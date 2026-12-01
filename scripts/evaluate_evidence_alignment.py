
"""
PaperPilot — QASPER Evidence Alignment Evaluation v3

Part 1: AI Core

Matches QASPER evidence against:
1. Paragraphs
2. Figure/table captions
3. Section headings

Run from the repository root:
    PYTHONPATH=src python scripts/evaluate_evidence_alignment.py

This evaluates evidence-source alignment, not retrieval
accuracy or whether evidence supports a generated claim.
"""

import csv
import re
from collections import Counter
from pathlib import Path

from datasets import load_dataset

from paperpilot.core.dataset import extract_passages


SAMPLE_SIZE = 100
OUTPUT_FILE = Path("data/evidence_alignment_results_v3.csv")


def normalize_text(text):
    """Normalize whitespace for deterministic matching."""
    if not isinstance(text, str):
        return ""
    return re.sub(r"\s+", " ", text).strip()


def match_evidence(evidence, passages, paper):
    """Locate evidence and return its source type and ID."""

    normalized = normalize_text(evidence)

    if not normalized:
        return "empty", ""

    paper_id = str(paper["id"])

    # 1. Match paragraph evidence.
    for passage in passages:
        if normalized in normalize_text(passage.text):
            return "paragraph", passage.passage_id

    # 2. Match figure/table evidence.
    prefix = "FLOAT SELECTED:"

    if normalized.startswith(prefix):
        expected = normalize_text(normalized[len(prefix):])

        figures = paper.get("figures_and_tables") or {}
        captions = figures.get("caption") or []

        for index, caption in enumerate(captions):
            actual = normalize_text(caption)

            if expected and (
                expected == actual or expected in actual
            ):
                return "figure_or_table", f"{paper_id}:f{index}"

    # 3. Match section-heading evidence.
    full_text = paper.get("full_text") or {}
    section_names = full_text.get("section_name") or []

    for section_index, section_name in enumerate(section_names):
        if normalized == normalize_text(section_name):
            return "section", f"{paper_id}:s{section_index}"

    return "unmatched", ""


def main():
    print("=" * 65)
    print("PAPERPILOT — EVIDENCE ALIGNMENT V3")
    print("=" * 65)

    dataset = load_dataset(
        "allenai/qasper",
        revision="refs/convert/parquet",
        split=f"train[:{SAMPLE_SIZE}]",
    )

    results = []
    summary = Counter()
    processed_papers = 0

    for paper_index, paper in enumerate(dataset, start=1):
        paper_id = str(paper.get("id", "unknown"))
        counts = Counter()

        try:
            passages = extract_passages(paper)

            qas = paper["qas"]
            questions = qas["question"]
            question_ids = qas["question_id"]
            answer_groups = qas["answers"]

            if not (
                len(questions)
                == len(question_ids)
                == len(answer_groups)
            ):
                raise ValueError(
                    "Question, ID and answer group counts differ"
                )

            for question_index, question in enumerate(questions):
                annotations = answer_groups[
                    question_index
                ].get("answer") or []

                for annotation in annotations:
                    if annotation.get("unanswerable", False):
                        continue

                    for evidence in annotation.get("evidence") or []:
                        source_type, source_id = match_evidence(
                            evidence, passages, paper
                        )

                        if source_type == "empty":
                            summary["empty"] += 1
                            continue

                        counts[source_type] += 1
                        summary[source_type] += 1

                        results.append({
                            "paper_id": paper_id,
                            "question_id": str(
                                question_ids[question_index]
                            ),
                            "question": question,
                            "result": source_type,
                            "source_id": source_id,
                            "evidence_preview": (
                                normalize_text(evidence)[:200]
                            ),
                        })

            processed_papers += 1

            print(
                f"[{paper_index:03d}/{len(dataset)}] "
                f"{paper_id} | "
                f"Paragraph: {counts['paragraph']} | "
                f"Table: {counts['figure_or_table']} | "
                f"Section: {counts['section']} | "
                f"Unmatched: {counts['unmatched']}"
            )

        except (KeyError, TypeError, ValueError, IndexError) as error:
            summary["processing_errors"] += 1
            print(f"[ERROR] Paper {paper_id}: {error}")

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    with OUTPUT_FILE.open(
        "w",
        newline="",
        encoding="utf-8",
    ) as file:
        writer = csv.DictWriter(
            file,
            fieldnames=[
                "paper_id",
                "question_id",
                "question",
                "result",
                "source_id",
                "evidence_preview",
            ],
        )

        writer.writeheader()
        writer.writerows(results)

    matched = (
        summary["paragraph"]
        + summary["figure_or_table"]
        + summary["section"]
    )

    total = matched + summary["unmatched"]

    print("\n" + "=" * 65)
    print("EVIDENCE ALIGNMENT V3 SUMMARY")
    print("=" * 65)

    print("Papers requested:", len(dataset))
    print("Papers processed:", processed_papers)
    print("Paragraph matches:", summary["paragraph"])
    print("Figure/table matches:", summary["figure_or_table"])
    print("Section matches:", summary["section"])
    print("Unmatched evidence:", summary["unmatched"])
    print("Empty evidence skipped:", summary["empty"])
    print("Processing errors:", summary["processing_errors"])
    print("Total nonempty evidence items:", total)

    if total:
        print(
            f"Combined alignment rate: "
            f"{matched / total * 100:.2f}%"
        )

    print("\nResults saved to:", OUTPUT_FILE)
    print("\nEVIDENCE ALIGNMENT V3 COMPLETED")


if __name__ == "__main__":
    main()
