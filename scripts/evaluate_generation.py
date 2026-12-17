"""Development only. Saves predictions as they are produced and scores them at the end.

A rejected or timed-out answer is logged and scored as a missing prediction (zero),
never as a refusal. An unavailable provider or a rejected key still stops the run.
"""

import argparse
import json
import random
import os
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

from paperpilot.app import errors
from paperpilot.app.answer_backend import CoreBackend, check_citations
from paperpilot.core.baseline import SentenceBaseline
from paperpilot.core.dataset import load_qasper
from paperpilot.core.documents import from_qasper
from paperpilot.core.provider import LocalChat
from paperpilot.core.retrieval.semantic import load_encoder
from paperpilot.evaluation.baselines import (PROMPT_VERSION, SYSTEMS, ContextExceeded, Meter,
                                             make_service)
from paperpilot.evaluation.gold import to_official_paper
from paperpilot.evaluation.metrics import evaluate, from_answer_record

# One bad reply says nothing about the next question. Other errors end the run.
PER_QUESTION = (errors.MalformedOutput, errors.InvalidCitation,
                errors.BackendTimeout, errors.RateLimited, ContextExceeded)


def sample_questions(rows, limit, seed):
    """Reproducible random question IDs across all papers, independent of row order."""
    ids = sorted(qid for row in rows for qid in row["qas"]["question_id"])
    return set(random.Random(seed).sample(ids, min(limit, len(ids))))


def read_lines(path):
    with open(path, encoding="utf-8") as file:
        return [json.loads(line) for line in file]


def usage(start, meter):
    """Cost of one question, including its support check. Only measured with a live model."""
    if meter is None:
        return {}
    return {"latency_ms": round((time.perf_counter() - start) * 1000),
            "tokens_in": meter.tokens_in, "tokens_out": meter.tokens_out}


def run(rows, model, encoder, predictions_file, failures_file, wanted=None,
        system="hybrid", meter=None, earlier=((), ())):
    """Return gold, predictions and failure counts. Each line is flushed at once.

    `earlier` holds the saved predictions and failures of an interrupted run.
    """
    gold, seen = {}, set()
    predictions = list(earlier[0])
    failures = Counter(item["error"] for item in earlier[1])
    done = {item["question_id"] for saved in earlier for item in saved}

    def save(file, item):
        file.write(json.dumps(item) + "\n")
        file.flush()

    for row in rows:
        if wanted is not None and wanted.isdisjoint(row["qas"]["question_id"]):
            continue
        doc = from_qasper(row)
        service = make_service(system, doc, encoder=encoder, model=model)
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
            if qid in done or (wanted is not None and qid not in wanted):
                continue
            if meter:
                meter.reset()
            start = time.perf_counter()
            try:
                record = backend.answer(question, doc.doc_id, [])
                check_citations(record, paper)
            except PER_QUESTION as exc:
                failures[exc.code] += 1
                save(failures_file, {"question_id": qid, "error": exc.code, **usage(start, meter)})
                continue
            copy = dict(record.model_dump(), question_id=qid, **usage(start, meter))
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
    parser.add_argument("--resume", action="store_true", help="Continue an interrupted run in "
                        "--predictions. Use the same options, model and code as before")
    parser.add_argument("--limit", type=int, help="Score a random sample of this many questions")
    parser.add_argument("--seed", type=int, default=17, help="Sampling seed for --limit")
    parser.add_argument("--system", choices=SYSTEMS, default="hybrid")
    parser.add_argument("--model-version", help="Weights, quantization, server build and context "
                        "size. Required with --local-llm")
    parser.add_argument("--timeout", type=float, default=120, help="Seconds per model call")
    parser.add_argument("--out", type=Path, help="Also write the aggregate report here")
    args = parser.parse_args()
    if args.local_llm and not args.model_version:
        parser.error("--local-llm needs --model-version, so the run can be reproduced")
    if args.limit is not None and args.limit < 1:
        parser.error("--limit must be at least 1")
    if args.resume and not args.predictions:
        parser.error("--resume needs the --predictions file of the interrupted run")
    meter = Meter() if args.local_llm else None
    # The app limits each call to 20 s. Whole papers need longer, so every system gets the same.
    model = (LocalChat(os.getenv("LLM_MODEL", ""), port=int(os.getenv("LLM_PORT", "11434")),
                       api_key=os.getenv("LLM_API_KEY", ""), timeout=args.timeout, transport=meter)
             if args.local_llm else SentenceBaseline())
    encoder = load_encoder()
    rows = load_qasper(args.split)
    wanted = None if args.limit is None else sample_questions(rows, args.limit, args.seed)
    name = f"generation_{args.system}_{args.split}_{datetime.now():%Y%m%d-%H%M%S}.jsonl"
    path = args.predictions or Path(__file__).resolve().parents[1] / "results" / "raw" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    print(f"Saving predictions to {path}", file=sys.stderr)
    failed = path.with_suffix(".failures.jsonl")
    earlier = (read_lines(path), read_lines(failed)) if args.resume else ((), ())
    # Mode x refuses to overwrite the predictions of an earlier run.
    mode = "a" if args.resume else "x"
    with (open(path, mode, encoding="utf-8") as predictions_file,
          open(failed, mode, encoding="utf-8") as failures_file):
        gold, predictions, failures = run(rows, model, encoder, predictions_file, failures_file,
                                           wanted, args.system, meter, earlier)
    report = json.dumps({"system": args.system, "split": args.split, "dataset_fingerprint": rows._fingerprint,
                      "provider": type(model).__name__,
                      **({"model": model.model, "model_version": args.model_version,
                          "prompt_version": PROMPT_VERSION, "temperature": 0,
                          "timeout_seconds": args.timeout} if args.local_llm else {}),
                      "papers": len(gold),
                      **({"limit": args.limit, "seed": args.seed} if args.limit else {}),
                      **({"resumed_after": sum(map(len, earlier))} if args.resume else {}),
                      "failed_questions": failures.total(), "failures": dict(failures),
                      "metrics": evaluate(gold, predictions)}, indent=2)
    print(report)
    if args.out:
        args.out.write_text(report + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
