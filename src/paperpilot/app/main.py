"""PaperPilot backend API (Part 2).

Run:  uvicorn paperpilot.app.main:app --app-dir src --reload     then open http://127.0.0.1:8000

Every error is returned as {"error": {"code", "message", "retryable"}} so the
interface can show a plain message and offer a retry when it makes sense.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import replace
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import errors
from .answer_backend import AnswerBackend, UnavailableBackend, make_backend, validate_record
from .config import CORE_SPLITS, Settings, load_settings
from .schemas import (
    AnswerRecord,
    AskRequest,
    CreateSessionRequest,
    Paper,
    PaperSummary,
    Session,
)
from .sessions import SessionStore

log = logging.getLogger("paperpilot")
WEB_DIR = Path(__file__).resolve().parents[3] / "frontend"


def _error(status: int, code: str, message: str, retryable: bool) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={"error": {"code": code, "message": message, "retryable": retryable}},
    )


def create_app(settings: Settings | None = None, backend: AnswerBackend | None = None) -> FastAPI:
    settings = settings or load_settings()
    app = FastAPI(title="PaperPilot API", version="0.1.0")
    store = SessionStore(settings.session_dir)

    # The backend is created lazily so a misconfigured backend (for example
    # ANSWER_BACKEND=core before Part 1's module exists) gives a clear error
    # on each request instead of stopping the server from starting.
    state: dict[str, AnswerBackend] = {}
    if backend is not None:
        state["backend"] = backend

    def get_backend() -> AnswerBackend:
        if "backend" not in state:
            state["backend"] = make_backend(settings.answer_backend, settings.mock_fail)
        return state["backend"]

    # ---------- error handling ----------

    @app.exception_handler(errors.AppError)
    async def _app_error(_: Request, exc: errors.AppError) -> JSONResponse:
        return _error(exc.status_code, exc.code, exc.message, exc.retryable)

    @app.exception_handler(RequestValidationError)
    async def _bad_request(_: Request, exc: RequestValidationError) -> JSONResponse:
        first = exc.errors()[0] if exc.errors() else {}
        field = ".".join(str(p) for p in first.get("loc", []) if p != "body")
        msg = first.get("msg", "Invalid request.")
        return _error(400, "invalid_request", f"{field}: {msg}" if field else msg, False)

    @app.exception_handler(Exception)
    async def _unexpected(_: Request, exc: Exception) -> JSONResponse:
        log.exception("Unhandled error", exc_info=exc)
        # Same as errors.AppError's defaults: an unknown failure is not assumed to be retryable.
        return _error(500, "internal_error", "Something went wrong on our side.", False)

    # ---------- API ----------

    def require_backend() -> AnswerBackend:
        """The backend, or a 503 if it could not start. Used by every route that serves
        paper or session content, so nothing is shown while the answer backend is down."""
        backend = get_backend()
        if isinstance(backend, UnavailableBackend):
            raise errors.BackendUnavailable(backend.reason)
        return backend

    @app.get("/api/health")
    def health() -> dict:
        # Reports the backend actually in use, not the one asked for in ANSWER_BACKEND: a
        # core that failed to start shows as unavailable. Always 200, so the interface loads
        # and can show the problem.
        backend = state.get("backend")
        if isinstance(backend, UnavailableBackend):
            return {"status": "unavailable", "backend": backend.name}
        return {"status": "ok", "backend": backend.name if backend else settings.answer_backend}

    @app.get("/api/papers", response_model=list[PaperSummary])
    def list_papers() -> list[PaperSummary]:
        return get_backend().list_papers()

    @app.get("/api/papers/{doc_id}", response_model=Paper)
    def get_paper(doc_id: str) -> Paper:
        return get_backend().get_paper(doc_id)

    @app.get("/api/papers/{doc_id}/sections", response_model=list[str])
    def list_sections(doc_id: str) -> list[str]:
        return [s.name for s in get_backend().get_paper(doc_id).sections]

    @app.post("/api/sessions", response_model=Session, status_code=201)
    def create_session(body: CreateSessionRequest) -> Session:
        backend = get_backend()
        backend.get_paper(body.doc_id)  # 404 if the paper does not exist
        return store.create(body.doc_id, backend.name)

    @app.get("/api/sessions/{session_id}", response_model=Session)
    def get_session(session_id: str) -> Session:
        require_backend()
        return store.get(session_id)

    @app.post("/api/sessions/{session_id}/questions", response_model=AnswerRecord)
    async def ask(session_id: str, body: AskRequest) -> AnswerRecord:
        backend = require_backend()
        session = store.get(session_id)
        paper = await run_in_threadpool(backend.get_paper, session.doc_id)
        # Known limitation: two questions sent at the same moment in one session both see
        # the history as it was before either answer. No turn is lost (add_turn re-reads
        # the file under a lock); the interface sends one question at a time.
        try:
            raw = await asyncio.wait_for(
                run_in_threadpool(backend.answer, body.question, session.doc_id, session.turns),
                timeout=settings.answer_timeout_seconds,
            )
        except asyncio.TimeoutError:
            # The worker thread cannot be cancelled, so Part 1's LLM client must use its own
            # HTTP timeout shorter than ANSWER_TIMEOUT_SECONDS (see docs/part2-application.md).
            raise errors.BackendTimeout() from None
        # Validate before saving: a malformed record, or one citing text that is not in
        # the paper, is never stored or shown (N4).
        record = validate_record(raw, session.doc_id, paper)
        store.add_turn(session_id, body.question, record, backend.name)
        return record

    # ---------- web interface ----------

    # The interface is served only once frontend/index.html exists.
    if (WEB_DIR / "index.html").exists():
        app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")

        @app.get("/", include_in_schema=False)
        def index() -> FileResponse:
            return FileResponse(WEB_DIR / "index.html")

    return app


def papers_by_id(split: str, paper_ids: tuple[str, ...]) -> list:
    """The QASPER papers named in CORE_PAPER_IDS, in the order given.

    Only a development split is read (the settings refuse "test"), so a held-out paper can
    never be loaded this way: its ID is simply not found. A missing ID stops the start-up
    with its name in the server log.
    """
    from paperpilot.core.dataset import load_qasper
    from paperpilot.core.documents import from_qasper

    if split not in CORE_SPLITS:  # checked again here, before any data is read
        raise ValueError(f"CORE_SPLIT must be one of {', '.join(CORE_SPLITS)}")
    wanted, found = set(paper_ids), {}
    for row in load_qasper(split):
        if str(row["id"]) in wanted:
            found[str(row["id"])] = row
            if len(found) == len(wanted):
                break
    missing = [i for i in paper_ids if i not in found]
    if missing:
        raise LookupError(f"CORE_PAPER_IDS not in the {split} split: {', '.join(missing)}")
    return [from_qasper(found[i]) for i in paper_ids]


def create_configured_app(settings: Settings | None = None) -> FastAPI:
    """The app `uvicorn paperpilot.app.main:app` serves, chosen by ANSWER_BACKEND.

    mock: fixed answers from two made-up papers (default; no data or model needed).
    core: Part 1's AI core on the CORE_PAPER_IDS papers, or else the first CORE_PAPERS
    papers, from the CORE_SPLIT QASPER split. If
    the core cannot start (data not downloaded, encoder missing, no local model), the
    server still starts and every request returns 503 with the reason.
    """
    settings = settings or load_settings()
    if settings.answer_backend != "core":
        return create_app(settings)
    try:
        from paperpilot.core import bootstrap

        model = None  # Part 1's default: deterministic sentence selection, no LLM
        if settings.core_model == "local":
            from paperpilot.core.provider import LocalChat

            model = LocalChat.from_env()
        if settings.core_paper_ids:
            papers = papers_by_id(settings.core_split, settings.core_paper_ids)
        else:
            papers = bootstrap.development_papers(settings.core_split, settings.core_papers)
        return bootstrap.build_app(papers, workspace_id=f"qasper-{settings.core_split}",
                                   settings=settings, model=model)
    except Exception as exc:  # noqa: BLE001 - any start-up failure becomes a clear 503
        # The details (which may include file paths) go to the server log only; the client
        # gets a fixed message.
        log.exception("ANSWER_BACKEND=core could not start: %s", type(exc).__name__)
        reason = ("The AI core could not start. See the server log for details. Check that the "
                  "QASPER data and the encoder are downloaded, or use ANSWER_BACKEND=mock.")
        # Its own session folder, apart from mock sessions in SESSION_DIR, as a working core has.
        fallback = replace(settings, session_dir=settings.session_dir / "core" / "unavailable")
        return create_app(fallback, UnavailableBackend(reason))


app = create_configured_app()
