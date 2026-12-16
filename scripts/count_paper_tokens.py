"""Count tokens per paper for the whole-paper baseline (development papers only).

    python scripts/count_paper_tokens.py
    -> results/paper_lengths_development.json

Development = train + validation. Held-out papers are not inspected now; their
counts are taken during the final held-out run.
"""
import json
from pathlib import Path

from paperpilot.evaluation.context_length import count_lengths, summarize, tiktoken_counter
from paperpilot.evaluation.splits import DATASET

OUT = Path("results/paper_lengths_development.json")


def main() -> None:
    from datasets import load_dataset
    counter = tiktoken_counter()
    lengths = {}
    for split in ("train", "validation"):
        papers = load_dataset(DATASET["name"], revision=DATASET["revision"], split=split)
        lengths.update(count_lengths(papers, counter))
    summary = summarize(lengths)
    summary["tokenizer"] = "tiktoken o200k_base (provider-neutral estimate)"
    summary["source_splits"] = ["train", "validation"]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
