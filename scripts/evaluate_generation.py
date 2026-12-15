"""Development only. Saves predictions as they are produced and scores them at the end.

A rejected or timed-out answer is logged and scored as a missing prediction (zero),
never as a refusal. An unavailable provider or a rejected key still stops the run.
"""

import argparse
import json
import random
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

from paperpilot.app import errors
from paperpilot.app.answer_backend import CoreBackend, check_citations
from paperpilot.core.dataset import load_qasper
from paperpilot.core.documents import from_qasper
from paperpilot.core.generation import VERIFY
from paperpilot.core.provider import LocalChat
from paperpilot.core.retrieval.bm25 import tokenize
from paperpilot.core.retrieval.semantic import load_encoder
from paperpilot.core.service import AnswerService
from paperpilot.evaluation.gold import to_official_paper
from paperpilot.evaluation.metrics import evaluate, from_answer_record


# One bad reply says nothing about the next question. Other errors end the run.
PER_QUESTION = (errors.MalformedOutput, errors.InvalidCitation,
                errors.BackendTimeout, errors.RateLimited)


class SentenceBaseline:
    """Diagnostic sentence selection only. Word overlap does not establish entailment."""

    def complete(self, instruction, data):
        if instruction == VERIFY:
            return {"verified": data["answer"] in data["sentences"].values()}
        words = {w for w in tokenize(data["question"]) if len(w) > 3}
        matches = [(len(words.intersection(tokenize(text))), key, text)
                   for key, text in data["sentences"].items() if len(text) <= 1500]
        if not matches or max(matches)[0] < 2:
            return dict(answer_type="unanswerable", status="not_in_paper", answer="", citations=[])
        _, key, text = max(matches, key=lambda match: match[0])
        return dict(answer_type="extractive", status="supported", answer=text,
                    citations=[{"id": key, "quote": text}])


def sample_questions(rows, limit, seed):
    """Reproducible random question IDs across all papers, independent of row order."""
    ids = sorted(qid for row in rows for qid in row["qas"]["question_id"])
    return set(random.Random(seed).sample(ids, min(limit, len(ids))))


def run(rows, model, encoder, predictions_file, failures_file, wanted=None):
    """Return gold, predictions and failure counts. Each line is flushed at once."""
    gold, predictions, failures, seen = {}, [], Counter(), set()

    def save(file, item):
        file.write(json.dumps(item) + "\n")
        file.flush()

    for row in rows:
        if wanted is not None and wanted.isdisjoint(row["qas"]["question_id"]):
            continue
        doc = from_qasper(row)
        service = AnswerService([doc], workspace_id="development", encoder=encoder, model=model)
        backend = CoreBackend(module=service)
        paper = backend.get_paper(doc.doc_id)
        paragraphs = doc.paragraph_lookup()
        reference = to_official_paper(row)
        if wanted is not None:
            reference["qas"] = [q for q in reference["qas"] if q["question_id"] in wanted]
        gold[doc.doc_id] = reference
        qas = row["qas"]
        for qid, question in zip(qas["question_id"], qas["question"], strict=True):
            if not qid or qid in seen:
                raise ValueError("Missing or repeated question ID")
            seen.add(qid)
            if wanted is not None and qid not in wanted:
                continue
            try:
                record = backend.answer(question, doc.doc_id, [])
                check_citations(record, paper)
            except PER_QUESTION as exc:
                failures[exc.code] += 1
                save(failures_file, {"question_id": qid, "error": exc.code})
                continue
            copy = dict(record.model_dump(), question_id=qid)
            predictions.append(from_answer_record(copy, paragraphs))
            save(predictions_file, predictions[-1])
    return gold, predictions, failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--split", choices=("train", "validation"), default="validation")
    parser.add_argument("--local-llm", action="store_true")
    parser.add_argument("--predictions", type=Path,
                        help="New JSONL file. Contains paper text, so keep it out of Git. "
                             "Default: a timestamped file in results/raw/")
    parser.add_argument("--limit", type=int, help="Score a random sample of this many questions")
    parser.add_argument("--seed", type=int, default=17, help="Sampling seed for --limit")
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be at least 1")
    model = LocalChat.from_env() if args.local_llm else SentenceBaseline()
    encoder = load_encoder()
    rows = load_qasper(args.split)
    wanted = None if args.limit is None else sample_questions(rows, args.limit, args.seed)
    name = f"generation_{args.split}_{datetime.now():%Y%m%d-%H%M%S}.jsonl"
    path = args.predictions or Path(__file__).resolve().parents[1] / "results" / "raw" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    print(f"Saving predictions to {path}", file=sys.stderr)
    # Mode x refuses to overwrite the predictions of an earlier run.
    with (open(path, "x", encoding="utf-8") as predictions_file,
          open(path.with_suffix(".failures.jsonl"), "x", encoding="utf-8") as failures_file):
        gold, predictions, failures = run(rows, model, encoder, predictions_file, failures_file,
                                           wanted)
    print(json.dumps({"split": args.split, "dataset_fingerprint": rows._fingerprint,
                      "provider": type(model).__name__, "papers": len(gold),
                      **({"limit": args.limit, "seed": args.seed} if args.limit else {}),
                      "failed_questions": failures.total(), "failures": dict(failures),
                      "metrics": evaluate(gold, predictions)}, indent=2))


if __name__ == "__main__":
    main()
