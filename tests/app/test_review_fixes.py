"""Tests for the fixes from Krishna's review of PR #6.

1. Answers citing text that is not in the paper are rejected (N4).
2. Exceptions from Part 1's module become clear error codes, not a generic 500.
3. Smaller items: retryable flag on internal errors, per-turn backend, timeout setting.
"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from paperpilot.app.answer_backend import CoreBackend, MockBackend
from paperpilot.app.config import Settings, load_settings
from paperpilot.app.main import create_app
from paperpilot.app.mock_data import MOCK_PAPERS

REAL_QUOTE = MOCK_PAPERS[0]["sections"][1]["paragraphs"][0]["sentences"][0]
SECOND_SENTENCE = MOCK_PAPERS[0]["sections"][1]["paragraphs"][0]["sentences"][1]


def client_for(tmp_path: Path, backend) -> TestClient:
    settings = Settings(answer_backend="mock", session_dir=tmp_path / "s", answer_timeout_seconds=5, mock_fail="")
    return TestClient(create_app(settings, backend), raise_server_exceptions=False)


def ask(client: TestClient, doc_id: str = "mock-0001"):
    sid = client.post("/api/sessions", json={"doc_id": doc_id}).json()["session_id"]
    return sid, client.post(f"/api/sessions/{sid}/questions", json={"question": "Which baselines?"})


# ---------- 1. citations must exist in the paper ----------


class _FixedAnswer(MockBackend):
    def __init__(self, evidence):
        super().__init__()
        self.evidence = evidence

    def answer(self, question, doc_id, history):
        return {"question_id": "q", "doc_id": doc_id, "answer": "x", "answer_type": "extractive",
                "status": "supported", "evidence": self.evidence}


def ev(section="Experiments", paragraph_id="p-010", sentence_ids=(0,), quote=REAL_QUOTE):
    return {"section": section, "paragraph_id": paragraph_id, "sentence_ids": list(sentence_ids), "quote": quote}


@pytest.mark.parametrize(
    "evidence",
    [
        [ev(quote="made-up quote")],                              # invented quote
        [ev(section="Nope", paragraph_id="p-999")],               # paragraph not in the paper
        [ev(paragraph_id="p-011")],                               # real quote, wrong paragraph
        [ev(section="Conclusion")],                               # wrong section label
        [ev(sentence_ids=(7,))],                                  # sentence id out of range
        [ev(), ev(quote="one good, one invented")],               # every item is checked
        [ev(sentence_ids=(0,), quote=SECOND_SENTENCE)],           # real quote, wrong sentence id
        [ev(sentence_ids=(1, 0), quote=REAL_QUOTE)],              # sentence ids out of order
        [ev(sentence_ids=(0, 0), quote=REAL_QUOTE)],              # repeated sentence id
        [ev(sentence_ids=(0, 1), quote=REAL_QUOTE)],              # cites 2 sentences, quotes the 1st
        [ev(sentence_ids=(0, 1), quote=SECOND_SENTENCE)],         # cites 2 sentences, quotes the 2nd
    ],
    ids=["invented-quote", "unknown-paragraph", "wrong-paragraph", "wrong-section",
         "bad-sentence-id", "one-bad-item", "wrong-sentence-id", "unordered-ids", "repeated-id",
         "extra-last-sentence", "extra-first-sentence"],
)
def test_invented_citations_are_rejected_and_not_saved(tmp_path, evidence):
    client = client_for(tmp_path, _FixedAnswer(evidence))
    sid, r = ask(client)
    assert r.status_code == 502
    assert r.json()["error"]["code"] == "invalid_citation"
    assert client.get(f"/api/sessions/{sid}").json()["turns"] == []


@pytest.mark.parametrize(
    "evidence",
    [
        ev(sentence_ids=(1,), quote=SECOND_SENTENCE),                      # the right sentence
        ev(sentence_ids=(0, 1), quote=REAL_QUOTE + " " + SECOND_SENTENCE),  # quote over two sentences
        ev(sentence_ids=(0, 1), quote=REAL_QUOTE[-20:] + " " + SECOND_SENTENCE[:15]),  # across the boundary
        ev(sentence_ids=(), quote=SECOND_SENTENCE),                         # no ids: whole paragraph
    ],
    ids=["second-sentence", "two-sentences", "across-boundary", "no-sentence-ids"],
)
def test_quote_inside_the_cited_sentences_is_accepted(tmp_path, evidence):
    client = client_for(tmp_path, _FixedAnswer([evidence]))
    _, r = ask(client)
    assert r.status_code == 200


def test_real_citation_with_extra_whitespace_is_accepted(tmp_path):
    client = client_for(tmp_path, _FixedAnswer([ev(quote="  " + REAL_QUOTE.replace(" ", "  "))]))
    _, r = ask(client)
    assert r.status_code == 200


# ---------- 2. Part 1 exceptions are translated ----------


class RateLimitError(Exception):
    """Same class name as common LLM SDK errors."""


class AuthenticationError(Exception):
    pass


def fake_core(answer_exc=None, paper_exc=None, paper=None):
    paper_data = MOCK_PAPERS[0] if paper is None else paper

    def get_paper(doc_id):
        if paper_exc:
            raise paper_exc
        return paper_data

    def answer(question, doc_id, history):
        raise answer_exc

    return SimpleNamespace(
        list_papers=lambda: [{"doc_id": "mock-0001", "title": "t", "num_sections": 3}],
        get_paper=get_paper,
        answer=answer,
    )


def test_unknown_paper_keyerror_becomes_404(tmp_path):
    client = client_for(tmp_path, CoreBackend(module=fake_core(paper_exc=KeyError("zzz"))))
    r = client.get("/api/papers/zzz")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"


def test_unreadable_paper_data_becomes_malformed_output(tmp_path):
    client = client_for(tmp_path, CoreBackend(module=fake_core(paper={"doc_id": "x"})))
    r = client.get("/api/papers/x")
    assert r.status_code == 502
    assert r.json()["error"]["code"] == "malformed_output"


@pytest.mark.parametrize(
    "exc,status,code",
    [
        (RateLimitError("slow down"), 429, "rate_limited"),
        (AuthenticationError("bad key"), 503, "auth_failed"),
        (TimeoutError("read timed out"), 504, "llm_timeout"),
        (RuntimeError("bug in Part 1"), 500, "internal_error"),
    ],
)
def test_part1_exceptions_become_clear_errors(tmp_path, exc, status, code):
    client = client_for(tmp_path, CoreBackend(module=fake_core(answer_exc=exc)))
    sid, r = ask(client)
    assert r.status_code == status
    assert r.json()["error"]["code"] == code
    assert client.get(f"/api/sessions/{sid}").json()["turns"] == []


# ---------- 3. smaller review items ----------


def test_internal_error_is_not_marked_retryable(tmp_path):
    client = client_for(tmp_path, CoreBackend(module=fake_core(answer_exc=RuntimeError("bug"))))
    _, r = ask(client)
    assert r.json()["error"]["retryable"] is False


def test_each_turn_records_its_backend(tmp_path):
    client = client_for(tmp_path, MockBackend())
    sid, r = ask(client)
    assert r.status_code == 200
    assert client.get(f"/api/sessions/{sid}").json()["turns"][0]["backend"] == "mock"


@pytest.mark.parametrize("value", ["abc", "0", "-5"])
def test_invalid_timeout_setting_gives_clear_message(monkeypatch, value):
    monkeypatch.setenv("ANSWER_TIMEOUT_SECONDS", value)
    with pytest.raises(ValueError, match="ANSWER_TIMEOUT_SECONDS must be a positive number"):
        load_settings()
