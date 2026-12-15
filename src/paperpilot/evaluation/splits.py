"""Held-out split (Team Guide §6 Part 3, §8.3): fixed once, saved to the repo, never tuned on.

- ``heldout``: every question in the QASPER *test* split (all labels are public,
  see week 1 check). Used only for the final runs.
- ``heldout_small``: a seeded, answer-type-stratified sample of ``heldout`` for
  expensive runs (e.g. whole-paper prompting). Questions in it are also in ``heldout``.
- ``development``: train + validation papers. All prompt, threshold and model
  tuning happens here.

The file stores IDs only (no paper text), so it is safe to commit.
"""
from __future__ import annotations

import hashlib
import json
import random
from collections import Counter, defaultdict
from typing import Iterable, Mapping

from paperpilot.evaluation.gold import iter_questions

SEED = 2026
SMALL_SIZE = 150
DATASET = {"name": "allenai/qasper", "revision": "refs/convert/parquet"}


def majority_type(annotations: list[dict]) -> str:
    """Most common official answer type among a question's annotations."""
    types = []
    for ans in annotations:
        if ans.get("unanswerable"):
            types.append("none")
        elif ans.get("extractive_spans"):
            types.append("extractive")
        elif ans.get("free_form_answer"):
            types.append("abstractive")
        elif ans.get("yes_no") is not None:
            types.append("boolean")
    if not types:
        return "none"
    counts = Counter(types)
    # Ties broken in a fixed order so the result never depends on dict ordering.
    return max(("extractive", "abstractive", "boolean", "none"), key=lambda t: counts[t])


def ids_hash(ids: Iterable[str]) -> str:
    return hashlib.sha256("\n".join(sorted(ids)).encode("utf-8")).hexdigest()


def stratified_sample(questions: Mapping[str, str], size: int, seed: int = SEED) -> list[str]:
    """Pick ``size`` question IDs, keeping each answer type's share (largest remainder)."""
    by_type = defaultdict(list)
    for qid, qtype in sorted(questions.items()):
        by_type[qtype].append(qid)
    total = len(questions)
    size = min(size, total)
    quotas = {t: size * len(ids) / total for t, ids in by_type.items()}
    alloc = {t: int(q) for t, q in quotas.items()}
    for t in sorted(quotas, key=lambda t: (quotas[t] - alloc[t], t), reverse=True)[: size - sum(alloc.values())]:
        alloc[t] += 1
    rng = random.Random(seed)
    chosen = []
    for t in sorted(by_type):
        chosen += rng.sample(by_type[t], alloc[t])
    return sorted(chosen)


def build_split(test_papers, dev_papers, small_size: int = SMALL_SIZE, seed: int = SEED) -> dict:
    heldout_q, heldout_papers = {}, []
    for paper in test_papers:
        heldout_papers.append(str(paper["id"]))
        for qid, _q, annotations in iter_questions(paper):
            heldout_q[qid] = majority_type(annotations)
    dev_ids = sorted(str(p["id"]) for p in dev_papers)

    overlap = set(heldout_papers) & set(dev_ids)
    if overlap:
        raise ValueError(f"{len(overlap)} papers appear in both held-out and development sets")

    small = stratified_sample(heldout_q, small_size, seed)
    return {
        "description": "PaperPilot evaluation split. IDs only. Fixed in week 2; do not edit "
                       "or tune on 'heldout' before the final run (Team Guide §8.3).",
        "dataset": DATASET,
        "seed": seed,
        "heldout": {
            "source_split": "test",
            "papers": sorted(heldout_papers),
            "questions": sorted(heldout_q),
            "answer_types": dict(sorted(Counter(heldout_q.values()).items())),
            "sha256": ids_hash(heldout_q),
        },
        "heldout_small": {
            "size": len(small),
            "questions": small,
            "answer_types": dict(sorted(Counter(heldout_q[q] for q in small).items())),
            "sha256": ids_hash(small),
        },
        "development": {
            "source_splits": ["train", "validation"],
            "papers": dev_ids,
            "sha256": ids_hash(dev_ids),
        },
    }


def verify_split(split: Mapping) -> None:
    """Raise if the saved file was edited by hand after it was fixed."""
    for key in ("heldout", "heldout_small"):
        if ids_hash(split[key]["questions"]) != split[key]["sha256"]:
            raise ValueError(f"'{key}' question list does not match its sha256")
    if ids_hash(split["development"]["papers"]) != split["development"]["sha256"]:
        raise ValueError("'development' paper list does not match its sha256")
    if not set(split["heldout_small"]["questions"]) <= set(split["heldout"]["questions"]):
        raise ValueError("heldout_small must be a subset of heldout")


def load_split(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        split = json.load(fh)
    verify_split(split)
    return split
