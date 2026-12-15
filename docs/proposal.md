# PaperPilot — Evidence-Aware Research Paper Explorer

**Project proposal · Generative AI — Final Project**
**Team:** Akhil (Part 1 – AI core) · Ashutosh (Part 2 – Application) · Krishna (Part 3 – Evaluation & quality)
**Version:** 0.4 (draft for team review) · **Date:** 15 December 2026

> **Sources of requirements:** the PaperPilot section of the course specification, the professor's project instructions, and the PaperPilot Team Project Guide v1.0 (`docs/team_guide_v1.0.pdf`).
> **Mandatory scope** (§3): the six functional and four non-functional requirements, paper upload, and the guide's evaluation plan. **Open:** the specification also requires items that §14 lists as extensions, so this scope must be revisited by the team. See `docs/requirements_gap.md`, section B.
> **Technology** (§10): the guide's suggestions; everything else is a candidate option. Final choices are made in week 2 by Akhil with the team (Team Guide §4.3).

---

## 1. Problem statement

Students and researchers reading scientific papers often need quick answers: which baseline models were used, what evidence supports the main improvement, or whether the authors tested a particular setting. General chatbots answer quickly, but they often sound confident without showing where the answer came from, and sometimes invent details the paper never states. Two problems follow:

1. **Unverifiable answers.** The reader cannot see which passage an answer came from, so a fluent invented claim looks exactly like a correct one.
2. **Inference presented as fact.** Models blend what a paper *reports* with what they *assume* from background knowledge.

**PaperPilot** is a question-answering tool for research papers. A user selects or uploads a paper and asks questions in a chat. The system finds the relevant passages, writes an answer, and shows the exact sentences it relied on. Every factual answer carries a status — **supported**, **inferred** or **not in paper** — and evidence that can be checked. Follow-up questions keep the context of the same paper. When the paper does not answer a question, PaperPilot says so and asks a clarifying question instead of guessing.

The core technical challenge is the **separation between what the paper says and what the model infers**. We treat it as something to measure: evidence F1, citation validity and the unsupported-answer rate.

---

## 2. Intended users

Postgraduate students and early-career researchers who review literature. They need answers they can verify, so a system that shows its sources is more useful to them than one that only sounds confident.

| Persona | Situation | Need |
|---|---|---|
| **MSc student writing a literature review** (primary) | Reads many NLP papers in a short time | Fast answers about baselines, datasets and results, each with the passage it came from |
| **PhD student reproducing a baseline** | Needs exact experimental settings | The precise passage, or a clear "not in paper", instead of a guess |

**Scope limit:** the system answers questions with evidence. It does not claim to summarise arbitrary papers well (Team Guide §2).

---

## 3. Mandatory scope

### 3.1 Functional requirements

| ID | Requirement | How PaperPilot meets it | Main owner |
|---|---|---|---|
| F1 | Import structured paper text and section labels from QASPER | Loader builds a document model: paper ID, title, abstract, sections, paragraphs (and sentences) with stable IDs | Part 1 |
| F2 | Passage search by meaning and keyword, and section navigation | BM25 + embedding indexes with hybrid ranking; section navigator in the interface | Part 1 search; Part 2 navigator |
| F3 | Answer multi-turn questions using selected passages | Follow-up rewriting into stand-alone questions; only retrieved passages go to the LLM; sessions keep history | Part 1 answers; Part 2 sessions |
| F4 | Show evidence for every factual answer | Each answer carries quoted passages with section and paragraph ID; evidence panel highlights them in the section text | Part 1 evidence; Part 2 display |
| F5 | Section summaries with citations to the source | Each summary sentence carries a citation that passes the validator | Part 1 |
| F6 | Detect unsupported questions and offer clarification | If no passage is relevant enough, or the validator rejects all evidence, return `not_in_paper` and suggested clarifying questions | Part 1 logic; Part 2 interface |
| U1 | **Paper upload** — the spec's scenario: *"A postgraduate student uploads a paper"* | Upload endpoint and button (Part 2); Part 1's loader converts the upload into the same document model; uploaded papers are labelled and excluded from the QASPER evaluation (as proposed in `docs/part2-application.md`). Input validation (file type and size) and a clear error on failed import. | Part 2 upload; Part 1 conversion |

### 3.2 Non-functional requirements

| ID | Requirement | How PaperPilot meets it | Main owner |
|---|---|---|---|
| N1 | Keep document IDs, section labels and evidence positions | Stable IDs `{paper_id}:s{section}:p{paragraph}`; evidence records keep section, paragraph ID and quote | Part 1 |
| N2 | Handle long documents without sending everything to the LLM | Retrieval sends only the top passages; the whole-paper baseline measures what this saves (tokens, papers over the context limit) | Part 1; tested by Part 3 |
| N3 | Reproducible document caches and session state | Cache key = paper ID + embedding model + chunk settings; sessions saved as JSON files and replayable; temperature 0; model and prompt version logged | Part 1 caches; Part 2 sessions; Part 3 tests |
| N4 | Reject invented citations; separate inference from quotation | Validator rejects non-existent IDs and quotes that are not exact substrings; status `supported` / `inferred` / `not_in_paper` | Part 1 validator; Part 3 audit |

### 3.3 Course rules that shape the design (Team Guide §3.3)

A complete, working application (not a set of demos); defined users and failure cases; pretrained models and APIs only (no GPU training); tests, a baseline comparison and failure analysis; every member able to explain every part.

---

## 4. Dataset and licence review

| Item | Details |
|---|---|
| **Dataset** | **QASPER** (`allenai/qasper` on Hugging Face): NLP papers with questions, answers and labelled evidence |
| **Licence** | **CC BY 4.0**, attribution to Dasigi et al. (2021). Paper text comes from the S2ORC corpus and each paper keeps its own copyright, so we use it only for course work, quote only short passages in reports, and **never commit the dataset** (`data/` is git-ignored). |
| **Size** | 1,585 papers, 5,049 questions. Splits: train 888 / validation 281 / test 416 papers |
| **Week 1 label check (29 Nov 2026)** | `scripts/check_qasper_splits.py` confirmed that **all splits have public labels**. Test: 416 papers, 1,451 questions, 3,554 labelled answers (3,110 with evidence; 366 unanswerable). The **test split is our held-out set**; train + validation are for development. |
| **Loading note** | `datasets` 4.x no longer runs QASPER's loading script, so we load the Hugging Face Parquet copy (`revision="refs/convert/parquet"`). |
| **Uploaded papers** | Used only in the app, never in the QASPER evaluation. Users are responsible for the rights to papers they upload. |
| **Limitation** | QASPER questions were written by readers who saw only the title and abstract, and the dataset covers NLP papers only (Team Guide §8.4). |

---

## 5. Architecture and data flow

Four layers, as in Team Guide §4. The evaluation harness calls the **same** question handler as the app, so measured results describe the real system.

```mermaid
flowchart TB
    UI["Web interface — Part 2<br/>paper selector · upload · chat · evidence panel · section navigator"]
    API["Backend API and session store — Part 2<br/>questions · session history (JSON files) · upload · error handling"]
    QH["Question handler — Part 1<br/>follow-up rewriting · hybrid retrieval · answer generation · citation validation · clarification"]
    IDX[("Paper index, cached on disk — Part 1<br/>passages with IDs · BM25 index · embedding index")]
    EXT["External services<br/>LLM API · embedding model"]
    EVAL["Evaluation harness — Part 3<br/>held-out split · metrics · baselines · ablations · citation audit"]
    QASPER[("QASPER<br/>(downloaded locally, not committed)")]

    UI --> API --> QH --> IDX
    QH --> EXT
    QASPER --> IDX
    API -- "uploaded paper → same document model" --> IDX
    EVAL -- "answer(question, doc_id, history)" --> QH
    QASPER -- "gold answers and evidence" --> EVAL
```

**Offline indexing (once per paper, then cached):** load the paper with stable IDs → split into passages that keep paragraph and sentence IDs → build BM25 and embedding indexes → save to disk with a traceable cache key.

**Online question answering:** receive question + history → rewrite follow-ups → hybrid retrieval → send only the top passages to the LLM with their IDs → parse into the shared answer format → validate every citation → return the answer, or a clarifying question when the paper does not support one.

### 5.1 Shared answer format

Defined in Team Guide §5 and recorded in `docs/interfaces.md` (owner: Akhil). Part 1 produces it, Part 2 displays it, Part 3 scores it. Fields: `question_id`, `doc_id`, `answer`, `answer_type` (QASPER labels), `status` (`supported` / `inferred` / `not_in_paper`), `evidence[]` with `section`, `paragraph_id`, `sentence_ids`, `quote`. Changing it needs a pull request and agreement from all three members.

---

## 6. Methodology

### 6.1 Systems we compare (Team Guide §8.1)

| System | What it does | Why |
|---|---|---|
| **Whole-paper prompting** (main baseline) | Full paper + question to the LLM; we record how many papers exceed the context limit | Shows the cost and context limit of skipping retrieval |
| **BM25 retrieval** | Keyword retrieval with the same answer generator | Isolates the effect of hybrid retrieval |
| **PaperPilot (full)** | Hybrid retrieval, citation validator and clarification | The system under test |

**Ablations** (one factor at a time): number of retrieved passages, chunk size, retrieval type (keyword, embedding, hybrid), validator on/off.

### 6.2 How we work

GitHub with protected `main`, pull requests reviewed by a member from another part, branches `part1/…`, `part2/…`, `part3/…`, and a dated `PROGRESS.md` entry per member per week (Team Guide §7). Each evaluation run records model name and version, prompt version and settings.

---

## 7. Evaluation plan

### 7.1 Metrics (Team Guide §8.2)

| Metric | What it measures | Owner |
|---|---|---|
| Answer token F1 | Word overlap with reference answers, using the **official QASPER evaluator** | Part 3 |
| Yes/no accuracy | Correct yes/no answers | Part 3 |
| Unanswerable precision and recall | Whether unanswerable questions are detected | Part 3 |
| Evidence precision, recall, F1 | Cited passages vs labelled evidence, at paragraph and sentence level | Part 3 |
| Unsupported-answer rate | Share of audited answers not supported by their cited passage | Part 3 with a second labeler |
| Citation validity | Share of citations that exist and quote exact text (target 100 % after validation) | Part 1 validator; reported by Part 3 |
| Latency and token use | Time and cost per question | Part 3 |

**Reference point:** the QASPER dataset card reports the Longformer baseline at about 33.6 answer F1 and 39.4 evidence F1. We compare only when using the same evaluation script and split.

### 7.2 Citation audit

100 answers sampled at random from the held-out results. Two members label each answer as supported or unsupported by its cited passage, independently. We report the unsupported-answer rate and Cohen's kappa. Krishna coordinates; the second labeler is another member.

### 7.3 Tests

pytest suite: loader on a small sample paper; validator cases (invented citation, altered quote, empty citation, valid citation); index cache reproducibility; follow-up rewriting in a two-turn test; API smoke test with Part 2; a fixed regression set of 20 questions; upload validation and failed-import handling.

### 7.4 Rules for fair evaluation (Team Guide §8.3)

The held-out split is fixed in week 2 and saved as a file. No prompt, threshold or model choice is tuned on it. Every run is logged, and failed or partial runs are reported, not hidden.

### 7.5 Limitations we will report (Team Guide §8.4)

Questions written from title and abstract only; summaries judged only on citation validity; results depend on the LLM version; NLP papers only; retrieval can miss evidence and produce `not_in_paper` for answerable questions (we measure how often).

---

## 8. End-to-end user journeys and success criteria

Five journeys built only on mandatory features. Each has reproducible inputs and is tested after integration.

| # | Journey | Steps | Measurable success criteria |
|---|---|---|---|
| **J1** | **Select or upload a paper** | Open the app → pick a QASPER paper, or upload a PDF → open its sections | Paper and section list load; an uploaded paper appears with its sections; a wrong file type or oversized file is rejected with a clear message |
| **J2** | **Ask a question and see evidence** | Ask "What baseline models were used?" | Answer shows a status badge and ≥ 1 quoted passage; every quote is an exact substring of its cited paragraph; clicking it highlights the passage in the section text |
| **J3** | **Follow-up questions** | Ask a question, then "Which of them performed best?" and one more follow-up in the same session | Follow-ups are answered about the same paper and the referenced item; session history is saved and can be reopened after a restart |
| **J4** | **Unsupported question → clarification** | Ask something the paper does not state (e.g. "How many GPUs were used?") | Status is `not_in_paper`; no invented claim is shown as supported; clarifying questions appear as buttons |
| **J5** | **Recover from an error** | Start with a deliberately broken API key, ask a question, fix the key, retry; also upload a corrupt PDF | Plain error message with a retry option; the app does not crash; no partial answer is shown as complete; the session continues after the fix |

These cover the guide's Part 2 "done when" criterion: a new user installs the app, selects a paper, asks five questions (≥ 2 follow-ups), sees evidence for each answer and recovers from a broken API key.

---

## 9. Milestones (Team Guide §9, 14-week plan; adjusted to the real calendar later)

| Weeks | Milestone | Done when |
|---|---|---|
| 1–2 | Setup and agreement | Repository and proposal on GitHub; QASPER downloaded; held-out split saved; answer format agreed; LLM and embedding choices recorded; mock app running |
| 3–5 | Corpus and evidence baseline | Development papers indexed; evidence recall measured; whole-paper and BM25 baselines on the development split; app shows papers and sections |
| 6–8 | Interactive question answering | Multi-turn sessions, validator, clarification, evidence panel, section summaries and paper upload working |
| 9–10 | Evaluation | Full held-out run; ablations; citation audit; error analysis written |
| 11 | Feature freeze | Bug fixes and tests only; clean-clone install test passed |
| 12 | Final polish | README, final metrics and limitations complete; demo rehearsed |
| 13–14 | Presentations and live demos | All members available |

Integration checkpoints in weeks 6 and 9: if the three parts do not run together end to end, feature work stops until they do.

---

## 10. Technology

Confirmed in week 2 (Team Guide §4.3). The guide's suggestions:

| Area | Suggested choice |
|---|---|
| Language | Python 3.11+ |
| Backend API | FastAPI |
| Frontend | Plain HTML and JavaScript served by FastAPI (`docs/part2-application.md`) |
| Keyword search | A BM25 library such as `rank-bm25` |
| Meaning search | A sentence-embedding model or embedding API (exact name and version recorded) |
| LLM | One API provider, chosen by Part 1; model name and version logged with every answer |
| Storage | JSON files for sessions, caches and results |
| Testing / version control | pytest; GitHub |

Candidate options for discussion only (not agreed): a PDF parser for uploads (e.g. PyMuPDF or GROBID), a cross-encoder reranker, an NLI model for claim support. No GPU training is needed; all local models run on CPU.

---

## 11. Roles (Team Guide §6)

| Member | Owns | Done when |
|---|---|---|
| **Akhil — Part 1: AI core** | QASPER loader, chunking, BM25 and embedding indexes, hybrid ranking, follow-up rewriting, answer generator, citation validator, clarification logic, section summaries; conversion of uploaded papers | `answer(question, doc_id, history)` returns the shared format for any paper; validator tests pass; evidence recall reported |
| **Ashutosh — Part 2: Application** | Backend API, session store, web interface, clarification flow, failure handling, configuration, setup instructions, paper upload | A new user installs the app, asks five questions with evidence and recovers from a broken API key |
| **Krishna — Part 3: Evaluation and quality** | Held-out split, metrics, baselines, ablations, citation audit, tests, documentation, final report | One command reproduces every result table from a clean clone; all tests pass; audit report reviewed |

All members: weekly PROGRESS entry, review one pull request from another part per week, explain one part at the weekly sync, run the full system from a clean clone before week 11.

---

## 12. Risks and mitigations (Team Guide §10)

| Risk | Mitigation | Owner |
|---|---|---|
| Invented citations | Validator rejects them; tests and citation audit measure how often they still occur | Part 1, Part 3 |
| Long papers exceed the context limit | Retrieval keeps prompts short; whole-paper baseline quantifies the problem | Part 1 |
| API cost or rate limits | Cache responses; develop on a small subset; spending limit | Part 2 |
| Non-reproducible answers | Temperature 0; log model name and version; store raw outputs | Part 1, Part 3 |
| Evaluation leakage | Held-out split fixed in week 2; never tuned on | Part 3 |
| Uploaded PDFs parse badly | Validate type and size; show a clear error; uploads kept out of the QASPER evaluation | Part 2, Part 1 |
| A member becomes unavailable | Shared interfaces, weekly sync, cross-part reviews | Team lead |
| Late integration problems | Checkpoints in weeks 6 and 9; feature freeze in week 11 | All |

---

## 13. Repository structure

As set up in `README.md`: `src/paperpilot/{core,app,evaluation}` for the three parts, `frontend/`, `scripts/`, `tests/`, `docs/`, git-ignored `data/`, and `PROGRESS.md`.

---

## 14. Items outside the agreed scope

The team left these out of the mandatory scope on 2026-12-01. Most of them **are required by the specification** (`docs/requirements_gap.md`, section B). Only the reranker and claim-level confidence are purely optional. The team will confirm scope, owners and dates at a sync and record the decision in `PROGRESS.md`.

| Item | Idea |
|---|---|
| Workspace and collections | Organise and revisit several papers; reading history; notes tied to paper IDs |
| Login and per-user access control | Separate users' papers, sessions and notes |
| Cross-paper comparison | Table of task, dataset, method and results for two or more papers, each cell cited or marked missing |
| Research dashboard and literature-matrix export | Paper coverage, cited sections, saved insights; export with citation locators |
| Citation correction and regeneration | Save a question, correct a citation, flag an answer, regenerate while keeping earlier versions |
| More retrieval options | Let the user choose keyword, embedding or hybrid search; reranker |
| Ingestion extras | Duplicate detection, import status indicators, retry from the failed stage |
| Richer evaluation | Manually checked question sets, cross-paper comparison tasks, a larger set of misleading questions, usability review with people outside the team, separate error categories (extraction / retrieval / generation) |
| Tagged releases | Version tags with change logs at major milestones |
| Claim-level confidence | NLI score per claim and passage |

---

## References

- Dasigi, P., Lo, K., Beltagy, I., Cohan, A., Smith, N. A., & Gardner, M. (2021). *A Dataset of Information-Seeking Questions and Answers Anchored in Research Papers.* NAACL-HLT 2021.
- QASPER dataset card: https://huggingface.co/datasets/allenai/qasper (CC BY 4.0)
- PaperPilot Team Project Guide v1.0 (`docs/team_guide_v1.0.pdf`)
