"""Application settings, read once from environment variables (and a local .env file)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    answer_backend: str
    session_dir: Path
    answer_timeout_seconds: float
    mock_fail: str  # "", "timeout", "rate_limit", "auth", "malformed" - for demos and tests only


def _positive_seconds(name: str, default: str) -> float:
    raw = os.getenv(name, default).strip()
    try:
        value = float(raw)
    except ValueError:
        value = 0.0
    if value <= 0:
        raise ValueError(f"{name} must be a positive number of seconds, got '{raw}'. Check your .env file.")
    return value


def load_settings() -> Settings:
    load_dotenv(override=False)
    return Settings(
        answer_backend=os.getenv("ANSWER_BACKEND", "mock").strip().lower(),
        session_dir=Path(os.getenv("SESSION_DIR", "var/sessions")),
        answer_timeout_seconds=_positive_seconds("ANSWER_TIMEOUT_SECONDS", "60"),
        mock_fail=os.getenv("MOCK_FAIL", "").strip().lower(),
    )
