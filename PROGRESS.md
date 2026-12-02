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
