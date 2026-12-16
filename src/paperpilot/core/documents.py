"""Immutable source snapshots for QASPER and already parsed uploads."""

import hashlib
import json
from collections.abc import Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from functools import cached_property
from types import MappingProxyType
from typing import Literal

from .dataset import extract_passages
from .segmentation import SPLITTER_VERSION, Sentence, split_sentences

SourceType = Literal["heading", "paragraph", "caption"]
CaptionKind = Literal["figure", "table", "unknown"]


@dataclass(frozen=True)
class Caption:
    text: str
    kind: CaptionKind = "unknown"
    section_index: int | None = None


@dataclass(frozen=True)
class Source:
    source_id: str
    source_type: SourceType
    raw: str
    section_id: str | None
    sentences: tuple[Sentence, ...] = ()
    caption_kind: CaptionKind | None = None


@dataclass(frozen=True)
class Section:
    section_id: str
    heading: Source
    paragraphs: tuple[Source, ...]


@dataclass(frozen=True)
class Document:
    doc_id: str
    document_version: str
    source_digest: str
    parser_version: str
    splitter_version: str
    title: str
    abstract: str
    sections: tuple[Section, ...]
    captions: tuple[Source, ...]

    def sources(self) -> Iterator[Source]:
        for section in self.sections:
            yield section.heading
            yield from section.paragraphs
        yield from self.captions

    @cached_property
    def _index(self) -> Mapping[str, Source]:
        index = {}
        for source in self.sources():
            if source.source_id in index:
                raise ValueError("Duplicate source ID")
            index[source.source_id] = source
        return MappingProxyType(index)

    def source(self, source_id: str | None) -> Source:
        if not isinstance(source_id, str) or source_id not in self._index:
            raise ValueError("Missing source ID")
        return self._index[source_id]

    def paragraph_lookup(self) -> dict[str, str]:
        """Part 3 scores exact raw paragraphs, including surrounding whitespace."""
        return {p.source_id: p.raw for section in self.sections for p in section.paragraphs}

    def to_paper(self) -> dict:
        """Project only the current FastAPI Paper fields."""
        return {
            "doc_id": self.doc_id,
            "title": self.title,
            "abstract": self.abstract,
            "sections": [
                {
                    "name": section.heading.raw,
                    "paragraphs": [
                        {
                            "paragraph_id": p.source_id,
                            "sentences": [p.raw[s.char_start:s.char_end] for s in p.sentences],
                        }
                        for p in section.paragraphs
                    ],
                }
                for section in self.sections
            ],
        }


def _digest(value) -> str:
    data = json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def from_qasper(paper: dict) -> Document:
    """Exclude question annotations and gold evidence from document identity."""
    full = paper["full_text"]
    names = full["section_name"]
    paragraphs = full["paragraphs"]
    if len(names) != len(paragraphs):
        raise ValueError("Section/paragraph mismatch")
    figures = paper.get("figures_and_tables") or {}
    captions = [Caption(text) for text in figures.get("caption") or []]
    if paper["id"] is None:
        raise ValueError("Missing document ID")
    return _build(
        str(paper["id"]), paper.get("title") or "", paper.get("abstract") or "",
        list(zip(names, paragraphs)), captions, "qasper-v1",
    )


def from_upload(
    upload_id: str,
    *,
    title: str,
    abstract: str,
    sections: Iterable[tuple[str | None, Sequence[str]]],
    captions: Iterable[Caption] = (),
    parser_version: str,
    source_bytes: bytes,
) -> Document:
    """Use a persistent upload key and ordered (heading, raw paragraphs) pairs."""
    if not isinstance(upload_id, str) or not upload_id.strip():
        raise ValueError("Missing upload ID")
    return _build(
        f"upload:{upload_id}", title, abstract, sections, captions, parser_version,
        hashlib.sha256(source_bytes).hexdigest(),
    )


def _build(doc_id, title, abstract, sections, captions, parser_version, source_digest=None):
    if not doc_id.strip() or not isinstance(parser_version, str) or not parser_version.strip():
        raise ValueError("Document ID and parser version are required")
    if not isinstance(title, str) or not isinstance(abstract, str):
        raise TypeError("Title and abstract must be strings")
    names, rows = [], []
    for name, paragraphs in sections:
        if name is not None and not isinstance(name, str):
            raise TypeError("Invalid heading")
        if isinstance(paragraphs, (str, bytes)) or not isinstance(paragraphs, Sequence):
            raise TypeError("Expected an ordered paragraph list")
        names.append(name)
        rows.append(tuple(paragraphs))

    # Reuse the original positional ID rules, but retain the unstripped source.
    full = {"section_name": names, "paragraphs": rows}
    groups = [[] for _ in names]
    for passage in extract_passages({"id": doc_id, "full_text": full}):
        raw = rows[passage.section_index][passage.paragraph_index]
        groups[passage.section_index].append(Source(
            passage.passage_id, "paragraph", raw, passage.section_id,
            split_sentences(raw, passage.passage_id),
        ))

    built = []
    for i, name in enumerate(names):
        sid = f"{doc_id}:s{i}"
        built.append(Section(sid, Source(sid, "heading", name or "", sid), tuple(groups[i])))

    figures = []
    for i, caption in enumerate(captions):
        if not isinstance(caption.text, str) or caption.kind not in ("figure", "table", "unknown"):
            raise ValueError("Invalid caption")
        parent = caption.section_index
        if parent is not None and (type(parent) is not int or not 0 <= parent < len(built)):
            raise ValueError("Invalid caption section")
        sid = built[parent].section_id if parent is not None else None
        figures.append(Source(f"{doc_id}:f{i}", "caption", caption.text, sid,
                              caption_kind=caption.kind))

    # Include empty positions, raw whitespace and actual segmentation boundaries.
    extracted = _digest([title, abstract, full,
                         [(c.raw, c.caption_kind, c.section_id) for c in figures]])
    source_digest = source_digest or extracted
    spans = [(p.source_id, [(s.char_start, s.char_end) for s in p.sentences])
             for group in groups for p in group]
    version = _digest([doc_id, source_digest, extracted, parser_version, SPLITTER_VERSION, spans])
    return Document(doc_id, version, source_digest, parser_version, SPLITTER_VERSION,
                    title, abstract, tuple(built), tuple(figures))
