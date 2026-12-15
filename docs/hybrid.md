# Hybrid retrieval

Use `Hybrid(document, scope=scope, encoder=encoder)` from `paperpilot.core.retrieval.hybrid` with the [cached Model2Vec encoder](semantic.md) and the [trusted scope](bm25.md). Both indexes receive the same immutable document and scope.

Each source earns `1 / (60 + rank)` once per ranking where it appears, starting at rank 1. A missing candidate earns zero from that ranking. Both complete positive-match lists are fused before applying the requested limit. Ties follow document order. Source IDs remain distinct for repeated text. The result retains the original source and versioned locator. Scores measure rank agreement and cannot establish factual support.

## Development comparison

After caching the model, run from the repository root.

```sh
HF_HUB_OFFLINE=1 PYTHONHASHSEED=17 PYTHONPATH=src python -B -m paperpilot.core.retrieval.benchmark --hybrid
```

The [hybrid run](../results/hybrid_development.json) used the same eligibility and evidence scoring loop as the [BM25](../results/bm25_development.json) and [semantic](../results/semantic_development.json) runs. Split fingerprints, eligible counts and evidence counts matched across methods. There were 2,240 training and 927 validation questions with evidence. The comparison reuses the saved baselines. Times are mean local top-10 search milliseconds, excluding loading and indexing. BM25 uses its seed 113 timing check. Semantic and hybrid use seed 17. Separate runs may differ in machine load.

| Split | Sources | Method | R@1 | R@5 | R@10 | MRR | Search ms |
|---|---|---|---:|---:|---:|---:|---:|
| Train | Paragraphs | BM25 | 12.61% | 38.60% | 53.81% | 0.3202 | 0.048 |
| Train | Paragraphs | Semantic | 14.17% | 42.63% | 57.73% | 0.3519 | 0.057 |
| Train | Paragraphs | RRF | 15.48% | 42.98% | 59.57% | 0.3669 | 0.292 |
| Train | All | BM25 | 11.80% | 37.55% | 54.46% | 0.3114 | 0.051 |
| Train | All | Semantic | 9.56% | 37.61% | 54.97% | 0.3003 | 0.061 |
| Train | All | RRF | 13.86% | 41.86% | 59.15% | 0.3475 | 0.358 |
| Validation | Paragraphs | BM25 | 13.07% | 39.35% | 55.02% | 0.3678 | 0.044 |
| Validation | Paragraphs | Semantic | 12.82% | 41.11% | 58.50% | 0.3883 | 0.053 |
| Validation | Paragraphs | RRF | 14.93% | 44.36% | 59.37% | 0.4080 | 0.263 |
| Validation | All | BM25 | 12.12% | 39.28% | 55.59% | 0.3610 | 0.045 |
| Validation | All | Semantic | 9.28% | 37.70% | 54.48% | 0.3338 | 0.057 |
| Validation | All | RRF | 13.65% | 43.44% | 60.23% | 0.3939 | 0.330 |

RRF improved all four quality measures over both individual methods within each source policy. Full candidate lists increase latency because both retrievers construct locators before fusion. Including headings and captions improved validation RRF Recall@10 but lowered MRR. Paragraphs remain the API-compatible source policy. No held-out evaluation or parameter sweep was performed.
