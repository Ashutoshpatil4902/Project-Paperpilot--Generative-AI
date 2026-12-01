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

### Challenges and Resolutions
- **Issue:** The converted Parquet dataset did not recognize the `qasper` configuration.
- **Resolution:** Removed the explicit configuration and successfully loaded the dataset using `revision="refs/convert/parquet"`.

### GitHub References
- Branch: `feature/ai-core`
- Script: `scripts/inspect_qasper.py`
- Commit/PR: Pending.

### Next Steps
- Inspect full-text sections and evidence annotations.
- Design structured document and passage models.
- Agree on shared interfaces with Ashutosh and Krishna.
- Implement the initial retrieval baseline and automated tests.

**Week 2 Summary:** Initial environment setup and dataset loading completed as of 1 December. Further AI Core development is ongoing.