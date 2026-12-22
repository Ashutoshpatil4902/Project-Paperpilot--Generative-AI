# Part 2 — Application (owner: Ashutosh)

Purpose: turn Part 1's answer module into a product a student can use, and handle what happens
when things go wrong.

## Requirements covered by Part 2

Mapped from the course specification for PaperPilot (sections 2–3) and the team guide (section 3).

| Requirement | Part 2 work |
|---|---|
| F2 Semantic passage search and section navigation | Section navigator; section text view with highlighted evidence |
| F3 Multi-turn questions | Sessions keep the paper and question history; history is passed to Part 1 |
| F4 Evidence spans for each factual response | Evidence panel; quotes highlighted in the section text |
| F6 Unsupported questions and clarification | "Not in paper" status; clarifying questions shown as buttons |
| N3 Reproducible session state | One JSON file per session, written atomically |
| N4 Distinguish inference from quotation | Supported / Inferred / Not in paper badges; answers without evidence are refused |

## Gaps found when checking the specification against the team guide

1. **Paper upload.** The specification says *"A postgraduate student uploads a paper"*; the team
   guide only covers papers already in QASPER. Proposal: Part 2 adds an upload endpoint and
   button (PDF or text); Part 1's loader converts it into the same document model; uploaded papers
   are labelled and excluded from the QASPER evaluation. To be agreed in the weekly sync.
2. **Proposal contents.** The specification requires `docs/proposal.md` to include an
   architecture diagram and a dataset access/licence review. Raised with Krishna.

## Planned design

- **Backend:** FastAPI. Endpoints: list papers, get paper, list sections, create session, get
  session, ask a question, request a section summary.
- **Answer boundary:** the API calls an `AnswerBackend`. A mock backend returns fixed records in the
  shared format until Part 1's module is ready; then `ANSWER_BACKEND=core` switches to it.
- **Validation:** every answer record is validated against the shared format before it is saved
  or shown. Malformed output is never displayed as an answer.
- **Errors:** one JSON shape `{"error": {"code", "message", "retryable"}}` for timeouts, rate limits,
  invalid API keys, malformed output, empty retrieval and bad input.
- **Frontend:** plain HTML/CSS/JavaScript served by the backend; no build step.

## Deliverables by week

| Week | Deliverable |
|---|---|
| 1 | Repository structure, `.gitignore`, `.env.example`, dependencies, Part 2 plan |
| 2 | API and interface running with mock answers in the shared format (backend done 2 Dec; interface done 9 Dec) |
| 5 | Paper selection and questions connected to Part 1's first real output (done 17 Dec: `ANSWER_BACKEND=core`) |
| 7 | Evidence panel; sessions with follow-up questions; failure messages |
| 8 | Section navigator and summary view |
| 9 | *Extension (not required by the spec):* application metrics: API latency (p50/p95), failure-injection recovery |
| 11 | Feature freeze; bug fixes only; clean-install test with Krishna |

## Done when (team guide)

A new user can install the app, select a paper, ask five questions in one session (including at
least two follow-ups), see evidence for each answer, and recover from a deliberately broken API key
without the app crashing.

## Open questions for the team

1. Function names exposed by Part 1's module (proposed: `answer(question, doc_id, history)`,
   `list_papers()`, `get_paper(doc_id)`).
2. Add an optional `clarifications` list (suggested questions) to the shared answer format?
3. Paper upload (gap 1 above).

## Proposed contract with Part 1 (for `docs/interfaces.md`)

From the review of PR #6. To agree with Akhil and copy into `docs/interfaces.md`:

1. **Function names:** `list_papers()`, `get_paper(doc_id)` and `answer(question, doc_id, history)`.
2. **Unknown paper:** `get_paper` returns `None` or raises `KeyError`; the API turns both into 404.
3. **Errors:** Part 1 does not need to import Part 2's error classes. The API translates
   `KeyError`/`LookupError` → 404, `TimeoutError` or SDK classes named `*Timeout*` → 504,
   `*RateLimit*` → 429, `*Authentication*` / `*PermissionDenied*` / `*Unauthorized*` → 503,
   `pydantic.ValidationError` → 502. Anything else is a 500 `internal_error`.
4. **Timeouts:** the API stops waiting after `ANSWER_TIMEOUT_SECONDS` (default 60), but it cannot
   cancel the running call. Part 1's LLM client must set its own HTTP timeout shorter than this
   (for example 45 s), so an abandoned call does not keep using tokens.
5. **Citations:** the API checks every evidence item against the paper before showing it:
   the paragraph exists, the section label matches, sentence ids are in range and the quote is
   exact text from that paragraph. Part 1's citation validator should already guarantee this; the
   API check is a second safety net (N4).
6. **Running the app:** use a single server worker; the session store's lock is per process.
