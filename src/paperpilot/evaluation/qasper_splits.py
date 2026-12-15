"""Week 1 check (Part 3): which QASPER splits have public answer and evidence labels?

Usage (from the repository root, inside the project virtualenv):
    pip install -r requirements.txt
    python scripts/check_qasper_splits.py            # prints a Markdown table
    python scripts/check_qasper_splits.py --json results/qasper_splits.json

The dataset is downloaded to the Hugging Face cache, NOT into this repository.
Paste the printed table into docs/proposal.md (section 4) and PROGRESS.md.
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path
from typing import Iterable, Mapping

SPLITS = ("train", "validation", "test")
PARQUET_REVISION = "refs/convert/parquet"


def answer_type(ans: Mapping) -> str:
    """Classify one QASPER answer using the official labels."""
    if ans.get("unanswerable"):
        return "unanswerable"
    if ans.get("extractive_spans"):
        return "extractive"
    if ans.get("free_form_answer"):
        return "abstractive"
    if ans.get("yes_no") is not None:
        return "yes_no"
    return "empty"


def iter_question_annotations(qas) -> Iterable[list]:
    """Yield, per question, the list of answer annotations.

    Handles both layouts the Hugging Face Parquet copy can arrive in:
    - columnar: qas = {"question": [...], "answers": [{"answer": [ans, ...]}, ...]}
    - row-wise: qas = [{"question": ..., "answers": {"answer": [ans, ...]}}, ...]
      or        qas = [{"question": ..., "answers": [{"answer": ans}, ...]}, ...]
    """
    if isinstance(qas, Mapping):
        for q_answers in qas["answers"]:
            yield list(q_answers["answer"])
        return
    for q in qas:
        answers = q["answers"]
        if isinstance(answers, Mapping):
            yield list(answers["answer"])
        else:
            yield [a["answer"] for a in answers]


def summarize_split(rows: Iterable[Mapping]) -> dict:
    """Count papers, questions, answers and how many answers carry labels/evidence."""
    papers = questions = answers = with_evidence = with_highlight = 0
    q_without_answers = 0
    types: Counter = Counter()

    for paper in rows:
        papers += 1
        for annotations in iter_question_annotations(paper["qas"]):
            questions += 1
            if not annotations:
                q_without_answers += 1
            for ans in annotations:
                answers += 1
                types[answer_type(ans)] += 1
                if ans.get("evidence"):
                    with_evidence += 1
                if ans.get("highlighted_evidence"):
                    with_highlight += 1

    labelled = answers - types.get("empty", 0)
    return {
        "papers": papers,
        "questions": questions,
        "answers": answers,
        "questions_without_answers": q_without_answers,
        "answers_with_label": labelled,
        "answers_with_evidence": with_evidence,
        "answers_with_highlighted_evidence": with_highlight,
        "answer_types": dict(types),
        "has_public_labels": labelled > 0 and with_evidence > 0,
    }


def to_markdown(results: dict) -> str:
    head = ("| Split | Papers | Questions | Answers | Labelled | With evidence | "
            "Extractive | Abstractive | Yes/No | Unanswerable | Public labels? |")
    sep = "|" + "---|" * 11
    lines = [head, sep]
    for split, r in results.items():
        t = r["answer_types"]
        lines.append(
            f"| {split} | {r['papers']} | {r['questions']} | {r['answers']} | "
            f"{r['answers_with_label']} | {r['answers_with_evidence']} | "
            f"{t.get('extractive', 0)} | {t.get('abstractive', 0)} | {t.get('yes_no', 0)} | "
            f"{t.get('unanswerable', 0)} | {'yes' if r['has_public_labels'] else 'NO'} |"
        )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", help="also write the raw counts to this file")
    args = parser.parse_args()

    from datasets import load_dataset  # imported here so the tests need no download

    results = {}
    # datasets>=4 no longer runs QASPER's loading script (qasper.py), so we read the
    # Parquet copy that Hugging Face converts automatically for every public dataset.
    for split in SPLITS:
        ds = load_dataset("allenai/qasper", revision=PARQUET_REVISION, split=split)
        results[split] = summarize_split(ds)

    print(to_markdown(results))
    if not results["test"]["has_public_labels"]:
        print("\nTest split has no public labels -> use 'validation' as the held-out set "
              "and record this change in docs/proposal.md (guide section 11).")
    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(results, fh, indent=2)

