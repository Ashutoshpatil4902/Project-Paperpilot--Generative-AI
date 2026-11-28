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
