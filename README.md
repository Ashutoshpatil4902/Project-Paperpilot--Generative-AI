# PaperPilot — Evidence-Aware Research Paper Explorer

PaperPilot answers questions about a research paper and shows the exact sentences each answer
relies on. Every answer is marked **Supported**, **Inferred** or **Not in paper**. When the paper
does not answer a question, PaperPilot says so and asks a clarifying question instead of guessing.

> Status: week 3 — backend API and web interface running with mock answers (Part 2). See [PROGRESS.md](PROGRESS.md).

## Team

| Part | Owner | Scope |
|---|---|---|
| 1. AI core | Akhil | Data loading, retrieval, answer generation, citation validation |
| 2. Application | Ashutosh | Backend API, sessions, web interface, failure handling |
| 3. Evaluation and quality | Krishna | Held-out evaluation, baselines, tests, documentation |

## Repository structure

```
.
├── .github/                 Pull request template
├── data/                    Local QASPER copy (git-ignored, never committed)
├── docs/                    Proposal, interface contract, per-part plans
├── frontend/                Web interface (Part 2)
├── scripts/                 Command-line entry points (download, index, evaluate)
├── src/paperpilot/
│   ├── core/                Part 1: loader, retrieval, answering, citation validation
│   ├── app/                 Part 2: API, sessions, failure handling
│   └── evaluation/          Part 3: metrics, baselines, ablations, citation audit
├── tests/                   pytest suite
├── .env.example             Required environment variables (copy to .env)
├── PROGRESS.md              Dated weekly progress record
├── pyproject.toml           Package and pytest configuration
└── requirements.txt         Python dependencies
```

## Getting started

Requires Python 3.11 or newer.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pip install -e .                   # makes `paperpilot` importable for scripts/
pip install -e .                   # makes `paperpilot` importable
cp .env.example .env               # fill in keys; .env is never committed
```

## Running the app (Part 2)

```bash
uvicorn paperpilot.app.main:app --app-dir src --reload
```

Open <http://127.0.0.1:8000> for the web interface; API documentation is at
<http://127.0.0.1:8000/docs>. `ANSWER_BACKEND` in `.env` chooses where answers come from:

- `mock` (default): two small made-up papers in the shared answer format. No data or model
  needed. To demonstrate failure handling, set `MOCK_FAIL` to `timeout`, `rate_limit`, `auth`
  or `malformed`.
- `core`: Part 1's AI core (hybrid search and citation-checked answers) on the papers in
  `CORE_PAPER_IDS` (QASPER IDs separated by commas, in the order shown), or else the first
  `CORE_PAPERS` papers, from the `CORE_SPLIT` QASPER split (`validation` or `train`; the held-out `test`
  split is refused). `CORE_MODEL=sentence` uses deterministic sentence selection and needs no
  LLM; `CORE_MODEL=local` uses the local model set by `LLM_MODEL` and `LLM_PORT`. The QASPER
  data and the encoder must be downloaded first (see `docs/end-to-end-integration.md`). Use a
  single worker, and keep `--reload` off. If the core cannot start (for example a listed paper
  is not in the split), the server still runs, `/api/health` reports `unavailable` and every
  request returns `backend_unavailable` (503). The reason is in the server log.

```bash
ANSWER_BACKEND=core CORE_PAPERS=5 HF_HUB_OFFLINE=1 uvicorn paperpilot.app.main:app --app-dir src
# or exactly these papers, for example the ones in the demo script
ANSWER_BACKEND=core CORE_PAPER_IDS=1605.06083,1704.06194,2002.01664 HF_HUB_OFFLINE=1 \
  uvicorn paperpilot.app.main:app --app-dir src
```

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Server status and active answer backend |
| GET | `/api/papers` | List papers |
| GET | `/api/papers/{doc_id}` | Full paper: sections, paragraphs, sentences |
| GET | `/api/papers/{doc_id}/sections` | Section names |
| POST | `/api/sessions` | Start a session `{"doc_id": ...}` |
| GET | `/api/sessions/{session_id}` | Session with every question and answer record |
| POST | `/api/sessions/{session_id}/questions` | Ask `{"question": ...}`; returns an answer record |

Every error has the shape `{"error": {"code", "message", "retryable"}}`:
`invalid_request` (400), `not_found` (404), `rate_limited` (429), `malformed_output` and `invalid_citation` (502),
`auth_failed` / `backend_unavailable` (503), `llm_timeout` (504).

`invalid_citation` means an answer cited a paragraph, section or sentence that is not in the paper,
or quoted text that is not in the cited sentences. The answer is not saved.

## Running the tests

```bash
pytest -q
```

## Dataset

[QASPER](https://huggingface.co/datasets/allenai/qasper) (CC BY 4.0): NLP papers with questions,
answers and labelled evidence. Paper text keeps its own copyright, so the dataset is never copied
into this repository.

## Workflow

- `main` is protected; changes arrive by pull request reviewed by a member from another part.
- Branches: `part1/<topic>`, `part2/<topic>`, `part3/<topic>`.
- Commit messages start with the part, for example `part2: add session store`.
- Every member adds a dated entry to [PROGRESS.md](PROGRESS.md) each week.
- Never commit `.env`, API keys, the `data/` folder, dataset copies or index files.
