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
