
"""
PaperPilot — QASPER Evidence Alignment v2
Part 1: AI Core

Checks paragraph evidence and figure/table caption evidence.

Run:
    PYTHONPATH=src python scripts/check_evidence_alignment.py

Note:
    Matching a caption does not verify the numerical contents
    of a table or prove that evidence supports an answer.
"""

import re

from datasets import load_dataset
from paperpilot.core.dataset import extract_passages


def normalize_text(text):
    """Normalize whitespace without changing substantive text."""
    if not isinstance(text, str):
        return ""
    return re.sub(r"\s+", " ", text).strip()


def match_paragraphs(evidence_text, passages):
    """Find paragraphs containing the evidence text."""
    evidence = normalize_text(evidence_text)

    if not evidence:
        return []

    matches = []

    for passage in passages:
        paragraph = normalize_text(passage.text)

        if evidence in paragraph:
            matches.append({
                "source_type": "paragraph",
                "source_id": passage.passage_id,
                "section": passage.section_name,
            })

    return matches


def match_figure_or_table(evidence_text, paper):
    """Match FLOAT SELECTED annotations to figure/table captions."""
    evidence = normalize_text(evidence_text)

    prefix = "FLOAT SELECTED:"

    if not evidence.startswith(prefix):
        return []

    expected_caption = normalize_text(
        evidence[len(prefix):]
    )

    if not expected_caption:
        return []

    figures = paper.get("figures_and_tables", {})
    captions = figures.get("caption", [])
    files = figures.get("file", [])

    matches = []

    for index, caption in enumerate(captions):
        actual_caption = normalize_text(caption)

        # Require the supplied caption text to match exactly
        # or appear as a complete substring.
        if (
            expected_caption == actual_caption
            or expected_caption in actual_caption
        ):
            matches.append({
                "source_type": "figure_or_table",
                "source_id": f"{paper['id']}:f{index}",
                "caption": actual_caption,
                "file": files[index] if index < len(files) else None,
            })

    return matches


def main():
    print("=" * 60)
    print("PAPERPILOT — EVIDENCE ALIGNMENT V2")
    print("=" * 60)

    dataset = load_dataset(
        "allenai/qasper",
        revision="refs/convert/parquet",
        split="train[:1]",
    )

    paper = dataset[0]
    passages = extract_passages(paper)

    questions = paper["qas"]["question"]
    answer_groups = paper["qas"]["answers"]

    total = 0
    paragraph_matched = 0
    figure_matched = 0
    unmatched = []

    print("\nPaper:", paper["title"])
    print("Extracted paragraphs:", len(passages))

    for question_index, question in enumerate(questions):
        print("\n" + "-" * 60)
        print("Question:", question)

        annotations = answer_groups[question_index].get(
            "answer", []
        )

        for annotation in annotations:
            if annotation.get("unanswerable", False):
                continue

            for evidence in annotation.get("evidence", []):
                if not normalize_text(evidence):
                    continue

                total += 1

                paragraph_matches = match_paragraphs(
                    evidence, passages
                )

                if paragraph_matches:
                    paragraph_matched += 1
                    for match in paragraph_matches:
                        print(
                            "PARAGRAPH MATCH:",
                            match["source_id"]
                        )
                    continue

                figure_matches = match_figure_or_table(
                    evidence, paper
                )

                if figure_matches:
                    figure_matched += 1
                    for match in figure_matches:
                        print(
                            "FIGURE/TABLE MATCH:",
                            match["source_id"]
                        )
                        print(
                            "Caption:",
                            match["caption"][:160]
                        )
                    continue

                unmatched.append({
                    "question": question,
                    "evidence": evidence,
                })

                print(
                    "UNMATCHED:",
                    normalize_text(evidence)[:180]
                )

    matched = paragraph_matched + figure_matched

    print("\n" + "=" * 60)
    print("EVIDENCE ALIGNMENT SUMMARY")
    print("=" * 60)

    print("Total evidence:", total)
    print("Paragraph matches:", paragraph_matched)
    print("Figure/table matches:", figure_matched)
    print("Unmatched:", len(unmatched))

    if total:
        print(
            f"Combined alignment: {matched / total * 100:.2f}%"
        )

    if unmatched:
        print("\nRemaining unmatched evidence:")
        for item in unmatched:
            print("\nQuestion:", item["question"])
            print("Evidence:", item["evidence"][:500])

    print("\nEVIDENCE ALIGNMENT V2 COMPLETED")


if __name__ == "__main__":
    main()
