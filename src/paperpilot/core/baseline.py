"""Deterministic extractive baseline shared by the demo and development scoring."""

from .generation import VERIFY
from .retrieval.bm25 import tokenize


class SentenceBaseline:
    """Diagnostic sentence selection only. Word overlap does not establish entailment."""

    def complete(self, instruction, data):
        if instruction == VERIFY:
            return {"verified": data["answer"] in data["sentences"].values()}
        words = {w for w in tokenize(data["question"]) if len(w) > 3}
        matches = [(len(words.intersection(tokenize(text))), key, text)
                   for key, text in data["sentences"].items() if len(text) <= 1500]
        if not matches or max(matches)[0] < 2:
            return dict(answer_type="unanswerable", status="not_in_paper", answer="", citations=[])
        _, key, text = max(matches, key=lambda match: match[0])
        return dict(answer_type="extractive", status="supported", answer=text,
                    citations=[{"id": key, "quote": text}])
