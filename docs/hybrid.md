# Hybrid retrieval

Use `Hybrid(document, scope=scope, encoder=encoder)` from `paperpilot.core.retrieval.hybrid` with the [cached Model2Vec encoder](semantic.md) and the [trusted scope](bm25.md). Both indexes receive the same immutable document and scope.

Stop words are removed from the BM25 query before ranking. Otherwise a shared "the" counts as lexical agreement, and any source in both lists outscores the best semantic hit until about rank 62. The semantic query is unchanged. "no" and "not" are kept, because they carry negation and NO is also nitric oxide. A query made only of stop words returns no results, so the answer service abstains.

Each source earns `1 / (60 + rank)` once per ranking where it appears, starting at rank 1. A missing candidate earns zero from that ranking. Both complete positive-match lists are fused before applying the requested limit. Ties follow document order. Source IDs remain distinct for repeated text. The result retains the original source and versioned locator. Scores measure rank agreement and cannot establish factual support.

## Development comparison

After caching the model, run from the repository root.

```sh
HF_HUB_OFFLINE=1 PYTHONHASHSEED=17 PYTHONPATH=src python -B -m paperpilot.core.retrieval.benchmark --hybrid
```

The [hybrid run](../results/hybrid_development.json) used the same eligibility and evidence scoring loop as the [BM25](../results/bm25_development.json) and [semantic](../results/semantic_development.json) runs. Eligible counts and evidence counts matched across methods. Dataset fingerprints differ between machines, so the refreshed RRF run does not share the baselines' fingerprints. There were 2,240 training and 927 validation questions with evidence. The comparison reuses the saved baselines. Times are mean local top-10 search milliseconds, excluding loading and indexing. BM25 uses its seed 113 timing check. Semantic and hybrid use seed 17. RRF was rerun on Windows, with a local model running on the same machine, and the baselines on macOS, so RRF times are not comparable with the other rows.

| Split | Sources | Method | R@1 | R@5 | R@10 | MRR | Search ms |
|---|---|---|---:|---:|---:|---:|---:|
| Train | Paragraphs | BM25 | 12.61% | 38.60% | 53.81% | 0.3202 | 0.048 |
| Train | Paragraphs | Semantic | 14.17% | 42.63% | 57.73% | 0.3519 | 0.057 |
| Train | Paragraphs | RRF | 16.13% | 44.07% | 61.20% | 0.3692 | 0.416 |
| Train | All | BM25 | 11.80% | 37.55% | 54.46% | 0.3114 | 0.051 |
| Train | All | Semantic | 9.56% | 37.61% | 54.97% | 0.3003 | 0.061 |
| Train | All | RRF | 12.73% | 40.85% | 59.49% | 0.3358 | 0.486 |
| Validation | Paragraphs | BM25 | 13.07% | 39.35% | 55.02% | 0.3678 | 0.044 |
| Validation | Paragraphs | Semantic | 12.82% | 41.11% | 58.50% | 0.3883 | 0.053 |
| Validation | Paragraphs | RRF | 14.93% | 45.43% | 61.26% | 0.4093 | 0.386 |
| Validation | All | BM25 | 12.12% | 39.28% | 55.59% | 0.3610 | 0.045 |
| Validation | All | Semantic | 9.28% | 37.70% | 54.48% | 0.3338 | 0.057 |
| Validation | All | RRF | 12.35% | 42.86% | 61.32% | 0.3775 | 0.435 |

RRF improved all four quality measures over both individual methods within each source policy. Full candidate lists increase latency because both retrievers construct locators before fusion. Including headings and captions left validation RRF Recall@10 almost unchanged but lowered MRR. Compared with the unfiltered BM25 query, removing stop words raised paragraph validation Recall@10 from 59.37% to 61.26% and MRR from 0.4080 to 0.4093. With all sources, Recall@10 rose from 60.23% to 61.32% while MRR fell from 0.3939 to 0.3775. Fusion depths of 5 to 30 and RRF constants of 5 to 40 were compared on these development splits and did not give a consistent gain, so both stay unchanged. Paragraphs remain the API-compatible source policy. No held-out evaluation was performed.
