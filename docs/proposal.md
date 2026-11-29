# PaperPilot — Evidence-Aware Research Paper Explorer

**Project proposal · Generative AI — Final Project**
**Team:** Akhil (Part 1 – AI core) · Ashutosh (Part 2 – Application) · Krishna (Part 3 – Evaluation & quality)
**Version:** 0.2 (draft for team review, aligned with Team Project Guide v1.0) · **Date:** 29 November 2026

> **Status of this draft.**
> - **Source of requirements:** the professor's updated requirements document, `GenAI_Projects_SE_ALL_Revised_Product_Requirements.pdf` (PaperPilot section, shared in the team group). Requirements quoted in §3 come from its sections 2–6. Items the Team Guide does not yet cover are listed in `docs/requirements_gap.md`; their owners are **proposals to be agreed at the sync**, not assignments.
> - **Technology:** everything named in §5 and §9 beyond the Team Guide's own suggestions (for example GROBID, a reranker, an NLI model, SQLite, authentication) is a **candidate option for discussion**. Final choices are made in week 2 by Akhil with the team (Team Guide §4.3) and recorded here by pull request.

---

## 1. Problem statement

Postgraduate students and researchers spend a lot of time reading papers to answer narrow questions: *Which baselines were used? What dataset? How large is the claimed improvement, and where exactly is it reported?* General-purpose LLM chat tools can answer these quickly, but they have three serious problems for research use:

1. **Unverifiable answers.** The user cannot easily see which passage an answer came from, so a fluent but invented claim looks exactly like a correct one.
2. **Inference presented as fact.** LLMs blend what a paper *reports* with what they *assume* from background knowledge (e.g. "the authors used BERT-base" when the paper only says "BERT").
3. **No research workflow.** Answers vanish into chat history. There is no durable workspace, no way to correct a citation, and no structured comparison across papers that could feed a literature review.

**PaperPilot** is a web application in which a user uploads papers into a personal workspace, asks multi-turn questions, and receives answers in which **every factual claim is linked to an exact, programmatically validated source passage**. Claims are labelled as *quotation*, *supported paraphrase*, *inference* or *unsupported*. When the paper does not answer the question, PaperPilot says so and offers a clarification rather than guessing. Users can compare papers in a structured table, correct citations, flag answers, and export an evidence-backed literature matrix.

The core technical challenge is **separating what the paper actually says from what the model infers**. We treat this as a measurable engineering problem: citation validity, evidence F1 and unsupported-answer rate.

---

## 2. Intended users

| Persona | Context | Primary need |
|---|---|---|
| **Priya, MSc student** (primary) | Writing a thesis literature review; reads 30–60 NLP/ML papers | Fast, *checkable* answers about methods, datasets and results; a comparison table she can trust in her thesis |
| **Jonas, PhD student** | Reproducing a baseline from a paper | Exact hyper-parameters and experimental settings, with the precise passage, so he does not depend on the LLM's memory |
| **Dr. Weber, supervisor** | Reviewing a student's literature matrix | Opens the shared export, clicks any cell and sees the supporting passage |

**Out of scope for v1.0:** scanned/image-only PDFs (OCR), non-English papers, real-time collaboration and automatic retrieval of papers from the web. These are listed in the roadmap (§13).

---

## 3. Product scope and features

### 3.1 Functional requirements (mapped to the official requirements)

| ID | Requirement | How PaperPilot meets it |
|---|---|---|
| FR1 | Import structured paper text and section metadata | PDF → GROBID TEI → section tree (title, number, heading path) → paragraphs with stable IDs. Also imports QASPER JSON directly. |
| FR2 | Semantic passage search and section navigation | Hybrid index (BM25 + dense embeddings); section sidebar; search results deep-link to the paragraph. |
| FR3 | Multi-turn Q&A from selected source passages | A conversation is bound to one paper or a collection. Follow-ups are rewritten into stand-alone queries using prior turns and the paper context. |
| FR4 | Evidence spans for every factual response | Each answer claim carries one or more citation locators; the UI highlights the exact span. |
| FR5 | Section-level summaries with citations | A map-style summary per section, with each sentence cited and cached per (paper version, section, prompt version). |
| FR6 | Identify unsupported questions and offer clarification | An answerability gate before generation. If evidence is insufficient: "not reported in this paper" plus suggested reformulations or nearest related passages. |
| FR7 | Integrated usable application | React web app + FastAPI backend, input validation, recoverable failures, persistent state. |
| FR8 | Workspace: upload, organise, revisit | Collections, tags, reading history, notes anchored to `paper_id` + paragraph ID. |
| FR9 | Cross-paper comparison (≥ 2 papers) | Structured extraction of *task, dataset(s), method(s), baselines, metrics, reported results* per paper into an inspectable table. Every cell is cited or marked missing. |
| FR10 | Inspect the passage behind each claim; mark missing, contradictory or speculative information | Click a claim to open the source section at the span. Explicit `MISSING`, `CONTRADICTORY` and `SPECULATIVE` badges. |
| FR11 | Configurable ingestion: status, duplicates, recovery, incremental indexing | Job state machine (`queued → parsing → chunking → embedding → indexed / failed`), SHA-256 + DOI/title duplicate detection, retry from the failed stage, per-paper incremental index update. |
| FR12 | Save question, correct citation, flag answer, regenerate without losing evidence | Answers are versioned. A regeneration creates a new version and keeps prior versions and their evidence. Citation corrections are stored as user annotations and fed back into retrieval as pinned evidence. |
| FR13 | ≥ 2 retrieval strategies + bounded answer workflow | Strategies: (a) dense, (b) BM25, (c) hybrid + cross-encoder rerank, selectable in settings. Answer workflow has a fixed maximum number of steps and tokens (§5.4). |
| FR14 | Research dashboard + exportable literature matrix | Paper coverage, source utilisation (which sections are cited), saved insights, export to CSV/Markdown/XLSX with citation locators. |

### 3.2 Extensions beyond the brief (startup "product" thinking)

- **Citation confidence indicator:** an NLI entailment score per claim and passage, shown as a small meter.
- **"Show me where it says that" mode:** paste any sentence (e.g. from your own draft) and PaperPilot finds supporting or contradicting passages in your collection.
- **BibTeX export** of cited papers alongside the matrix.
- **Table-aware evidence:** table captions and text-extracted table cells are indexed as separate evidence units (QASPER marks these as `FLOAT SELECTED`).

### 3.3 Non-functional requirements

| ID | Requirement | Design decision / measurable target |
|---|---|---|
| NFR1 | Preserve document IDs, section labels, provenance | Immutable `paper_version_id`. Paragraph ID = `{paper_version_id}:{section_idx}:{para_idx}` + content hash. |
| NFR2 | Long documents without passing everything to the LLM | Retrieval caps context at ≤ 8 passages / ≤ 3,000 input tokens per answer step (configurable). |
| NFR3 | Reproducible caches and session state | Caches keyed by (content hash, model ID, prompt version, retrieval config). Seeds fixed. Model and prompt versions logged with every answer. |
| NFR4 | Reject invented citations; distinguish inference from quotation | The citation validator (§5.5) drops or flags any locator that does not resolve. Claim labels: `QUOTE`, `SUPPORTED`, `INFERENCE`, `UNSUPPORTED`. |
| NFR5 | Independent storage; restarts lose no work; per-user access control | Separate stores for documents, conversations, answers, annotations and citations (JSON files, SQLite proposed for per-user data). Stateless API process. JWT auth with owner checks on every query (row-level ownership). |
| NFR6 | Programmatic citation validity | `valid ⇔ paragraph exists in index ∧ text[start:end] == displayed_span ∧ hash matches`. Target: **100 %** of displayed citations valid (invalid ones are never shown as valid). |
| NFR7 | Upload limits, retryable errors, bounded tokens, no GPU | PDF only, ≤ 20 MB, ≤ 60 pages. Exponential-backoff retries (max 3). Per-request and per-user daily token budget. All models run on CPU or via API. |
| NFR8 | Extraction separate from interpretation; separate error categories | Error taxonomy: `E-EXTRACT` (parsing/structure), `E-RETRIEVE` (evidence not found or wrong), `E-SYNTH` (generation unfaithful or wrong). Reported separately in the evaluation. |
| NFR9 | Reproducible local start, secret-free config, automated tests, cost budget | `docker compose up`, `.env.example`, pytest + Vitest + Playwright in CI, documented cost budget (§9). |
| — | Latency (our target) | p50 answer ≤ 6 s and p95 ≤ 12 s on a laptop CPU + API LLM. Ingestion of a 15-page paper ≤ 60 s. |

---

## 4. Dataset and licence review

| Item | Details |
|---|---|
| **Primary dataset** | **QASPER** (Allen Institute for AI): https://huggingface.co/datasets/allenai/qasper |
| **Licence** | **CC BY 4.0.** Redistribution and adaptation are allowed with attribution. We will cite Dasigi et al. (2021) in the README and evaluation report. |
| **Size** | 1,585 NLP papers and 5,049 questions. Splits: train 888 / validation 281 / test 416 papers. |
| **Structure used** | `full_text` (section names + paragraphs), `figures_and_tables` (captions), `qas` with answers of types *extractive spans*, *yes/no*, *free-form* or *unanswerable*, plus `evidence` paragraphs and `highlighted_evidence`. |
| **How we use it** | (1) **Development:** prompt and retrieval tuning on *train/validation* only. (2) **Held-out evaluation:** a fixed, seeded sample from *test*, frozen before final tuning. (3) **Product demo corpus:** a small set of QASPER papers plus ~10 open-access arXiv PDFs (licence checked per paper). |
| **Limitation** | QASPER labels support evidence-aware QA, *not* the quality of free-form summaries or cross-paper comparison. We therefore build our own **manually checked** sets for summaries, comparisons and refusals (§7.2). |
| **Week 1 label check (done 29 Nov 2026)** | `scripts/check_qasper_splits.py` confirmed that **all splits have public labels**: test = 416 papers, 1,451 questions, 3,554 labelled answers (3,110 with evidence; 366 unanswerable). The **test split is therefore our held-out set**. Train/validation counts match the dataset card. Loading uses the Hugging Face Parquet copy (`refs/convert/parquet`), because `datasets` 4.x no longer runs the original loading script. |
| **Repository policy** | We do **not** commit the dataset. A script `scripts/fetch_qasper.py` downloads it via the `datasets` library. Only our own annotation files (question IDs, gold labels, our manual checks) are committed. No API keys or private papers are committed. |

---

## 5. System architecture

> **Candidate design, not yet agreed.** The components below show one way to meet the PDF's requirements. Model and tool names are examples; Part 1 confirms the actual choices in week 2.

### 5.1 High-level architecture

```mermaid
flowchart LR
    subgraph Client
        UI[Web interface: HTML/JS<br/>Workspace · Reader · Chat · Compare · Dashboard]
    end

    subgraph API["FastAPI backend (stateless)"]
        AUTH[Auth & access control]
        PAPERS[Papers / Collections API]
        QA[Q&A / Conversation API]
        CMP[Comparison API]
        DASH[Dashboard / Export API]
    end

    subgraph Workers["Ingestion worker (job queue)"]
        PARSE[PDF → GROBID TEI<br/>section tree]
        CHUNK[Paragraph / span<br/>normaliser + IDs]
        EMB[Embedder<br/>bge-small, CPU]
        IDX[Incremental indexer]
    end

    subgraph Core["Evidence pipeline"]
        REW[Query rewriter<br/>multi-turn]
        RET[Retriever<br/>dense · BM25 · hybrid]
        RR[Cross-encoder reranker]
        GATE[Answerability gate]
        GEN[Claim-structured generator<br/>LLM API]
        VAL[Citation validator +<br/>NLI support check]
    end

    subgraph Storage
        PG[(Storage: JSON sessions + on-disk indexes<br/>papers · sections · paragraphs<br/>embeddings · conversations<br/>answers · citations · annotations · jobs)]
        FS[(Object store / volume<br/>original PDFs, TEI)]
        CACHE[(Cache<br/>embeddings · LLM responses)]
    end

    LLM[(LLM provider API)]
    GROBID[[GROBID container]]

    UI <--> AUTH
    UI <--> PAPERS & QA & CMP & DASH
    PAPERS --> PG & FS
    PAPERS -- enqueue job --> PARSE
    PARSE <--> GROBID
    PARSE --> CHUNK --> EMB --> IDX --> PG
    QA --> REW --> RET --> RR --> GATE --> GEN --> VAL --> QA
    CMP --> RET
    CMP --> GEN
    RET <--> PG
    GEN <--> LLM
    GEN <--> CACHE
    VAL <--> PG
```

### 5.2 Data model (core entities)

```
User(id, email, password_hash, created_at)
Collection(id, owner_id, name, description)
Paper(id, owner_id, sha256, doi, title, authors, year, status)
PaperVersion(id, paper_id, parser, parser_version, created_at)       -- immutable
Section(id, paper_version_id, idx, heading, heading_path, number)
Paragraph(id, section_id, idx, text, char_len, content_hash, embedding vector)
IngestionJob(id, paper_id, stage, status, attempts, error_code, error_detail, updated_at)
Conversation(id, owner_id, scope_type[paper|collection], scope_id)
Turn(id, conversation_id, role, text, rewritten_query, created_at)
Answer(id, turn_id, version, strategy, model_id, prompt_version,
       tokens_in, tokens_out, cost_eur, latency_ms, status)
Claim(id, answer_id, idx, text, label[QUOTE|SUPPORTED|INFERENCE|UNSUPPORTED], nli_score)
Citation(id, claim_id, paragraph_id, char_start, char_end, span_text, valid, validator_msg)
Annotation(id, owner_id, target_type, target_id, kind[note|citation_fix|flag|saved], body)
ComparisonTable(id, owner_id, paper_ids[], schema_version)
ComparisonCell(id, table_id, paper_id, field, value, status[FOUND|MISSING|CONTRADICTORY|SPECULATIVE])
```

Documents, conversations, answers, citations and annotations are stored **independently**. Restarting the UI, swapping the LLM or re-indexing never deletes user work. Old answers keep pointing to the `PaperVersion` they were generated from.

### 5.3 Ingestion pipeline

1. **Validate** the upload: MIME type and magic bytes are PDF, size ≤ 20 MB, page count ≤ 60, not encrypted.
2. **Duplicate check**: SHA-256 exact match, then normalised title/DOI fuzzy match. The user can link to the existing paper or force a new version.
3. **Parse** with GROBID (CPU Docker image) into TEI XML. **Fallback:** PyMuPDF text with heuristic heading detection, marked `parser=fallback` and shown as a lower-quality badge.
4. **Normalise** into sections → paragraphs. Store figure/table captions as separate units.
5. **Embed** paragraphs on CPU (`BAAI/bge-small-en-v1.5`, 384-dim) and update the BM25 index **for that paper only** (incremental).
6. Each stage commits its outputs and status. A failure records `error_code`, and **Retry** resumes from the failed stage rather than starting over.

### 5.4 Answer workflow (bounded)

```
1. Rewrite      follow-up → stand-alone query (uses last k=4 turns)          [LLM, ≤ 300 tok]
2. Retrieve     top-30 candidates via selected strategy, scoped to paper/collection
3. Rerank       cross-encoder (ms-marco-MiniLM-L-6-v2, CPU) → top-8
4. Gate         answerability check: rerank scores + LLM judgement → ANSWER | CLARIFY | REFUSE
5. Generate     JSON-structured answer: list of claims, each with cited paragraph IDs
                and verbatim quote spans                                     [LLM, ≤ 3k in / 600 out]
6. Validate     resolve every locator; exact-match the span; NLI(passage ⇒ claim)
7. Repair (≤1)  if a claim fails validation → one targeted retry with the failure reason;
                still failing → claim relabelled UNSUPPORTED or removed
8. Return       answer + claims + validated citations + cost/latency metadata
```

Hard limits: **at most 3 LLM calls per answer**, a configurable token ceiling, and a 20 s timeout. Every step is logged for the evaluation.

### 5.5 Citation validity and claim labelling (core technical contribution)

A citation is **valid** only if all of these hold:

1. `paragraph_id` exists in the index for a `PaperVersion` the user can access.
2. `paragraph.text[char_start:char_end] == span_text` after whitespace normalisation, so the locator reproduces the displayed text.
3. `content_hash` still matches. If not, the paper was re-ingested and the citation is marked stale.

Claim labels:

- **QUOTE**: the claim text is a verbatim span from a valid citation.
- **SUPPORTED**: a paraphrase where NLI entailment(passage, claim) ≥ τ (τ tuned on validation, initially 0.7).
- **INFERENCE**: a model reasoning step that combines supported facts. Shown in italics with an "inferred" badge.
- **UNSUPPORTED**: no valid citation or entailment < τ. Hidden by default and shown only in an "unsupported claims" drawer.

The model may not produce a citation locator itself as free text. It selects from passage IDs it was given, and the validator rejects anything else. This removes invented citations by construction, and the evaluation measures how often the model *tried* to cite outside the provided set.

### 5.6 Cross-paper comparison

A fixed, versioned extraction schema (`task, datasets, methods, baselines, metrics, main_results`) is filled **per paper, per field** with targeted retrieval queries. Each value is cited or marked `MISSING`. A consistency pass flags `CONTRADICTORY` values (e.g. abstract and results table report different numbers) and `SPECULATIVE` values (claims phrased as future work). The table is editable, and user edits are stored as annotations without overwriting the model's extraction.

---

## 6. Methodology

### 6.1 Baselines and improved pipeline

| System | Description | Why |
|---|---|---|
| **B0 – Full-document prompting** | Entire paper text (truncated to the model context) + question → answer with "cite paragraph numbers" | Required comparison; represents "just paste the paper into ChatGPT" |
| **B1 – Single-pass retrieval** | Dense top-k (k=5) → one LLM call → answer with cited IDs | Standard naive RAG |
| **P – PaperPilot workflow** | Query rewrite → hybrid retrieval → rerank → answerability gate → claim-structured generation → validation + one repair step | Our improved pipeline |

**Ablations** (to show which components matter): P without rerank, P without the gate, P without NLI validation, and dense vs BM25 vs hybrid retrieval.

### 6.2 Development process

- **Scrum-lite with one-week sprints.** Sprint planning on Monday, a short async stand-up in our team chat, and a review + `PROGRESS.md` update every Sunday.
- **GitHub workflow:** `main` is protected. Feature branches, PRs with at least one reviewer (rotating, so every member reads every subsystem), issues linked to backlog items, and CI must pass before merge.
- **Experiment tracking:** every evaluation run writes `results/{date}_{run_id}/` with config, git commit, metrics JSON and raw outputs. Summary tables are regenerated by script, never edited by hand.

---

## 7. Evaluation plan

### 7.1 Metrics

| Metric | Definition | Source |
|---|---|---|
| **Answer F1** | Token-level F1 against QASPER gold answers (official QASPER scoring, max over annotators) | QASPER |
| **Answer accuracy (judged)** | Correct / partially correct / wrong on our 40 held-out questions, judged by two team members independently; disagreements resolved and Cohen's κ reported | Own set |
| **Evidence P / R / F1** | Overlap of cited paragraphs with gold evidence paragraphs | QASPER + own set |
| **Citation validity** | % of displayed citations passing the validator (§5.5); also % of *attempted* invalid citations | Automatic |
| **Support precision** | % of SUPPORTED/QUOTE claims a human agrees are actually supported by the cited passage (sampled) | Manual |
| **Unsupported-answer rate** | % of answers containing ≥ 1 claim a human judges unsupported | Manual sample |
| **Refusal accuracy** | Correct refusal/clarification on unanswerable or misleading queries; false-refusal rate on answerable ones | QASPER unanswerable + own set |
| **Comparison cell accuracy** | % of table cells correct and correctly cited, plus correct `MISSING` labels | Own 12 tasks |
| **Cost** | € per answer (tokens × recorded price at run time) | Logged |
| **Latency** | p50 / p95 end-to-end seconds | Logged |
| **Usability** | Task completion, time on task, SUS questionnaire, observed difficulties | Usability study |

### 7.2 Evaluation sets

| Set | Size | Construction |
|---|---|---|
| QASPER test sample | ≥ 300 questions (seeded) | Automatic metrics for B0 / B1 / P. Frozen before final tuning. |
| **Held-out evidence questions** | **≥ 40** | Written by us over ≥ 8 papers, spanning ≥ 4 section types (method, experiments, results, related work, limitations). Gold evidence marked manually by one member and checked by another. |
| **Cross-paper comparison tasks** | **≥ 12** | Pairs/triples of papers on the same task. Gold table filled manually with evidence. |
| **Refusal / misleading queries** | **≥ 10** (target 20) | E.g. asking for a dataset the paper never uses, a false-premise question ("Why did the authors' GPT-4 baseline fail?") or out-of-paper questions. |
| Summary checks | 10 sections | Manual faithfulness check of each cited summary sentence. |

**Leakage control:** the held-out sets are created in a separate branch and committed with a hash before the final tuning sprint. Prompt and threshold tuning uses only the train/validation splits.

### 7.3 Reporting

All failures are reported, not just successes. The evaluation report includes a confusion breakdown by error category (`E-EXTRACT`, `E-RETRIEVE`, `E-SYNTH`), ≥ 10 qualitatively analysed failure cases, and a cost/latency vs quality trade-off plot for B0, B1 and P.

### 7.4 Usability review

- **Participants:** ≥ 3 people outside the team (target 5), ideally Master's/PhD students who read papers regularly.
- **Protocol:** a 30-minute moderated session, think-aloud, with scripted tasks based on journeys J1–J5 using the same demo corpus for everyone. Followed by the SUS questionnaire and a short interview.
- **Logging:** each difficulty is recorded in `eval/usability/log.md` (participant ID, task, what happened, severity 1–4) and opened as a GitHub issue labelled `usability`.
- **Follow-up:** every critical defect (severity ≥ 3) is reproduced with a written test or reproduction steps, then fixed. We show at least one before/after improvement, or document a justified decision not to change the product.
- **Ethics/privacy:** participants are anonymous (P1–P5) and no personal data is stored. Participants use demo accounts.

---

## 8. End-to-end user journeys and success criteria

The brief requires **five journeys in the proposal**, and **six journeys exercised** in the final product. We define six. J1–J5 are the five proposal journeys, and J6 is the failure/recovery case. Each has reproducible inputs in `tests/journeys/` and is automated with Playwright where practical.

| # | Journey | Steps | Measurable success criteria |
|---|---|---|---|
| **J1** | **Upload & explore** | Sign in → create collection "Thesis RAG" → upload 3 PDFs → watch status → open paper → navigate sections | All 3 reach `indexed` in ≤ 60 s each; section tree matches the PDF headings for ≥ 90 % of sections; a duplicate upload is detected and offered "link existing" |
| **J2** | **Evidence-backed multi-turn Q&A** | Ask "What baselines were used?" → follow-up "Which of them performed best?" → click a citation | Follow-up resolves "them" correctly; 100 % of shown citations valid; clicking scrolls to and highlights the exact span; p95 latency ≤ 12 s |
| **J3** | **Unsupported question / clarification** | Ask a question the paper cannot answer, then a false-premise question | System replies "not reported" or corrects the premise, shows the nearest related passages and offers ≥ 1 reformulation; no fabricated claim shown as supported |
| **J4** | **Cross-paper comparison & export** | Select 2–3 papers → "Compare" → inspect cells → edit one cell → export matrix | Table generated for all schema fields; every non-missing cell cited; edit persists after reload; CSV/XLSX export contains locators |
| **J5** | **Citation review, correction & regeneration** | Flag an answer as wrong → correct a citation to a different paragraph → regenerate | New answer version created; previous version and its evidence still viewable; corrected citation is used as pinned evidence in the regenerated answer |
| **J6** | **Failed import recovery & saved workspace** | Upload a corrupted / oversize / encrypted PDF and one that makes GROBID time out → retry → log out, restart the backend container, log back in | Clear error message per failure type; retry resumes from the failed stage; after restart all collections, notes, conversations and answer versions are intact |

**Product-level acceptance targets for v1.0** (initial targets, to be re-baselined after v0.1):

- Citation validity of displayed citations: **100 %**.
- Evidence F1 (P) ≥ evidence F1 (B1) **+ 10 points** on the QASPER test sample.
- Refusal accuracy ≥ **80 %** on the misleading/unanswerable set, with a false-refusal rate ≤ **15 %** on answerable questions.
- Cost per answer for P ≤ **50 %** of B0.
- SUS score ≥ **70** from ≥ 3 external usability participants.

---

## 9. Technology options and compute / cost budget

> **To be decided in week 2 (Team Guide §4.3).** Rows marked *Team Guide* are the guide's own suggestions; all other entries are candidates for discussion with Akhil and Ashutosh.

| Layer | Candidate option | Rationale |
|---|---|---|
| Frontend | Plain HTML, CSS and JavaScript served by FastAPI (no build step), as planned in `docs/part2-application.md` | Simplest option the team can maintain (Team Guide §4.3); React stays an option if the UI grows |
| Backend | Python 3.11, FastAPI, Pydantic, SQLAlchemy + Alembic | Typed, testable, async |
| Storage | JSON files for sessions, caches and results (Team Guide §4.3); on-disk BM25 (`rank-bm25`) and embedding indexes. *Proposed:* SQLite for users, collections and annotations once the workspace and access-control features land | Easy to inspect, version and replay; SQLite keeps per-user data durable without a server |
| Jobs | Ingestion job records with per-stage status, run by a background worker | Resumable ingestion stages |
| PDF parsing | **GROBID** (Docker, CPU); PyMuPDF fallback | Section-aware structure from scientific PDFs |
| Embeddings | `BAAI/bge-small-en-v1.5` via sentence-transformers (CPU) | Small, strong, no GPU |
| Reranker | `cross-encoder/ms-marco-MiniLM-L-6-v2` (CPU) | Cheap precision boost |
| NLI check | `cross-encoder/nli-deberta-v3-small` (CPU) | Claim–passage support scoring |
| LLM | Provider-agnostic interface. Default: a small, low-cost API model; a larger model for the comparison and ablation runs. Exact models are fixed at v0.1 and logged per run. | Swap models without code changes |
| Auth | JWT (access + refresh), bcrypt, owner checks on every repository query | Per-user access control |
| Testing | pytest, Hypothesis (validator property tests), Vitest, Playwright (journeys), GitHub Actions CI | Automated core tests |
| Ops | `python -m venv` + `pip install -r requirements.txt` + `.env.example` (already in the repo); Docker Compose optional, adding GROBID only if PDF upload is agreed | Reproducible local startup |

**No-GPU statement:** all local models run on a standard laptop CPU. No training, LoRA or QLoRA is required. Any optional fine-tuning (e.g. of the reranker threshold) is lightweight and CPU-based.

**API cost budget (estimate, to be verified at v0.1 against current provider prices):**

| Activity | Approx. volume | Token estimate |
|---|---|---|
| Development and prompt iteration | ~3,000 calls | ~10 M tokens |
| B0 full-document runs (≥ 300 Q) | 300 calls × ~8–10 k tokens | ~3 M tokens |
| B1 + P + ablations | ~2,500 calls × ~3–4 k tokens | ~9 M tokens |
| Comparison tasks, summaries, demo | — | ~2 M tokens |

We set a **hard team budget cap (e.g. €40)** with per-day spend alerts at the provider and an in-app per-user daily token limit. Actual spending is tracked in `docs/cost_log.md`. Response caching is keyed by prompt version, so repeated evaluation runs do not re-bill.

---

## 10. Milestones and timeline

*Dates assume work starts on 30 Nov 2026 and that presentations are in the last two weeks of the semester. We will adjust once the official schedule is published.*

| Week | Dates | Goal | Deliverables |
|---|---|---|---|
| 1 | 30 Nov – 6 Dec | Kick-off | Repo, draft proposal, team guide, QASPER label check (Team Guide week 1 checklist) |
| 2 | 7 – 13 Dec | Agreement + feasibility | Tech choices confirmed (Part 1 with team); answer format agreed; held-out split fixed; QASPER ingestion → sections/paragraphs |
| 3 | 14 – 20 Dec | **v0.1 – feasibility & baseline** | First metrics table (answer F1, evidence F1, cost) for B0/B1; tagged release + change log |
| — | 21 Dec – 3 Jan | Holiday (reduced pace) | Annotation of held-out questions (async), reading |
| 4 | 4 – 10 Jan | Core pipeline | Hybrid + rerank, answerability gate, claim-structured generation, citation validator + property tests |
| 5 | 11 – 17 Jan | Product integration | PDF upload/ingestion jobs, auth, workspace, reader with span highlighting, multi-turn chat |
| 6 | 18 – 24 Jan | **v0.2 – integrated end-to-end workflow** | Journeys J1–J3 working end-to-end; tagged release + demo script |
| 7 | 25 – 31 Jan | Comparison & feedback loop | Comparison table, corrections/flags/regeneration, dashboard, export; J4–J6 |
| 8 | 1 – 7 Feb | Evaluation & usability | Full held-out evaluation, ablations, refusal set; usability sessions with ≥ 3 external users |
| 9 | 8 – 14 Feb | **v1.0 – tested product & final evidence** | Fixes from usability, final evaluation report, README with metrics/limitations, demo video; tagged release |
| 10–11 | Final 2 weeks | Presentations | Live demo rehearsal; every member rehearses explaining the whole system |

This follows the suggested sequence in the brief: **paper corpus and evidence baseline (v0.1) → interactive Q&A (v0.2) → citation and answer evaluation (v1.0)**. Each tagged release includes a short change log in `CHANGELOG.md` and a reproducible demo or test command (e.g. `make demo-v0.1`, `make eval-v0.1`).

### 10.1 Initial prioritised backlog (MoSCoW)

The full backlog lives in GitHub Issues/Projects. Each item has acceptance criteria, an owner and links to its PRs.

| Pri | Item | Acceptance criteria | Release |
|---|---|---|---|
| Must | QASPER loader + paragraph IDs | All papers in the dev split load. IDs are stable across two runs (test). | v0.1 |
| Must | B0 / B1 baselines + metric scripts | Answer F1 and evidence F1 reproduced by one command; results saved with git hash | v0.1 |
| Must | Citation validator | Property tests: a valid locator always reproduces its span; fabricated IDs are always rejected | v0.2 |
| Must | PDF ingestion with job states + retry | J1 and J6 pass; failed jobs resume from the failed stage | v0.2 |
| Must | Multi-turn Q&A with evidence highlighting | J2 passes; 100 % of displayed citations valid | v0.2 |
| Must | Answerability gate / refusal | J3 passes; refusal accuracy measured on the ≥ 10-query set | v0.2 |
| Must | Auth + per-user access control | Cross-user access attempts return 404/403 (integration test) | v0.2 |
| Must | Cross-paper comparison table + export | J4 passes for 12 comparison tasks | v1.0 |
| Must | Correct / flag / regenerate with answer versions | J5 passes; previous versions are retained | v1.0 |
| Should | Hybrid retrieval + reranker + ablations | Ablation table in the evaluation report | v1.0 |
| Should | Section summaries with citations | 10 sections manually checked for faithfulness | v1.0 |
| Should | Research dashboard | Coverage, source utilisation and saved insights visible per collection | v1.0 |
| Could | "Show me where it says that" mode | Finds supporting/contradicting passages for a pasted sentence | post-1.0 |
| Could | BibTeX export | Valid BibTeX for cited papers | post-1.0 |
| Won't (v1) | OCR, multilingual, live collaboration | — | roadmap |

---

## 11. Team responsibilities

Each member **owns** one subsystem end-to-end (design, code, tests, documentation), but PR reviews rotate so that every member reviews code in all three areas. Every member must be able to explain the full system at the presentation.

| Member | Primary ownership | Secondary / shared |
|---|---|---|
| **Akhil – Part 1: AI core** | QASPER loader with stable paper/section/paragraph/sentence IDs, chunking, BM25 + embedding indexes cached on disk, hybrid retrieval, follow-up rewriting, answer generator (shared answer format), citation validator, clarification logic, cited section summaries. *Proposed additions (gap list):* PDF ingestion and duplicate detection, cross-paper comparison extraction, regeneration with pinned evidence | Answer-format contract `docs/interfaces.md`; evidence-recall numbers for Part 3; error category `E-EXTRACT` / `E-RETRIEVE` |
| **Ashutosh – Part 2: Application** | FastAPI backend (papers, sessions, questions, sections, summaries, history), session store, web interface (paper selector, chat, evidence panel, section navigator, status badges, clarification buttons), failure handling (timeouts, rate limits, bad keys, malformed output, empty retrieval), `.env` configuration, setup README. *Proposed additions (gap list):* workspace and collections, per-user access control, upload status UI, correction/flag/regenerate UI, comparison table UI, dashboard and matrix export | `.gitignore` / `.env.example`; API smoke tests and clean-install test with Krishna |
| **Krishna – Part 3: Evaluation & quality** | Held-out split (fixed in week 2), metrics (answer token F1, yes/no accuracy, unanswerable P/R, evidence P/R/F1, latency, tokens), baselines (whole-paper, BM25-only), ablations, 100-answer citation audit with Cohen's κ, pytest suite and 20-question regression set, README test instructions, limitations, final report, demo script. *Proposed additions (gap list):* 40 manually checked questions, 12 comparison tasks, ≥ 10 refusal/misleading queries, 6 journey tests, usability review, error categories, cost log, CHANGELOG for v0.1/v0.2/v1.0 | Keeps `docs/proposal.md` current; error category `E-SYNTH` reporting; second labeler is another member |

**Shared by all:** writing and cross-checking the 40 held-out questions, 12 comparison tasks and refusal set (each member annotates one third, and another member verifies it); weekly `PROGRESS.md` entries recording each person's own contributions.

---

## 12. Risks and mitigations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| GROBID mis-parses sections or tables | Medium | High | PyMuPDF fallback, parser-quality badge, `E-EXTRACT` tracking, QASPER JSON path for evaluation independent of PDF parsing |
| LLM ignores the citation format / invents IDs | Medium | High | JSON schema output, closed-set passage IDs, validator + repair step, measured "attempted invalid citation" rate |
| NLI model too strict or lenient on paraphrases | Medium | Medium | Tune τ on validation; human spot-check of support precision; show the score instead of hiding borderline claims |
| API cost overrun | Low | Medium | Caching, hard budget cap, small model by default, B0 run on a subset if needed |
| API outage / rate limits during the demo | Medium | High | Retries with backoff, cached demo answers, provider fallback configured |
| Scope creep (too many features) | High | Medium | Prioritised backlog (MoSCoW); v0.2 must deliver J1–J3 before extras |
| Uneven contribution / single-person knowledge silos | Medium | High | Rotating reviews, ownership table, weekly PROGRESS entries per member, internal "explain-the-system" session before the presentation |
| Held-out data leakage into tuning | Low | High | Hash-committed frozen sets; tuning only on train/validation |
| Holiday period slows progress | High | Medium | v0.1 before the break; annotation is async-friendly work |

---

## 13. Roadmap beyond v1.0

OCR for scanned PDFs, automatic import from arXiv/Semantic Scholar, shared collections for supervisors, a browser extension for in-place questions while reading, multilingual papers, and active learning from user citation corrections to improve the reranker.

---

## 14. Repository structure (planned)

```
paperpilot/
├── README.md               # product overview, setup, demo, metrics, limitations
├── PROGRESS.md             # dated weekly log (who did what, experiments, links)
├── docs/
│   ├── proposal.md         # this document
│   ├── architecture.md     # diagrams, data flow
│   ├── evaluation_report.md
│   └── cost_log.md
├── backend/                # FastAPI app, pipeline, workers
├── frontend/               # React app
├── eval/                   # harness, metric scripts, frozen sets (our annotations only)
├── scripts/                # fetch_qasper.py, seed_demo.py
├── tests/                  # unit, integration, journeys/
├── docker-compose.yml
└── .env.example
```

## References

- Dasigi, P., Lo, K., Beltagy, I., Cohan, A., Smith, N. A., & Gardner, M. (2021). *A Dataset of Information-Seeking Questions and Answers Anchored in Research Papers.* NAACL-HLT 2021.
- QASPER dataset card: https://huggingface.co/datasets/allenai/qasper (CC BY 4.0).
- GROBID: https://github.com/kermitt2/grobid
