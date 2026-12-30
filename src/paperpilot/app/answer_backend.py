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


def validate_record(raw: Any, doc_id: str, paper: Paper | None = None) -> AnswerRecord:
    """Turn backend output into an AnswerRecord, or raise MalformedOutput / InvalidCitation.

    When `paper` is given, every evidence item is also checked against the paper's
    text, so an answer citing a made-up quote or paragraph is never shown (N4).
    """
    try:
        record = raw if isinstance(raw, AnswerRecord) else AnswerRecord.model_validate(raw)
    except ValidationError as exc:
        raise errors.MalformedOutput() from exc
    if record.doc_id != doc_id:
        # An answer about a different paper must never be shown in this session.
        raise errors.MalformedOutput("The answer service returned an answer for a different paper.")
    if paper is not None:
        check_citations(record, paper)
    return record


def _normalize(text: str) -> str:
    return " ".join(text.split())


def check_citations(record: AnswerRecord, paper: Paper) -> None:
    """Raise InvalidCitation unless every evidence item exists in the paper.

    An evidence item is valid only if its paragraph exists in the paper, its section
    label matches that paragraph's section, its sentence ids are in range, sorted,
    unique and consecutive, the quote is exact text from those cited sentences
    (whitespace differences are ignored), and the quote needs every cited sentence:
    it must not fit without the first or the last one. An item without sentence ids
    is checked against the whole paragraph.
    """
    paragraphs = {
        para.paragraph_id: (section.name, para.sentences)
        for section in paper.sections
        for para in section.paragraphs
    }
    for item in record.evidence:
        where = f"paragraph '{item.paragraph_id}'"
        if item.paragraph_id not in paragraphs:
            raise errors.InvalidCitation(f"The answer cited {where}, which is not in this paper.")
        section_name, sentences = paragraphs[item.paragraph_id]
        if item.section != section_name:
            raise errors.InvalidCitation(
                f"The answer cited {where} under section '{item.section}', "
                f"but it belongs to '{section_name}'."
            )
        ids = item.sentence_ids
        if any(i < 0 or i >= len(sentences) for i in ids):
            raise errors.InvalidCitation(f"The answer cited a sentence that does not exist in {where}.")
        if ids and ids != list(range(ids[0], ids[0] + len(ids))):
            raise errors.InvalidCitation(
                f"The answer cited sentences in {where} that are not in order or not next to each other."
            )
        cited = [sentences[i] for i in ids] if ids else sentences
        quote = _normalize(item.quote)
        if quote not in _normalize(" ".join(cited)):
            where_text = f"the cited sentences of {where}" if ids else where
            raise errors.InvalidCitation(f"The answer quoted text that is not in {where_text}.")
        # The ids must match what the quote covers: if the quote still fits without the
        # first or the last cited sentence, the answer cited (and would highlight) too much.
        if len(ids) > 1 and (quote in _normalize(" ".join(cited[1:]))
                             or quote in _normalize(" ".join(cited[:-1]))):
            raise errors.InvalidCitation(
                f"The answer cited more sentences in {where} than its quote covers."
            )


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

    def __init__(self, module_name: str = "paperpilot_core", module: Any = None):
        if module is not None:  # tests pass a fake module directly
            self._core = module
            return
        try:
            self._core = importlib.import_module(module_name)
        except ImportError as exc:
            raise errors.BackendUnavailable(
                f"ANSWER_BACKEND=core but module '{module_name}' is not installed yet."
            ) from exc

    def list_papers(self) -> list[PaperSummary]:
        raw = self._call(self._core.list_papers)
        return self._parse(lambda: [PaperSummary.model_validate(p) for p in raw])

    def get_paper(self, doc_id: str) -> Paper:
        paper = self._call(self._core.get_paper, doc_id, doc_id=doc_id)
        if paper is None:
            raise errors.NotFound(f"No paper with id '{doc_id}'.")
        return self._parse(lambda: Paper.model_validate(paper))

    def answer(self, question: str, doc_id: str, history: list[Turn]) -> AnswerRecord:
        plain_history = [{"question": t.question, "answer": t.answer.model_dump()} for t in history]
        raw = self._call(self._core.answer, question, doc_id, plain_history, doc_id=doc_id)
        return validate_record(raw, doc_id)

    @staticmethod
    def _parse(build):
        try:
            return build()
        except ValidationError as exc:
            raise errors.MalformedOutput("Part 1 returned paper data we could not read.") from exc

    @staticmethod
    def _call(fn, *args, doc_id: str | None = None):
        """Call Part 1 and translate its exceptions into errors the API can explain.

        Part 1 may raise paperpilot.app.errors types directly. Other exceptions are
        mapped by type, or by class name for LLM SDK errors, so Part 1 does not have to
        import Part 2's classes. Anything unknown stays a 500 internal_error.
        """
        try:
            return fn(*args)
        except errors.AppError:
            raise
        except LookupError as exc:  # KeyError, IndexError
            raise errors.NotFound(f"No paper with id '{doc_id}'." if doc_id else "Not found.") from exc
        except ValidationError as exc:
            raise errors.MalformedOutput() from exc
        except TimeoutError as exc:
            raise errors.BackendTimeout() from exc
        except Exception as exc:
            name = type(exc).__name__.lower()
            if "ratelimit" in name:
                raise errors.RateLimited() from exc
            if any(k in name for k in ("authentication", "permissiondenied", "unauthorized")):
                raise errors.AuthError() from exc
            if "timeout" in name:
                raise errors.BackendTimeout() from exc
            raise


class UnavailableBackend:
    """Stands in when the real backend could not start, so the server still runs and every
    request gets a clear 503 explaining why, instead of the server failing to start."""

    name = "unavailable"

    def __init__(self, reason: str):
        self.reason = reason

    def _fail(self, *_: Any) -> Any:
        raise errors.BackendUnavailable(self.reason)

    list_papers = get_paper = answer = _fail


def make_backend(name: str, mock_fail: str = "") -> AnswerBackend:
    if name == "mock":
        return MockBackend(fail_mode=mock_fail)
    if name == "core":
        return CoreBackend()
    raise errors.BackendUnavailable(f"Unknown ANSWER_BACKEND '{name}'. Use 'mock' or 'core'.")
