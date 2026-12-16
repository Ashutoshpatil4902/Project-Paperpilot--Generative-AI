"""Common retrieval boundary. The caller supplies a trusted scope on every search."""

from dataclasses import dataclass
from typing import Protocol

from ..documents import Source, SourceType
from ..evidence import EvidenceLocator


@dataclass(frozen=True)
class Scope:
    """Bound by the application after checking access, never taken from query text."""

    workspace_id: str
    doc_id: str
    document_version: str
    source_types: frozenset[SourceType] = frozenset({"paragraph"})

    def __post_init__(self):
        if not all(isinstance(s, str) and s.strip()
                   for s in (self.workspace_id, self.doc_id, self.document_version)):
            raise ValueError("A workspace and a versioned document are required")
        if not isinstance(self.source_types, frozenset) or not (
            self.source_types and self.source_types <= {"paragraph", "caption", "heading"}
        ):
            raise ValueError("Specify a nonempty immutable set of supported source types")


@dataclass(frozen=True)
class Result:
    rank: int
    score: float
    strategy: str
    source: Source
    locator: EvidenceLocator


class Retriever(Protocol):
    def search(self, query: str, *, scope: Scope, top_k: int = 5) -> list[Result]: ...
