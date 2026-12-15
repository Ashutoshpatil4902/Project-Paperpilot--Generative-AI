# Semantic passage retrieval

The Part 1 `Semantic` retriever uses the MIT-licensed [potion-retrieval-32M model](https://huggingface.co/minishlab/potion-retrieval-32M/tree/6fc8051fab2a1e0ee76689cf08c853792ac285e7). Model2Vec pools static token embeddings into a 512-dimensional sentence or passage vector. Load the encoder once and reuse it across documents. Keep each index private to its trusted workspace, document version, source types and model revision.

Install the repository requirements, then cache the pinned model once with network access. The default loader only reads the cache.

```sh
PYTHONPATH=src python -c 'from paperpilot.core.retrieval.semantic import load_encoder; load_encoder(offline=False)'
HF_HUB_OFFLINE=1 PYTHONHASHSEED=17 PYTHONPATH=src python -m paperpilot.core.retrieval.benchmark --semantic
```

Construct `Semantic(document, scope=scope, encoder=load_encoder())` and use the [same search protocol as BM25](bm25.md). Only sources containing letters or numbers are encoded. Rank positive cosine scores with document order breaking ties. Quotes retain exact source offsets and versioned locators. Static embeddings have limited sensitivity to word order and negation. A positive score cannot establish factual support.

## QASPER development comparison, 15 December 2026

The [semantic run](../results/semantic_development.json) reused the BM25 question loop, evidence matching and exclusions. Both split fingerprints and counts match the [BM25 baseline](../results/bm25_development.json) at `311a377`. Training included 2,240 questions and validation included 927. All sources includes headings and captions alongside paragraphs. Times are local means in milliseconds per indexed paper and per top-10 query, including encoding and locator creation as applicable. They exclude one-time model loading and dataset conversion. BM25 times come from the earlier seed 113 run, so machine load may differ.

| Split | Sources | Method | R@1 | R@5 | R@10 | MRR | Index ms | Search ms |
|---|---|---|---:|---:|---:|---:|---:|---:|
| Train | Paragraphs | BM25 | 12.61% | 38.60% | 53.81% | .3202 | 2.436 | .048 |
| Train | Paragraphs | Semantic | 14.17% | 42.63% | 57.73% | .3519 | .231 | .057 |
| Train | All | BM25 | 11.80% | 37.55% | 54.46% | .3114 | 2.723 | .051 |
| Train | All | Semantic | 9.56% | 37.61% | 54.97% | .3003 | .415 | .061 |
| Validation | Paragraphs | BM25 | 13.07% | 39.35% | 55.02% | .3678 | 2.291 | .044 |
| Validation | Paragraphs | Semantic | 12.82% | 41.11% | 58.50% | .3883 | .207 | .053 |
| Validation | All | BM25 | 12.12% | 39.28% | 55.59% | .3610 | 2.433 | .045 |
| Validation | All | Semantic | 9.28% | 37.70% | 54.48% | .3338 | .246 | .057 |

Paragraph semantic search recovered more evidence at ranks 5 and 10 on validation. BM25 had higher first-rank recall. Adding headings and captions reduced semantic misses at full depth from 48 to 11 but lowered MRR. Inspect those ranking changes before choosing a service default. No held-out evaluation was run.
