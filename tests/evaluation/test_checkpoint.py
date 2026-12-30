"""Offline checks that the integration checkpoint passes a working system and catches broken ones."""

import importlib.util
from pathlib import Path

import httpx
import numpy as np
import pytest

from paperpilot.core.baseline import SentenceBaseline
from paperpilot.core.provider import LocalChat, ProviderUnavailable
from paperpilot.evaluation.checkpoint import MISLEADING, quotes_are_exact, run_checkpoint
from paperpilot.evaluation.splits import ids_hash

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
    return {(s["journey"], s["step"]) for s in report["execution"]["steps"] if s["status"] == "fail"}


def test_working_system_passes_and_upload_is_reported_as_missing(tmp_path):
    rejected = LocalChat("m", transport=httpx.MockTransport(lambda _: httpx.Response(401)))
    report = run(tmp_path, SentenceBaseline(),
                 {"backend_unavailable": Down(), "auth_failed": rejected})
    assert report["execution"]["result"] == "pass", failed(report)
    assert report["execution"]["not_built"] == ["J1 upload a PDF"]
    assert {s["journey"] for s in report["execution"]["steps"]} == {"J1", "J2", "J3", "J4", "J5"}
    assert report["answer_quality"]["all_questions"]["Questions"] == 2
    assert report["answer_quality"]["all_questions"]["Evidence F1"] == 1.0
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
    assert report["execution"]["result"] == "fail"
    assert ("J4", "no claim is shown for a misleading question") in failed(report)


def test_model_that_is_down_fails_instead_of_counting_as_a_refusal(tmp_path):
    report = run(tmp_path, Down())
    assert report["execution"]["result"] == "fail"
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


def checkpoint_script():
    path = Path(__file__).resolve().parents[2] / "scripts" / "integration_checkpoint.py"
    spec = importlib.util.spec_from_file_location("integration_checkpoint", path)
    script = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(script)
    return script


def manifest(**changes):
    """A valid set in memory. The protected evaluation files are not touched."""
    return {"source_split": "validation", "sha256": ids_hash(["q1"]),
            "questions": [{"paper_id": "p", "question_id": "q1"}], **changes}


@pytest.mark.parametrize("split", [
    "test", "heldout", "dev", "Test", " test", "validation ", "", None, 0, True, ["validation"],
    {"train": 1}, "test[:5]", "validation[:5]", "train+test", "validation+test"])
def test_other_splits_never_reach_the_loader(split, monkeypatch):
    script = checkpoint_script()
    monkeypatch.setattr(script, "load_qasper", lambda *_: pytest.fail("the loader was called"))
    with pytest.raises(ValueError, match="development split"):
        script.load_development_rows(manifest(source_split=split))


def test_a_missing_split_never_reaches_the_loader(monkeypatch):
    script, missing = checkpoint_script(), manifest()
    del missing["source_split"]
    monkeypatch.setattr(script, "load_qasper", lambda *_: pytest.fail("the loader was called"))
    with pytest.raises(ValueError, match="development split"):
        script.load_development_rows(missing)


@pytest.mark.parametrize("split", ["train", "validation"])
def test_development_splits_are_loaded_by_exact_name(split, monkeypatch):
    script, calls = checkpoint_script(), []
    monkeypatch.setattr(script, "load_qasper", lambda name: calls.append(name) or [])
    assert script.load_development_rows(manifest(source_split=split)) == [] and calls == [split]


def test_execution_can_pass_while_the_answers_are_wrong(tmp_path):
    rows = [row("a"), row("b")]
    for item in rows:
        item["qas"]["answers"][0]["answer"][0].update(extractive_spans=["forty"], evidence=["Other."])
    questions = [{"paper_id": k, "question_id": "q-" + k} for k in ("a", "b")]
    report = run_checkpoint(rows, questions, encoder=Encoder(), model=SentenceBaseline(),
                            session_dir=tmp_path, broken={"backend_unavailable": Down()})
    quality = report["answer_quality"]
    assert report["execution"]["result"] == "pass"
    assert quality["answers_shown"] == 2 and quality["shown_exact_match"] == 0
    assert quality["shown_answer_f1"] == [0.0, 0.0]
