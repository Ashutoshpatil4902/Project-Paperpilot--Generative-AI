"""Equal-weight reciprocal rank fusion within one trusted document scope."""

from dataclasses import replace

from ..documents import Document
from . import Result, Scope
from .bm25 import BM25
from .semantic import Encoder, Semantic

RRF_K = 60


def _fuse(rankings: tuple[list[Result], ...], scope: Scope,
          order: dict[str, int], top_k: int) -> list[Result]:
    scores: dict[str, float] = {}
    candidates: dict[str, Result] = {}
    for ranking in rankings:
        seen = set()
        for hit in ranking:
            key = hit.source.source_id
            loc = hit.locator
            if (loc.doc_id != scope.doc_id or loc.document_version != scope.document_version
                    or loc.source_id != key or key not in order
                    or loc.source_type != hit.source.source_type
                    or loc.source_type not in scope.source_types):
                raise PermissionError("Candidate outside retrieval scope")
            if key in seen:
                continue
            seen.add(key)
            candidates.setdefault(key, hit)
            scores[key] = scores.get(key, 0.0) + 1 / (RRF_K + hit.rank)

    ranked = sorted(scores, key=lambda key: (-scores[key], order[key]))
    return [
        replace(candidates[key], rank=rank, score=scores[key], strategy="hybrid")
        for rank, key in enumerate(ranked[:top_k], 1)
    ]


class Hybrid:
    def __init__(self, document: Document, *, scope: Scope, encoder: Encoder):
        self._scope = scope
        self._lexical = BM25(document, scope=scope)
        self._semantic = Semantic(document, scope=scope, encoder=encoder)
        self._order = {s.source_id: i for i, s in enumerate(document.sources())
                       if s.source_type in scope.source_types}

    def search(self, query: str, *, scope: Scope, top_k: int = 5) -> list[Result]:
        if scope != self._scope:
            raise PermissionError("Retrieval scope mismatch")
        if type(top_k) is not int or top_k < 0:
            raise ValueError("top_k must be a nonnegative integer")
        if not top_k or not self._order:
            return []
        # Fuse before truncation so a shared lower-ranked source can win at k=1.
        rankings = tuple(index.search(query, scope=scope, top_k=len(self._order))
                         for index in (self._lexical, self._semantic))
        return _fuse(rankings, scope, self._order, top_k)
