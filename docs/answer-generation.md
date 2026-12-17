# Evidence-grounded answers

Construct one service per trusted workspace and set of pinned document versions.
Part 2 can inject this instance without changing the existing mock default.

```python
from paperpilot.app.answer_backend import CoreBackend
from paperpilot.core.provider import LocalChat
from paperpilot.core.retrieval.semantic import load_encoder
from paperpilot.core.service import AnswerService

service = AnswerService(documents, workspace_id=workspace_id,
                        encoder=load_encoder(), model=LocalChat.from_env())
backend = CoreBackend(module=service)
record = backend.answer(question, doc_id, [])
```

The existing automatic core import still expects `paperpilot_core`. This example uses explicit
injection. Only supply authorized documents. Changing the workspace or versions requires a
new service. [Follow-ups](end-to-end-integration.md#follow-ups) use a short topic
from the current service's verified sources. The transcript stays out of the prompt.

## Local generation

Use an already running trusted local Chat Completions server with JSON mode. Set
`LLM_MODEL` and optionally `LLM_PORT` (default 11434) and a dedicated local `LLM_API_KEY`
in the process environment. Never commit credentials. Requests go to IPv4 loopback
with proxies and redirects disabled. The server sees the question and selected text,
which can contain personal data. Disable server logging and external forwarding.
No paper IDs, workspace IDs or history are sent. Other providers can implement
`Model.complete(instruction, data)`. The HTTP timeout applies per network operation.
Part 2 enforces its own overall timeout.

Hybrid search selects five paragraphs. Only complete sentences inside validated spans
enter the prompt, up to 60 sentences, 2,000 characters each and 12,000 total.
The model must cite request-local sentence IDs and copy entire sentences verbatim.
The core derives the actual paragraph IDs, sentence positions and quotes from the pinned
document. Malformed results and invalid citations raise API errors. Insufficient
evidence, a missing extractive span or a failed support check triggers abstention.
A second call checks the short answer against cited text alone. The same model can
make correlated errors. Exact quotation checks cannot prove entailment.

## Development evaluation

With PR #2's evaluation modules available, run
`HF_HUB_OFFLINE=1 PYTHONPATH=src python scripts/evaluate_generation.py --split validation`.
The only other split allowed is train. Add `--local-llm` to explicitly use a configured
local model. Predictions use a copy with the original QASPER question ID.
Only aggregate results are printed. Predictions are saved one by one to a new file in
`results/raw/`, or to the path given with `--predictions`. They contain paper text, so
never commit them. Rejected output, invalid citations, timeouts and rate limits are listed
by question ID in a matching `.failures.jsonl` file. They score zero as missing predictions
and are counted in `failed_questions`. An unavailable provider or a rejected key stops the
run. Saved predictions can be scored with `scripts/evaluate_predictions.py`.

Use `--limit 50` for a first trial of a new model. It scores a random sample of questions
that stays the same for a given `--seed` (default 17). Report sample scores as a trial only.
Score a limited run from its own output, because `evaluate_predictions.py` counts every
question outside the sample as missing.

The [offline baseline](../results/generation_sentence_baseline.json) selects the sentence
with the most distinct question tokens longer than three characters, requiring two
matches. Scientific names count as words, and "What method did they use?" selects a
sentence that names a method. Its second check tests copying only. It cannot generate yes/no answers or
paraphrases. All 1,005 validation questions were scored using PR #2 at c2dd9ad.
There were 728 sentence selections and 277 abstentions. Answer F1 was 0.1351,
evidence F1 was 0.1970 and yes/no accuracy was zero. No predictions were missing
and no unknown citations were dropped. These results establish a diagnostic baseline.
Live model quality remains unmeasured.
