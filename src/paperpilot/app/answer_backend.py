"""The boundary between the application (Part 2) and the AI core (Part 1).

The API only talks to an `AnswerBackend`. Two implementations exist:

* `MockBackend` - returns records in the shared answer format from two made-up
  papers, so the API and interface can be built before Part 1's module exists.
* `CoreBackend` - calls Part 1's `answer(question, doc_id, history)` once it is
  merged. Selected with ANSWER_BACKEND=core.

Whatever the backend returns is validated against `AnswerRecord` before it is
saved or shown, so malformed output never reaches the user as a real answer.
"""

from __future__ import annotations

import importlib
import re
import uuid
from typing import Any, Protocol

from pydantic import ValidationError

from . import errors
from .mock_data import MOCK_PAPERS
from .schemas import AnswerRecord, Paper, PaperSummary, Turn

_WORD = re.compile(r"[a-z0-9][a-z0-9\-]*")
_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "did", "do", "does", "for", "from", "how",
    "in", "is", "it", "of", "on", "or", "paper", "the", "this", "to", "used", "use", "was",
    "were", "what", "which", "who", "why", "with", "they", "their", "authors", "about",
}


class AnswerBackend(Protocol):
    name: str

    def list_papers(self) -> list[PaperSummary]: ...

    def get_paper(self, doc_id: str) -> Paper: ...

    def answer(self, question: str, doc_id: str, history: list[Turn]) -> AnswerRecord: ...


def validate_record(raw: Any, doc_id: str) -> AnswerRecord:
    """Turn backend output into an AnswerRecord, or raise MalformedOutput."""
    try:
        record = raw if isinstance(raw, AnswerRecord) else AnswerRecord.model_validate(raw)
    except ValidationError as exc:
        raise errors.MalformedOutput() from exc
    if record.doc_id != doc_id:
        # An answer about a different paper must never be shown in this session.
        raise errors.MalformedOutput("The answer service returned an answer for a different paper.")
    return record


def _tokens(text: str) -> set[str]:
    return {w for w in _WORD.findall(text.lower()) if w not in _STOPWORDS and len(w) > 2}


class MockBackend:
    """Fixed-behaviour backend for development. Not an AI system: it picks the
    sentences with the most word overlap so the interface has realistic data."""

    name = "mock"

    def __init__(self, fail_mode: str = ""):
        self._papers = {p["doc_id"]: Paper.model_validate(p) for p in MOCK_PAPERS}
        self.fail_mode = fail_mode

    def list_papers(self) -> list[PaperSummary]:
        return [
            PaperSummary(doc_id=p.doc_id, title=p.title, num_sections=len(p.sections))
            for p in self._papers.values()
        ]

    def get_paper(self, doc_id: str) -> Paper:
        try:
            return self._papers[doc_id]
        except KeyError:
            raise errors.NotFound(f"No paper with id '{doc_id}'.") from None

    def answer(self, question: str, doc_id: str, history: list[Turn]) -> AnswerRecord:
        self._maybe_fail()
        paper = self.get_paper(doc_id)
        # Very small stand-in for follow-up handling: reuse words from the previous question.
        query = _tokens(question)
        if history and len(query) < 3:
            query |= _tokens(history[-1].question)

        scored = []
        for section in paper.sections:
            for para in section.paragraphs:
                for i, sentence in enumerate(para.sentences):
                    overlap = len(query & _tokens(sentence))
                    if overlap:
                        scored.append((overlap, section.name, para.paragraph_id, i, sentence))
        scored.sort(key=lambda s: s[0], reverse=True)
        qid = f"user-{uuid.uuid4().hex[:12]}"

        if not scored or scored[0][0] < 2:
            return AnswerRecord(
                question_id=qid,
                doc_id=doc_id,
                answer="The paper does not appear to answer this question.",
                answer_type="unanswerable",
                status="not_in_paper",
                clarifications=[
                    f"What does the {s.name} section say?" for s in paper.sections[:3]
                ],
            )

        top = scored[:2]
        evidence = [
            {"section": s, "paragraph_id": p, "sentence_ids": [i], "quote": q}
            for _, s, p, i, q in top
        ]
        status = "supported" if len(top) == 1 or top[0][2] == top[1][2] else "inferred"
        return AnswerRecord(
            question_id=qid,
            doc_id=doc_id,
            answer=" ".join(q for *_, q in top),
            answer_type="extractive",
            status=status,
            evidence=evidence,
        )

    def _maybe_fail(self) -> None:
        if self.fail_mode == "timeout":
            raise errors.BackendTimeout()
        if self.fail_mode == "rate_limit":
            raise errors.RateLimited()
        if self.fail_mode == "auth":
            raise errors.AuthError()
        if self.fail_mode == "malformed":
            raise errors.MalformedOutput()


class CoreBackend:
    """Adapter for Part 1's module. Expects a module `paperpilot_core` exposing
    `list_papers()`, `get_paper(doc_id)` and `answer(question, doc_id, history)`.
    The exact names are confirmed in docs/interfaces.md before this is switched on."""

    name = "core"

    def __init__(self, module_name: str = "paperpilot_core"):
        try:
            self._core = importlib.import_module(module_name)
        except ImportError as exc:
            raise errors.BackendUnavailable(
                f"ANSWER_BACKEND=core but module '{module_name}' is not installed yet."
            ) from exc

    def list_papers(self) -> list[PaperSummary]:
        return [PaperSummary.model_validate(p) for p in self._core.list_papers()]

    def get_paper(self, doc_id: str) -> Paper:
        paper = self._core.get_paper(doc_id)
        if paper is None:
            raise errors.NotFound(f"No paper with id '{doc_id}'.")
        return Paper.model_validate(paper)

    def answer(self, question: str, doc_id: str, history: list[Turn]) -> AnswerRecord:
        plain_history = [{"question": t.question, "answer": t.answer.model_dump()} for t in history]
        return validate_record(self._core.answer(question, doc_id, plain_history), doc_id)


def make_backend(name: str, mock_fail: str = "") -> AnswerBackend:
    if name == "mock":
        return MockBackend(fail_mode=mock_fail)
    if name == "core":
        return CoreBackend()
    raise errors.BackendUnavailable(f"Unknown ANSWER_BACKEND '{name}'. Use 'mock' or 'core'.")
