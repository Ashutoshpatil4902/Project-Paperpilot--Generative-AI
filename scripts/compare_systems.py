"""Paired comparison of saved predictions on one development split.

Scores each question with the official QASPER functions (a missing prediction is zero) and
bootstraps whole papers, because questions about the same paper are not independent.

    python scripts/compare_systems.py hybrid=a.jsonl bm25=b.jsonl whole-paper=c.jsonl

The first system is the reference. Differences are reference minus the other system.
"""

import argparse
import json
import random
from pathlib import Path

from paperpilot.core.dataset import load_qasper
from paperpilot.evaluation import official_qasper_evaluator as official
from paperpilot.evaluation.gold import to_official_gold


def question_scores(gold, predictions):
    """{paper_id: [(answer F1, evidence F1), ...]} in a fixed question order."""
    by_id = {p["question_id"]: p for p in predictions}
    scores = {}
    for paper_id, paper in gold.items():
        rows = []
        for qid, refs in official.get_answers_and_evidence({paper_id: paper}, False).items():
            pred = by_id.get(qid)
            rows.append((0.0, 0.0) if pred is None else (
                max(official.token_f1_score(pred["predicted_answer"], r["answer"]) for r in refs),
                max(official.paragraph_f1_score(pred["predicted_evidence"], r["evidence"])
                    for r in refs)))
        if rows:
            scores[paper_id] = rows
    return scores


def paired_difference(a, b, metric, samples, seed):
    """Mean of a minus b with a 95% percentile interval over resampled papers."""
    papers = [(sum(x[metric] - y[metric] for x, y in zip(a[p], b[p], strict=True)), len(a[p]))
              for p in sorted(a)]
    rng = random.Random(seed)
    means = []
    for _ in range(samples):
        draw = rng.choices(papers, k=len(papers))
        means.append(sum(d for d, _ in draw) / sum(n for _, n in draw))
    means.sort()
    return {"difference": sum(d for d, _ in papers) / sum(n for _, n in papers),
            "ci95": [means[int(0.025 * samples)], means[int(0.975 * samples) - 1]]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", metavar="NAME=FILE")
    parser.add_argument("--split", choices=("train", "validation"), default="validation")
    parser.add_argument("--samples", type=int, default=10000)
    parser.add_argument("--seed", type=int, default=17)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    gold = to_official_gold(load_qasper(args.split))
    runs = {}
    for item in args.runs:
        name, _, path = item.partition("=")
        with open(path, encoding="utf-8") as file:
            runs[name] = question_scores(gold, [json.loads(line) for line in file])
    reference, *others = runs
    report = {"split": args.split, "reference": reference, "bootstrap_samples": args.samples,
              "seed": args.seed, "resampled_unit": "paper", "comparisons": {
                  other: {label: paired_difference(runs[reference], runs[other], i,
                                                   args.samples, args.seed)
                          for i, label in enumerate(("Answer F1", "Evidence F1"))}
                  for other in others}}
    text = json.dumps(report, indent=2)
    print(text)
    if args.out:
        args.out.write_text(text + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
