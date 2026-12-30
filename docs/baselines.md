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

Evidence-matching rule, the same as in `paperpilot.core.evidence_failure_analysis` (PR #28):

- A gold evidence string counts as paragraph evidence only if it equals a whole paragraph of the
  paper after collapsing whitespace. Evidence from all annotators who gave a Yes/No answer is
  pooled.
- "Gold evidence in the prompt" means at least one sentence from such a paragraph reached the
  prompt. It does not establish that the context is sufficient to answer: the rest of that
  paragraph, or other evidence paragraphs, may be missing. Every evidence paragraph of at
  least one annotator had a sentence in the prompt for only 39 of the 129 questions, and for 10
  of the 13 in the sample. Even that does not prove the question can be answered from the prompt.

Missing evidence annotations. The 28 validation yes/no questions without paragraph evidence
are of two kinds:

- 18 have no evidence marked by any annotator, and all 18 are "No". A missing annotation does not
  mean the paper lacks the information: it shows only that nobody marked a passage. Some may be
  "No" because the paper never mentions the topic, but this has not been checked by hand. If so,
  a refusal follows the prompt, which says lack of evidence is not "No".
- 10 cite only a figure or table, which this rule cannot match to paragraphs: 5 "Yes", 4 "No"
  and 1 where the annotators disagree.

In the PR #26 sample this is 6 "No" questions with no evidence and 1 with figure/table evidence
only. These questions may still be answerable; the comparison does not apply to them.

PR #26 paired trial (A = current prompt, B = A plus balanced Yes and No examples), 20 validation
questions, one shared context per question: 0 correct and 0 Yes/No attempts in either arm;
14 abstentions each. Where each question ended, from the trial trace imported into the PR #28
analysis (all 40 context hashes match):

| Gold | Evidence | A | B |
|---|---|---|---|
| Yes (10) | paragraph, in prompt | 4 abstained, 4 citation rejected, 2 text answers | 4 abstained, 1 citation rejected, 1 parse error, 4 text answers |
| No (3) | paragraph, in prompt | 3 abstained | 3 abstained |
| No (7) | none, or figure/table only | 7 abstained | 7 abstained |

What the trace shows: the model never drafted Yes or No (no Boolean attempt in any of the 40
traces), so no Boolean answer was lost in citation checks or verification. The citation
rejections and the parse error were non-Boolean drafts. All 13 questions with paragraph evidence
had some of it in the prompt, so a complete retrieval miss does not explain them. Whether the
retrieved context was sufficient was not checked, so insufficient context remains a possible
cause next to the model's own behaviour.

Control on 300 random **training** questions of all types (`--limit 300`, seed 17), B minus A
with 95% intervals over papers:

| Measure | A | B | B − A |
|---|---:|---:|---:|
| Answer F1 | 0.157 | 0.178 | +0.021 [-0.008, 0.049] |
| Evidence F1 | 0.228 | 0.268 | +0.040 [0.005, 0.075] |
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
- Prompt B is not adopted. Open for the team: how to score "No" without annotated evidence, and
  whether to try a larger model before more prompt work.

### Reproducing the yes/no diagnosis

All runs used the model setup recorded in `results/yesno-diagnosis/trial_metadata.json`
(Qwen3-4B Q4_K_M, llama.cpp b13385, context 32768, temperature 0, 120 s timeout, seed 17).
The steps that call the model expect this server on port 18080:

```bash
llama-server -m Qwen3-4B-Q4_K_M.gguf --alias qwen3-4b --host 127.0.0.1 --port 18080 \
  -c 32768 -np 1 -ngl 99 -ctk q8_0 -ctv q8_0 --reasoning off
export LLM_MODEL=qwen3-4b LLM_PORT=18080 HF_HUB_OFFLINE=1 PYTHONPATH=src
```

Steps that call the model may differ on other hardware or server builds. The offline steps
need no model; all of them were rerun on 29 December. The counts are the same;
the control intervals above are from that rerun and differ from the first ones by about 0.002 or less.

| Step | Command (from the repository root, `PYTHONPATH=src`) | Saved result |
|---|---|---|
| Paired trial | `python -m paperpilot.core.yesno_experiment --run-local`, see `docs/yesno-experiment.md` | `results/yesno-diagnosis/trial_trace.jsonl`, `trial_metadata.json` |
| Trace import (offline) | `python -m paperpilot.core.evidence_failure_analysis --trace results/yesno-diagnosis/trial_trace.jsonl` | table above |
| Evidence coverage (offline) | `python scripts/yesno_diagnosis/evidence_coverage.py` | first table, and the 18 / 10 split |
| Training control | `python scripts/yesno_diagnosis/control.py A --local-llm --split train --limit 300 --model-version "<model_version from trial_metadata.json>" --predictions results/raw/pr26-yesno/control_A.jsonl --out results/raw/pr26-yesno/control_A.json`, then the same with `B` | `results/yesno-diagnosis/control_A.json`, `control_B.json` |
| Control intervals (offline) | `python scripts/compare_systems.py B=<control_B.jsonl> A=<control_A.jsonl> --split train --limit 300` (without `--limit`, questions never asked count as zero) | control table |
| Control answer types (offline) | `python scripts/yesno_diagnosis/control_answer_types.py` | yes/no accuracy row |
| Yes/no-only prompt | `python scripts/yesno_diagnosis/yesno_only_prompt.py` | `results/yesno-diagnosis/yesno_only_prompt_output.txt` |

The trace holds only question IDs, context hashes and outcome flags. The control predictions
contain paper text, so they stay in `results/raw/` and out of Git; steps that read them need a
local rerun of the control first.

## Why citations are rejected (2026-12-30)

The hybrid run above rejected 207 of 1,005 replies for an invalid citation. Each of those
questions was drafted again with the same model and server settings. The same draft then went
through the unchanged AI core three times: as it was, with the sentence ID corrected (`id`), and
with partial quotes also extended to the full sentence (`id+part`). A repair is made only when the
quote identifies exactly one sentence in the prompt. The other 798 questions keep their saved result.
These are diagnostics on development data. The app does not use the repairs.

197 of the 207 drafts were rejected again. Their causes:

| Cause | Replies |
|---|---:|
| Exact sentence, wrong ID | 111 |
| Part of the cited sentence | 33 |
| Nearly exact (similarity of at least 0.9) | 25 |
| Part of another sentence | 16 |
| Reworded or invented | 12 |

| Measure | No repair | `id` | `id+part` |
|---|---:|---:|---:|
| Still rejected, of the 207 | 197 | 86 | 42 |
| Answer F1, all 1,005 questions | 0.1701 | 0.1950 | 0.2056 |
| Evidence F1, all 1,005 questions | 0.2201 | 0.2564 | 0.2707 |

Paired differences with 95% intervals:

| Compared | Answer F1 | Evidence F1 |
|---|---:|---:|
| `id` minus no repair | +0.025 [0.018, 0.033] | +0.036 [0.026, 0.048] |
| `id+part` minus no repair | +0.035 [0.026, 0.046] | +0.051 [0.038, 0.064] |
| `id+part` minus `id` | +0.011 [0.005, 0.016] | +0.014 [0.008, 0.021] |

- Most rejections are reference errors: in 160 of 197 the quote is real paper text from the
  prompt. At most 37 are changed or invented text, and 25 of those are nearly exact.
- The recovered answers score about as well as the 777 answers accepted in the saved run: with
  `id+part`, answer F1 0.228 against 0.217 and evidence F1 0.320 against 0.282.
- Yes/no accuracy stays at 0%. The repairs do not address that problem.

### Limits

- One small model and one prompt, hybrid retrieval only.
- 10 of the 207 drafts passed without any repair this time, so model output varies slightly
  between runs. The repairs are therefore compared with the new "no repair" run.
- Only questions rejected for an invalid citation were redrafted, not the 21 malformed replies.
- With `id+part` the core cites more text than the model quoted. Whether the app should do either
  repair is a decision for the team.

To reproduce, start the model server above, then:

```bash
python scripts/citation_rejections.py --predictions results/raw/qwen3-4b_hybrid-v2.jsonl \
  --out results/citation_rejections.json --raw results/raw/citation-rejections
R=results/raw/citation-rejections
python scripts/compare_systems.py none=$R/none.jsonl id=$R/id.jsonl id+part=$R/id+part.jsonl
```

`results/citation_rejections_comparison.json` holds the differences as "no repair" minus the
other run, so its signs are reversed. The saved predictions and their `.failures.jsonl` file are
in `results/raw/`, out of Git, so another machine must repeat the hybrid run first.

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
