# Requirements gap check — Team Guide v1.0 vs the PaperPilot specification

**Prepared by:** Krishna (Part 3) · **Updated:** 2026-12-01 · **For:** team review

**Sources compared:** the PaperPilot section of the course specification, the professor's project instructions, and the PaperPilot Team Project Guide v1.0. The guide says (§3.3) that if it differs from the specification, the specification wins and the guide is updated.

## A. Real gaps between the guide and the specification

| # | Specification says | Guide says | Resolution |
|---|---|---|---|
| G1 | *"A postgraduate student uploads a paper"* | Only papers already in QASPER | Added to the mandatory scope as **U1 Paper upload** (proposal §3.1): Part 2 adds the upload endpoint and button; Part 1's loader converts uploads into the same document model; uploaded papers are labelled and excluded from the QASPER evaluation. This follows Ashutosh's proposal in `docs/part2-application.md`. |
| G2 | The proposal must include an architecture diagram | Not listed | Covered: proposal §5 |
| G3 | The proposal must include a dataset access and licence review | Not listed | Covered: proposal §4 |

## B. Possible extensions — not required

These are product ideas the team may adopt later; none is required by the specification or the guide. The full list is in proposal §14, to be decided together at a sync:

- Workspace and collections; login and per-user access control
- Cross-paper comparison table
- Research dashboard and literature-matrix export
- Citation correction, flagging and regeneration with answer versions
- User-selectable retrieval strategies; reranker
- Ingestion extras (duplicate detection, status indicators, retry from the failed stage)
- Richer evaluation (manually checked question sets, comparison tasks, usability review, separate error categories)
- Tagged releases with change logs

## Decision log

| Date | Decision | Where recorded |
|---|---|---|
| 2026-12-01 | Mandatory scope = F1–F6, N1–N4, paper upload, and the guide's evaluation plan; everything else is an optional extension | PR #2 review; next PROGRESS entry |
| Next sync | Which optional extensions to adopt | PROGRESS.md |
