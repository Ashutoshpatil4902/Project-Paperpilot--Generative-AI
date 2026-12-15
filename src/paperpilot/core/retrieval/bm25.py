"""Single-document BM25 over available sources. No model or corpus download."""

import heapq
import math
import re
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass

from ..documents import Document
from ..evidence import locate
from . import Result, Scope

# Unicode letters/digits, decimal components and common scientific language names.
# Split hyphens, slashes and underscores so BERT-base also matches BERT.
_TERM = re.compile(r"\d+(?:\.\d+)+(?:e[+-]?\d+)?|[^\W_]+(?:\+\+|#)?")


def tokenize(text: str) -> list[str]:
    """Normalize only for scoring. Never apply normalization to source offsets."""
    return _TERM.findall(unicodedata.normalize("NFKC", text).casefold())


@dataclass(frozen=True)
class BM25Config:
    k1: float = 1.2
    b: float = 0.75

    def __post_init__(self):
        for value in (self.k1, self.b):
            if type(value) not in (int, float) or not math.isfinite(value):
                raise ValueError("Parameters must be finite numbers")
        if self.k1 <= 0 or not 0 <= self.b <= 1:
            raise ValueError("Expected k1 > 0 and 0 <= b <= 1")


class BM25:
    """Build one inverted index per scope. Tie order follows Document.sources()."""

    def __init__(self, document: Document, *, scope: Scope, config: BM25Config = BM25Config()):
        if (scope.doc_id, scope.document_version) != (document.doc_id, document.document_version):
            raise PermissionError("Document outside retrieval scope")
        self._scope = scope
        self._document = document
        self._sources = []
        lengths = []
        postings = defaultdict(list)
        for source in document.sources():
            if source.source_type not in scope.source_types:
                continue
            counts = Counter(tokenize(source.raw))
            if not counts:
                continue
            position = len(self._sources)
            self._sources.append(source)
            lengths.append(counts.total())
            for term, count in counts.items():
                postings[term].append((position, count))

        # Precompute each term's contribution once per source. Positive IDF keeps
        # frequent terms usable in small papers and single-paragraph documents.
        n = len(lengths)
        average = sum(lengths) / n if n else 1
        norm = [config.k1 * (1 - config.b + config.b * length / average) for length in lengths]
        self._weights = {}
        for term, entries in postings.items():
            df = len(entries)
            idf = math.log1p((n - df + 0.5) / (df + 0.5))
            self._weights[term] = [
                (i, idf * tf * (config.k1 + 1) / (tf + norm[i])) for i, tf in entries
            ]

    def search(self, query: str, *, scope: Scope, top_k: int = 5) -> list[Result]:
        if scope != self._scope:
            raise PermissionError("Retrieval scope mismatch")
        if type(top_k) is not int or top_k < 0:
            raise ValueError("top_k must be a nonnegative integer")
        if not top_k:
            return []
        scores = defaultdict(float)
        for term in sorted(set(tokenize(query))):
            for position, weight in self._weights.get(term, ()):
                scores[position] += weight
        ranked = heapq.nsmallest(top_k, scores, key=lambda i: (-scores[i], i))
        results = []
        for rank, i in enumerate(ranked, 1):
            source = self._sources[i]
            # Preserve the full raw source. The quote excludes outer whitespace
            # because paragraph evidence must start and end inside sentences.
            start = len(source.raw) - len(source.raw.lstrip())
            end = len(source.raw.rstrip())
            locator = locate(self._document, source.source_id, start, end)
            results.append(Result(rank, scores[i], "bm25", source, locator))
        return results
