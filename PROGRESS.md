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
