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
    # Used only when answer_backend == "core": which QASPER papers Part 1 loads, and which model.
    core_split: str = "validation"
    core_papers: int = 5
    core_model: str = "sentence"


def _positive_seconds(name: str, default: str) -> float:
    raw = os.getenv(name, default).strip()
    try:
        value = float(raw)
    except ValueError:
        value = 0.0
    if value <= 0:
        raise ValueError(f"{name} must be a positive number of seconds, got '{raw}'. Check your .env file.")
    return value


CORE_SPLITS = ("train", "validation")  # never "test": it is the held-out evaluation split
CORE_MODELS = ("sentence", "local")


def _choice(name: str, default: str, allowed: tuple[str, ...]) -> str:
    value = os.getenv(name, default).strip().lower()
    if value not in allowed:
        raise ValueError(f"{name} must be one of {', '.join(allowed)}, got '{value}'. Check your .env file.")
    return value


def _positive_int(name: str, default: str) -> int:
    raw = os.getenv(name, default).strip()
    if not raw.isdigit() or int(raw) <= 0:
        raise ValueError(f"{name} must be a whole number above 0, got '{raw}'. Check your .env file.")
    return int(raw)


def load_settings() -> Settings:
    load_dotenv(override=False)
    return Settings(
        answer_backend=os.getenv("ANSWER_BACKEND", "mock").strip().lower(),
        session_dir=Path(os.getenv("SESSION_DIR", "var/sessions")),
        answer_timeout_seconds=_positive_seconds("ANSWER_TIMEOUT_SECONDS", "60"),
        mock_fail=os.getenv("MOCK_FAIL", "").strip().lower(),
        core_split=_choice("CORE_SPLIT", "validation", CORE_SPLITS),
        core_papers=_positive_int("CORE_PAPERS", "5"),
        core_model=_choice("CORE_MODEL", "sentence", CORE_MODELS),
    )
