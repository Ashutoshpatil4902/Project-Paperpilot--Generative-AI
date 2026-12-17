"""Bounded reference resolution. Transcript text never enters the model prompt."""

import re
from collections import OrderedDict
from dataclasses import dataclass
from threading import Lock

from .documents import Document
from .evidence import reconstruct, resolve_api_evidence

# Restrict carried context to one short scientific name from the actual source.
_NAME = re.compile(r"(?<![\w-])[A-Za-z][A-Za-z0-9-]{1,39}(?![\w-])")
_METHODS = re.compile(r"\b(?:random forests?|logistic regression|linear regression|"
                      r"support vector machines?|neural networks?|transformers?)\b", re.I)
# QASPER replaces citations, figures and formulas with tokens that look like names.
_NOT_NAMES = re.compile(r"(?:(?:BIB|TAB|FIG|SEC|EQ)REF|INLINEFORM|DISPLAYFORM)\d+|F1-.*", re.I)
_REFERENCE = re.compile(r"\b(?:it|its|itself|them|the former|the latter)\b"
                        r"|\b(?:this|that|these|those)\s+(?:method|model|approach|result)s?\b"
                        r"|^(?:and\b|what about\b|how about\b)|\b(?:this|that|those|these)\s*\??$", re.I)
_ACCURACY = re.compile(r"\b(?:accurate|accuracy)\b", re.I)
_STOP = frozenset("how what when where which does were have their about could would "
                  "they that this those these with from then also into there method model "
                  "approach result itself them former latter subject used".split())


def names(text: str) -> set[str]:
    identifiers = {s for s in _NAME.findall(text)
                   if (sum(c.isupper() for c in s) >= 2 or any(c.isdigit() for c in s))
                   and not _NOT_NAMES.fullmatch(s)}
    return (identifiers - {"F1", "AUC", "ROC", "BLEU", "MRR"}) | set(_METHODS.findall(text))


@dataclass(frozen=True)
class FollowUp:
    topic: str
    question: str
    terms: frozenset[str]

    def accepts(self, sentence: str) -> bool:
        # Topic overlap alone cannot substantiate the requested property.
        if {s.casefold() for s in names(sentence)} != {self.topic.casefold()}:
            return False
        return bool(self.terms.intersection(re.findall(r"\w+", sentence.casefold())))


class Conversation:
    """One bounded cache per AnswerService. Only the latest supplied turn can link."""

    def __init__(self):
        self._topics = OrderedDict()
        self._lock = Lock()

    def remember(self, doc: Document, record: dict) -> None:
        candidates = set()
        for item in record["evidence"]:
            loc = resolve_api_evidence(doc, doc.document_version, item)
            candidates.update(names(reconstruct(doc, loc)))
        if len(candidates) != 1:
            return
        with self._lock:
            self._topics[record["question_id"]] = (doc.doc_id, doc.document_version, candidates.pop())
            if len(self._topics) > 256:
                self._topics.popitem(last=False)

    def resolve(self, doc: Document, question: str, history: list) -> FollowUp | None:
        """Return None for a standalone question. Raise on unsafe or unclear references."""
        if not _REFERENCE.search(question) or names(question):
            return None
        if history == []:
            # First turn: "this model" can mean the paper's own. Search it normally.
            return None
        if not isinstance(history, list) or not history or not isinstance(history[-1], dict):
            raise Unresolved()
        previous = history[-1].get("answer")
        if not isinstance(previous, dict) or previous.get("doc_id") != doc.doc_id:
            raise Unresolved()
        key = previous.get("question_id")
        if not isinstance(key, str) or len(key) > 64:
            raise Unresolved()
        with self._lock:
            entry = self._topics.get(key)
        if not entry or entry[:2] != (doc.doc_id, doc.document_version):
            raise Unresolved()
        topic = entry[2]
        terms = {w for w in re.findall(r"\w+", question.casefold())
                 if len(w) > 3 or w in ("f1", "auc")} - _STOP
        if _ACCURACY.search(question):
            terms.update(("accuracy", "accurate"))
        if not terms:
            raise Unresolved()
        resolved = f"{question} (Subject: {topic})"
        if re.fullmatch(r"how accurate (?:is|was) (?:it|th(?:is|at) (?:model|method))\??",
                        question.strip(), re.I):
            resolved = f"What accuracy did {topic} achieve?"
        if len(resolved) > 2000:
            raise Unresolved()
        return FollowUp(topic, resolved, frozenset(terms))


class Unresolved(Exception):
    """Ask the user to name the subject instead of guessing."""
