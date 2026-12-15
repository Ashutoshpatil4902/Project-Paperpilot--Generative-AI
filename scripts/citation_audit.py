"""Citation audit helper (procedure: docs/citation_audit.md).

Step 1 - make the two blank label sheets from a run's answer records (JSON lines,
shared answer format):
    python scripts/citation_audit.py sample --answers results/heldout_run.jsonl --out results/audit
    -> results/audit/audit_labeller_A.csv and audit_labeller_B.csv (identical, blank labels)

Step 2 - each labeller fills the "label" column (supported / unsupported) on their own.

Step 3 - score agreement:
    python scripts/citation_audit.py score --a results/audit/audit_labeller_A.csv \
        --b results/audit/audit_labeller_B.csv --out results/audit/audit_summary.json
"""
import argparse
import json
from pathlib import Path

from paperpilot.evaluation.audit import (
    SAMPLE_SIZE, SEED, auditable, read_labels, sample, score, template_rows, write_csv,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sample")
    s.add_argument("--answers", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--size", type=int, default=SAMPLE_SIZE)
    s.add_argument("--seed", type=int, default=SEED)
    c = sub.add_parser("score")
    c.add_argument("--a", required=True)
    c.add_argument("--b", required=True)
    c.add_argument("--out")
    args = parser.parse_args()

    if args.cmd == "sample":
        with open(args.answers, encoding="utf-8") as fh:
            records = [json.loads(line) for line in fh if line.strip()]
        pool, skipped = auditable(records)
        rows = template_rows(sample(pool, args.size, args.seed))
        out = Path(args.out)
        out.mkdir(parents=True, exist_ok=True)
        for who in ("A", "B"):
            write_csv(out / f"audit_labeller_{who}.csv", rows)
        print(f"Sampled {len(rows)} of {len(pool)} auditable answers "
              f"({skipped} without evidence skipped). Sheets in {out}")
    else:
        result = score(read_labels(args.a), read_labels(args.b))
        text = json.dumps(result, indent=2)
        print(text)
        if args.out:
            Path(args.out).write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
