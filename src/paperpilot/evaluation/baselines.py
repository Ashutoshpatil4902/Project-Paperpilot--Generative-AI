"""The systems compared in Team Guide §8.1. Only the evidence selection differs.

hybrid       PaperPilot: BM25 + Model2Vec rank fusion, top five paragraphs.
bm25         Keyword retrieval with the same limits, prompt and citation checks.
whole-paper  Every paragraph sentence of the paper in one prompt, no retrieval.
"""
from __future__ import annotations

import hashlib
import random

import httpx

from paperpilot.app.errors import AppError
from paperpilot.core.evidence import locate, reconstruct
from paperpilot.core.generation import GENERATE, VERIFY
from paperpilot.core.retrieval.bm25 import BM25
from paperpilot.core.service import AnswerService

SYSTEMS = ("hybrid", "bm25", "whole-paper")
PROMPT_VERSION = hashlib.sha256((GENERATE + VERIFY).encode("utf-8")).hexdigest()[:12]


class ContextExceeded(AppError):
    code = "context_exceeded"
    message = "The prompt is longer than the model's context window."


def whole_paper(doc, index, scope, query):
    """All paragraph sentences in document order. Captions and headings cannot be cited."""
    spans, sentences = {}, {}
    for section in doc.sections:
        for source in section.paragraphs:
            for sentence in source.sentences:
                key = f"s{len(spans)}"
                spans[key] = locate(doc, source.source_id, sentence.char_start, sentence.char_end)
                sentences[key] = reconstruct(doc, spans[key])
    return spans, sentences


def make_service(system, doc, *, encoder, model):
    options = {
        "hybrid": {},
        "bm25": {"build_index": lambda doc, scope: BM25(doc, scope=scope)},
        "whole-paper": {"build_index": lambda doc, scope: None, "context": whole_paper},
    }[system]
    return AnswerService([doc], workspace_id="development", encoder=encoder, model=model, **options)


class Meter(httpx.BaseTransport):
    """Count the tokens the local server reports and recognise an oversized prompt."""

    def __init__(self, inner=None):
        self._inner = inner or httpx.HTTPTransport()
        self.reset()

    def reset(self):
        self.tokens_in = self.tokens_out = 0

    def handle_request(self, request):
        response = self._inner.handle_request(request)
        response.read()
        if response.status_code == 400 and "exceed_context_size" in response.text:
            raise ContextExceeded()
        if response.is_success:
            usage = response.json().get("usage") or {}
            self.tokens_in += usage.get("prompt_tokens", 0)
            self.tokens_out += usage.get("completion_tokens", 0)
        return response

    def close(self):
        """LocalChat opens one client per call. Keep the shared transport usable."""


def sample_questions(rows, limit, seed):
    """Reproducible random question IDs across all papers, independent of row order."""
    ids = sorted(qid for row in rows for qid in row["qas"]["question_id"])
    return set(random.Random(seed).sample(ids, min(limit, len(ids))))
