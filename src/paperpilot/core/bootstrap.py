"""Compose Part 1 with the existing FastAPI backend without changing its defaults."""

import hashlib
import json
from collections.abc import Iterable
from dataclasses import replace
from functools import lru_cache
from itertools import islice

from ..app.answer_backend import CoreBackend
from ..app.config import Settings, load_settings
from .baseline import SentenceBaseline
from .dataset import load_qasper
from .documents import Document, from_qasper, from_upload
from .generation import Model
from .retrieval.semantic import Encoder, load_encoder
from .service import AnswerService


@lru_cache(maxsize=1)
def cached_encoder() -> Encoder:
    """Share only the offline encoder across workspaces, never document indexes."""
    return load_encoder(offline=True)


def development_papers(split: str, limit: int) -> list[Document]:
    if split not in ("train", "validation") or type(limit) is not int or limit <= 0:
        raise ValueError("Choose train or validation and a positive paper count")
    return [from_qasper(row) for row in islice(load_qasper(split), limit)]


def build_app(documents: Iterable[Document], *, workspace_id: str,
              settings: Settings | None = None, encoder: Encoder | None = None,
              model: Model | None = None):
    """The caller supplies authorized immutable snapshots for a single workspace."""
    from ..app.main import create_app

    settings = settings or load_settings()
    docs = tuple(documents)
    if not isinstance(workspace_id, str) or not workspace_id.strip() or not docs:
        raise ValueError("A workspace and at least one paper are required")
    if any(not isinstance(doc, Document) or not doc.paragraph_lookup() for doc in docs):
        raise ValueError("Each paper must contain parsed paragraph text")
    service = AnswerService(
        docs, workspace_id=workspace_id,
        encoder=cached_encoder() if encoder is None else encoder,
        model=SentenceBaseline() if model is None else model,
    )
    # Part 2 sessions contain only doc_id. A changed snapshot must never reopen
    # a prior session against different evidence, even after a process restart.
    versions = sorted((doc.doc_id, doc.document_version) for doc in docs)
    namespace = hashlib.sha256(json.dumps([workspace_id, versions]).encode()).hexdigest()
    scoped = replace(settings, answer_backend="core",
                     session_dir=settings.session_dir / "core" / namespace)
    return create_app(settings=scoped, backend=CoreBackend(module=service))


def create_demo():
    """Local Uvicorn factory using a parsed example and three validation papers."""
    text = "The research team ran ten training trials. Each trial lasted two hours."
    example = from_upload(
        "training-example", title="Training trials (synthetic example)", abstract="",
        sections=[("Methods", [text])], parser_version="demo-v1", source_bytes=text.encode(),
    )
    return build_app([example, *development_papers("validation", 3)], workspace_id="demo")
