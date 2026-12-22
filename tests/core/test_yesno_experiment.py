"""Synthetic selection and provider fixtures only. No weights or dataset access."""

import hashlib
import json

import pytest

from paperpilot.core import yesno_experiment as exp
from paperpilot.core.documents import from_qasper
from paperpilot.core.generation import GENERATE, VERIFY, InvalidOutput, generate
from paperpilot.core.retrieval import Scope
from paperpilot.core.retrieval.bm25 import BM25


def rows():
    annotations = [[label, label] for label in (True, False) for _ in range(14)]
    annotations += [[True, False], [True], [False, None]]
    return [{"qas": {"question_id": [str(i)], "answers": [
        {"answer": [{"yes_no": label} for label in labels]}]}}
        for i, labels in enumerate(annotations)]


def test_reproducible_unanimous_sample():
    data = rows()
    data[0]["qas"]["answers"][0]["answer"][0]["unanswerable"] = True
    sample = exp.select(data)
    assert len(sample) == 20 and sum(v[2] for v in sample.values()) == 10
    assert not set(sample).intersection({"0", "28", "29", "30"})
    assert exp.manifest(sample) == exp.manifest(exp.select(data[::-1]))
    with pytest.raises(ValueError):
        exp.select(data + data)
    with pytest.raises(ValueError):
        exp.select(data[:12])


def test_default_cli_never_runs_model(monkeypatch, tmp_path):
    data = rows()
    monkeypatch.setattr(exp, "RESULTS", tmp_path)
    path = tmp_path / "yesno_validation_ids.json"
    path.write_text(json.dumps(exp.manifest(exp.select(data))))
    monkeypatch.setattr(exp, "load_qasper", lambda split: {"validation": data}[split])
    monkeypatch.setattr(exp, "load_encoder", lambda **kw: pytest.fail("encoder requested"))
    monkeypatch.setattr("sys.argv", ["experiment"])
    exp.main()
    path.write_text("{}")
    with pytest.raises(ValueError, match="frozen"):
        exp.main()


TEXT = "The test used independent samples."
QUERY = "Did the test use independent samples?"


class Fake:
    def __init__(self, answer="Yes", verify=True, quote=TEXT):
        self.calls = []
        self.answer, self.verify, self.quote = answer, verify, quote

    def complete(self, prompt, data):
        self.calls.append((prompt, data))
        if prompt == VERIFY:
            return {"verified": self.verify}
        if isinstance(self.answer, Exception):
            raise self.answer
        if self.answer is None:
            return dict(answer_type="unanswerable", answer="", status="not_in_paper", citations=[])
        return dict(answer_type="yes_no", answer=self.answer, status="supported",
                    citations=[{"id": "s0", "quote": self.quote}])


def setup_paper():
    doc = from_qasper({"id": "p", "full_text": {"section_name": ["Trial"],
                                               "paragraphs": [[TEXT]]}})
    scope = Scope("lab", doc.doc_id, doc.document_version)
    return doc, BM25(doc, scope=scope), scope


def test_frozen_context_and_unchanged_production(monkeypatch):
    doc, index, scope = setup_paper()
    production = Fake()
    assert generate(doc, index, scope, QUERY, production)["answer"] == "Yes"
    reference = json.loads((exp.RESULTS / "baseline_hybrid.json").read_text())
    assert hashlib.sha256((GENERATE + VERIFY).encode()).hexdigest()[:12] == reference["prompt_version"]
    original = index.search
    searches = []

    def spy(*args, **kwargs):
        searches.append(args)
        return original(*args, **kwargs)

    monkeypatch.setattr(index, "search", spy)
    model = Fake()
    a, b = exp.paired(doc, index, scope, model, "q", QUERY, True)
    assert len(searches) == 1
    assert model.calls[:2] == production.calls
    assert model.calls[0][1] == model.calls[2][1]
    assert model.calls[1] == model.calls[3]
    assert model.calls[2][0] == exp.PROMPTS["B"] != GENERATE
    assert all(f'"answer":"{label}"' in exp.PROMPTS["B"] for label in ("Yes", "No"))
    assert a["context_sha256"] == b["context_sha256"]
    assert a["correct"] and b["correct"]
    assert TEXT not in json.dumps([a, b]) and QUERY not in json.dumps([a, b])


@pytest.mark.parametrize("kwargs,outcome,attempt,abstained", [
    ({"answer": InvalidOutput()}, "parse_error", None, False),
    ({"answer": "Yes."}, "parse_error", True, False),
    ({"quote": TEXT + " "}, "citation_rejection", True, False),
    ({"verify": False}, "verification_rejection", True, True),
    ({"verify": "false"}, "parse_error", True, False),
    ({"answer": None}, "abstention", False, True),
    ({"answer": TimeoutError()}, "provider_error", None, False),
    ({"answer": "No"}, "answered", True, False),
])
def test_failure_attribution(kwargs, outcome, attempt, abstained):
    for trace in exp.paired(*setup_paper(), Fake(**kwargs), "q", QUERY, True):
        assert trace["outcome"] == outcome and not trace["correct"]
        assert trace["raw_boolean_attempt"] == attempt
        assert trace["abstained"] == abstained
        if kwargs.get("verify") is False:
            assert trace["raw_correct"] and trace["stage"] == "verification"


def test_accuracy_counts_refusals_and_errors():
    traces = []
    for i in range(20):
        model = Fake(answer="No" if i < 10 else None)
        traces.extend(exp.paired(*setup_paper(), model, str(i), QUERY, i >= 10))
    assert exp.summarize(traces)["B"]["accuracy"] == 0.5
    with pytest.raises(ValueError):
        exp.summarize(traces[:-1])
