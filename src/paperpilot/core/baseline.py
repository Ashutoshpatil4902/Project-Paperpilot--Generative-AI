"""Deterministic extractive baseline shared by the demo and development scoring."""

import re

from .conversation import names
from .generation import VERIFY
from .retrieval.bm25 import tokenize


class SentenceBaseline:
    """Diagnostic sentence selection only. Word overlap does not establish entailment."""

    def complete(self, instruction, data):
        if instruction == VERIFY:
            return {"verified": data["answer"] in data["sentences"].values()}
        question = data["question"]
        method = re.fullmatch(r"(?:what|which) (?:method|model|approach) did they use\??",
                              question.strip(), re.I)
        words = {w for w in tokenize(question) if len(w) > 3 or w in ("f1", "auc")}
        words.update(term for name in names(question) for term in tokenize(name))
        matches = []
        for key, text in data["sentences"].items():
            if len(text) > 1500:
                continue
            tokens = set(tokenize(text))
            if "accurate" in tokens:
                tokens.add("accuracy")
            score = len(words.intersection(tokens))
            if method:
                score = 2 if names(text) and tokens & {
                    "used", "employed", "adopted", "method", "approach", "model"
                } else 0
            matches.append((score, key, text))
        if not matches or max(matches)[0] < 2:
            return dict(answer_type="unanswerable", status="not_in_paper", answer="", citations=[])
        _, key, text = max(matches, key=lambda match: match[0])
        return dict(answer_type="extractive", status="supported", answer=text,
                    citations=[{"id": key, "quote": text}])
