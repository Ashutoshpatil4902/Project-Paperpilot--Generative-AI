"""Deterministic sentence spans in the original Python string (Unicode code points)."""

import re
from dataclasses import dataclass

SPLITTER_VERSION = "punctuation-v1"
# Western punctuation needs a following space or end. CJK boundaries need neither.
_END = re.compile(r"""(?:[.!?]+["'”’»)}\]]*(?=\s|$)|[。！？]+[」』”’】]*)""")
_ABBREVIATION = re.compile(
    r"(?i)(?:\b(?:dr|mr|mrs|prof|fig|eq|sec|vs|al|e\.g|i\.e)|(?:\b[a-z]\.)+[a-z])\.$"
)


@dataclass(frozen=True)
class Sentence:
    sentence_id: str
    char_start: int
    char_end: int


def split_sentences(raw: str, paragraph_id: str) -> tuple[Sentence, ...]:
    """Heuristic boundaries without replacing whitespace or normalizing text."""
    spans = []
    start = 0

    def emit(end: int) -> None:
        nonlocal start
        while start < end and raw[start].isspace():
            start += 1
        if start < end:
            spans.append(Sentence(f"{paragraph_id}:t{len(spans)}", start, end))
        start = end

    for boundary in _END.finditer(raw):
        end = boundary.end()
        if boundary.group() == "." and _ABBREVIATION.search(raw, start, end):
            continue
        emit(end)
    emit(len(raw.rstrip()))
    return tuple(spans)
