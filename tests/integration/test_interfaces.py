"""Offline checks for the examples and component boundaries in docs/interfaces.md."""

import json
import re
from importlib.util import find_spec
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from paperpilot.app.answer_backend import CoreBackend, validate_record
from paperpilot.app.config import Settings
from paperpilot.app.main import create_app
from paperpilot.app.schemas import AnswerRecord, Paper
from paperpilot.core.dataset import extract_passages

CONTRACT = Path(__file__).resolve().parents[2] / "docs" / "interfaces.md"


@pytest.fixture
def examples():
    blocks = re.findall(r"```json\n(.*?)\n```", CONTRACT.read_text(encoding="utf-8"), re.S)
    paper, locators, answer = map(json.loads, blocks)
    return paper, locators, answer


def source(text):
    return {
        "id": "demo-1",
        "full_text": {"section_name": ["Methods"], "paragraphs": [["", " ", text]]},
    }


def test_documented_source_positions_and_quotes(examples):
    """Check the proposed locator examples independently of the legacy API."""
    paper, locators, answer = examples
    paragraph, heading, caption = locators
    passage, = extract_passages(source(paragraph["raw"]))
    section, = paper["sections"]
    para, = section["paragraphs"]
    citation, = answer["evidence"]
    assert passage.paper_id == paper["doc_id"] == answer["doc_id"]
    assert passage.section_id == heading["source_id"] == paragraph["section_id"]
    assert heading["raw"] == section["name"] == citation["section"]
    assert passage.passage_id == paragraph["source_id"] == para["paragraph_id"]
    assert citation["paragraph_id"] == passage.passage_id
    assert caption["source_id"] == f"{passage.paper_id}:f0"
    assert caption["caption_kind"] == "table"
    assert {item["document_version"] for item in locators} == {"v1"}
    for item in locators:
        assert item["doc_id"] == paper["doc_id"]
        start, end = item["char_start"], item["char_end"]
        assert 0 <= start < end <= len(item["raw"])
        assert item["raw"][start:end] == item["quote"]
    assert citation["sentence_ids"] == paragraph["sentence_ids"] == [1]
    assert para["sentences"][1] == citation["quote"] == paragraph["quote"]
    assert validate_record(answer, paper["doc_id"], Paper(**paper)).model_dump() == answer


def test_core_adapter_through_fastapi(tmp_path, examples):
    paper, _, answer = examples
    doc_id = paper["doc_id"]
    summary = {"doc_id": doc_id, "title": paper["title"], "num_sections": 1}
    followup = dict(answer, question_id="user-demo-2", answer_type="yes_no", answer="Yes")
    bad = dict(answer, question_id="user-demo-3", doc_id="other")
    service = SimpleNamespace(
        list_papers=Mock(return_value=[summary]),
        get_paper=Mock(side_effect=lambda key: paper if key == doc_id else None),
        answer=Mock(side_effect=[answer, followup, bad, TimeoutError()]),
    )
    settings = Settings("core", tmp_path, 5, "")
    with TestClient(create_app(settings, CoreBackend(module=service))) as client:
        assert client.get("/api/papers").json() == [summary]
        assert client.get(f"/api/papers/{doc_id}").json() == paper
        assert client.get("/api/papers/unknown").status_code == 404
        session = client.post("/api/sessions", json={"doc_id": doc_id})
        assert session.status_code == 201
        path = "/api/sessions/" + session.json()["session_id"]
        question = {"question": "How long did training last?"}
        assert client.post(path + "/questions", json=question).json() == answer
        service.answer.assert_called_once_with(question["question"], doc_id, [])
        second = {"question": "Was that ten epochs?"}
        assert client.post(path + "/questions", json=second).json() == followup
        service.answer.assert_called_with(second["question"], doc_id, [dict(question, answer=answer)])
        for status, code in [(502, "malformed_output"), (504, "llm_timeout")]:
            failure = client.post(path + "/questions", json=question)
            assert failure.status_code == status
            error = failure.json()["error"]
            assert error["code"] == code and error["retryable"] is True
        turns = client.get(path).json()["turns"]
        assert [turn["answer"] for turn in turns] == [answer, followup]


@pytest.mark.skipif(
    find_spec("paperpilot.evaluation.metrics") is None,
    reason="Evaluation adapter is on PR #2 until integration",
)
def test_qasper_prediction_boundary(examples):
    from paperpilot.evaluation.gold import paragraph_lookup, to_official_gold
    from paperpilot.evaluation.official_qasper_evaluator import get_answers_and_evidence
    from paperpilot.evaluation.metrics import from_answer_record

    _, locators, example = examples
    raw = "  " + locators[0]["raw"] + "  "
    row = source(raw)
    passage, = extract_passages(row)
    lookup = paragraph_lookup(row)
    assert lookup == {passage.passage_id: raw}
    assert passage.text == raw.strip()
    for kind, answer in [
        ("extractive", example["answer"]),
        ("abstractive", "They trained for ten epochs."),
        ("yes_no", "Yes"),
        ("yes_no", "No"),
        ("unanswerable", "This paper does not specify that."),
    ]:
        fields = dict(example, answer_type=kind, answer=answer)
        refusal = kind == "unanswerable"
        if refusal:
            fields.update(status="not_in_paper", evidence=[], clarifications=["Training duration?"])
        record = AnswerRecord(**fields)
        annotation = {
            "unanswerable": refusal,
            "extractive_spans": [answer] if kind == "extractive" else [],
            "free_form_answer": answer if kind == "abstractive" else "",
            "yes_no": (answer == "Yes") if kind == "yes_no" else None,
            "evidence": [] if refusal else [raw],
        }
        question = {
            "question_id": "qas-42",
            "question": "Synthetic question",
            "answers": [{"answer": annotation}],
        }
        gold = to_official_gold([dict(row, qas=[question])])
        reference, = get_answers_and_evidence(gold, False)["qas-42"]
        types = {"yes_no": "boolean", "unanswerable": "none"}
        assert reference["type"] == types.get(kind, kind)
        prediction = from_answer_record(
            dict(record.model_dump(), question_id=question["question_id"]), lookup
        )
        assert prediction["predicted_answer"] == reference["answer"]
        assert prediction["predicted_evidence"] == reference["evidence"]
        assert record.question_id == "user-demo-1"
        assert prediction["question_id"] == "qas-42"
        assert prediction["predicted_answer"] == ("Unanswerable" if refusal else answer)
        assert prediction["predicted_evidence"] == ([] if refusal else [raw])
        assert prediction["unknown_citations"] == 0
