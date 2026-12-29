"""Fixed 20-question regression set (Team Guide §6 Part 3, tests).

Picked once from the *development* data (QASPER validation split), never from the
held-out test split. Used to catch regressions whenever Part 1 changes retrieval,
prompts or the validator: the same 20 questions are answered after every change and
the scores are compared with the previous run.

Selection rules (deterministic, seed 2026):
- fixed quota per answer type: 6 extractive, 5 abstractive, 5 yes/no, 4 unanswerable;
- answerable questions must have at least one annotation with text evidence
  (not only a table/figure), so evidence metrics are meaningful;
- at most one question per paper, so one unusual paper cannot dominate.
The file stores IDs only (no paper text).
"""
from __future__ import annotations

import random
from typing import Iterable, Mapping

from paperpilot.evaluation.gold import iter_questions
from paperpilot.evaluation.splits import ids_hash, majority_type

SEED = 2026
SOURCE_SPLIT = "validation"
DEVELOPMENT_SPLITS = ("train", "validation")  # Never "test": it is the held-out split.
QUOTAS = {"extractive": 6, "abstractive": 5, "boolean": 5, "none": 4}


def has_text_evidence(annotations: list[dict]) -> bool:
    return any(
        any(e.strip() and "FLOAT SELECTED" not in e for e in (ann.get("evidence") or []))
        for ann in annotations if not ann.get("unanswerable")
    )


def candidates(papers: Iterable[Mapping]) -> dict[str, list[tuple[str, str]]]:
    """``{answer_type: [(paper_id, question_id), ...]}`` of eligible questions."""
    pool: dict[str, list[tuple[str, str]]] = {t: [] for t in QUOTAS}
    for paper in papers:
        pid = str(paper["id"])
        for qid, _question, annotations in iter_questions(paper):
            qtype = majority_type(annotations)
            if qtype == "none":
                if all(a.get("unanswerable") for a in annotations):
                    pool["none"].append((pid, qid))
            elif has_text_evidence(annotations):
                pool[qtype].append((pid, qid))
    return pool


def select(papers: Iterable[Mapping], quotas: Mapping[str, int] = QUOTAS, seed: int = SEED) -> dict:
    pool = candidates(papers)
    rng = random.Random(seed)
    used_papers: set[str] = set()
    chosen = []
    for qtype in sorted(quotas):
        options = sorted(pool[qtype])
        rng.shuffle(options)
        picked = 0
        for pid, qid in options:
            if picked == quotas[qtype]:
                break
            if pid in used_papers:
                continue
            used_papers.add(pid)
            chosen.append({"paper_id": pid, "question_id": qid, "answer_type": qtype})
            picked += 1
        if picked < quotas[qtype]:
            raise ValueError(f"only {picked} eligible '{qtype}' questions for quota {quotas[qtype]}")
    chosen.sort(key=lambda q: q["question_id"])
    return {
        "description": "PaperPilot regression set: 20 development questions answered after every "
                       "Part 1 change. IDs only. Do not edit; regenerate only with team agreement.",
        "source_split": SOURCE_SPLIT,
        "seed": seed,
        "quotas": dict(quotas),
        "questions": chosen,
        "sha256": ids_hash(q["question_id"] for q in chosen),
    }


def verify(regression: Mapping, heldout_question_ids: Iterable[str] = ()) -> None:
    """Raise ValueError for an unusable set. Call this before loading any data.

    The hash covers the question IDs only, so the split name needs its own check. Only the exact
    development names pass, which also rejects slices such as "validation+test".
    """
    split = regression.get("source_split")
    if split not in DEVELOPMENT_SPLITS:
        raise ValueError(f"the regression set must use a development split, not {split!r}")
    qids = [q["question_id"] for q in regression["questions"]]
    if ids_hash(qids) != regression["sha256"]:
        raise ValueError("regression set was edited: sha256 does not match")
    if len(set(qids)) != len(qids):
        raise ValueError("duplicate question IDs in the regression set")
    if len({q["paper_id"] for q in regression["questions"]}) != len(qids):
        raise ValueError("more than one question per paper")
    leaked = set(qids) & set(heldout_question_ids)
    if leaked:
        raise ValueError(f"{len(leaked)} regression questions are in the held-out split")
