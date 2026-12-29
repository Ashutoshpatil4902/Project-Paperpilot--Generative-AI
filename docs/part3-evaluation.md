# Part 3 — Evaluation and quality (owner: Krishna)

Purpose: show whether PaperPilot works, how well, and where it fails (Team Guide §6, §8).
Every number in the final report must be reproducible by one command from a clean clone.

## What is in the repository

| File | What it does |
|---|---|
| `eval/heldout_split.json` | Fixed evaluation split (IDs only). `heldout` = every question of the QASPER **test** split; `heldout_small` = seeded, answer-type-stratified sample of 150 of them for expensive runs; `development` = train + validation papers. Each list carries a SHA-256 so hand edits are detected. |
| `scripts/make_heldout_split.py` | Creates the split once; `--check` verifies the committed file. Refuses to overwrite. |
| `src/paperpilot/evaluation/official_qasper_evaluator.py` | The official QASPER evaluator (allenai/qasper-led-baseline, Apache 2.0), vendored **unchanged** so our Answer F1 / Evidence F1 are comparable with published numbers. |
| `src/paperpilot/evaluation/gold.py` | Converts Hugging Face rows to the evaluator's JSON shape; maps Part 1 passage IDs (`{paper_id}:s{i}:p{j}`) to paragraph text. |
| `src/paperpilot/evaluation/metrics.py` | Official scores + extra metrics (below); converts shared-format answer records into predictions. |
| `scripts/evaluate_predictions.py` | Scores a predictions file on `heldout`, `heldout_small` or a development split. |
| `eval/regression_set.json` + `scripts/make_regression_set.py` | Fixed 20-question regression set from the validation split (6 extractive, 5 abstractive, 5 yes/no, 4 unanswerable; one question per paper; text evidence only). `--check` verifies it and confirms none is in the held-out split. |
| `src/paperpilot/evaluation/audit.py` + `scripts/citation_audit.py` | Citation audit: seeded sample of 100 answers, label sheets for two labellers, unsupported-answer rate and Cohen's kappa. Procedure: `docs/citation_audit.md`. |
| `src/paperpilot/evaluation/baselines.py` + `scripts/evaluate_generation.py --system` | Hybrid, BM25 and whole-paper systems with the same generator; tokens and latency per question. Method and results: `docs/baselines.md`. |
| `scripts/compare_systems.py` | Paired differences between saved runs with bootstrap intervals over papers. |
| `src/paperpilot/evaluation/context_length.py` + `scripts/count_paper_tokens.py` | Tokens per development paper and how many exceed 8k / 16k / 32k / 128k contexts, for the whole-paper baseline. Output: `results/paper_lengths_development.json`. |

## Metrics

| Metric | Definition | Source |
|---|---|---|
| Answer F1 (+ by type) | Token F1 after SQuAD normalisation, max over annotators | Official evaluator |
| Evidence F1 | Paragraph-set F1 against gold evidence paragraphs, max over annotators; missing prediction = 0 | Official evaluator |
| Evidence precision / recall | P and R of the annotator reference with the best evidence F1 (same rule as official) | Ours |
| Yes/no accuracy | Over questions with ≥ 1 boolean reference; correct if the normalised answer equals any boolean reference | Ours |
| Unanswerable precision / recall | Gold unanswerable = **all** annotators marked it unanswerable; predicted = normalised answer is "unanswerable" (status `not_in_paper` maps to this) | Ours |
| Unknown citations dropped | Cited paragraph IDs that do not exist in the paper; they never earn evidence credit | Ours |
| Latency, tokens | n / mean / p50 / p95 from `latency_ms`, `tokens_in`, `tokens_out` | Ours |

Sentence-level evidence metrics (using `highlighted_evidence`) follow once Part 1 adds sentence IDs.

## Fair-evaluation rules (Team Guide §8.3)

1. `eval/heldout_split.json` was fixed in week 2. Nobody tunes prompts, thresholds or models on `heldout`.
2. Development and tuning use `development` (train + validation) only.
3. Every run records model name/version, prompt version and settings, and is reported even if it fails.

## What Part 3 needs from Part 1's answer format (input for `docs/interfaces.md`)

- `question_id` exactly as in QASPER (so gold labels can be found).
- `evidence[].paragraph_id` using the Part 1 scheme `{paper_id}:s{section_index}:p{paragraph_index}` (as in `paperpilot.core.dataset`).
- `status` ∈ `supported | inferred | not_in_paper`; `not_in_paper` is scored as "Unanswerable".
- `answer_type` ∈ `extractive | abstractive | yes_no | unanswerable` (QASPER labels).
- Optional but wanted for the cost/latency comparison: `latency_ms`, `tokens_in`, `tokens_out`, `model`, `prompt_version`.

Review of Part 2's proposed contract (`docs/part2-application.md`, "Proposed contract with Part 1")
and the app's `AnswerRecord` (`src/paperpilot/app/schemas.py`), 2026-12-09. Open points for the sync:

1. **Yes/no answers.** Yes/no accuracy compares the normalised answer with the gold "yes"/"no"
   exactly, so "Yes, they used BERT." scores as wrong. Proposal: when `answer_type` is `yes_no`,
   `answer` is exactly `Yes` or `No`; any explanation goes in a separate optional field.
2. **Cost and latency fields.** `AnswerRecord` has no `latency_ms`, `tokens_in`, `tokens_out`,
   `model` or `prompt_version`. The week 4 baseline comparison needs them. Proposal: add them as
   optional fields, filled by Part 1's generator.
3. **Question ID.** `answer(question, doc_id, history)` has no question ID, and the app assigns
   `user-…` IDs. Proposal: the evaluation harness sets the QASPER `question_id` on each record
   itself; no change to Part 1's signature needed.
4. **Sentence-level evidence.** The guide asks for evidence scores at sentence level, but QASPER
   gold evidence is paragraph text and Part 1 has no sentence IDs yet. `sentence_ids` are
   indices within the paragraph, so they are only comparable if Part 1 and Part 3 use the same
   sentence splitter. Proposal: Part 1 exposes its splitter; Part 3 splits gold paragraphs with it.
   Until then, evidence is scored at paragraph level only.

## Deliverables by week

| Week | Deliverable | Status |
|---|---|---|
| 1 | Proposal draft, gap list, QASPER label check | PR #2 |
| 2 | Held-out split and metrics code; regression set, citation audit tools and paper-length count prepared early | this branch |
| 4 | Whole-paper and BM25 baseline results on development | PR #20, `docs/baselines.md` |
| 6 | Integration checkpoint with the team | Passed 29 December without PDF upload, `docs/integration-checkpoint.md` |
| 9 | Full held-out results | |
| 10 | Ablations and citation audit | |
| 11 | Test suite passing in a clean clone | |
| 12 | Final report draft | |

## How to run

```bash
pip install -r requirements.txt && pip install -e .
pytest -q                                              # offline tests
python scripts/make_heldout_split.py --check           # verify the fixed split
python scripts/make_regression_set.py --check          # verify the regression set
python scripts/count_paper_tokens.py                   # paper lengths for the whole-paper baseline
python scripts/evaluate_predictions.py --predictions results/run.jsonl --subset heldout_small
```
