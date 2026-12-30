"""Why drafts are rejected for invalid citations, and what repairing the reference would change.

An experiment for Part 3 only. The app and the AI core do not use it.
"""
from __future__ import annotations

import difflib
from typing import Mapping

ARMS = ("none", "id", "id+part")


def _flat(text: str) -> str:
    return " ".join(text.split())


def classify(citation: Mapping, sentences: Mapping[str, str]) -> str:
    """The cause of one rejected citation. Whitespace is ignored here, but not by the core."""
    quote, own = _flat(str(citation.get("quote"))), _flat(sentences.get(citation.get("id"), ""))
    texts = [_flat(s) for s in sentences.values()]
    if quote == own:
        return "whitespace only"
    if quote in texts:
        return "exact sentence, wrong id"
    if quote and quote in own:
        return "part of the cited sentence"
    if quote and any(quote in t for t in texts):
        return "part of another sentence"
    if quote and quote in " ".join(texts):
        return "spans several sentences"
    best = max((difflib.SequenceMatcher(None, quote, t, autojunk=False).ratio() for t in texts),
               default=0)
    return "nearly exact" if best >= 0.9 else "reworded or invented"


def repair(draft: Mapping, sentences: Mapping[str, str], arm: str) -> dict:
    """Correct a reference only when the quote itself identifies one supplied sentence.

    id        The quote is exactly one supplied sentence: use the ID of that sentence.
    id+part   Also, the quote is part of exactly one supplied sentence: cite all of it.
    Anything else is left as it is, so the core still rejects it. No text is ever invented.
    """
    if arm not in ARMS:
        raise ValueError(f"Unknown arm {arm}")
    if arm == "none" or not isinstance(draft.get("citations"), list):
        return dict(draft)
    fixed = []
    for item in draft["citations"]:
        ok = (isinstance(item, Mapping) and isinstance(item.get("id"), str)
              and isinstance(item.get("quote"), str) and item["quote"].strip())
        if ok and sentences.get(item["id"]) != item["quote"]:
            quote = item["quote"]
            matches = [k for k, s in sentences.items() if s == quote]
            if not matches and arm == "id+part":
                matches = [k for k, s in sentences.items() if quote in s]
            if len(matches) == 1:
                item = {**item, "id": matches[0], "quote": sentences[matches[0]]}
        if item not in fixed:
            fixed.append(item)
    return {**draft, "citations": fixed}
