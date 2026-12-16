# Baseline comparison on the development split (Part 3)

Week 4 deliverable (Team Guide §6, §8.1). Three systems answer the same QASPER **validation**
questions with the same model, prompts, citation checks and support check. Only the
sentences placed in the first prompt differ.

| System | Sentences in the prompt |
|---|---|
| `hybrid` | Top five paragraphs from BM25 + Model2Vec rank fusion, at most 60 sentences / 12,000 characters |
| `bm25` | Same limits, top five paragraphs from BM25 alone |
| `whole-paper` | Every paragraph sentence of the paper. No captions or headings, because the answer format cannot cite them |

The held-out split was not used.

## Scoring

- Official QASPER evaluator, all questions counted. A rejected reply (malformed JSON, inexact
  quote, timeout, prompt over the context window) scores zero as a missing prediction and is
  counted by cause in `failures`. It is never counted as "Unanswerable".
- Latency and tokens cover a whole question, including the support check. The summaries
  describe answered questions only; failed ones are in the local `.failures.jsonl` file.
- `scripts/compare_systems.py` gives the paired difference with a 95% bootstrap interval.
  It resamples papers, because questions about one paper are not independent.

## How to reproduce

Start a local server with a context window large enough for whole papers, then:

```bash
export LLM_MODEL=<name> LLM_PORT=<port> HF_HUB_OFFLINE=1
for s in hybrid bm25 whole-paper; do
  python scripts/evaluate_generation.py --local-llm --system $s \
    --model-version "<weights, quantization, server build, context size>" \
    --predictions results/raw/$s.jsonl --out results/baseline_$s.json
done
python scripts/compare_systems.py hybrid=results/raw/hybrid.jsonl bm25=results/raw/bm25.jsonl \
  whole-paper=results/raw/whole-paper.jsonl --out results/baseline_comparison.json
```

Predictions contain paper text and stay in `results/raw/`, which Git ignores.
If a run is interrupted, repeat its command with `--resume` to ask only the missing questions.
Add `--limit 50` for a quick trial. Without `--local-llm` the same commands run the
deterministic sentence selector, which checks the pipeline without a model.
