# Yes/No evidence and failure analysis

From the repository root with the validation dataset and Model2Vec weights cached, run
`HF_HUB_OFFLINE=1 PYTHONPATH=src python -m paperpilot.core.evidence_failure_analysis`.
This rebuilds 20 hybrid contexts locally without generation. The command replaces
`questions.csv` and `report.json` in `results/raw/yesno-analysis/`. Use `--out`
to select a separate directory for each run.

To import the [paired experiment](yesno-experiment.md), add
`--trace results/raw/yesno-RUN/trace.jsonl` using the actual run directory.
Repeat the flag only for disjoint parts of the same run. Check the original
metadata for model and prompt versions before combining files. Duplicate keys,
unrecognized IDs, and mismatched context hashes stop the import. Aggregate
scores and ordinary prediction logs cannot identify the failed stage.

Coverage counts questions once. The reports contain one row per question and
variant. Boolean annotations are pooled. A paragraph matches by complete text
with whitespace collapsed. A hit means at least one sentence from a matching
paragraph reached the prompt. It does not establish that the answer was present.
Without paragraph annotations this comparison is inapplicable. Unmapped
non-caption evidence is unknown. Unannotated questions may still be answerable.

Outcomes count observed traces by variant. A decoded nonboolean draft can
also fail citation checks, so do not sum these flags. A rejection is scored
as a miss but delivers no answer. Missing traces or unobserved draft flags
stay unknown. Coverage alone cannot attribute a generation failure.
