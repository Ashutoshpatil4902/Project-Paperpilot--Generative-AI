
"""
PaperPilot — Evidence Alignment Failure Analysis
Part 1: AI Core

Analyzes unmatched evidence from the batch evaluation.

Usage:
    python scripts/analyze_alignment_failures.py
"""

from pathlib import Path
import pandas as pd


RESULTS_FILE = Path("data/evidence_alignment_results_v3.csv")


def main():
    print("=" * 65)
    print("PAPERPILOT — EVIDENCE ALIGNMENT FAILURE ANALYSIS")
    print("=" * 65)

    if not RESULTS_FILE.exists():
        raise FileNotFoundError(
            f"Results file not found: {RESULTS_FILE}"
        )

    df = pd.read_csv(RESULTS_FILE)

    print("\nTotal evidence records:", len(df))

    print("\nAlignment outcomes:")
    print(df["result"].value_counts().to_string())

    unmatched = df[df["result"] == "unmatched"].copy()

    print("\nTotal unmatched:", len(unmatched))

    if unmatched.empty:
        print("\nNo unmatched evidence found.")
        return

    print("\nPapers with most unmatched evidence:")

    counts = (
        unmatched.groupby("paper_id")
        .size()
        .sort_values(ascending=False)
    )

    print(counts.head(10).to_string())

    print("\n" + "=" * 65)
    print("UNMATCHED EVIDENCE EXAMPLES")
    print("=" * 65)

    for index, (_, row) in enumerate(
        unmatched.head(15).iterrows(), start=1
    ):
        print(f"\nExample {index}")
        print("Paper ID:", row["paper_id"])
        print("Question ID:", row["question_id"])
        print("Question:", row["question"])
        print("Evidence:", row["evidence_preview"])
        print("-" * 65)

    print("\nAnalysis completed.")


if __name__ == "__main__":
    main()
