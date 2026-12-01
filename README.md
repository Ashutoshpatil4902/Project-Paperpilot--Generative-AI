# PaperPilot — Evidence-Aware Research Paper Explorer

PaperPilot answers questions about a research paper and shows the exact sentences each answer
relies on. Every answer is marked **Supported**, **Inferred** or **Not in paper**. When the paper
does not answer a question, PaperPilot says so and asks a clarifying question instead of guessing.

> Status: week 1 — repository setup and planning. See [PROGRESS.md](PROGRESS.md).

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
cp .env.example .env               # fill in keys; .env is never committed
```

Run and test instructions are added as each part lands.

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
