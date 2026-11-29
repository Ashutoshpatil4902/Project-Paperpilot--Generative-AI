# Requirements gap check — Team Guide v1.0 vs professor's revised PDF

**Prepared by:** Krishna (Part 3) · **Date:** 2026-11-29 · **For:** team review at the week 1 sync

**Source:** `GenAI_Projects_SE_ALL_Revised_Product_Requirements.pdf` (PaperPilot section, shared in the team group). Each item below is taken from that document's PaperPilot section: §2 *Functional requirements*, §3 *Non-functional requirements*, §5 *Required product acceptance and evaluation* and §6 *GitHub repository and ongoing development*. If your copy of the spec does not contain these items, it is the earlier version; please use the updated PDF the professor sent with the project allocation.

**Status:** nothing in this list is agreed yet. Owners are suggestions for the week 2 sync. Items the team decides not to build should be moved to an "optional extensions" section with a short reason, since the PDF calls the updated requirements mandatory.

The Team Guide (§3.3) says: *"If it differs from this guide, the PDF wins, and we update this guide to match."*
I compared every requirement in the professor's revised PaperPilot PDF with the guide. The guide covers the original Q&A core well (F1–F6, N1–N4). The items below are **required by the PDF but missing or unassigned in the guide**. The owners are **proposals** for us to agree on.

## A. Product features missing from the guide

| # | PDF requirement (§2/§3) | In guide? | Suggested owner (to agree) |
|---|---|---|---|
| G1 | Workspace: upload, organise and revisit multiple papers; durable collections, reading history, notes tied to paper IDs | No | Ashutosh (UI + storage), Akhil (paper IDs) |
| G2 | Cross-paper comparison (≥ 2 papers): extract task, dataset, methods, results into an inspectable table | No | Akhil (extraction), Ashutosh (table UI), Krishna (evaluation) |
| G3 | Inspect the passage behind every claim, jump to its section; mark **missing / contradictory / speculative** information | Partly (evidence panel) | Akhil (labels), Ashutosh (display) |
| G4 | Configurable ingestion: status indicators, duplicate detection, failed-import recovery, incremental indexing when a paper is added | No (guide is QASPER-only, no upload) | Akhil (pipeline), Ashutosh (status UI) |
| G5 | Save a question, correct a citation, flag an unsupported answer, regenerate without losing prior evidence | No | Ashutosh (UI + versioned answers), Akhil (regenerate with pinned evidence) |
| G6 | At least two retrieval strategies exposed to the user; bounded answer workflow | Partly (hybrid + BM25 internally) | Akhil (strategies), Ashutosh (setting in UI) |
| G7 | Research dashboard: paper coverage, source utilisation, saved insights, **exportable literature matrix** | No | Ashutosh (dashboard), Akhil (matrix data) |
| G8 | Per-user access controls; documents, conversations, annotations and citations stored independently | Partly (JSON sessions; no users) | Ashutosh |
| G9 | Upload size/type limits, retryable indexing errors, bounded token use | Partly (failure handling) | Ashutosh (limits), Akhil (token bounds) |
| G10 | Documented API-cost / compute budget | No | Krishna (cost log), Akhil (token logging) |

## B. Evaluation requirements missing from the guide (all Part 3)

| # | PDF requirement (§5) | Guide currently says |
|---|---|---|
| E1 | ≥ 40 held-out evidence questions spanning multiple sections, **manually checked** | QASPER held-out split only |
| E2 | ≥ 12 cross-paper comparison tasks with manually checked evidence | — |
| E3 | Compare full-document prompting, single-pass retrieval and improved workflow on accuracy, evidence F1, **citation validity, cost and latency** | Whole-paper + BM25 baselines (OK; add cost and citation validity to every table) |
| E4 | Demonstrate refusal on ≥ 10 unanswerable or deliberately misleading queries | Unanswerable P/R only (add a misleading/false-premise set) |
| E5 | Exercise ≥ 6 complete journeys: upload, question, cross-paper comparison, citation review, correction, saved workspace, recovery from failed import | Only Part 2 "done when" (5 questions + broken API key) |
| E6 | Proposal must define 5 end-to-end journeys with measurable success criteria | Not in guide (already in our draft proposal §8) |
| E7 | Usability review with ≥ 3 people outside the team; log difficulties, reproduce critical defects, show one improvement or a justified decision not to change | — |
| E8 | Publish error categories for **extraction, retrieval and synthesis** separately | Error analysis, but no categories |

## C. Repository / process requirements missing from the guide

| # | PDF requirement (§6) | Suggested owner (to agree) |
|---|---|---|
| R1 | Tagged releases **v0.1** (feasibility + baseline), **v0.2** (integrated end-to-end), **v1.0** (tested product) — each with change log and reproducible demo/test run | Team lead (tags), Krishna (CHANGELOG + demo command) |
| R2 | Prioritised feature backlog with acceptance criteria and dated issue/PR links | Team lead |
| R3 | README must include API cost assumptions and next-version roadmap | Krishna |

## D. Suggested mapping of releases onto the guide's milestones

| Release | Guide weeks | Content |
|---|---|---|
| v0.1 | end of week 4–5 | Corpus indexed, whole-paper + BM25 baselines on dev split |
| v0.2 | week 6 integration checkpoint | End-to-end Q&A in the app with evidence |
| v1.0 | week 11–12 | Feature freeze passed, full evaluation, final report |

## Decision needed at the sync

1. Agree to add sections A–C to the guide (v1.1) and to `docs/proposal.md`.
2. Confirm owners for G1–G10.
3. Decide whether PDF upload uses a parser (e.g. GROBID or PyMuPDF), since the guide currently assumes QASPER-only input.
