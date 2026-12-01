"""Citation audit tools (Team Guide §6 Part 3, §8.2): sampling and Cohen's kappa.

Procedure: see docs/citation_audit.md. Two members label the same 100 sampled answers
independently as "supported" or "unsupported" by their cited passages; we report the
unsupported-answer rate and the agreement between the labellers (Cohen's kappa).
"""
from __future__ import annotations

import csv
import random
from collections import Counter
from typing import Iterable, Mapping, Sequence

LABELS = ("supported", "unsupported")
SAMPLE_SIZE = 100
SEED = 2026
TEMPLATE_FIELDS = ["audit_id", "question_id", "doc_id", "status", "question", "answer",
                   "cited_paragraph_ids", "quotes", "label", "notes"]


def auditable(records: Iterable[Mapping]) -> tuple[list[Mapping], int]:
    """Answers that cite evidence. ``not_in_paper`` answers have nothing to audit."""
    keep, skipped = [], 0
    for r in records:
        if r.get("status") != "not_in_paper" and r.get("evidence"):
            keep.append(r)
        else:
            skipped += 1
    return keep, skipped


def sample(records: Iterable[Mapping], size: int = SAMPLE_SIZE, seed: int = SEED) -> list[Mapping]:
    """Seeded random sample, in a fixed order that does not depend on input order."""
    pool = sorted(records, key=lambda r: r["question_id"])
    rng = random.Random(seed)
    return rng.sample(pool, min(size, len(pool)))


def template_rows(sampled: Sequence[Mapping], questions: Mapping[str, str] | None = None) -> list[dict]:
    rows = []
    for i, r in enumerate(sampled, start=1):
        ev = r.get("evidence") or []
        rows.append({
            "audit_id": f"A{i:03d}",
            "question_id": r["question_id"],
            "doc_id": r.get("doc_id", ""),
            "status": r.get("status", ""),
            "question": (questions or {}).get(r["question_id"], ""),
            "answer": r.get("answer", ""),
            "cited_paragraph_ids": " | ".join(e.get("paragraph_id", "") for e in ev),
            "quotes": " | ".join(e.get("quote", "") for e in ev),
            "label": "",
            "notes": "",
        })
    return rows


def write_csv(path, rows: Sequence[Mapping]) -> None:
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=TEMPLATE_FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def read_labels(path) -> dict[str, str]:
    """``{audit_id: label}``; raises on missing or unknown labels."""
    labels = {}
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            label = row["label"].strip().lower()
            if label not in LABELS:
                raise ValueError(f"{path}: {row['audit_id']} has label {row['label']!r}; "
                                 f"use one of {LABELS}")
            labels[row["audit_id"]] = label
    return labels


def cohen_kappa(a: Sequence[str], b: Sequence[str]) -> float | None:
    """Cohen's kappa for two labellers. ``None`` when undefined (both used one label only)."""
    if len(a) != len(b) or not a:
        raise ValueError("label lists must be non-empty and of equal length")
    n = len(a)
    p_observed = sum(x == y for x, y in zip(a, b)) / n
    ca, cb = Counter(a), Counter(b)
    p_expected = sum(ca[c] / n * cb[c] / n for c in set(a) | set(b))
    if p_expected == 1.0:
        return None
    return (p_observed - p_expected) / (1 - p_expected)


def score(labels_a: Mapping[str, str], labels_b: Mapping[str, str]) -> dict:
    if set(labels_a) != set(labels_b):
        raise ValueError("the two label files must contain the same audit IDs")
    ids = sorted(labels_a)
    a = [labels_a[i] for i in ids]
    b = [labels_b[i] for i in ids]
    disagreements = [i for i, x, y in zip(ids, a, b) if x != y]
    return {
        "n": len(ids),
        "unsupported_rate_labeller_a": a.count("unsupported") / len(ids),
        "unsupported_rate_labeller_b": b.count("unsupported") / len(ids),
        "observed_agreement": 1 - len(disagreements) / len(ids),
        "cohen_kappa": cohen_kappa(a, b),
        "disagreements": disagreements,
    }
