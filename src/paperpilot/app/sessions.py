"""Session store: one JSON file per session (requirement N3, reproducible session state).

Each file records the selected paper, which backend answered, every question
and every answer record, so a session can be inspected or replayed later.
Writes are atomic (write to a temp file, then rename) so a crash never leaves a
half-written session.
"""

from __future__ import annotations

import os
import re
import tempfile
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

from . import errors
from .schemas import AnswerRecord, Session, Turn

_SESSION_ID = re.compile(r"^[0-9a-f]{32}$")


class SessionStore:
    def __init__(self, directory: Path):
        self.directory = Path(directory)
        self.directory.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def _path(self, session_id: str) -> Path:
        # Only accept our own id format, so a request can never point at another file.
        if not _SESSION_ID.match(session_id):
            raise errors.NotFound(f"No session with id '{session_id}'.")
        return self.directory / f"{session_id}.json"

    def create(self, doc_id: str, backend: str) -> Session:
        session = Session(session_id=uuid.uuid4().hex, doc_id=doc_id, backend=backend)
        self._write(session)
        return session

    def get(self, session_id: str) -> Session:
        path = self._path(session_id)
        if not path.exists():
            raise errors.NotFound(f"No session with id '{session_id}'.")
        return Session.model_validate_json(path.read_text(encoding="utf-8"))

    def add_turn(
        self, session_id: str, question: str, answer: AnswerRecord, backend: str = "unknown"
    ) -> Session:
        # The lock serialises writes within one server process. Run the app with a single
        # worker: separate worker processes do not share this lock.
        with self._lock:
            session = self.get(session_id)
            session.turns.append(
                Turn(
                    question=question,
                    asked_at=datetime.now(timezone.utc),
                    answer=answer,
                    backend=backend,
                )
            )
            self._write(session)
        return session

    def _write(self, session: Session) -> None:
        path = self._path(session.session_id)
        fd, tmp = tempfile.mkstemp(dir=self.directory, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(session.model_dump_json(indent=2))
            os.replace(tmp, path)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise
