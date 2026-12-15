"""Cosine retrieval over a single versioned paper using static sentence embeddings."""

from typing import Protocol

import numpy as np

from ..documents import Document
from ..evidence import locate
from . import Result, Scope

MODEL = "minishlab/potion-retrieval-32M"
REVISION = "6fc8051fab2a1e0ee76689cf08c853792ac285e7"


class Encoder(Protocol):
    def encode(self, sentences: list[str]) -> np.ndarray: ...


def load_encoder(*, offline: bool = True) -> Encoder:
    """Load once per service. Downloads require explicit opt-in."""
    from huggingface_hub import snapshot_download
    from model2vec import StaticModel

    path = snapshot_download(
        MODEL, revision=REVISION, local_files_only=offline, token=False,
        allow_patterns=["*.json", "model.safetensors"],
    )
    return StaticModel.from_pretrained(path, max_length=None)


def _unit_vectors(encoder: Encoder, texts: list[str]) -> np.ndarray:
    rows = np.asarray(encoder.encode(texts), dtype=np.float32)
    if rows.ndim != 2 or rows.shape[0] != len(texts) or not rows.shape[1]:
        raise ValueError("Expected one embedding per input")
    norms = np.linalg.norm(rows, axis=1, keepdims=True)
    if not np.isfinite(norms).all():
        raise ValueError("Invalid embedding")
    return np.divide(rows, norms, out=np.zeros_like(rows), where=norms > 0)


class Semantic:
    def __init__(self, document: Document, *, scope: Scope, encoder: Encoder):
        if (scope.doc_id, scope.document_version) != (document.doc_id, document.document_version):
            raise PermissionError("Document outside retrieval scope")
        self._scope = scope
        self._document = document
        self._encoder = encoder
        self._sources = [
            s for s in document.sources()
            if s.source_type in scope.source_types and any(c.isalnum() for c in s.raw)
        ]
        if self._sources:
            self._vectors = _unit_vectors(encoder, [s.raw for s in self._sources])

    def search(self, query: str, *, scope: Scope, top_k: int = 5) -> list[Result]:
        if scope != self._scope:
            raise PermissionError("Retrieval scope mismatch")
        if type(top_k) is not int or top_k < 0:
            raise ValueError("top_k must be a nonnegative integer")
        if not top_k or not self._sources or not any(c.isalnum() for c in query):
            return []
        vector = _unit_vectors(self._encoder, [query])[0]
        scores = self._vectors @ vector
        # Keep document order for ties and omit zero vectors and nonpositive matches.
        ranked = np.argsort(-scores, kind="stable")
        results = []
        for i in ranked[:top_k]:
            if scores[i] <= 0:
                break
            source = self._sources[i]
            raw = source.raw
            locator = locate(self._document, source.source_id,
                             len(raw) - len(raw.lstrip()), len(raw.rstrip()))
            results.append(Result(len(results) + 1, float(scores[i]), "semantic", source, locator))
        return results
