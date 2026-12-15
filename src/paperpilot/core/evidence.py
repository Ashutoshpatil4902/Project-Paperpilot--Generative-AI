"""Resolve evidence only against the document snapshot supplied by the caller."""

from dataclasses import dataclass

from .documents import CaptionKind, Document, SourceType


@dataclass(frozen=True)
class EvidenceLocator:
    doc_id: str
    document_version: str
    source_type: SourceType
    source_id: str
    section_id: str | None
    char_start: int
    char_end: int
    sentence_ids: tuple[int, ...] = ()
    caption_kind: CaptionKind | None = None

    @classmethod
    def from_dict(cls, data: dict) -> "EvidenceLocator":
        """Restore JSON arrays to immutable tuples. Always resolve before use."""
        ids = data.get("sentence_ids", ())
        if not isinstance(ids, (list, tuple)):
            raise ValueError("Expected a sequence of sentence positions")
        return cls(**dict(data, sentence_ids=tuple(ids)))


def locate(document: Document, source_id: str, start: int, end: int) -> EvidenceLocator:
    """Derive metadata from a half-open range of raw Unicode code points."""
    source = document.source(source_id)
    if type(start) is not int or type(end) is not int or not 0 <= start < end <= len(source.raw):
        raise ValueError("Invalid source offsets")
    if not source.raw[start:end].strip():
        raise ValueError("Empty quotation")

    ids = ()
    if source.source_type == "paragraph":
        sentences = source.sentences
        ids = tuple(i for i, s in enumerate(sentences) if s.char_start < end and start < s.char_end)
        if not ids or start < sentences[ids[0]].char_start or end > sentences[ids[-1]].char_end:
            raise ValueError("Quotation endpoints must be inside sentences")

    return EvidenceLocator(
        document.doc_id, document.document_version, source.source_type, source_id,
        source.section_id, start, end, ids, source.caption_kind,
    )


def reconstruct(document: Document, locator: EvidenceLocator) -> str:
    """Reject stale, foreign or altered locators before returning the source slice."""
    if not document.document_version or locator.document_version != document.document_version:
        raise ValueError("Document version mismatch")
    if locator.doc_id != document.doc_id:
        raise ValueError("Wrong document")
    if not isinstance(locator.sentence_ids, tuple) or any(
        type(i) is not int for i in locator.sentence_ids
    ):
        raise ValueError("Invalid sentence IDs")
    expected = locate(document, locator.source_id, locator.char_start, locator.char_end)
    if locator != expected:
        raise ValueError("Evidence metadata does not match the source span")
    raw = document.source(locator.source_id).raw
    return raw[locator.char_start:locator.char_end]


def validate_quote(document: Document, locator: EvidenceLocator, quote: str) -> bool:
    """Check exact provenance. Semantic support requires separate assessment."""
    try:
        return reconstruct(document, locator) == quote
    except ValueError:
        return False


def to_api_evidence(document: Document, locator: EvidenceLocator) -> dict:
    """The existing app accepts only paragraphs. Retain the locator separately."""
    quote = reconstruct(document, locator)
    if locator.source_type != "paragraph":
        raise ValueError("The current API accepts only paragraph evidence")
    sentences = document.source(locator.source_id).sentences
    for i in locator.sentence_ids[1:]:
        if sentences[i - 1].char_end == sentences[i].char_start:
            raise ValueError("Adjacent sentences require separate API evidence items")
    return {
        "section": document.source(locator.section_id).raw,
        "paragraph_id": locator.source_id,
        "sentence_ids": list(locator.sentence_ids),
        "quote": quote,
    }


def to_api_items(document: Document, locator: EvidenceLocator) -> list[dict]:
    """The API joins sentences with spaces. Split only where that alters a quote."""
    reconstruct(document, locator)
    sentences = document.source(locator.source_id).sentences
    boundaries = [locator.char_start]
    for i in locator.sentence_ids[1:]:
        if sentences[i - 1].char_end == sentences[i].char_start:
            boundaries.append(sentences[i].char_start)
    boundaries.append(locator.char_end)
    return [
        to_api_evidence(document, locate(document, locator.source_id, start, end))
        for start, end in zip(boundaries, boundaries[1:])
    ]


def resolve_api_evidence(document: Document, version: str, evidence: dict) -> EvidenceLocator:
    """Recover a unique exact match from legacy evidence and a trusted version pin."""
    if not version or version != document.document_version:
        raise ValueError("Missing or stale version")
    source = document.source(evidence.get("paragraph_id"))
    if source.source_type != "paragraph" or evidence.get("section") != document.source(
        source.section_id
    ).raw:
        raise ValueError("Wrong source or section")
    positions = evidence.get("sentence_ids")
    sentences = source.sentences
    if not isinstance(positions, list) or not positions or any(
        type(i) is not int or not 0 <= i < len(sentences) for i in positions
    ):
        raise ValueError("Invalid sentence positions")
    quote = evidence.get("quote")
    if not isinstance(quote, str) or not quote.strip():
        raise ValueError("Missing quotation")
    left = sentences[positions[0]].char_start
    right = sentences[positions[-1]].char_end
    start = source.raw.find(quote, left, right)
    if start < 0 or source.raw.find(quote, start + 1, right) >= 0:
        raise ValueError("Missing or ambiguous quotation")
    locator = locate(document, source.source_id, start, start + len(quote))
    if locator.sentence_ids != tuple(positions):
        raise ValueError("Incorrect sentence selection")
    return locator
