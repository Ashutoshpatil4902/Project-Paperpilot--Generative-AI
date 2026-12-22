"""Synthetic annotations and Milestone 9 trace records. No model or dataset access."""

import csv
import json

import numpy as np
import pytest

from paperpilot.core import evidence_failure_analysis as analysis
from paperpilot.core.documents import from_qasper
from paperpilot.core.evidence import locate

ROW = {
    "id": "p",
    "full_text": {"section_name": ["Trial"], "paragraphs": [["First trial.", "Second trial."]]},
    "qas": {"question_id": ["q"], "question": ["Was the first trial reported?"],
            "answers": [{"answer": [{"yes_no": True, "evidence": ["First trial."]}]}]},
}


@pytest.mark.parametrize("evidence,kind,hit", [
    ([], "no_annotation", "not_applicable"),
    (["FLOAT SELECTED: Figure 1"], "figure_table_only", "not_applicable"),
    ([" Other."], "unmapped", "unknown"),
    (["First   trial."], "paragraph", True),
    (["Second trial."], "paragraph", False),
    (["FLOAT SELECTED: Figure 1", "First trial."], "paragraph", True),
])
def test_coverage(evidence, kind, hit):
    doc = from_qasper(ROW)
    spans = {"s0": locate(doc, "p:s0:p0", 0, 12)}
    refs = [{"yes_no": False, "evidence": evidence},
            {"yes_no": None, "evidence": ["First trial."]}]
    assert analysis.coverage(doc, refs, spans) == (kind, hit)


@pytest.mark.parametrize("outcome,attempt,correct,answer", [
    ("parse_error", None, False, "not_delivered"),
    ("citation_rejection", True, False, "not_delivered"),
    ("verification_rejection", True, False, "not_delivered"),
    ("abstention", False, False, "not_delivered"),
    ("answered", False, False, "incorrect"),
    ("answered", True, True, "correct"),
])
def test_trace_classification(outcome, attempt, correct, answer):
    item = dict(outcome=outcome, context_sha256="hash", raw_boolean_attempt=attempt, correct=correct)
    result = analysis.classify(item, "hash")
    assert result["outcome"] == outcome and result["final_answer"] == answer
    assert result["no_boolean_attempt"] == ("unknown" if attempt is None else not attempt)
    assert result["scored_correct"] == correct


class Fixed:
    def encode(self, texts):
        return np.ones((len(texts), 2))


def test_absent_and_partial_trace_import(tmp_path):
    sample = {"q": (0, 0, True)}
    summary, records = analysis.analyze([ROW], sample, Fixed(), {})
    assert summary["annotations"] == {"paragraph": 1}
    assert summary["variants"]["A"]["observed_counts"]["parse_error"] == "unknown"
    assert records[0]["scored_correct"] == records[1]["no_boolean_attempt"] == "unknown"
    trace = dict(question_id="q", variant="B", context_sha256=records[0]["context_sha256"],
                 stage="verification", raw_boolean_attempt=True, raw_correct=True,
                 outcome="verification_rejection", abstained=True, correct=False)
    path = tmp_path / "trace.jsonl"
    path.write_text(json.dumps(trace) + "\n")
    traces = analysis.read_traces([path], sample)
    updated, paired = analysis.analyze([ROW], sample, Fixed(), traces)
    assert updated["variants"]["B"]["observed_counts"]["verification_rejection"] == 1
    assert paired[0] == records[0] and paired[1]["gold_in_prompt"] is True
    assert paired[1]["final_answer"] == "not_delivered"
    assert paired[1]["raw_correct"] is True and paired[1]["scored_correct"] is False
    analysis.write_report(tmp_path, updated, paired)
    output = (tmp_path / "report.json").read_text()
    assert "First trial." not in output and json.loads(output)["records"] == paired
    with (tmp_path / "questions.csv").open() as file:
        assert [r["outcome"] for r in csv.DictReader(file)] == ["unknown", "verification_rejection"]
    with pytest.raises(ValueError):
        analysis.read_traces([path, path], sample)
    with pytest.raises(ValueError):
        analysis.read_traces([path], {})
    with pytest.raises(ValueError):
        analysis.classify(trace, "different")
