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
