# Local AI Core demo

From the repository root with the project environment active, the [pinned encoder](semantic.md)
and QASPER validation split cached, run a single worker.

```sh
HF_HUB_OFFLINE=1 PYTHONPATH=src python -m uvicorn paperpilot.core.bootstrap:create_demo --factory --host 127.0.0.1 --port 8017 --no-access-log
```

Open [the demo](http://127.0.0.1:8017/). Select **Training trials (synthetic example)** and ask
“How many training trials did the team run?” Inspect the Methods citation for
“The research team ran ten training trials.” The other three papers come from validation.
The demo uses deterministic sentence selection even if provider credentials exist.
Word overlap cannot establish factual support. No LLM is required.

## Integration boundary

`paperpilot.core.bootstrap.build_app` accepts an authorized collection of immutable
documents and a trusted workspace ID. Combine `development_papers("train", 3)` or
validation papers with documents produced by `from_upload` from already parsed
sections, source bytes, a stable upload ID and parser version. No PDF parsing or
upload endpoint is included. Pass a model explicitly to opt into another provider.

The factory injects `CoreBackend(module=service)` into Part 2. Existing app defaults
stay unchanged. Only the encoder is shared across workspaces. Hybrid search uses
paragraphs and generation checks exact cited sentences before the API validates
and saves the turn. History is excluded from generation until individual turns
carry trusted version pins.

The session directory is scoped by a hash of the workspace and sorted document
ID/version pairs. Reopening the same collection restores sessions. Changing even
one paper isolates the previous collection's sessions without deleting them.
This is a local demo with no user authentication. Use non-sensitive inputs.

Part 3 evaluation uses a copy of the answer with the original QASPER question ID
and raw paragraph lookup. Interactive IDs stay unchanged. See
[the evaluation instructions](answer-generation.md). Uploads are excluded.
