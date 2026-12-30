"""Application settings, read once from environment variables (and a local .env file)."""

from __future__ import annotations

import os
import re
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
    # If set, exactly these QASPER papers are loaded, in this order, and core_papers is ignored.
    core_paper_ids: tuple[str, ...] = ()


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


# QASPER papers are identified by their arXiv ID, for example 1605.06083.
_PAPER_ID = re.compile(r"\d{4}\.\d{4,5}")
MAX_CORE_PAPER_IDS = 50


def _paper_ids(name: str) -> tuple[str, ...]:
    raw = os.getenv(name, "").strip()
    if not raw:
        return ()
    ids = tuple(part.strip() for part in raw.split(","))
    bad = [i for i in ids if not _PAPER_ID.fullmatch(i)]
    if bad:
        raise ValueError(f"{name} must be QASPER paper IDs separated by commas, such as "
                         f"1605.06083,1704.06194; not {', '.join(repr(b) for b in bad)}. "
                         "Check your .env file.")
    if len(set(ids)) != len(ids):
        raise ValueError(f"{name} lists the same paper twice. Check your .env file.")
    if len(ids) > MAX_CORE_PAPER_IDS:
        raise ValueError(f"{name} lists {len(ids)} papers; the most is {MAX_CORE_PAPER_IDS}.")
    return ids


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
        core_paper_ids=_paper_ids("CORE_PAPER_IDS"),
    )
