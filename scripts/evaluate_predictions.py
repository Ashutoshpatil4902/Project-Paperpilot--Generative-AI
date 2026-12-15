"""Score a predictions file against QASPER gold labels.

    python scripts/evaluate_predictions.py --predictions results/run.jsonl --subset heldout_small
    python scripts/evaluate_predictions.py --predictions results/run.jsonl --dev-split validation

Each line of the predictions file: {"question_id", "predicted_answer", "predicted_evidence": [...]}
(optional: "status", "latency_ms", "tokens_in", "tokens_out"). Prints JSON; --out saves it.
"""
import argparse
import json
from pathlib import Path

from paperpilot.evaluation.gold import iter_questions, to_official_paper
from paperpilot.evaluation.metrics import evaluate
from paperpilot.evaluation.splits import DATASET, load_split


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--predictions", required=True)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--subset", choices=["heldout", "heldout_small"])
    group.add_argument("--dev-split", choices=["train", "validation"])
    parser.add_argument("--text-evidence-only", action="store_true")
    parser.add_argument("--out")
    args = parser.parse_args()

    from datasets import load_dataset
    hf_split = "test" if args.subset else args.dev_split
    papers = load_dataset(DATASET["name"], revision=DATASET["revision"], split=hf_split)

    wanted = None
    if args.subset:
        wanted = set(load_split("eval/heldout_split.json")[args.subset]["questions"])

    gold = {}
    for paper in papers:
        official = to_official_paper(paper)
        if wanted is not None:
            official["qas"] = [q for q in official["qas"] if q["question_id"] in wanted]
        if official["qas"]:
            gold[str(paper["id"])] = official

    with open(args.predictions, encoding="utf-8") as fh:
        preds = [json.loads(line) for line in fh if line.strip()]

    result = evaluate(gold, preds, text_evidence_only=args.text_evidence_only)
    text = json.dumps(result, indent=2)
    print(text)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
