"""Create eval/regression_set.json once (20 development questions). Refuses to overwrite.

    python scripts/make_regression_set.py           # writes eval/regression_set.json
    python scripts/make_regression_set.py --check   # verifies the committed file
"""
import argparse
import json
from collections import Counter
from pathlib import Path

from paperpilot.evaluation.regression import SOURCE_SPLIT, select, verify
from paperpilot.evaluation.splits import DATASET, load_split

OUT = Path("eval/regression_set.json")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    heldout = load_split("eval/heldout_split.json")["heldout"]["questions"]

    if args.check:
        reg = json.loads(OUT.read_text(encoding="utf-8"))
        verify(reg, heldout)
        print(f"OK: {OUT} unchanged, {len(reg['questions'])} questions, none in the held-out split")
        return
    if OUT.exists():
        raise SystemExit(f"{OUT} already exists. The regression set is fixed; use --check.")

    from datasets import load_dataset
    papers = load_dataset(DATASET["name"], revision=DATASET["revision"], split=SOURCE_SPLIT)
    reg = select(papers)
    verify(reg, heldout)
    OUT.write_text(json.dumps(reg, indent=1) + "\n", encoding="utf-8")
    print(f"Wrote {OUT}: {len(reg['questions'])} questions from {SOURCE_SPLIT}")
    print("Answer types:", dict(Counter(q["answer_type"] for q in reg["questions"])))


if __name__ == "__main__":
    main()
