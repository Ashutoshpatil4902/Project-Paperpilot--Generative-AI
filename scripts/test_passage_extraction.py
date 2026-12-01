
"""
PaperPilot — Passage Extraction Smoke Test

Run from the repository root:

PYTHONPATH=src python scripts/test_passage_extraction.py
"""

from datasets import load_dataset

from paperpilot.core.dataset import (
    extract_passages,
    find_passage,
    validate_passage,
)


def main():
    print("=" * 60)
    print("PAPERPILOT — PASSAGE EXTRACTION TEST")
    print("=" * 60)

    dataset = load_dataset(
        "allenai/qasper",
        revision="refs/convert/parquet",
        split="train[:1]",
    )

    paper = dataset[0]

    print("\nPaper:", paper["title"])
    print("Paper ID:", paper["id"])

    passages = extract_passages(paper)

    print("\nTotal extracted passages:", len(passages))

    assert passages, "No passages extracted"

    print("\nFirst three passages:")

    for passage in passages[:3]:
        print("\n" + "-" * 50)
        print("Passage ID:", passage.passage_id)
        print("Section:", passage.section_name)
        print("Text:", passage.text[:250], "...")

    first_passage = passages[0]

    found = find_passage(
        passages,
        first_passage.passage_id,
    )

    assert found == first_passage

    print("\nTesting source validation...")

    valid_count = sum(
        validate_passage(paper, passage)
        for passage in passages
    )

    print("Validated passages:", valid_count)
    print("Total passages:", len(passages))

    assert valid_count == len(passages)

    print("\nPASSAGE EXTRACTION TEST PASSED")


if __name__ == "__main__":
    main()
