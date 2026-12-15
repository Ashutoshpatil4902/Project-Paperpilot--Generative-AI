"""Development-only QASPER retrieval benchmark. Outputs aggregate metrics, no text."""

import hashlib
import json
import math
import platform
import statistics
from collections import Counter, defaultdict
from dataclasses import asdict
from time import perf_counter_ns

from ..dataset import load_qasper
from ..documents import from_qasper
from . import Scope
from .bm25 import BM25, BM25Config

SPLITS = ("train", "validation")
TYPES = frozenset({"paragraph", "heading", "caption"})
CUTOFFS = (1, 5, 10)


def evidence_keys(annotations):
    """Union of distinct (caption flag, whitespace-collapsed text) pairs."""
    keys = set()
    for annotation in annotations:
        if annotation.get("unanswerable"):
            continue
        for item in annotation.get("evidence") or []:
            text = " ".join(item.split())
            caption = text.startswith("FLOAT SELECTED:")
            text = text.removeprefix("FLOAT SELECTED:").strip()
            if text:
                keys.add((caption, text))
    return keys


def score(ranked_ids, targets):
    """One credit per gold item, even if its text occurs in several locations."""
    ranks = {sid: i for i, sid in enumerate(ranked_ids, 1)}
    first = [min((ranks[s] for s in ids if s in ranks), default=math.inf) for ids in targets]
    return {
        **{f"recall@{k}": sum(r <= k for r in first) / len(first) for k in CUTOFFS},
        "mrr": 1 / min(first),
    }


def timings(values):
    ordered = sorted(values)
    return {
        "mean_ms": statistics.mean(values) / 1e6,
        "p95_ms": ordered[math.ceil(0.95 * len(values)) - 1] / 1e6,
        "total_s": sum(values) / 1e9,
    }


def evaluate(rows, config=BM25Config(), *, source_types=TYPES, index_factory=None):
    counts = Counter(questions=0, excluded=0, evaluated=0, evidence=0, unmatched=0,
                     ambiguous=0, no_hit=0)
    scores = defaultdict(list)
    index_times, query_times = [], []
    digest = hashlib.sha256()
    for row in rows:
        doc = from_qasper(row)
        scope = Scope("development", doc.doc_id, doc.document_version, source_types)
        start = perf_counter_ns()
        index = (BM25(doc, scope=scope, config=config) if index_factory is None
                 else index_factory(doc, scope=scope))
        index_times.append(perf_counter_ns() - start)

        # Build target mapping independently of the tokenized index.
        lookup = defaultdict(set)
        for source in doc.sources():
            text = " ".join(source.raw.split())
            lookup[(source.source_type == "caption", text)].add(source.source_id)

        limit = sum(map(len, lookup.values()))
        qas = row["qas"]
        for qid, query, group in zip(qas["question_id"], qas["question"], qas["answers"], strict=True):
            counts["questions"] += 1
            keys = evidence_keys(group["answer"])
            if not keys:
                counts["excluded"] += 1
                continue
            targets = [lookup[key] for key in sorted(keys)]
            counts["evaluated"] += 1
            counts["evidence"] += len(targets)
            counts["unmatched"] += sum(not ids for ids in targets)
            counts["ambiguous"] += sum(len(ids) > 1 for ids in targets)
            start = perf_counter_ns()
            hits = index.search(query, scope=scope, top_k=10)
            query_times.append(perf_counter_ns() - start)

            # Measure MRR beyond ten without charging a second search to latency.
            full = index.search(query, scope=scope, top_k=limit)
            if hits != full[:10]:
                raise RuntimeError("Inconsistent top-k ranking")
            ranked = [hit.source.source_id for hit in full]
            digest.update(json.dumps([doc.document_version, qid, ranked]).encode())
            metrics = score(ranked, targets)
            counts["no_hit"] += metrics["mrr"] == 0
            for key, value in metrics.items():
                scores[key].append(value)
        del index  # Keep disposal of the previous index outside the timed interval.
    if not counts["evaluated"]:
        raise ValueError("No evidence-bearing questions")
    return {
        "papers": len(index_times), **counts,
        **{key: statistics.mean(values) for key, values in scores.items()},
        "index": timings(index_times), "search_top10": timings(query_times),
        "ranking_sha256": digest.hexdigest(),
    }


def main():
    import argparse
    from functools import partial
    from importlib.metadata import version

    parser = argparse.ArgumentParser(description=__doc__)
    methods = parser.add_mutually_exclusive_group()
    methods.add_argument("--semantic", action="store_true", help="Use cached Model2Vec weights")
    methods.add_argument("--hybrid", action="store_true", help="Fuse BM25 and Model2Vec ranks")
    args = parser.parse_args()
    config = BM25Config()
    report = {"python": platform.python_version(), "parameters": asdict(config)}
    factory = None
    if args.semantic or args.hybrid:
        from .semantic import MODEL, REVISION, Semantic, load_encoder

        encoder = load_encoder()
        factory = partial(Semantic, encoder=encoder)
        report["parameters"] = {
            "model": MODEL, "revision": REVISION, "model2vec": version("model2vec"),
            "numpy": version("numpy"), "scoring": "positive cosine",
        }
        if args.hybrid:
            from .hybrid import Hybrid, RRF_K

            factory = partial(Hybrid, encoder=encoder)
            report["parameters"].update(scoring="RRF", rrf_k=RRF_K, bm25=asdict(config))
    for split in SPLITS:
        rows = load_qasper(split)
        report[split] = {
            "dataset_fingerprint": rows._fingerprint,
            "all_sources": evaluate(rows, config, index_factory=factory),
            "paragraphs_only": evaluate(rows, config, source_types=frozenset({"paragraph"}),
                                        index_factory=factory),
        }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
