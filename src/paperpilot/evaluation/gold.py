"""Gold references from QASPER rows, in the official evaluator's format.

The Hugging Face Parquet copy stores ``qas`` column-wise; the official evaluator
expects the original JSON layout (a list of question records). This module bridges
the two, so ``metrics.py`` can call the official functions unchanged.
"""
from __future__ import annotations

from typing import Any, Iterator, Mapping

ANSWER_TYPES = ("extractive", "abstractive", "boolean", "none")


def iter_questions(paper: Mapping[str, Any]) -> Iterator[tuple[str, str, list[dict]]]:
    """Yield ``(question_id, question, annotations)`` for every question of a paper.

    Works for both the columnar Parquet layout and the original row-wise JSON layout.
    """
    qas = paper["qas"]
    if isinstance(qas, Mapping):
        for qid, question, answers in zip(qas["question_id"], qas["question"], qas["answers"]):
            yield str(qid), question, list(answers["answer"])
        return
    for q in qas:
        answers = q["answers"]
        annotations = list(answers["answer"]) if isinstance(answers, Mapping) else [a["answer"] for a in answers]
        yield str(q["question_id"]), q["question"], annotations


def to_official_paper(paper: Mapping[str, Any]) -> dict:
    """Convert one QASPER row to the original JSON shape used by the official evaluator."""
    return {
        "qas": [
            {"question_id": qid, "question": question,
             "answers": [{"answer": dict(ann)} for ann in annotations]}
            for qid, question, annotations in iter_questions(paper)
        ]
    }


def to_official_gold(papers) -> dict:
    """``{paper_id: paper_in_official_shape}`` for ``get_answers_and_evidence``."""
    return {str(p["id"]): to_official_paper(p) for p in papers}


def paragraph_lookup(paper: Mapping[str, Any]) -> dict[str, str]:
    """Map Part 1 passage IDs (``{paper_id}:s{i}:p{j}``) to the raw paragraph text.

    Mirrors the ID scheme in ``paperpilot.core.dataset.extract_passages`` (Part 1).
    The value is the *unstripped* paragraph text, because the official evaluator
    compares predicted and gold evidence as exact strings.
    """
    paper_id = str(paper["id"])
    full_text = paper["full_text"]
    lookup = {}
    for s, paragraphs in enumerate(full_text["paragraphs"]):
        for p, text in enumerate(paragraphs):
            if isinstance(text, str) and text.strip():
                lookup[f"{paper_id}:s{s}:p{p}"] = text
    return lookup
