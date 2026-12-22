# Paired Yes/No prompt diagnostic

From the repository root in the project environment, verify the sample without inference.

```sh
HF_HUB_OFFLINE=1 PYTHONPATH=src python -m paperpilot.core.yesno_experiment
```

The [manifest](../results/yesno_validation_ids.json) fixes 20 validation question IDs.
Rank by the SHA-256 digest of JSON-encoded [seed, question ID] with seed 17.
Select the first ten of each polarity among questions with at least two unanimous
boolean annotations and no mixed answer types. Check the ID order and label digest
before running. The generator receives no labels. This balanced diagnostic sample
cannot estimate accuracy across all 129 questions.

## Optional local run

Only after approval, use a trusted loopback Chat Completions server matching
[the hybrid run](../results/baseline_hybrid.json). Set LLM_MODEL and LLM_MODEL_VERSION
to the corresponding model and model_version values. Confirm the weights and
server settings independently. The version string is a local declaration.
LLM_PORT defaults to 11434. Disable server logging and external forwarding.
Append `--run-local` to the command above to run both arms.

A uses GENERATE unchanged. B adds matched positive and negative examples.
Each question uses one frozen hybrid top-five paragraph context, identical
sentence IDs and quotes, temperature zero, the same provider, verifier, timeout
and citation checks. The first arm alternates by question. Each arm makes one
draft request and at most one verification request per question with evidence.

## Reading the trace

Each run creates a new ignored results/raw/yesno-* folder. Metadata and trace.jsonl
contain IDs, hashes, settings and diagnostic flags only. The boolean-attempt flag
checks the decoded draft before schema validation for a yes_no type or normalized
Yes/No text. Null means no observable draft. Raw correctness is defined only for
recognizable polarity. Parse errors include schema failures. A failed support
check also counts as an abstention. Missing citations cause a refusal, while
incorrect citations are rejected. Compare the same IDs across arms and inspect
whether correct drafts were lost in validation. Final accuracy uses the existing
Part 3 normalization and all 20 questions per arm, including failures as zero.
Authentication or server availability errors stop the experiment. Discard partial
runs from comparisons.
