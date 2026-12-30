# Integration checkpoint, week 6 (Part 3)

Team Guide §9: in weeks 6 and 9 all three parts must run together end to end on the development
split. `scripts/integration_checkpoint.py` runs the journeys J1-J5 of `proposal.md` §8 through
the HTTP API with the real AI core and scores the answers with the Part 3 metrics.

```bash
# Without a model (deterministic sentence selection)
HF_HUB_OFFLINE=1 PYTHONPATH=src python scripts/integration_checkpoint.py
# With the local model server from docs/baselines.md, "Reproducing the yes/no diagnosis"
LLM_MODEL=qwen3-4b LLM_PORT=18080 HF_HUB_OFFLINE=1 PYTHONPATH=src \
  python scripts/integration_checkpoint.py --local-llm --model-version "<version>" \
  --out results/integration_checkpoint.json
```

Both take under a minute and exit with 1 if a step fails. An agreed feature that does not exist is
reported as `not_built`, never as passed. The report holds no paper text.
Only the train and validation splits are accepted; anything else stops the run before data is
loaded.

The report has two separate parts. `execution` says whether the parts ran together, and only it sets
the exit code. `answer_quality` compares the answers with the QASPER references.

## Execution, 30 December 2026: pass, with one feature missing

Run with Qwen3-4B on this branch merged with `main` (PR #27 and PR #29). The outcomes are the same
as on 29 December. The report is `results/integration_checkpoint.json`.

| Journey | Result |
|---|---|
| J1 Select or upload a paper | 21 papers open with their sections. **PDF upload is not built** |
| J2 Ask and see evidence | 20 regression questions: 3 answered, 11 refused, 6 withheld for an invalid citation. Every shown quote is exact |
| J3 Follow-ups | Two follow-ups on a synthetic paper are right; the session is unchanged after a restart |
| J4 Unsupported question | 10 of 10 misleading questions refused, no claim shown |
| J5 Recover from an error | Model down and key rejected: clear error, nothing saved, same session answers after the repair. The key rejection is simulated, because the local server accepts any key |

A pass means the parts work together. It does not mean the answers are correct.

## Answer quality on the same 20 questions

| Measure | Result |
|---|---|
| Answers shown | 3 of 20 |
| Shown answers that match a reference exactly | 0 of 3 |
| Answer F1 of the shown answers | 0.18, 0.26, 0.93 |
| Evidence F1 of the shown answers | 1.00, 0.67, 0.67 |
| Answer F1, all 20 questions | 0.27 |
| Evidence F1, all 20 questions | 0.37 |

An exact match is strict for a free-text answer, so 0 of 3 does not prove that all three are wrong.
The scores over all 20 also give credit for refusing unanswerable questions. Twenty questions are
too few to measure quality. See `baselines.md` for that.

## Before the demo

| # | Gap | Owner |
|---|---|---|
| 1 | The default papers are a poor demo. On the first five validation papers, 4 of 14 dataset questions were answered and none correctly. Use the papers below | Part 3, done below |
| 2 | Papers can only be chosen by count, so the demo needs `CORE_PAPERS=23`. A setting for paper IDs would be cleaner | Part 2, proposed |
| 3 | PDF upload (U1) is in the agreed scope for weeks 6-8 and has no parser owner | Part 1 or 2, open |
| 4 | A failed start reported healthy, showed raw exception text to clients and left old mock sessions readable. Found by Akhil | Part 2, fixed in PR #29 |
| 5 | Follow-ups such as "How accurate was it?" asked for clarification on both real papers tried. Only the synthetic paper shows a resolved follow-up | Part 1, to discuss |
| 6 | 6 of 20 questions end as `invalid_citation` with this model. The final model is not agreed | All |

## Demo script

Needs the model server. Start:

```bash
ANSWER_BACKEND=core CORE_MODEL=local CORE_PAPERS=23 LLM_MODEL=qwen3-4b LLM_PORT=18080 \
  HF_HUB_OFFLINE=1 uvicorn paperpilot.app.main:app --app-dir src
```

Rehearsed on 29 December over HTTP. Each answer took under 2 seconds.

| Step | Paper | Ask | Shows |
|---|---|---|---|
| 1 | 1605.06083 | What is the size of the dataset? | Answer 30,000 with a quote to highlight |
| 2 | same session | How many descriptions does it have per image? | Second turn, answer 5 |
| 3 | same session | What is the capital of France? | Refusal without a claim |
| 4 | 1704.06194 | What does KBQA abbreviate for | Another paper, exact answer |
| 5 | same session | What about its accuracy? | Asks which method is meant |
| 6 | 2002.01664 | What accuracy does the proposed model achieve? | Answer 98.24% |
| 7 | any | Stop the model server, ask, start it, ask again | Clear error, then recovery |
| 8 | any | Restart the app and reopen the session | History is kept |

Steps 7 and 8 were checked by the checkpoint script, not by hand in the browser. The questions in
steps 1 and 4 were chosen because the saved baseline run answered them correctly, so the demo is
not evidence of answer quality. If asked, give the numbers in `baselines.md`.
