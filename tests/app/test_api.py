"""API tests for Part 2. Run with:  pytest -q"""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from paperpilot.app.answer_backend import MockBackend
from paperpilot.app.config import Settings
from paperpilot.app.main import create_app


def make_client(tmp_path: Path, fail_mode: str = "", backend=None, timeout: float = 5) -> TestClient:
    settings = Settings(
        answer_backend="mock",
        session_dir=tmp_path / "sessions",
        answer_timeout_seconds=timeout,
        mock_fail=fail_mode,
    )
    return TestClient(create_app(settings, backend or MockBackend(fail_mode=fail_mode)))


@pytest.fixture
def client(tmp_path: Path) -> TestClient:
    return make_client(tmp_path)


def new_session(client: TestClient, doc_id: str = "mock-0001") -> str:
    r = client.post("/api/sessions", json={"doc_id": doc_id})
    assert r.status_code == 201, r.text
    return r.json()["session_id"]


# ---------- happy path ----------


def test_health(client):
    assert client.get("/api/health").json()["status"] == "ok"


def test_list_papers_and_sections(client):
    papers = client.get("/api/papers").json()
    assert {p["doc_id"] for p in papers} == {"mock-0001", "mock-0002"}
    sections = client.get("/api/papers/mock-0001/sections").json()
    assert sections == ["Introduction", "Experiments", "Conclusion"]


def test_answer_has_shared_format_and_real_quotes(client):
    sid = new_session(client)
    r = client.post(f"/api/sessions/{sid}/questions", json={"question": "Which baseline models were compared?"})
    assert r.status_code == 200, r.text
    rec = r.json()
    assert set(rec) >= {"question_id", "doc_id", "answer", "answer_type", "status", "evidence"}
    assert rec["doc_id"] == "mock-0001"
    assert rec["status"] in {"supported", "inferred"}
    # Every quote must be exact text from the cited paragraph.
    paper = client.get("/api/papers/mock-0001").json()
    paras = {p["paragraph_id"]: p["sentences"] for s in paper["sections"] for p in s["paragraphs"]}
    for ev in rec["evidence"]:
        assert ev["quote"] in " ".join(paras[ev["paragraph_id"]])


def test_unanswerable_question_offers_clarification(client):
    sid = new_session(client)
    rec = client.post(f"/api/sessions/{sid}/questions", json={"question": "How many GPUs were used?"}).json()
    assert rec["status"] == "not_in_paper"
    assert rec["evidence"] == []
    assert rec["clarifications"]


def test_session_keeps_five_questions_with_follow_ups(client, tmp_path):
    """Part 2 'done when': five questions in one session, including follow-ups."""
    sid = new_session(client)
    questions = [
        "Which baseline models were compared?",
        "And their accuracy?",
        "How much faster does the compact encoder train?",
        "What about future work?",
        "How many GPUs were used?",
    ]
    for q in questions:
        assert client.post(f"/api/sessions/{sid}/questions", json={"question": q}).status_code == 200
    session = client.get(f"/api/sessions/{sid}").json()
    assert [t["question"] for t in session["turns"]] == questions
    # Saved to disk so it can be replayed (N3).
    assert (tmp_path / "sessions" / f"{sid}.json").exists()


def test_session_survives_app_restart(tmp_path):
    first = make_client(tmp_path)
    sid = new_session(first)
    first.post(f"/api/sessions/{sid}/questions", json={"question": "Which baseline models were compared?"})
    second = make_client(tmp_path)  # new app, same session folder
    assert len(second.get(f"/api/sessions/{sid}").json()["turns"]) == 1


# ---------- input validation ----------


@pytest.mark.parametrize("body", [{}, {"question": ""}, {"question": "   "}, {"question": "x" * 2001}])
def test_bad_question_is_rejected(client, body):
    sid = new_session(client)
    r = client.post(f"/api/sessions/{sid}/questions", json=body)
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "invalid_request"


def test_unknown_paper_and_session(client):
    assert client.post("/api/sessions", json={"doc_id": "nope"}).json()["error"]["code"] == "not_found"
    assert client.get("/api/sessions/" + "0" * 32).status_code == 404
    # Path-traversal style ids are refused, not looked up on disk.
    assert client.get("/api/sessions/..%2F..%2Fetc%2Fpasswd").status_code == 404


# ---------- failure handling ----------


@pytest.mark.parametrize(
    "mode,status,code,retryable",
    [
        ("timeout", 504, "llm_timeout", True),
        ("rate_limit", 429, "rate_limited", True),
        ("auth", 503, "auth_failed", False),
        ("malformed", 502, "malformed_output", True),
    ],
)
def test_backend_failures_return_clear_errors_and_save_nothing(tmp_path, mode, status, code, retryable):
    client = make_client(tmp_path, fail_mode=mode)
    sid = new_session(client)
    r = client.post(f"/api/sessions/{sid}/questions", json={"question": "Which baseline models?"})
    assert r.status_code == status
    assert r.json()["error"] == {"code": code, "message": r.json()["error"]["message"], "retryable": retryable}
    # A failed question is never recorded as a completed turn.
    assert client.get(f"/api/sessions/{sid}").json()["turns"] == []


def test_broken_key_then_recovery(tmp_path):
    """Part 2 'done when': recover from a deliberately broken API key without crashing."""
    backend = MockBackend(fail_mode="auth")
    client = make_client(tmp_path, backend=backend)
    sid = new_session(client)
    assert client.post(f"/api/sessions/{sid}/questions", json={"question": "Which baseline models?"}).status_code == 503
    backend.fail_mode = ""  # key fixed
    assert client.post(f"/api/sessions/{sid}/questions", json={"question": "Which baseline models?"}).status_code == 200


class _BadBackend(MockBackend):
    def __init__(self, payload):
        super().__init__()
        self.payload = payload

    def answer(self, question, doc_id, history):
        return self.payload


@pytest.mark.parametrize(
    "payload",
    [
        {"answer": "missing fields"},
        # Claims to be supported but cites nothing: must not be shown as checked.
        {"question_id": "q", "doc_id": "mock-0001", "answer": "x", "answer_type": "extractive",
         "status": "supported", "evidence": []},
        # Answer for a different paper.
        {"question_id": "q", "doc_id": "mock-0002", "answer": "x", "answer_type": "unanswerable",
         "status": "not_in_paper", "evidence": []},
    ],
)
def test_malformed_backend_output_is_never_shown(tmp_path, payload):
    client = make_client(tmp_path, backend=_BadBackend(payload))
    sid = new_session(client)
    r = client.post(f"/api/sessions/{sid}/questions", json={"question": "Which baseline models?"})
    assert r.status_code == 502
    assert client.get(f"/api/sessions/{sid}").json()["turns"] == []


class _SlowBackend(MockBackend):
    def answer(self, question, doc_id, history):
        import time

        time.sleep(1.0)
        return super().answer(question, doc_id, history)


def test_slow_backend_times_out(tmp_path):
    client = make_client(tmp_path, backend=_SlowBackend(), timeout=0.2)
    sid = new_session(client)
    r = client.post(f"/api/sessions/{sid}/questions", json={"question": "Which baseline models?"})
    assert r.status_code == 504
    assert r.json()["error"]["retryable"] is True


def test_core_backend_not_installed_gives_clear_error(tmp_path):
    settings = Settings(answer_backend="core", session_dir=tmp_path, answer_timeout_seconds=5, mock_fail="")
    client = TestClient(create_app(settings))
    r = client.get("/api/papers")
    assert r.status_code == 503
    assert r.json()["error"]["code"] == "backend_unavailable"
