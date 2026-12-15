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
