# Citation audit procedure (Part 3)

**Goal:** measure how often PaperPilot's answers are *not* supported by the passages they cite (the unsupported-answer rate), and show that the judgement is reliable by having two people label independently (Team Guide §6 Part 3, §8.2).

**When:** week 10, on the results of the full held-out run. Coordinator: Krishna. Second labeller: another member, agreed at the sync.

## 1. Sampling

- Input: the answer records of the full PaperPilot run on `heldout` (shared answer format, JSON lines).
- Only answers that cite evidence can be audited. `not_in_paper` answers and answers without evidence are excluded, and their number is reported.
- 100 answers are drawn at random with seed 2026. The draw does not depend on file order, so anyone can reproduce it:

```bash
python scripts/citation_audit.py sample --answers results/heldout_run.jsonl --out results/audit
```

This writes two identical sheets, `audit_labeller_A.csv` and `audit_labeller_B.csv`, with an empty `label` column.

## 2. Labelling rules

Each labeller works **alone**, without discussing items or looking at the other sheet, and opens each cited paragraph in the paper (IDs `paperid:sX:pY`).

| Label | Use when |
|---|---|
| `supported` | Every factual claim in the answer is stated in, or follows directly from, the cited passages. For `inferred` answers: the conclusion follows from the combined cited passages without outside knowledge. |
| `unsupported` | At least one factual claim is missing from the cited passages, contradicts them, or needs outside knowledge; or a quote is not in the cited paragraph. |

Rules of thumb:
- Judge **support only**, not whether the answer is complete or well written.
- Whether the answer matches the gold QASPER answer does not matter here; that is measured by answer F1.
- If unsure, choose `unsupported` and write the reason in `notes`.

## 3. Scoring

```bash
python scripts/citation_audit.py score --a results/audit/audit_labeller_A.csv \
    --b results/audit/audit_labeller_B.csv --out results/audit/audit_summary.json
```

Reported:
- unsupported-answer rate for each labeller;
- observed agreement and **Cohen's kappa** = (p_o − p_e) / (1 − p_e), where p_o is the share of items both labelled the same and p_e the agreement expected by chance from each labeller's label frequencies. Kappa is reported as undefined if both labellers used only one label;
- the list of disagreements.

Interpretation (Landis & Koch): 0.41–0.60 moderate, 0.61–0.80 substantial, above 0.80 almost perfect.

## 4. Resolving disagreements

After both sheets are complete, the labellers discuss each disagreement and agree a final label, without changing their original sheets. The final unsupported-answer rate uses the agreed labels; kappa is always computed on the **original independent** labels. Both sheets, the agreed labels and the summary are kept in `results/audit/` and reviewed by one other member (Team Guide "done when").
