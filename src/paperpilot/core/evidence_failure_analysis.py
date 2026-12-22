"""Offline Yes/No attribution. No generation model is constructed or called."""

import argparse
import csv
import json
import os
from collections import Counter
from pathlib import Path

from .dataset import load_qasper
from .documents import from_qasper
from .generation import _context
from .retrieval import Scope
from .retrieval.benchmark import evidence_keys
from .retrieval.hybrid import Hybrid
from .retrieval.semantic import REVISION, load_encoder
from .yesno_experiment import PROMPTS, RESULTS, digest, manifest, select

UNKNOWN = "unknown"
OUTCOMES = ("answered", "abstention", "parse_error", "citation_rejection",
            "verification_rejection", "provider_error", "empty_retrieval")


def coverage(doc, annotations, spans):
    """Match gold to whole paragraphs, then check actual prompt locator membership."""
    keys = evidence_keys(a for a in annotations if type(a.get("yes_no")) is bool)
    text = {s for caption, s in keys if not caption}
    targets = {pid for pid, raw in doc.paragraph_lookup().items() if " ".join(raw.split()) in text}
    if targets:
        visible = {loc.source_id for loc in spans.values()}
        return "paragraph", bool(visible & targets)
    if not keys:
        return "no_annotation", "not_applicable"
    if not text:
        return "figure_table_only", "not_applicable"
    return "unmapped", UNKNOWN


def read_traces(paths, sample):
    """Accept one paired trace.jsonl or disjoint partial files from the same run."""
    traces = {}
    for path in paths:
        with path.open(encoding="utf-8-sig") as file:
            for n, line in enumerate(file, 1):
                if not line.strip():
                    continue
                item = json.loads(line)
                key = item.get("question_id"), item.get("variant")
                if key[0] not in sample or key[1] not in PROMPTS or key in traces:
                    raise ValueError(f"Unknown or duplicate trace key at line {n}")
                traces[key] = item
    return traces


def classify(trace, fingerprint):
    """Use only observed flags. A rejection is not an incorrect delivered answer."""
    if trace is not None and trace.get("context_sha256") != fingerprint:
        raise ValueError("Trace context differs from the frozen prompt evidence")
    trace = trace or {}
    stage = trace.get("stage", UNKNOWN)
    outcome = trace.get("outcome", UNKNOWN)
    if stage not in ("retrieval", "generation", "verification", UNKNOWN):
        raise ValueError("Unrecognized diagnostic stage")
    if outcome not in (*OUTCOMES, UNKNOWN):
        raise ValueError("Unrecognized diagnostic stage or outcome")
    attempt = trace.get("raw_boolean_attempt")
    correct = trace.get("correct")
    raw_correct = trace.get("raw_correct")
    if any(v is not None and type(v) is not bool for v in (attempt, correct, raw_correct)):
        raise ValueError("Expected boolean trace flags or null")
    final = UNKNOWN
    if outcome == "answered" and correct is not None:
        final = "correct" if correct else "incorrect"
    elif outcome not in ("answered", UNKNOWN):
        final = "not_delivered"
    return {
        "stage": stage, "outcome": outcome,
        "no_boolean_attempt": UNKNOWN if attempt is None else not attempt,
        "raw_correct": UNKNOWN if raw_correct is None else raw_correct,
        "final_answer": final,
        "scored_correct": UNKNOWN if correct is None else correct,
    }


def analyze(rows, sample, encoder, traces):
    records = []
    annotations = Counter()
    retrieval = Counter()
    for qid, (i, j, label) in sample.items():
        row = rows[i]
        doc = from_qasper(row)
        scope = Scope("yesno-validation", doc.doc_id, doc.document_version)
        index = Hybrid(doc, scope=scope, encoder=encoder)
        spans, sentences = _context(doc, index, scope, row["qas"]["question"][j])
        fingerprint = digest([doc.document_version, [vars(loc) for loc in spans.values()], sentences])
        kind, hit = coverage(doc, row["qas"]["answers"][j]["answer"], spans)
        annotations[kind] += 1
        retrieval[str(hit).lower()] += 1
        for variant in PROMPTS:
            trace = traces.get((qid, variant))
            records.append(dict(question_id=qid, variant=variant, gold="Yes" if label else "No",
                                annotation=kind, gold_in_prompt=hit, context_sha256=fingerprint,
                                **classify(trace, fingerprint)))
    summary = {"questions": len(sample), "annotations": dict(annotations),
               "gold_in_prompt": dict(retrieval), "variants": {}}
    for variant in PROMPTS:
        arm = [r for r in records if r["variant"] == variant]
        counts = Counter(r["outcome"] for r in arm)
        observed = len(arm) - counts[UNKNOWN]
        summary["variants"][variant] = {
            "known_outcomes": observed, "unknown_outcomes": counts[UNKNOWN],
            "observed_counts": {k: counts[k] if observed else UNKNOWN for k in OUTCOMES},
            **{field: dict(Counter(str(r[field]).lower() for r in arm))
               for field in ("no_boolean_attempt", "raw_correct", "final_answer", "scored_correct")},
        }
    return summary, records


def write_report(folder, summary, records):
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "questions.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=records[0].keys(), lineterminator="\n")
        writer.writeheader()
        writer.writerows(records)
    (folder / "report.json").write_text(
        json.dumps({"summary": summary, "records": records}, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trace", type=Path, action="append", default=[])
    parser.add_argument("--out", type=Path, default=RESULTS / "raw" / "yesno-analysis")
    args = parser.parse_args()
    os.environ["HF_HUB_OFFLINE"] = "1"
    rows = load_qasper("validation")
    sample = select(rows)
    frozen = json.loads((RESULTS / "yesno_validation_ids.json").read_text())
    if manifest(sample) != frozen:
        raise ValueError("Frozen validation sample mismatch")
    traces = read_traces(args.trace, sample)
    summary, records = analyze(rows, sample, load_encoder(offline=True), traces)
    summary.update(sample=frozen, encoder_revision=REVISION, dataset_fingerprint=rows._fingerprint)
    write_report(args.out, summary, records)
    print(json.dumps({k: summary[k] for k in ("questions", "annotations", "gold_in_prompt")}))


if __name__ == "__main__":
    main()
