"""Offline checks that the integration checkpoint passes a working system and catches broken ones."""

import importlib.util
import json
from pathlib import Path

import httpx
import numpy as np
import pytest

from paperpilot.core.baseline import SentenceBaseline
from paperpilot.core.provider import LocalChat, ProviderUnavailable
from paperpilot.evaluation.checkpoint import MISLEADING, quotes_are_exact, run_checkpoint
from paperpilot.evaluation.regression import verify

ROOT = Path(__file__).resolve().parents[2]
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


@pytest.mark.parametrize("split", ["test", "Test", "test[:5]", "validation+test", "", None])
def test_only_development_splits_are_accepted_and_nothing_else_is_loaded(split, tmp_path, monkeypatch):
    manifest = json.loads((ROOT / "eval" / "regression_set.json").read_text(encoding="utf-8"))
    for allowed in ("train", "validation"):
        verify(dict(manifest, source_split=allowed))
    path = ROOT / "scripts" / "integration_checkpoint.py"
    spec = importlib.util.spec_from_file_location("integration_checkpoint", path)
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    (tmp_path / "eval").mkdir()
    (tmp_path / "eval" / "regression_set.json").write_text(
        json.dumps(dict(manifest, source_split=split)), encoding="utf-8")
    monkeypatch.setattr(script, "ROOT", tmp_path)
    monkeypatch.setattr("sys.argv", ["integration_checkpoint.py"])
    for name in ("load_qasper", "load_encoder"):
        monkeypatch.setattr(script, name, lambda *_: pytest.fail("data was loaded"))
    with pytest.raises(ValueError, match="development split"):
        script.main()


def test_a_missing_split_is_rejected():
    manifest = json.loads((ROOT / "eval" / "regression_set.json").read_text(encoding="utf-8"))
    del manifest["source_split"]
    with pytest.raises(ValueError, match="development split"):
        verify(manifest)
