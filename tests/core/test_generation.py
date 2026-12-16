"""No model downloads, credentials or live HTTP calls."""

import json
from dataclasses import replace

import httpx
import numpy as np
import pytest

from paperpilot.app import errors
from paperpilot.app.answer_backend import CoreBackend, check_citations
from paperpilot.core.documents import from_qasper
from paperpilot.core.generation import generate, InvalidCitation, VERIFY
from paperpilot.core.provider import LocalChat
from paperpilot.core.retrieval import Scope
from paperpilot.core.retrieval.bm25 import BM25
from paperpilot.core.service import AnswerService

TEXT = "We ran ten trials."
QUESTION = "How many trials?"


class Encoder:
    def encode(self, texts):
        return np.ones((len(texts), 2))


class Mock:
    def __init__(self, *, verified=True, **changes):
        self.payload = dict(answer_type="extractive", answer="ten", status="supported",
                            citations=[{"id": "s0", "quote": TEXT}])
        self.payload.update(changes)
        self.verified = verified
        self.calls = []

    def complete(self, instruction, data):
        self.calls.append(data)
        if instruction == VERIFY:
            return {"verified": self.verified}
        return self.payload


def paper():
    return from_qasper({"id": "private-doc", "title": "Sample", "abstract": "",
                        "full_text": {"section_name": ["Methods"],
                                      "paragraphs": [["  " + TEXT + " Next step."]]}})


def backend(model):
    return CoreBackend(module=AnswerService([paper()], workspace_id="private-lab",
                                           encoder=Encoder(), model=model))


@pytest.mark.parametrize("kind,text,status", [
    ("extractive", "ten", "supported"),
    ("abstractive", "They performed ten trials.", "supported"),
    ("abstractive", "There were multiple trials.", "inferred"),
    ("yes_no", "Yes", "supported"), ("yes_no", "No", "supported"),
])
def test_success_round_trip(kind, text, status):
    model = Mock(answer_type=kind, answer=text, status=status)
    api = backend(model)
    doc_id = api.list_papers()[0].doc_id
    question = {"Yes": "Were ten trials run?", "No": "Were eleven trials run?"}.get(text, QUESTION)
    record = api.answer(question, doc_id, [])
    check_citations(record, api.get_paper(doc_id))
    assert (record.answer_type, record.answer, record.status) == (kind, text, status)
    assert record.evidence[0].model_dump() == {
        "paragraph_id": doc_id + ":s0:p0", "section": "Methods", "sentence_ids": [0], "quote": TEXT}
    assert model.calls[1]["sentences"] == {"s0": TEXT}
    assert "private" not in json.dumps(model.calls)
    assert record.question_id != api.answer(question, doc_id, []).question_id


@pytest.mark.parametrize("changes", [
    {"answer_type": "unanswerable", "status": "not_in_paper", "answer": "", "citations": []},
    {"citations": []}, {"answer": "eleven"}, {"verified": False},
])
def test_refuse_without_support(changes):
    record = backend(Mock(**changes)).answer(QUESTION, paper().doc_id, [])
    assert record.status == "not_in_paper" and record.answer_type == "unanswerable"
    assert record.evidence == [] and record.clarifications


@pytest.mark.parametrize("key,quote", [("s99", TEXT), ("s1", TEXT), ("s0", TEXT.lower()),
                                       ("s0", TEXT + " "), ("s0", "ten")])
def test_reject_invented_or_inexact_citations(key, quote):
    model = Mock(citations=[{"id": key, "quote": quote}])
    with pytest.raises(errors.InvalidCitation):
        backend(model).answer(QUESTION, paper().doc_id, [])
    assert len(model.calls) == 1


def test_reject_foreign_versions_before_generation():
    doc = paper()
    scope = Scope("lab", doc.doc_id, doc.document_version)
    hit = BM25(doc, scope=scope).search("trials", scope=scope)[0]

    class StaleIndex:
        def search(self, *args, **kwargs):
            return [replace(hit, locator=replace(hit.locator, document_version="stale"))]

    model = Mock()
    with pytest.raises(InvalidCitation):
        generate(doc, StaleIndex(), scope, QUESTION, model)
    with pytest.raises(PermissionError):
        generate(doc, StaleIndex(), replace(scope, doc_id="other"), QUESTION, model)
    assert not model.calls


def test_missing_document_and_empty_retrieval():
    model = Mock()
    api = backend(model)
    with pytest.raises(errors.NotFound):
        api.answer(QUESTION, "unknown", [])
    assert api.answer("???", paper().doc_id, []).status == "not_in_paper"
    assert not model.calls


@pytest.mark.parametrize("changes", [{"answer_type": "yes_no", "answer": "Maybe"},
                                     {"verified": "false"}, {"extra": "invalid"}])
def test_malformed_output(changes):
    with pytest.raises(errors.MalformedOutput):
        backend(Mock(**changes)).answer(QUESTION, paper().doc_id, [])


def test_local_provider_round_trip_and_privacy(monkeypatch):
    def handler(request):
        assert request.url.host == "127.0.0.1"
        assert request.headers["authorization"] == "Bearer dummy-secret"
        assert b"dummy-secret" not in request.content and b"private" not in request.content
        body = json.loads(request.content)
        assert body["model"] == "fixture"
        data = {"verified": True} if body["messages"][0]["content"] == VERIFY else Mock().payload
        return httpx.Response(200, json={"choices": [{"finish_reason": "stop",
                                                      "message": {"content": json.dumps(data)}}]})

    monkeypatch.setenv("LLM_MODEL", "fixture")
    monkeypatch.setenv("LLM_API_KEY", "dummy-secret")
    model = LocalChat.from_env()
    model._transport = httpx.MockTransport(handler)
    assert backend(model).answer(QUESTION, paper().doc_id, []).answer == "ten"


@pytest.mark.parametrize("status,error", [(401, errors.AuthError), (429, errors.RateLimited),
                                          (503, errors.BackendUnavailable),
                                          (302, errors.BackendUnavailable),
                                          (200, errors.MalformedOutput),
                                          (0, errors.BackendTimeout)])
def test_provider_failure_is_not_a_refusal(status, error):
    def handler(request):
        if not status:
            raise httpx.ReadTimeout("sensitive")
        return httpx.Response(status, text="sensitive")

    model = LocalChat("fixture", transport=httpx.MockTransport(handler))
    with pytest.raises(error) as caught:
        backend(model).answer(QUESTION, paper().doc_id, [])
    assert "sensitive" not in str(caught.value)
