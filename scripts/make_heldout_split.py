"""Create eval/heldout_split.json once (week 2). Refuses to overwrite an existing file.

    python scripts/make_heldout_split.py            # writes eval/heldout_split.json
    python scripts/make_heldout_split.py --check    # verifies the committed file
"""
import argparse
import json
from pathlib import Path

from paperpilot.evaluation.splits import DATASET, build_split, load_split

OUT = Path("eval/heldout_split.json")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="only verify the existing file")
    parser.add_argument("--force", action="store_true",
                        help="overwrite (needs team agreement; held-out must stay fixed)")
    args = parser.parse_args()

    if args.check:
        split = load_split(OUT)
        print(f"OK: {OUT} is unchanged. heldout={len(split['heldout']['questions'])} questions, "
              f"heldout_small={split['heldout_small']['size']}, "
              f"development={len(split['development']['papers'])} papers")
        return
    if OUT.exists() and not args.force:
        raise SystemExit(f"{OUT} already exists. The held-out split is fixed; use --check.")

    from datasets import load_dataset
    load = lambda s: load_dataset(DATASET["name"], revision=DATASET["revision"], split=s)
    split = build_split(load("test"), list(load("train")) + list(load("validation")))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(split, indent=1) + "\n", encoding="utf-8")
    print(f"Wrote {OUT}")
    print(json.dumps({k: split[k].get("answer_types") for k in ("heldout", "heldout_small")}, indent=1))
    print("heldout sha256:", split["heldout"]["sha256"])


if __name__ == "__main__":
    main()
