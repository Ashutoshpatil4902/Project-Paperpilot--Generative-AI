# Requirements gap check — Team Guide v1.0 vs the PaperPilot specification

**Prepared by:** Krishna (Part 3) · **Updated:** 2026-12-15 · **For:** team review

**Sources compared:** the PaperPilot section of the professor's specification (`GenAI_Projects_SE_ALL_Revised_Product_Requirements.pdf`, 22 November 2026, pages 1-3, shared in the team group), the professor's project instructions, and the PaperPilot Team Project Guide v1.0. The guide says (§3.3) that if it differs from the specification, the specification wins and the guide is updated.

## A. Real gaps between the guide and the specification

| # | Specification says | Guide says | Resolution |
|---|---|---|---|
| G1 | *"A postgraduate student uploads a paper"* | Only papers already in QASPER | Added to the mandatory scope as **U1 Paper upload** (proposal §3.1): Part 2 adds the upload endpoint and button; Part 1's loader converts uploads into the same document model; uploaded papers are labelled and excluded from the QASPER evaluation. This follows Ashutosh's proposal in `docs/part2-application.md`. |
| G2 | The proposal must include an architecture diagram | Not listed | Covered: proposal §5 |
| G3 | The proposal must include a dataset access and licence review | Not listed | Covered: proposal §4 |

## B. Required by the specification, not yet in the agreed plan

**Correction (2026-12-15):** earlier versions of this file called these items "possible extensions, not required". They are listed as requirements in the specification. The 2026-12-01 team decision left them out of the mandatory scope, so the team needs to revisit it. Owners and dates are open.

| # | Specification requires | Section | Current plan |
|---|---|---|---|
| S1 | Workspace for several papers: collections, reading history, notes | §2 | Optional (proposal §14) |
| S2 | Comparison table across at least two papers: task, dataset, methods, results | §2 | Optional |
| S3 | Inspect the passage behind every claim; mark missing, contradictory or speculative information | §2 | Partly covered by F4 and the answer status; contradictions are not |
| S4 | Ingestion status, duplicate detection, failed-import recovery, incremental indexing | §2 | Clear error on failed import is in U1; the rest is optional |
| S5 | Save a question, correct a citation, flag an answer, regenerate without losing prior evidence | §2 | Optional |
| S6 | At least two retrieval strategies exposed; bounded answer workflow | §2 | Retrieval types are compared in evaluation; user choice is optional |
| S7 | Dashboard (paper coverage, source use, saved insights) and literature-matrix export | §2 | Optional |
| S8 | Documents, conversations, annotations and citations stored independently; per-user access control | §3 | Sessions are stored; the rest is optional |
| S9 | Separate error categories for extraction, retrieval and synthesis; documented API-cost budget | §3 | Error categories optional; cost budget not planned |
| S10 | At least 40 held-out evidence questions and 12 cross-paper comparison tasks, with manually checked evidence | §5 | Held-out split exists; the manual check and comparison tasks do not |
| S11 | At least six complete journeys, including comparison, citation review, correction, saved workspace and failed-import recovery | §5 | Five journeys, mandatory features only |
| S12 | Refusal on at least 10 unanswerable or misleading queries | §5 | Unanswerable metrics exist; no misleading-query set |
| S13 | Usability review with at least three people outside the team (§5 also says "where practical") | §5 | Optional |
| S14 | Tagged milestones v0.1, v0.2 and v1.0 with change logs | §6 | Optional |

Not in the specification, so still optional: reranker and claim-level NLI confidence (proposal §14).

## Decision log

| Date | Decision | Where recorded |
|---|---|---|
| 2026-12-01 | Mandatory scope = F1–F6, N1–N4, paper upload, and the guide's evaluation plan; everything else is an optional extension | PR #2 review; next PROGRESS entry |
| 2026-12-15 | Section B corrected against the specification; no scope change decided yet | This file; PR #2 |
| Open | Confirm S1-S14 as mandatory, or record an agreed reason for leaving any out; assign owners and dates | PROGRESS.md |
