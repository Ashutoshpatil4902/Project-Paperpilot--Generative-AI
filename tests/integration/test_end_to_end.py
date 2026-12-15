"""Offline Part 1 -> Part 2 -> Part 3 integration, with no network or disk models."""

import numpy as np
import pytest
from fastapi.testclient import TestClient

from paperpilot.app.config import Settings
from paperpilot.core import bootstrap
from paperpilot.core.documents import from_qasper, from_upload
from paperpilot.core.evidence import reconstruct, resolve_api_evidence
from paperpilot.core.provider import ProviderUnavailable
from paperpilot.evaluation.gold import paragraph_lookup
from paperpilot.evaluation.metrics import from_answer_record

TEXT = "The research team ran ten training trials."
QUESTION = "How many training trials did the team run?"


class Encoder:
    def encode(self, texts):
        return np.ones((len(texts), 2))


def upload(version="v1"):
    return from_upload("example", title="Example", abstract="", parser_version=version,
                       source_bytes=TEXT.encode(), sections=[("Methods", ["", "  " + TEXT + "  "])])


def client(path, docs, workspace="test", **kwargs):
    settings = Settings("mock", path, 5, "")
    return TestClient(bootstrap.build_app(docs, workspace_id=workspace, settings=settings,
                                           encoder=Encoder(), **kwargs))


def session(api, doc):
    response = api.post("/api/sessions", json={"doc_id": doc.doc_id})
    assert response.status_code == 201 and response.json()["backend"] == "core"
    return "/api/sessions/" + response.json()["session_id"]


def test_upload_session_citation_and_replay(tmp_path):
    doc = upload()
    with client(tmp_path, [doc]) as api:
        assert api.get("/api/health").json()["backend"] == "core"
        assert api.get("/api/papers").json()[0]["doc_id"] == doc.doc_id
        assert api.get("/api/papers/" + doc.doc_id).json() == doc.to_paper()
        url = session(api, doc)
        record = api.post(url + "/questions", json={"question": QUESTION}).json()
        assert record["answer"] == TEXT and record["status"] == "supported"
        citation, = record["evidence"]
        assert citation["paragraph_id"] == "upload:example:s0:p1"
        loc = resolve_api_evidence(doc, doc.document_version, citation)
        assert loc.char_start == 2 and reconstruct(doc, loc) == TEXT
        refusal = api.post(url + "/questions", json={"question": "Which planets orbit Mars?"}).json()
        assert refusal["status"] == "not_in_paper" and not refusal["evidence"]
    with client(tmp_path, [doc]) as reopened:
        turns = reopened.get(url).json()["turns"]
        assert [t["answer"] for t in turns] == [record, refusal]
    for docs, workspace in [([upload("v2")], "test"), ([doc], "different")]:
        with client(tmp_path, docs, workspace) as other:
            assert other.get(url).status_code == 404


def test_qasper_to_evaluation_and_cached_encoder(tmp_path, monkeypatch):
    row = {"id": "p", "full_text": {"section_name": ["Methods"], "paragraphs": [[" " + TEXT]]},
           "qas": {"question_id": ["original-42"], "question": [QUESTION]}}
    calls = []
    monkeypatch.setattr(bootstrap, "load_qasper", lambda split: [row])
    monkeypatch.setattr(bootstrap, "load_encoder", lambda offline: calls.append(offline) or Encoder())
    bootstrap.cached_encoder.cache_clear()
    try:
        doc, = bootstrap.development_papers("train", 1)
        assert doc == from_qasper(row)
        settings = Settings("mock", tmp_path, 5, "")
        for workspace in ("one", "two"):
            app = bootstrap.build_app([doc], workspace_id=workspace, settings=settings)
            with TestClient(app) as api:
                url = session(api, doc)
                record = api.post(url + "/questions", json={"question": QUESTION}).json()
                qid = row["qas"]["question_id"][0]
                pred = from_answer_record(dict(record, question_id=qid), paragraph_lookup(row))
                assert pred["question_id"] == qid != record["question_id"]
                assert pred["predicted_evidence"] == [" " + TEXT]
                assert pred["unknown_citations"] == 0
        assert calls == [True]
    finally:
        bootstrap.cached_encoder.cache_clear()


@pytest.mark.parametrize("failure,status,code", [
    (TimeoutError(), 504, "llm_timeout"),
    (ProviderUnavailable(), 503, "backend_unavailable"),
    ({"answer": "missing fields"}, 502, "malformed_output"),
    (dict(answer_type="extractive", answer="ten", status="supported",
          citations=[{"id": "s0", "quote": TEXT.lower()}]), 502, "invalid_citation"),
    (dict(answer_type="extractive", answer="ten", status="supported",
          citations=[{"id": "s999", "quote": TEXT}]), 502, "invalid_citation"),
])
def test_failure_never_persists(tmp_path, failure, status, code):
    class Broken:
        def complete(self, instruction, data):
            if isinstance(failure, Exception):
                raise failure
            return failure

    doc = upload()
    with client(tmp_path, [doc], model=Broken()) as api:
        url = session(api, doc)
        result = api.post(url + "/questions", json={"question": QUESTION})
        assert result.status_code == status and result.json()["error"]["code"] == code
        assert api.get(url).json()["turns"] == []


def test_bad_inputs(tmp_path, monkeypatch):
    monkeypatch.setattr(bootstrap, "load_qasper", lambda split: pytest.fail("unexpected data access"))
    for split, limit in [("test", 1), ("train", 0), ("validation", True)]:
        with pytest.raises(ValueError):
            bootstrap.development_papers(split, limit)
    doc = upload()
    for docs in ([], [doc, doc], [None]):
        with pytest.raises(ValueError):
            client(tmp_path, docs)
    with client(tmp_path, [doc]) as api:
        assert api.post("/api/sessions", json={"doc_id": "other"}).status_code == 404
        url = session(api, doc)
        assert api.post(url + "/questions", json={"question": " "}).status_code == 400
        assert api.get(url).json()["turns"] == []
