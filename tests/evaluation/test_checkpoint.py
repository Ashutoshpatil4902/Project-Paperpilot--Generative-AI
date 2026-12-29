"""Offline checks that the integration checkpoint passes a working system and catches broken ones."""

import httpx
import numpy as np
import pytest

from paperpilot.core.baseline import SentenceBaseline
from paperpilot.core.provider import LocalChat, ProviderUnavailable
from paperpilot.evaluation.checkpoint import MISLEADING, quotes_are_exact, run_checkpoint

TEXT = "The corpus contains ninety annotated dialogues."


class Encoder:
    def encode(self, texts):
        return np.ones((len(texts), 2))


class Down:
    def complete(self, instruction, data):
        raise ProviderUnavailable()


def row(key):
    answer = {"unanswerable": False, "extractive_spans": [TEXT], "yes_no": None,
              "free_form_answer": "", "evidence": [TEXT], "highlighted_evidence": [TEXT]}
    return {"id": key, "title": "", "abstract": "",
            "full_text": {"section_name": ["Data"], "paragraphs": [[TEXT]]},
            "figures_and_tables": {"caption": [], "file": []},
            "qas": {"question_id": ["q-" + key],
                    "question": ["How many annotated dialogues does the corpus contain?"],
                    "answers": [{"answer": [answer]}]}}


def run(tmp_path, model, broken=None):
    questions = [{"paper_id": k, "question_id": "q-" + k} for k in ("a", "b")]
    return run_checkpoint([row("a"), row("b"), row("unused")], questions, encoder=Encoder(),
                          model=model, session_dir=tmp_path,
                          broken=broken or {"backend_unavailable": Down()})


def failed(report):
    return {(s["journey"], s["step"]) for s in report["steps"] if s["status"] == "fail"}


def test_working_system_passes_and_upload_is_reported_as_missing(tmp_path):
    rejected = LocalChat("m", transport=httpx.MockTransport(lambda _: httpx.Response(401)))
    report = run(tmp_path, SentenceBaseline(),
                 {"backend_unavailable": Down(), "auth_failed": rejected})
    assert report["result"] == "pass", failed(report)
    assert report["not_built"] == ["J1 upload a PDF"]
    assert {s["journey"] for s in report["steps"]} == {"J1", "J2", "J3", "J4", "J5"}
    assert report["regression_metrics"]["Questions"] == 2
    assert report["regression_metrics"]["Evidence F1"] == 1.0
    assert TEXT not in str(report)  # IDs and counts only, never paper text.


def test_model_that_answers_everything_fails_the_misleading_questions(tmp_path):
    class Gullible:
        def complete(self, instruction, data):
            if "answer" in data:
                return {"verified": True}
            key, text = next(iter(data["sentences"].items()))
            return {"answer_type": "extractive", "answer": text, "status": "supported",
                    "citations": [{"id": key, "quote": text}]}

    report = run(tmp_path, Gullible())
    assert report["result"] == "fail"
    assert ("J4", "no claim is shown for a misleading question") in failed(report)


def test_model_that_is_down_fails_instead_of_counting_as_a_refusal(tmp_path):
    report = run(tmp_path, Down())
    assert report["result"] == "fail"
    assert {"J2", "J3", "J4", "J5"} <= {journey for journey, _ in failed(report)}


def test_a_failure_with_the_wrong_code_is_caught(tmp_path):
    report = run(tmp_path, SentenceBaseline(), {"auth_failed": Down()})
    assert failed(report) == {("J5", "auth_failed: clear error and nothing saved")}


def test_altered_quote_is_not_exact():
    paper = {"sections": [{"paragraphs": [{"paragraph_id": "p", "sentences": [TEXT]}]}]}
    for quote, pid, expected in [(TEXT, "p", True), (TEXT.lower(), "p", False), (TEXT, "x", False)]:
        record = {"evidence": [{"quote": quote, "paragraph_id": pid}]}
        assert quotes_are_exact(record, paper) is expected


def test_enough_misleading_questions_and_no_missing_papers(tmp_path):
    assert len(set(MISLEADING)) >= 10
    with pytest.raises(ValueError):
        run_checkpoint([row("a")], [{"paper_id": "z", "question_id": "q"}], encoder=Encoder(),
                       model=SentenceBaseline(), broken={}, session_dir=tmp_path)
