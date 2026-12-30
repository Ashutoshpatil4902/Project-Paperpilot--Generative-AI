# PROGRESS

Dated weekly record. Each member adds one entry per week about their own work, at the bottom.
Entries are never edited or deleted; mistakes are fixed with a correction entry.

## Week 1 - 2026-11-28 - Ashutosh (Part 2)

Completed:
- Created the repository and its folder structure: `src/paperpilot/{core,app,evaluation}` for the
  three parts, `frontend/`, `scripts/`, `tests/`, `docs/`, and a git-ignored `data/` folder.
- Week 1 checklist item 7: `.gitignore` excludes `.env`, `data/`, dataset copies, index caches and
  runtime state; `.env.example` documents the variables.
- Added `pyproject.toml`, `requirements.txt` and a pull request template.
- Checked the course specification for PaperPilot against the team guide and wrote the Part 2 plan
  (`docs/part2-application.md`).

Design decisions:
- `src/` layout with one subpackage per part, so ownership is clear and imports stay stable.
- Plain HTML/JS frontend served by FastAPI (no build step) - proposed for team agreement.

Obstacles:
- The specification says users upload a paper; the team guide only covers QASPER papers.
- The specification requires an architecture diagram and a dataset licence review in the proposal.
- Both raised for the weekly sync.

Links: PR `part2/repo-setup`

Next:
- Agree the answer format (`docs/interfaces.md`) with Akhil and Krishna.
- Start the FastAPI backend with mock answers in the shared format.

## Week 1 — 2026-11-29 — Akhil Nair (Part 1: AI Core)

**Focus:** Project selection, requirements analysis and AI Core planning.

### Completed
- Participated in project selection and reviewed PaperPilot's scope.
- Reviewed the project requirements for evidence-aware research-paper question answering.
- Identified the main AI Core responsibilities: dataset processing, semantic retrieval, answer generation and citation validation.
- Considered how PaperPilot could be developed as a complete research product rather than a basic PDF chatbot.

### Technical Decisions
- Use QASPER as the initial benchmark dataset.
- Develop AI Core functionality as modular Python components.
- Prioritize evidence provenance and citation reliability.

### Challenges
- The PaperPilot project involves substantial requirements beyond basic RAG, including evidence verification, multi-document research workflows and reliable citation handling.
- Shared interfaces with the application and evaluation components still need to be agreed upon.

### GitHub References
- No individual code commit or pull request for Week 1.

### Next Steps
- Configure the development environment.
- Inspect QASPER and its evidence annotations.
- Begin the AI Core implementation.

---

## Week 1 - 2026-11-29 - Krishna (Part 3)

Completed:
- Week 1 checklist item 3: compiled the draft `docs/proposal.md` (problem statement, users,
  requirements, architecture diagram, dataset licence review, baseline, evaluation plan, five user
  journeys with success criteria, milestones, risks, roles) and committed the team guide as
  `docs/team_guide_v1.0.pdf`.
- Covered the gaps Ashutosh raised in his week 1 entry: architecture diagram (proposal §5) and
  dataset access/licence review (proposal §4).
- Compared the team guide with the course specification: `docs/requirements_gap.md` lists 10 product,
  8 evaluation and 3 repository items that are missing or unassigned (including paper upload).
- Week 1 checklist item 4 (with Akhil): `src/paperpilot/evaluation/qasper_splits.py` +
  `scripts/check_qasper_splits.py` report which QASPER splits have public answer/evidence labels;
  4 offline tests in `tests/evaluation/test_qasper_splits.py`.

Experiments and results:
- Ran `scripts/check_qasper_splits.py` (output in `results/qasper_splits.json`):

| Split | Papers | Questions | Answers | With evidence | Extractive | Abstractive | Yes/No | Unanswerable |
|---|---|---|---|---|---|---|---|---|
| train | 888 | 2593 | 2675 | 2308 | 1363 | 622 | 409 | 281 |
| validation | 281 | 1005 | 1764 | 1552 | 962 | 431 | 208 | 163 |
| test | 416 | 1451 | 3554 | 3110 | 1817 | 878 | 493 | 366 |

- Result: **all three splits have public answer and evidence labels**, so the test split can be the
  held-out set (no fallback to validation needed). Train/validation counts match the dataset card;
  total questions = 5,049, matching the paper.
- Licence: CC BY 4.0; paper text keeps its own copyright, so the dataset stays out of the repo.

Obstacles (dataset):
- `datasets` 4.x no longer runs QASPER's loading script (`qasper.py`): "Dataset scripts are no
  longer supported".

Fixes (dataset):
- Load the auto-converted Parquet copy (`revision="refs/convert/parquet"`); the module handles both
  columnar and row-wise layouts of the `qas` field. Tests: 6 passing.

Obstacles:
- Scope differences between the guide and the specification (upload, workspace, comparison,
  dashboard, tagged releases) need a team decision.

Links: PR `part3/week1-proposal`

Next:
- Fix the held-out split (`eval/heldout_split.json`, seeded) and commit the metrics code.
- Review the answer-format contract (`docs/interfaces.md`) with Akhil and Ashutosh.

## Week 2 — 2026-12-01 — Akhil Nair (Part 1: AI Core)

**Reporting Period:** 30 November – 6 December 2026  
**Last Updated:** 1 December 2026  
**Status:** In Progress  
**Focus:** Development environment configuration and QASPER dataset integration.

### Completed
- Configured Python 3.12.16 and the project-specific virtual environment.
- Configured VS Code and Jupyter kernel support.
- Created the `feature/ai-core` development branch.
- Installed the initial project dependencies.
- Developed `scripts/inspect_qasper.py`.
- Successfully loaded the QASPER dataset.
- Verified 888 training, 281 validation and 416 test papers.
- Inspected paper metadata and the top-level question-answer structure.

### Technical Findings
- QASPER contains 1,585 papers across three splits.
- Main fields: `id`, `title`, `abstract`, `full_text`, `qas`, `figures_and_tables`.
- The test split is reserved for held-out evaluation.

### Evidence Alignment Results
- Passage extraction (`core/dataset.py`): stable IDs of the form `paper:s<section>:p<paragraph>`;
  56/56 passages validated against the source text on the first training paper.
- Batch alignment (`scripts/evaluate_evidence_alignment.py`) on 100 training papers: 857/857
  evidence annotations matched (741 paragraphs, 73 figure/table captions, 43 section headings),
  0 unmatched, 0 processing errors.
- These numbers measure where QASPER's evidence sits in the paper, not retrieval or answer quality.

### Challenges and Resolutions
- **Issue:** The converted Parquet dataset did not recognize the `qasper` configuration.
- **Resolution:** Removed the explicit configuration and successfully loaded the dataset using `revision="refs/convert/parquet"`.

### GitHub References
- Branch: `feature/ai-core`
- Script: `scripts/inspect_qasper.py`
- PR #5 (`feature/ai-core`)

### Next Steps
- Inspect full-text sections and evidence annotations.
- Design structured document and passage models.
- Agree on shared interfaces with Ashutosh and Krishna.
- Implement the initial retrieval baseline and automated tests.

**Week 2 Summary:** Initial environment setup and dataset loading completed as of 1 December. Further AI Core development is ongoing.

## Week 2 - 2026-12-01 - Krishna (Part 3)

Completed:
- PR #2 review round 1 (Ashutosh): split the work into 5 logical commits, linked issues #3 and #4,
  added `pip install -e .` to the README setup; the split-check script now creates `results/` itself.
- PR #2 review round 2: limited the proposal and gap list to the agreed scope (commit 329daa6).
- Held-out split fixed in `eval/heldout_split.json` (commit a6978cf):
  - heldout = all 1,451 questions of the QASPER test split (416 papers); majority answer types:
    875 extractive, 267 abstractive, 210 yes/no, 99 unanswerable
  - heldout_small = 150 of them, stratified by answer type, seed 2026 (90 / 28 / 22 / 10),
    for expensive runs such as whole-paper prompting
  - development = 1,169 train + validation papers
  - each list carries a SHA-256; `python scripts/make_heldout_split.py --check` detects edits
- Metrics: official QASPER evaluator vendored unchanged (Apache 2.0). Wrapper adds evidence
  precision/recall, yes/no accuracy, unanswerable precision/recall, dropped unknown citations,
  latency and token summaries. Adapter maps Part 1 passage IDs (`paperid:s3:p2`) to paragraph text.
- Regression set fixed in `eval/regression_set.json`: 20 questions from the validation split
  (6 extractive, 5 abstractive, 5 yes/no, 4 unanswerable), one per paper, text evidence only;
  `--check` confirms none is in the held-out split.
- Citation audit prepared: procedure in `docs/citation_audit.md` (seeded sample of 100 answers,
  labelling rules, independent labelling, Cohen's kappa, resolving disagreements) and
  `scripts/citation_audit.py` to create the label sheets and score them.
- Paper-length count for the whole-paper baseline (`scripts/count_paper_tokens.py`).
- `docs/part3-evaluation.md`: Part 3 plan and what evaluation needs from `docs/interfaces.md`.

Decisions:
- Scope (outcome of the week 1 open point, decided in the PR #2 review on 2026-12-01):
  mandatory = F1-F6, N1-N4, paper upload and the guide's evaluation plan; everything else is
  listed as optional extensions (proposal section 14), to be chosen together at a sync.
- A question counts as gold-unanswerable only if all annotators marked it unanswerable.
- A missing prediction scores 0 for evidence, the same rule as the official evaluator.
- Regression questions come from validation, never from the held-out test split.

Experiments and results:
- 36 offline tests pass. The metrics wrapper reproduces the official Answer F1 and Evidence F1
  exactly, including 50 randomised prediction sets.
- Paper length, 1,169 development papers (tiktoken o200k_base estimate, + 500 tokens for the
  prompt; output in `results/paper_lengths_development.json`):
  - tokens per paper: mean 5,541, median 5,252, p90 8,349, p95 10,463, max 36,973
  - papers exceeding the context limit: 8k = 165 (14.1%), 16k = 17 (1.5%), 32k = 2 (0.2%),
    128k = 0
  - Consequence: with a 128k-context model every paper fits, so the whole-paper baseline is
    feasible; retrieval then has to earn its place through lower cost and latency and better
    evidence, not through fitting the paper. With an 8k model, 14% of papers would be truncated.

Obstacles:
- `make_heldout_split.py` failed with `ModuleNotFoundError: No module named 'paperpilot'`
  because the editable install was missing from the virtual environment.
- While adding this entry, an editor paste replaced the formatting of earlier PROGRESS entries.

Fixes:
- Re-ran `pip install -e .` (already documented in the README setup).
- Restored `PROGRESS.md` with `git restore` before committing; this entry is appended only.

Coordination:
- Reviewed Akhil's `feature/ai-core` branch: his passage IDs match the evaluation code. Raised
  sentence IDs, conversion of uploaded papers, who runs the baselines, a results file-name
  mismatch in the alignment scripts and the missing `pandas` dependency.

Links: PR #2, issues #3 and #4, commits 329daa6, 6c384b4, 81bcc82, a6978cf, 0bb12f5 and the
following commits on branch `part3/heldout-split-and-metrics`

Next week:
- Open the week 2 PR once PR #2 is merged.
- Agree `docs/interfaces.md` with Akhil and Ashutosh at the sync; confirm the LLM and its
  context size, which decides the whole-paper baseline row above.
- Whole-paper and BM25 baseline runs on the development split once Part 1's generator is ready
  (week 4 deliverable).

## Week 2 - 2026-12-02 - Ashutosh (Part 2)

Completed:
- FastAPI backend in `src/paperpilot/app/`: endpoints to list papers, get a paper, list sections,
  start a session, get a session and ask a question within a session.
- Session store: one JSON file per session, written atomically, so sessions survive a restart and
  can be replayed (N3).
- Answer-backend boundary: a mock backend returns records in the shared answer format from two
  made-up papers (no QASPER text committed); `ANSWER_BACKEND=core` will call Part 1's module.
- Failure handling: timeout, rate limit, invalid API key, malformed output, unknown paper/session
  and bad input each return a clear error code, message and `retryable` flag. Failed questions are
  never saved; answers marked supported/inferred without evidence are rejected (N4).
- README: run instructions, API table and error codes. Part 2 plan: week 9 metrics labelled as an
  extension (not required by the spec).

Experiments and results:
- 21 pytest tests in `tests/app/` pass, including the guide's "done when" checks: five questions
  in one session with follow-ups, and recovery after a broken API key.
- Manual run: started the server and asked a question end to end on the mock paper.

Obstacles:
- `docs/interfaces.md` (shared answer format) is not agreed yet, so the API follows the example in
  team guide section 5 and adds an optional `clarifications` list. To confirm with Akhil.
- Part 1's function names are not fixed yet; `CoreBackend` uses assumed names.

Correction to my week 1 entry: the link `PR part2/repo-setup` should read PR #1 (the branch was
deleted after merging).

Links: PR #1 (merged), branch `part2/backend-api`

Next:
- Web interface (paper selector, chat, evidence panel, section navigator) on the mock backend.
- Agree `docs/interfaces.md` with Akhil and Krishna.

## Week 2 (update) - 2026-12-05 - Ashutosh (Part 2)

Completed (fixes from Krishna's review of PR #6):
- Citation check (N4): the API now rejects any answer whose evidence cites a paragraph that is not
  in the paper, a wrong section, a sentence id out of range, or a quote that is not exact text from
  that paragraph. New error code `invalid_citation` (502); the answer is never saved.
- Part 1 errors: `CoreBackend` translates exceptions from Part 1's module (unknown paper → 404,
  unreadable data → 502, rate limit → 429, bad key → 503, timeout → 504) instead of a generic 500.
- Smaller items: internal errors are no longer marked retryable; each saved turn records which
  backend answered it; an invalid `ANSWER_TIMEOUT_SECONDS` gives a clear message; removed unused
  `list_ids`; documented the single-worker limitation.
- Wrote the proposed Part 1 contract (function names, errors, LLM client timeout) in
  `docs/part2-application.md` for Akhil to confirm in `docs/interfaces.md`.

Experiments and results:
- 39 pytest tests pass (18 new), including 6 invented-citation cases and 6 Part 1 error cases.
- Reproduced both main review findings before fixing them: an invented quote returned 200 and a
  `KeyError` from Part 1 returned 500.

Obstacles:
- A timed-out request cannot be cancelled inside the API; Part 1's LLM client needs its own
  shorter HTTP timeout (agreed item for `docs/interfaces.md`).

Links: PR #6

Next:
- Web interface on the mock backend.

## Week 3 - 2026-12-09 - Ashutosh (Part 2)

Completed:
- Web interface in `frontend/` (plain HTML/CSS/JS, served by the backend at `/`): paper selector
  with abstract, chat panel with Supported / Inferred / Not in paper badges, evidence panel showing
  each quote with section, paragraph and sentence ids, section navigator, and section text with
  the cited sentences highlighted.
- Clarification flow: when the paper does not answer, suggested questions appear as buttons.
- Error display: the server's plain message, with a Retry button only for retryable errors; a
  failed request never shows a partial answer.
- Security: all server text is inserted with `textContent`, never `innerHTML`.
- Completes the week 2 Part 2 deliverable from the team guide (API and interface on mock answers).

Experiments and results:
- 42 pytest tests pass (3 new: index page served, static files served, no `innerHTML`).
- Browser check with Playwright: a supported answer showed its badge and 2 highlighted sentences;
  an unanswerable question showed "Not in paper" with 3 clarification buttons; with
  `MOCK_FAIL=rate_limit` the page showed the rate-limit message with a Retry button and no answer.
  No JavaScript errors.

Obstacles:
- Still on the mock backend: `docs/interfaces.md` and Part 1's `answer()` are not ready yet.

Links: PR #6 (merged), branch `part2/web-interface`

Next:
- Connect to Part 1's module once `docs/interfaces.md` is agreed (week 5 deliverable).
- Paper upload (in the spec; agreed as mandatory in the proposal).

## Week 3 - 2026-12-09 - Krishna (Part 3)

Completed:
- Reviewed and approved PR #7 (Part 2 web interface): ran the full suite and the guide's Part 2
  "done when" check against the mock backend. Raised three non-blocking points: the Retry button
  can remove the wrong message (`frontend/app.js:120`), broken-key recovery needs a server restart
  and starts a new session (J3/J5 of the proposal, for week 7), and the `innerHTML` test could also
  cover `outerHTML`, `insertAdjacentHTML` and `document.write`.
- Merged the PR #2 branch (which now includes main) into `part3/heldout-split-and-metrics`;
  PROGRESS.md conflict resolved by keeping every entry unchanged, in date order.
- Reviewed Part 2's proposed Part 1 contract and the app's `AnswerRecord` against what evaluation
  needs; four open points recorded in `docs/part3-evaluation.md` for `docs/interfaces.md`:
  yes/no answers must be exactly "Yes"/"No", optional latency/token/model fields, the harness sets
  the QASPER `question_id`, and one shared sentence splitter for sentence-level evidence.

Experiments and results:
- PR #7: 42 tests pass. In one mock session, 5 questions with 2 follow-ups gave supported,
  supported, inferred, inferred and not_in_paper; every answered question had 2 evidence quotes
  and all 5 turns were saved. `MOCK_FAIL=auth` returned HTTP 503 with a clear message and the
  server stayed up.
- This branch after the merge: 75 tests pass (36 evaluation + 39 app).

Obstacles:
- PR #2's approval was dismissed when main was merged into its branch, so it needs a new approval
  before it can be merged.
- The mock backend matches words only: the proposal's follow-up "Which of them performed best?"
  returns not_in_paper, so demos must use questions the mock can match.
- `docs/interfaces.md` is not written yet (week 1 checklist item 6, Akhil); the week 4 baselines
  depend on it and on Part 1's generator.

Links: PR #2, PR #7, branch `part3/heldout-split-and-metrics`

Next:
- Agree the four contract points with Akhil and Ashutosh at the sync.
- Whole-paper and BM25 baseline runs on the development split once Part 1's generator is ready
  (week 4 deliverable).

## Week 3 (update) - 2026-12-10 - Ashutosh (Part 2)

Completed:
- PR #7 (web interface) reviewed and approved by Krishna and merged into `main`.
- Reviewed PR #8 (Part 3 held-out split, metrics, regression set, citation audit). It was merged
  into PR #2's branch without a review, so I checked it before re-approving #2:
  - `pytest -q`: 75 passed on the PR #8 branch.
  - `scripts/make_heldout_split.py --check` (1,451 / 150 / 1,169) and
    `scripts/make_regression_set.py --check` (20 questions, none in the held-out split): both OK.
  - The vendored QASPER evaluator is byte-identical to allenai/qasper-led-baseline at the cited
    commit; the metrics wrapper drops unknown paragraph IDs, so invented citations score nothing.
- Requested changes on PR #2: no self-merging into a branch under review, remove the AI tool tag
  from PR #8's description, and list the PR #8 content in PR #2's description.
- PR #5 (Part 1): Krishna pushed the fixes from my review onto Akhil's branch; waiting for Akhil
  to confirm the changes before I re-approve.

Review feedback received:
- From Krishna on PR #7: the Retry button removes the last message on screen, which can be the
  wrong one (`frontend/app.js`). Accepted; fix planned for the next Part 2 push.

Correction:
- The week 3 entry (2026-12-09) should link PR #7, not PR #6, for the web interface.

Links: PR #2, PR #5, PR #7 (merged), PR #8

Next:
- Fix the Retry button, then paper upload.
- Re-approve PR #2 and PR #5 once the requested changes are in.

## Week 4 - 2026-12-15 - Akhil Nair (Part 1: AI Core)

Focus: Shared document and answer interfaces after PR #5.

Completed:
- Drafted `docs/interfaces.md` to connect passage IDs to the reader and evaluation.
  Kept the existing AnswerRecord fields and specified versioned source offsets for
  paragraphs, headings and captions.
- Added `tests/integration/test_interfaces.py` with synthetic papers, an injected
  FastAPI service and checks against Part 3's QASPER conversion.

Experiments and results:
- Offline pytest on `part1/interfaces`: 58 passed, 1 skipped because PR #2 is still open.
- Temporary combined-source compatibility test using PR #9, PR #2's evaluation
  modules and the new contract tests: 95 passed. Both evaluation manifest checks
  passed. No branches were merged and no model or dataset run was performed.

Open issue: The API checks quotes against the full paragraph. A valid quote can
still point to the wrong sentence. Typed evidence and version storage remain proposals.

Links: `part1/interfaces` based on PR #5 (`00b1358`). Compatibility checks used
PR #2 (`48a3a4f`) and PR #9 (`a014c77`).

Next: Agree on the splitter and source-version rules with Parts 2 and 3, then
implement sentence-level source resolution.

## Week 4 (update) - 2026-12-15 - Akhil Nair (Part 1: AI Core)

Focus: Unified document and evidence model on `part1/document-evidence-model`,
based on PR #10 (`cb7ee7f`).

Completed:
- Added `documents.py`, `segmentation.py` and `evidence.py` under `src/paperpilot/core/`
  for QASPER and parsed uploads. Stable source IDs and versioned Unicode offsets
  let the reader reconstruct quotes from raw text. Hardened index checks in `dataset.py`.
- Added `tests/core/test_documents.py` and `tests/core/test_evidence.py` covering
  repeated headings, empty paragraphs, stale versions and incorrect citations.

Integration decision:
- The API joins sentences with spaces. For adjacent sentences without whitespace,
  the adapter emits separate evidence items to preserve the original quotation.

Experiments and results:
- Offline pytest: 113 passed, 2 skipped because the Part 3 modules are pending.
- Temporary combined-source compatibility test with PR #2 (`48a3a4f`): 151 passed.
  Both evaluation manifest checks passed. Synthetic inputs only.

Limitations and next steps:
- Review sentence boundaries on development papers. Agree with Part 2 on storing
  versions and displaying heading and caption evidence before exposing those types.

## Week 4 - 2026-12-15 - Krishna (Part 3)

Completed:
- PR #2 review (Akhil): restored the two PROGRESS entries dropped when main was merged in
  (`1c79300`): my week 3 entry and Akhil's week 4 entry, both unchanged.
- Checked the mandatory scope against the professor's specification PDF. Workspace, cross-paper
  comparison, citation correction, dashboard/export, access control and tagged releases are
  requirements there, so the 2026-12-01 scope decision needs revisiting. Corrected
  `docs/requirements_gap.md` (section B, S1-S14) and the scope notes in `docs/proposal.md`.

Experiments and results:
- 95 tests pass; the held-out split and regression set manifest checks both report no changes.

Obstacles:
- The scope is not settled: S1-S14 need a team decision, owners and dates.

Links: PR #2

Next:
- Agree the scope at the sync and record the outcome here.

## Week 4 (update) - 2026-12-15 - Akhil Nair (Part 1: AI Core)

Focus: BM25 passage retrieval on `part1/bm25-retrieval`, synced with main (`8a629c0`).

Completed:
- Added a per-document BM25 index, scoped search and versioned results in
  `src/paperpilot/core/retrieval/`. Paragraphs are the default for the current API.
- Applied feedback from PRs #10 and #11 on this branch. Clarified the Week 5
  interface in `docs/interfaces.md` and added context checks for `etc.`, `no.`
  and `Figs.` in `segmentation.py`. Added eight boundary cases in `test_documents.py`.
  Splitter v3 changes document versions, so saved citations need their original snapshots.

Experiments and results:
- Evaluated 2,240 training and 927 validation questions with annotated evidence.
  On validation, searching paragraphs, headings and captions gave Recall@1/5/10
  of 12.12% / 39.28% / 55.59% and MRR 0.3610. Mean top-10 search took 0.045 ms
  per question and indexing took 2.433 ms per paper on the rerun. Three hash seeds reproduced
  the same rankings. See `docs/bm25.md` and `results/bm25_development.json`.
- Offline pytest: 156 passed, 2 skipped. A temporary compatibility run with
  PR #2's evaluation modules (`c2dd9ad`) passed all 194 tests.

Limitations and next steps:
- Adding headings and captions reduced validation questions with no relevant hit
  from 68 to 42, but paragraph-only MRR was higher (0.3678). Review missed
  training examples before comparing semantic retrieval. No held-out run.

## Week 4 (update) - 2026-12-15 - Akhil Nair (Part 1: AI Core)

Focus: Semantic retrieval on `part1/semantic-retrieval`, based on PR #12 (`311a377`).

- Added a pinned Model2Vec encoder and scoped cosine ranking in
  `src/paperpilot/core/retrieval/semantic.py`. Reused versioned evidence locators
  and the question loop in `benchmark.py` for direct comparison with BM25.
- Evaluated 2,240 training and 927 validation questions. Paragraph semantic
  Recall@10 reached 58.50% against BM25's 55.02% on validation. MRR rose from
  0.3678 to 0.3883, while Recall@1 fell from 13.07% to 12.82%.
- Offline pytest including `tests/core/test_semantic.py` passed 168 tests.
  Two checks awaiting PR #2 were skipped. No held-out evaluation was run.
- Adding headings and captions lowered semantic MRR to 0.3338. Review these
  ranking errors before changing defaults. See `docs/semantic.md` and
  `results/semantic_development.json` for timings and limitations.

## Week 4 (update) - 2026-12-15 - Akhil Nair (Part 1: AI Core)

Focus: Hybrid retrieval on `part1/hybrid-retrieval`, based on PR #13 (`9dd1635`).

- Combined BM25 and Model2Vec with equal-weight reciprocal rank fusion in
  `src/paperpilot/core/retrieval/hybrid.py`. Kept document order for ties and
  counted each versioned source once per ranking.
- Reused the development benchmark for 2,240 training and 927 validation
  questions. Paragraph validation Recall@10 reached 59.37% and MRR 0.4080,
  compared with 58.50% and 0.3883 for Model2Vec. Mean top-10 search increased
  from 0.053 to 0.263 ms because fusion processes both complete rankings.
- Seven new checks in `tests/core/test_hybrid.py` passed. Offline pytest had
  175 passes and two skips pending PR #2. No held-out data was used.
- Review the trade-off between paragraph MRR and caption coverage before
  integration. See `docs/hybrid.md` and `results/hybrid_development.json`.

## Week 4 (update) - 2026-12-15 - Akhil Nair (Part 1: AI Core)

Focus: Evidence-grounded answers on `part1/answer-generation`, based on PR #14 (`eff1208`).

- Added hybrid evidence selection, exact sentence citation checks, a second
  support check and abstention in `core/generation.py`. Added a loopback model
  provider and an injectable service in `core/provider.py` and `core/service.py`.
- Ran 26 focused tests in `tests/core/test_generation.py`. Offline pytest had
  201 passes and two skips. A temporary combination with PR #2 (`c2dd9ad`)
  passed 239 tests after including the frontend assets in the test copy.
- Ran `scripts/evaluate_generation.py` on all 1,005 validation questions with
  a deterministic sentence selector. Answer F1 was 0.1329 and evidence F1
  was 0.1894 with zero unknown citations. The selector cannot answer yes/no.
  See `results/generation_sentence_baseline.json` and `docs/answer-generation.md`.
- Next, evaluate the four answer types with a configured local model and
  review factual support manually. The HTTP provider was tested with mocks only.

## Week 4 (update) - 2026-12-15 - Akhil Nair (Part 1: AI Core)

Focus: End-to-end integration on `part1/end-to-end-integration` from PR #12 (`9d910bc`).

- Added `core/bootstrap.py` to inject the hybrid answer service into FastAPI
  with a cached offline encoder and sessions scoped to workspace and document
  versions. Shared the unchanged sentence selector between `core/baseline.py`
  and `scripts/evaluate_generation.py`.
- Eight focused tests in `tests/integration/test_end_to_end.py` passed, including
  failure paths that must leave the session unchanged. Full offline suite passed
  all 247 tests.
- Verified saved answers over local HTTP for a synthetic parsed upload and one
  QASPER validation question. Reconstructed the validation quote and checked
  the original question ID with Part 3. No unknown citations in that prediction.
- The demo uses deterministic extraction. Coordinate PDF ingestion and session
  version handling with Part 2. See `docs/end-to-end-integration.md`.

## Week 4 - 2026-12-15 - Ashutosh (Part 2)

Completed:
- Approved and merged PR #5 (Part 1 dataset loading and passage IDs) after the fixes from my
  2 December review were pushed to the branch. Checked `main` after the merge: 56 tests pass
  (42 app + 14 core).
- Fixed the Retry button reported by Krishna in the PR #7 review: Retry now removes the failed
  question's own message instead of the last message on screen, and does nothing while another
  question is still running.

Experiments and results:
- Browser check with Playwright: the first question fails with a retryable 429, a second question
  is answered, then Retry is clicked. Before the fix the second answer was deleted and the failed
  question appeared twice; after the fix both questions keep their answers. No JavaScript errors.
- `pytest -q`: 56 passed.

Obstacles:
- PR #2 (Part 3 proposal, which now also contains PR #8) is still waiting for the changes I
  requested on 2026-12-10.
- `docs/interfaces.md` is still missing, so the app stays on the mock backend.

Links: PR #5 (merged), PR #7 review, branch `part2/retry-fix`

Next:
- Paper upload (mandatory in the proposal).
- Connect to Part 1's `answer()` once `docs/interfaces.md` is agreed (week 5 deliverable).

## Week 4 (update) - 2026-12-15 - Ashutosh (Part 2)

Completed:
- Reviewed and approved PR #10 (Akhil, `docs/interfaces.md`). Checked it against the Part 2 code:
  the service methods (`list_papers`, `get_paper`, `answer`), the history format and the error
  codes all match the current API. `pytest -q` on the branch: 58 passed, 1 skipped (needs PR #2).
- Asked for two edits in the review: a "Week 5 minimum" list separating what we build first from
  later work (document versions, character offsets, heading/caption evidence, claims, cost), and
  "available papers" instead of "authorized papers", since login is outside the agreed scope.
- Resolved the PR #2 merge conflicts with `main` (after PR #5 merged): kept every PROGRESS entry
  unchanged in date order and both Part 1 (`datasets`, `pandas`) and Part 3 (`tiktoken`)
  requirements. On the merged branch: 92 tests pass and both evaluation `--check` scripts pass.

Review feedback received:
- From Akhil in `docs/interfaces.md`: the citation check accepts a quote from anywhere in the
  paragraph, so a wrong sentence id can pass. Confirmed in `answer_backend.py`; fix planned for
  the next Part 2 push.

Links: PR #10, PR #2

Next:
- Check the quote against the cited sentences only.
- Switch the core module name to `paperpilot.core.service` when Part 1's service exists.

## Week 4 (update) - 2026-12-15 - Krishna (Part 3)

Focus: Stop words in hybrid retrieval on `part3/hybrid-candidate-depth`, found while reviewing PR #12.

- Shared stop words counted as BM25 agreement in rank fusion and could bury the best
  semantic hit. `core/retrieval/hybrid.py` now removes them from the BM25 query only.
- Paragraph validation Recall@10 rose from 59.37% to 61.26% and MRR from 0.4080 to 0.4098.
  With headings and captions, MRR fell from 0.3939 to 0.3780. The answer service searches
  paragraphs only. Limiting fusion depth did not help.
- Sentence baseline on 1,005 validation questions: Answer F1 0.1363 (was 0.1329),
  evidence F1 0.1964 (was 0.1894). Offline pytest passed all 240 tests.
  No held-out data was used.
- Next: `scripts/evaluate_generation.py` stops on the first rejected citation. Record failures
  per question before running it with a local model.

## Week 4 (update) - 2026-12-16 - Krishna (Part 3)

Focus: Akhil's review of PR #16 on `part3/hybrid-candidate-depth`.

- Kept "no" and "not" in the BM25 query, for negation and for NO (nitric oxide). A query made
  only of stop words now returns no results instead of arbitrary semantic matches.
- Added six regression cases in `tests/core/test_hybrid.py`. All six fail on the previous code.
  Offline pytest passed all 254 tests.
- Reran the benchmark: paragraph validation Recall@10 stays at 61.26% and MRR is 0.4093
  (was 0.4098). The sentence baseline scores did not change. No development question consists
  only of stop words. No held-out data was used.
- Restored three progress entries that a merge from `main` had dropped from this branch.

## Week 4 (update) - 2026-12-16 - Akhil Nair (Part 1: AI Core)

Focus: Conversational follow-ups on `part1/conversational-followups` from `c755975` (PR #18).

- Added bounded, version-aware topic lookup in `core/conversation.py` and
  `core/service.py`. Updated `generation.py` and `baseline.py` to retrieve fresh
  evidence for follow-ups without sending previous answer text to the model.
- Eight tests in `tests/integration/test_followups.py` passed. Full offline suite
  passed 255 tests. A cached Model2Vec smoke test retrieved a separate BERT
  accuracy citation on a synthetic paper with a competing SVM result.
- Documented reference handling in `docs/end-to-end-integration.md` and
  `docs/answer-generation.md`. Unknown names, ambiguous references and cache
  loss can require clarification. Next, check more aliases and comparisons.

## Week 4 (update) - 2026-12-16 - Ashutosh (Part 2)

Completed:
- PR #9: merged `main` and resolved the `PROGRESS.md` conflict raised by Akhil and Krishna,
  keeping every entry unchanged in date order. 247 tests pass. Approved by Akhil and merged.
- Reviewed and approved PR #16 (Krishna, stop words in hybrid ranking): 240 tests pass.
- PR #17 (Krishna, generation evaluation): updating the branch from `main` kept main's version of
  `scripts/evaluate_generation.py` and dropped the new `run()` and per-question error handling,
  so 6 tests failed. Restored the branch's version with main's only change (the shared
  `SentenceBaseline` in `paperpilot.core.baseline`): 253 tests pass.
- Checked `main` after Part 1's end-to-end integration (PR #18): 247 tests pass and the Part 2
  application files are unchanged; the AI core plugs in through the existing `CoreBackend`.

Obstacles:
- `docs/requirements_gap.md` now lists S1–S14 (workspace, comparison table, dashboard, export,
  access control and more) as specification requirements, reversing the 2026-12-01 decision.
  Most are Part 2 features; the source document and owners need agreeing at the next sync.

Links: PR #9, PR #16, PR #17, PR #18

Next:
- Agree the S1–S14 scope at the sync.
- Paper upload; section navigator for repeated and empty headings; sentence-level quote check.

## Week 4 (update) - 2026-12-16 - Krishna (Part 3)

Focus: Whole-paper and BM25 baselines on `part3/development-baselines`, based on PRs #16 and #17.

- Added `src/paperpilot/evaluation/baselines.py` and `--system hybrid|bm25|whole-paper` in
  `scripts/evaluate_generation.py`. The systems share the generator, prompts and citation
  checks. Tokens and latency are recorded per question when a local model is used.
- Added `scripts/compare_systems.py` for paired differences with bootstrap intervals over papers.
- Pipeline check with the offline sentence selector on 1,005 validation questions (no LLM):
  Answer F1 / evidence F1 were 0.1363 / 0.1964 for hybrid, 0.1301 / 0.1845 for BM25 and
  0.1262 / 0.1724 for whole-paper. The 95% intervals for hybrid minus BM25 include zero.
  Offline pytest passed all 259 tests. No held-out data was used.
- Reviewed PR #19: 69 standalone development questions are refused before retrieval, 57 of them
  answerable. Restored three progress entries dropped in a merge on PR #16.
- Open: the same comparison with a live local model. The model choice needs team agreement.
  See `docs/baselines.md`.

## Week 4 (update) - 2026-12-17 - Ashutosh (Part 2)

Completed:
- Citation check now works at sentence level (`answer_backend.check_citations`): sentence ids
  must be sorted, unique and consecutive, and the quote must come from the cited sentences, not
  just anywhere in the paragraph. Evidence without sentence ids is still checked against the whole
  paragraph. Gap reported by Akhil in `docs/interfaces.md` (PR #10). Strengthens N4.
- Section navigator finds sections by position instead of by name, so papers with a repeated
  heading or a section without a heading work. Evidence opens the section that holds its
  paragraph. Repeated headings are numbered ("Introduction (2)") and empty ones show as
  "Untitled section N". Found while reviewing PR #11.
- Reviewed, approved and merged PR #19 (Akhil, conversational follow-ups) after the PROGRESS
  conflict with `main` was resolved.

Experiments and results:
- `pytest -q`: 276 passed. 6 new citation tests; on the old check, 3 of them (wrong sentence id,
  sentence ids out of order, repeated sentence id) were accepted with HTTP 200.
- Browser check with Playwright on a test paper with two "Introduction" sections and one section
  without a heading: before the fix the second "Introduction" button opened the first one and an
  answer citing it showed no highlight; after the fix each button opens its own section and the
  cited sentence is highlighted. No JavaScript errors.

Obstacles:
- The S1–S14 scope in `docs/requirements_gap.md` still needs a team decision and owners.

Links: PR #10, PR #11, PR #19, branch `part2/citation-and-section-fixes`

Next:
- Paper upload (mandatory, U1 in the proposal).

## Week 4 (update) - 2026-12-17 - Krishna (Part 3)

Focus: Baseline comparison with a live local model on `part3/development-baselines` (PR #20).

- Ran Qwen3-4B on all 1,005 validation questions. Answer F1 / evidence F1 were 0.1681 / 0.2181
  for hybrid, 0.1734 / 0.2297 for BM25 and 0.1145 / 0.1514 for whole-paper.
- Hybrid and BM25 cannot be separated: the 95% intervals include zero. Both beat whole-paper,
  where 47% of replies were rejected, mostly for invalid citations (23% for the other two).
- Added `--resume` to `scripts/evaluate_generation.py` after the model server stopped during the
  whole-paper run. No saved answers were lost. No held-out data was used.
- Open: no system got any of the 129 yes/no questions right. The prompt has no yes/no example,
  which may be the cause; to discuss with Akhil. The model choice still needs team agreement.
- Results and limits: `docs/baselines.md`.

## Week 4 (update) - 2026-12-17 - Akhil Nair (Part 1: AI Core)

Focus: Controlled Yes/No prompt experiment on `part1/yesno-prompt-experiment`
from `ddd210e` (PR #20).

- Added `core/yesno_experiment.py` and `docs/yesno-experiment.md` to compare
  the production prompt with balanced examples using the same evidence.
  Local diagnostics separate draft attempts from parsing, citation and verifier failures.
- Verified 10 Yes and 10 No validation IDs in `results/yesno_validation_ids.json`
  using seed 17 and at least two unanimous annotations per question.
- Ran `tests/core/test_yesno_experiment.py` and `tests/core/test_generation.py`
  offline. All 38 passed. No inference or model downloads. Next, confirm the
  matching Qwen3-4B server and obtain approval before running the paired trial.

## Week 4 (update 2) - 2026-12-17 - Ashutosh (Part 2)

Completed:
- PR #25 (sentence-level citation check, section navigator fix) approved by Krishna and merged.
  `main` after the merge: 276 tests pass.
- Reviewed and approved PR #20 (Krishna, hybrid / BM25 / whole-paper baselines on the
  development split): 286 tests pass, the held-out split check is unchanged, no conflicts with
  `main`, and the results use the validation split only. Noted for Part 1: 0 of 129 yes/no
  questions were answered correctly, probably because the prompt has no yes/no example.

Review feedback received:
- From Krishna on PR #25: the stricter check accepted all 78,642 single- and two-sentence citations
  built from the 281 validation papers, and the sentence baseline scores did not change. Two
  non-blocking suggestions, accepted for the next Part 2 push:
  1. An item may still cite more sentences than its quote covers; reject it when the quote still
     fits without the first or the last cited sentence (`docs/interfaces.md` §2, rule 3).
  2. The evidence panel shows the raw heading; use the navigator's labels there too.

Links: PR #20, PR #25

Next:
- Krishna's two suggestions from PR #25, then paper upload.

## Week 4 (update 3) - 2026-12-17 - Ashutosh (Part 2)

Completed:
- `ANSWER_BACKEND=core` now starts Part 1's AI core from the normal app
  (`uvicorn paperpilot.app.main:app`). Before, it looked for a module `paperpilot_core` that does
  not exist, so the real AI only ran through Part 1's separate demo command. New settings:
  `CORE_SPLIT` (validation or train; the held-out test split is refused), `CORE_PAPERS` and
  `CORE_MODEL` (sentence selection without an LLM, or the local model). If the core cannot start,
  the server still runs and every request returns `backend_unavailable` (503) with the reason.
  Week 5 Part 2 deliverable ("connected to Part 1's first real output").
- Krishna's two suggestions from the PR #25 review:
  - A citation that lists more sentences than its quote covers is rejected (the quote must not
    fit without the first or the last cited sentence; `docs/interfaces.md` section 2, rule 3).
  - The evidence panel uses the navigator's section labels ("Introduction (2)",
    "Untitled section N").

Experiments and results:
- `pytest -q`: 286 passed. 7 new tests for the core wiring (answer through the normal app with an
  offline encoder, clear 503 when the data is missing, mock still the default, bad settings
  rejected) and 3 new citation tests.
- Browser check with Playwright: the evidence line for a quote from the second "Introduction"
  reads "Introduction (2)", matching the navigator. No JavaScript errors.
- Not run here: the real AI core on downloaded QASPER data, because this environment cannot
  download the dataset or the encoder. The tests replace both.

Links: PR #25 review, branch `part2/core-backend`

Next:
- Paper upload (U1). The PDF-to-sections parser needs an owner (Part 1 or Part 2).

## Week 4 (update) - 2026-12-17 - Krishna (Part 3)

Focus: Why no system answers yes/no questions, on `part3/yesno-diagnosis`; review of PR #26.

- Ran Akhil's paired prompt trial (PR #26) with the baseline Qwen3-4B setup: 0 of 20 correct and
  no Yes/No attempts with either prompt. Approved PR #26 as a diagnostic tool.
- Control on 300 training questions: the prompt with examples raised evidence F1 by +0.040
  [0.006, 0.077] but lowered unanswerable recall from 0.79 to 0.67, and still answered no yes/no
  question. Not adopted.
- Only 52 of the 129 validation yes/no questions have gold evidence in the hybrid prompt. Most
  "No" answers have no evidence at all ("not mentioned"), which the prompt refuses by design.
- A yes/no-only prompt gave "Yes" on 18 of 40 "Yes" questions but also on 10 of 40 "No" ones.
- Open: scoring of "not mentioned" questions and a larger model, for the team. No held-out data
  was used. Details: `docs/baselines.md`.

## Week 5 - 2026-12-21 - Akhil Nair (Part 1: AI Core)

Focus: Offline evidence attribution on `part1/evidence-failure-analysis` from PR #26 (`2d5e502`).

- Added `core/evidence_failure_analysis.py` and `docs/evidence-failure-analysis.md`.
  Reconstructed 20 frozen validation contexts and generated local CSV and JSON reports.
- All 10 Yes and three No questions with paragraph annotations had a matching
  paragraph in the prompt. Six No questions lacked annotations and one had only
  figure/table evidence. No per-question model traces were available.
- All 25 focused tests passed across `test_evidence_failure_analysis.py` and
  `test_yesno_experiment.py`. Next, import the paired traces to distinguish
  missing boolean attempts from parsing, citation and verification failures.

## Week 5 - 2026-12-22 - Ashutosh (Part 2)

Completed:
- Rebased `part2/core-backend` onto `main` after PRs #20 and #26 were merged. The only conflict
  was in PROGRESS.md; every entry from both sides was kept. Opened PR #29 (core wiring and the
  PR #25 review fixes). It was closed by mistake on 22 December and reopened the same day with no
  changes.
- Resolved the PROGRESS.md conflict on Krishna's PR #27 by merging `main` into
  `part3/yesno-diagnosis`. Akhil's 17 December entry and Krishna's yes/no entry are both kept,
  in that order, since Krishna's entry reports his review of Akhil's experiment. No content
  was changed.

Reviews:
- Approved Akhil's PR #28 (offline evidence coverage for the 20 frozen yes/no validation
  questions). It adds new files only and does not change app behaviour. 311 tests passed on the
  branch, it is up to date with `main`, and it reads only the validation split.
- Read Krishna's PR #27 (docs only: the PR #26 trial results). Its numbers match his PR #26
  review. Because I pushed the merge commit, an approval from Akhil is also needed.

Experiments and results:
- `pytest -q`: 308 passed on PR #29 after the rebase, 298 on PR #27 after the conflict fix and
  311 on PR #28.

Open for the team:
- How to score "No" answers without evidence in the paper (6 of the 10 "No" questions in the
  PR #26 sample), and whether to try a larger model than Qwen3-4B. For the app, these answers
  would show as `not_in_paper`.

Links: PR #27, PR #28, PR #29

Next:
- Paper upload (U1). The PDF-to-sections parser needs an owner (Part 1 or Part 2).

## Week 5 - 2026-12-22 - Krishna (Part 3)

Focus: Trial traces and reproducibility for the yes/no diagnosis, on `part3/yesno-diagnosis`.

- Added the PR #26 trial trace and metadata to `results/yesno-diagnosis/`, and imported them into
  the PR #28 analysis offline. All 40 context hashes match. The model never drafted Yes or No:
  every "No" question was refused, and the "Yes" questions, all with gold evidence in the
  prompt, ended as refusals, citation rejections or text answers.
- `docs/baselines.md` now states the evidence-matching rule and splits the 28 validation yes/no
  questions without paragraph evidence into 18 with none (all "No") and 10 with figure/table
  evidence only.
- Moved the one-off diagnosis scripts into `scripts/yesno_diagnosis/` with their commands, and
  added a reproduction table. The offline coverage step was rerun and gives the same counts. No
  new inference and no held-out data.
- Reviewed PR #29 (Part 2) with an end-to-end run of `ANSWER_BACKEND=core` on cached validation
  data: 321 tests pass on the branch merged with `main`, answers pass the citation check, and a
  session keeps all its turns after a server restart. For the demo: `LLM_PORT` must match the
  local model server, `CORE_MODEL=sentence` answers are weak, and there is no PDF upload yet.

## Week 6 - 2026-12-29 - Krishna (Part 3)

Focus: Final clarifications for the yes/no diagnosis (PR #27), requested by Akhil.

- `docs/baselines.md` now says that a missing evidence annotation does not mean the paper lacks
  the information, and that gold evidence in the prompt does not establish that the context is
  sufficient. Every evidence paragraph of at least one annotator had a sentence in the prompt for
  only 39 of the 129 questions. The earlier claim that retrieval is not the limit is withdrawn.
- Corrections to my 17 December entry: 18 of the 58 questions labelled only "No" have no
  annotated evidence, not most of them, and "not mentioned" was an assumption. Of the 10
  questions with figure/table evidence only, 5 are "Yes", 4 "No" and 1 is disputed.
- Reran every offline step. The documented command for the control intervals did not reproduce
  them, because questions never asked counted as zero. `compare_systems.py --limit` fixes this:
  evidence F1 +0.040 [0.005, 0.075]. The week 4 comparison is unchanged.
- `evidence_coverage.py` prints the annotation split, and the model server command is documented.
  No new inference and no held-out data.

## Week 6 (update) - 2026-12-29 - Krishna (Part 3)

Focus: Week 6 integration checkpoint and demo check, on `part3/integration-checkpoint`.

- Added `scripts/integration_checkpoint.py`: journeys J1-J5 through the API, the AI core and the
  Part 3 metrics in under a minute. It passes with Qwen3-4B, also on the code of PR #29. PDF
  upload is reported as not built.
- With Qwen3-4B, 3 of the 20 regression questions were answered, 11 refused and 6 withheld for an
  invalid citation. All 10 misleading questions were refused.
- On the first five validation papers, 4 of 14 questions were answered and none correctly, so
  they do not suit a demo. `docs/integration-checkpoint.md` has a rehearsed demo script with
  other papers, and the open gaps with owners.
- Reproduced the three startup problems Akhil found in PR #29. My approval on 22 December missed
  them.
- Akhil's review of PR #30: changing `source_split` to `test` passed the manifest check, because
  the hash covers question IDs only. `regression.verify` now accepts only train and validation,
  before any data is loaded, with regression tests.
- 30 December: the report now separates `execution` from `answer_quality`, as Akhil asked. Rerun
  with Qwen3-4B on `main` with PR #29: execution passes, but none of the 3 answers shown matches
  a reference exactly (answer F1 0.18, 0.26 and 0.93).
- Next: agree the PDF parser owner and the final model at the sync.

## Week 6 - 2026-12-30 - Ashutosh (Part 2)

Focus: Krishna's change request on PR #29 (`part2/core-backend`).

Feedback received:
- Krishna approved PR #29 on 22 December after running it with the cached QASPER data:
  `/api/health` reported the core, papers and sections loaded, four questions answered or
  refused correctly, and a session came back after a restart.
- On 29 December he replaced that approval with a change request. He reproduced three startup
  problems Akhil had found by making the QASPER loader fail with `ANSWER_BACKEND=core`.

Completed:
- `/api/health` reports the backend in use. A core that failed to start now shows as
  `{"status": "unavailable", "backend": "unavailable"}` instead of a working core. It still
  returns 200, so the interface loads and shows the problem.
- The client gets a fixed message ("The AI core could not start. See the server log...").
  The exception text, which can contain file paths, goes only to the server log.
- Sessions are not served while the core is unavailable: reading, creating or asking in a
  session returns `backend_unavailable` (503). The fallback app also uses its own session
  folder, so sessions created with `ANSWER_BACKEND=mock` are never mixed in.
- One regression test for each problem. All three fail on the previous commit (`10348a7`).
- Merged `main` into the branch. The PROGRESS.md conflict was resolved by keeping every entry,
  in date order.

Team updates since 22 December:
- PR #28 (Akhil, evidence coverage) merged on 22 December after my approval.
- PR #27 (Krishna, yes/no diagnosis) merged on 29 December after Akhil's approval.
- PR #30 (Krishna, week 6 integration checkpoint) is open. Krishna reports that the checkpoint
  passes on PR #29 with Qwen3-4B (`CORE_MODEL=local`).

Experiments and results:
- `pytest -q`: 325 passed after merging `main`.

Links: PR #29 review, PR #30

Next:
- Krishna's demo notes from the PR #29 review: the demo `.env` must set `LLM_PORT` to the
  llama.cpp server's port, and the demo should use `CORE_MODEL=local`.
- Paper upload (U1), listed for weeks 6-8. The PDF-to-sections parser still needs an owner.

## Week 6 (update) - 2026-12-30 - Ashutosh (Part 2)

Completed:
- PR #29 merged by Krishna on 30 December, after he rechecked the three startup fixes on
  `3da2c16` (325 tests, a failed start on a live server, a working core). I had also asked Akhil
  to review; it was merged before he did, so any feedback from him goes in a follow-up.
- `CORE_PAPER_IDS` (gap 2 in `docs/integration-checkpoint.md`, PR #30): the core loads exactly the
  QASPER papers listed, in that order, instead of the first `CORE_PAPERS`. The demo can use its
  three papers directly instead of `CORE_PAPERS=23`. IDs are checked when the settings load
  (arXiv format, no repeats, at most 50). Only `train` or `validation` is read, so a held-out
  paper is never found. A missing ID stops the core, with the ID in the server log only.
  Without `CORE_PAPER_IDS` nothing changes.

Reviews:
- PR #30 (Krishna, week 6 integration checkpoint): resolved its PROGRESS.md conflict with `main`
  (both entries kept, 338 tests). Reviewed it: the development-split check rejects numbers,
  lists, wrong case, padded strings, slices and a missing value before any data loads. Asked for
  gap 4 to be marked fixed and for tests with non-string splits. Krishna had already done both in
  `ad53ca9`, pushed a few minutes before my review, so I dismissed my change request. PR #30 now
  waits for Akhil's re-review.

Experiments and results:
- `pytest -q`: 343 passed. 18 new tests for `CORE_PAPER_IDS` with a fake QASPER loader: order
  kept, reading stops once every paper is found, missing ID gives 503 with the ID only in the
  log, the test split is never read, the count path is unchanged, and 14 valid and invalid
  settings values.
- Not run here: the setting on the downloaded QASPER data, which this environment cannot
  download.

Links: PR #29, PR #30, branch `part2/paper-ids`

Next:
- Paper upload (U1). The PDF-to-sections parser still needs an owner (Part 1 or Part 2).

## Week 6 (update 2) - 2026-12-30 - Krishna (Part 3)

Focus: Why replies are rejected for invalid citations, on `part3/citation-rejections`.

- Added `scripts/citation_rejections.py` and `evaluation/citation_repair.py`. They redraft the 207
  rejected questions of the hybrid Qwen3-4B run and test two repairs outside the app.
- Of the 197 rejected again, 111 quote an exact sentence under the wrong ID and 49 quote part of
  a sentence. Only 37 change or invent text, and 25 of those are nearly exact.
- Correcting the ID leaves 86 rejected and raises answer F1 by 0.025 and evidence F1 by 0.036.
  Also extending partial quotes leaves 42 rejected, with +0.035 and +0.051. All intervals exclude
  zero. Details are in `docs/baselines.md`. Development data only.
- Rechecked the three startup fixes in PR #29 on a live server and approved it.
- Next: decide with Part 1 whether the core should correct the sentence ID.
