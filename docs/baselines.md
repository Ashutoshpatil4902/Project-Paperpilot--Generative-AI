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

## Results with a local model

Qwen3-4B (Q4_K_M, llama.cpp b13385, temperature 0, reasoning off, 32,768-token context) on all
1,005 validation questions from 281 papers. The team has not agreed on the final model yet.

| Measure | hybrid | bm25 | whole-paper |
|---|---:|---:|---:|
| Answer F1 | 0.1681 | 0.1734 | 0.1145 |
| Evidence F1 | 0.2181 | 0.2297 | 0.1514 |
| Rejected replies (scored zero) | 228 (23%) | 231 (23%) | 477 (47%) |
| of these, invalid citations | 207 | 209 | 464 |
| Yes/no accuracy (129 questions) | 0% | 0% | 0% |
| "Not in paper" replies | 509 | 512 | 354 |
| of these, truly unanswerable (precision) | 8.4% | 9.0% | 9.3% |

Paired differences, hybrid minus the other system, with 95% intervals:

| Compared with | Answer F1 | Evidence F1 |
|---|---:|---:|
| bm25 | -0.005 [-0.022, 0.011] | -0.012 [-0.032, 0.009] |
| whole-paper | +0.054 [0.035, 0.073] | +0.067 [0.042, 0.092] |

- Hybrid and BM25 cannot be separated: both intervals include zero. The better retrieval
  scores of hybrid did not lead to better answers with this model.
- Both retrieval systems beat whole-paper. Part of that gap comes from invalid citations, which
  score zero, so it does not show answer quality alone.

Speed on the same 50 random questions (`--limit 50`, seed 17), run back to back on an RTX 5050
Laptop GPU. Rejected replies are included:

| Measure | hybrid | bm25 | whole-paper |
|---|---:|---:|---:|
| Median seconds per question | 1.2 | 1.3 | 3.8 |
| Mean input tokens per question | 1,037 | 1,063 | 5,528 |

### Limits

- One small quantized model and one prompt. The results may not hold for another model.
- No system got a yes/no question right. In a check of 40 such questions with hybrid, the model
  tried a yes/no answer once. The prompt's only answered example is a text quote, which may be
  the cause. This has not been tested.
- The latency in `results/baseline_*.json` is not comparable between systems. Those runs took
  place at different times, some while other programs used the GPU. Use the table above.
- The whole-paper run stopped after 913 questions and was continued with `--resume`.

## Yes/no diagnosis (2026-12-17)

Why no system answers yes/no questions. Same model and server settings as above.
These are diagnostics on development data, not results for the final report.

Where the gold evidence is, before any model call (validation, hybrid prompt):

| Questions | With gold paragraph evidence | Gold evidence in the prompt |
|---|---:|---:|
| All 129 yes/no | 101 | 52 |
| PR #26 sample, 10 "Yes" | 10 | 10 |
| PR #26 sample, 10 "No" | 3 | 3 |

For 6 of the 10 "No" questions neither annotator marked evidence: "No" there means the paper
does not mention it. The prompt says lack of evidence is not "No", so these are refused.

PR #26 paired trial (A = current prompt, B = A plus balanced Yes and No examples), 20 validation
questions, one shared context per question: 0 correct and 0 Yes/No attempts in either arm;
14 abstentions each.

Control on 300 random **training** questions of all types (`--limit 300`, seed 17), B minus A
with 95% intervals over papers:

| Measure | A | B | B − A |
|---|---:|---:|---:|
| Answer F1 | 0.157 | 0.178 | +0.021 [-0.008, 0.050] |
| Evidence F1 | 0.228 | 0.268 | +0.040 [0.006, 0.077] |
| Unanswerable recall | 0.79 | 0.67 | |
| Yes/no accuracy (37 questions) | 0% | 0% | |

A short prompt for yes/no-shaped questions only, on 40 new training questions per gold type:

| Gold answer | "Yes" given | "No" given |
|---|---:|---:|
| Yes | 18 | 1 |
| No | 10 | 1 |
| Unanswerable | 6 | 1 |

- The model can answer Yes/No: prompt B handles a two-sentence example. On real papers it
  refuses or quotes text instead.
- The yes/no-only prompt finds "Yes" but leans towards it and almost never says "No".
- Prompt B is not adopted. Open for the team: how to score "No" when nothing is mentioned, and
  whether to try a larger model before more prompt work.

The trial uses `paperpilot.core.yesno_experiment` from PR #26. The control and the yes/no-only
prompt were one-off scripts outside the repository, so these numbers are not reproducible from
a clean clone yet.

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
