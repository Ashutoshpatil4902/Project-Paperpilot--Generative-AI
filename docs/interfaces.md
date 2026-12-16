# PaperPilot shared interfaces

**Draft for team review · 15 December 2026**

Baseline `00b1358` (PR #5). The examples use synthetic data. This document proposes a contract for Parts 1–3. The current application still uses mock answers. Changes to the shared format require review by all three contributors.

## Week 5 minimum

- Preserve paragraph IDs and zero-based sentence positions.
- Keep the current Paper and AnswerRecord payloads.
- Use `list_papers()`, `get_paper(doc_id)` and `answer(question, doc_id, history)` with the error mapping below.

Document versions, offsets and typed heading/caption evidence stay internal to Part 1 for now. Exposing them in the API, claim-level links and cost reporting are later integration work.

## 1. Document identity and representation

Part 1 owns conversion and source resolution. Part 2 presents available papers and validates responses. Part 3 scores predictions against the original dataset.

| Source in the AI Core | API representation | Rule |
|---|---|---|
| QASPER paper ID or assigned upload ID | `doc_id` | Preserve the original QASPER string. Assign uploads stable IDs in a separate namespace. |
| Section index and name | `sections[].name` | Keep source order and label. Add `section_id` for repeated names. |
| Passage ID | `paragraph_id` | Use `{doc_id}:s{section_index}:p{paragraph_index}`. |
| Passage text | `sentences[]` | Split once, in source order. Keep the unmodified source separately. |

Indexes start at zero. Skip blank paragraphs without renumbering later paragraphs. Never derive a paragraph ID from its position in a filtered list. Reject negative indexes, duplicate IDs and mismatched section arrays. Use the same representation for uploads and dataset papers. Preserve the original heading even when a display fallback is needed.

Current Paper payload

```json
{
  "doc_id": "demo-1",
  "title": "A small classification study",
  "abstract": "We compare two classifiers.",
  "sections": [
    {
      "name": "Methods",
      "paragraphs": [
        {
          "paragraph_id": "demo-1:s0:p2",
          "sentences": ["We used BERT.", "Training lasted ten epochs."]
        }
      ]
    }
  ]
}
```

The example skips two empty source paragraphs. A paper summary contains `doc_id`, `title` and `num_sections`. Pin each session and citation to an immutable document version. Record the source digest, parser version and splitter version with it. Retain prior versions for saved answers.

## 2. Sentence IDs and evidence locators

Use a single deterministic splitter in Part 1 for indexing, highlighting and evaluation. Store zero-based sentence positions within the original paragraph. The locator for the second sentence above is paragraph `demo-1:s0:p2` with `sentence_ids=[1]`. A chunk or search rank never replaces a source ID.

### Versioned source index

A source key is the tuple `(doc_id, document_version, source_id)`. Treat document IDs as opaque strings. Construct keys from recorded positions, never by splitting a user-supplied ID. Positions are zero-based, non-negative decimal integers without leading zeros. Preserve source order even for repeated headings or captions.

| Source type | Stable source ID within the version | Authoritative text |
|---|---|---|
| `heading` | `{doc_id}:s{i}` | Raw section heading at index i |
| `paragraph` | `{doc_id}:s{i}:p{j}` | Raw paragraph j of section i |
| Sentence within paragraph | `{doc_id}:s{i}:p{j}:t{k}` | Sentence k in the paragraph, exposed as integer k in `sentence_ids` |
| `caption` | `{doc_id}:f{n}` | Entry n in the document-wide ordered figure/table caption list |

The proposed source index stores a caption's kind (`figure`, `table` or `unknown`) and optional parent section when established by the source. Never infer a section from proximity alone. A caption does not establish facts found only in the image. Keep the QASPER annotation prefix `FLOAT SELECTED:` outside the source text. Preserve the original annotation separately for scoring. Never cite a synthetic fallback heading.

Assign an immutable version when ingesting a document. Reuse it for an identical source, extraction configuration and segmentation result. Create a new version on any change to the original content, parser, splitter, extracted text or offsets. A saved answer resolves against its pinned version even after reindexing. A missing version makes a citation unavailable. Never substitute the newest document. An unversioned legacy record remains readable, with its provenance marked unverified unless the original snapshot can be identified.

### Exact reconstruction

Store raw strings before stripping, whitespace normalization or Unicode conversion. Offsets count Unicode code points in that individual source string. The start is inclusive and the end exclusive. Sentence offsets are relative to the raw paragraph, including leading whitespace. Keep the source slice on the server so the browser does not confuse code points with UTF-16 positions.

The following synthetic source-index examples illustrate the proposed internal locators. The `raw` field here supplies test input. The resolver obtains it from trusted storage in production.

```json
[
  {"doc_id":"demo-1","document_version":"v1","source_type":"paragraph","source_id":"demo-1:s0:p2","section_id":"demo-1:s0","sentence_ids":[1],"char_start":14,"char_end":41,"raw":"We used BERT. Training lasted ten epochs.","quote":"Training lasted ten epochs."},
  {"doc_id":"demo-1","document_version":"v1","source_type":"heading","source_id":"demo-1:s0","section_id":"demo-1:s0","char_start":0,"char_end":7,"raw":"Methods","quote":"Methods"},
  {"doc_id":"demo-1","document_version":"v1","source_type":"caption","source_id":"demo-1:f0","caption_kind":"table","char_start":9,"char_end":17,"raw":"Table 1. Accuracy","quote":"Accuracy"}
]
```

1. Resolve the pinned version and source key. Check type, section identity and label. Reject unknown or duplicate IDs.
2. Require `0 <= char_start < char_end <= len(raw)` and a nonblank slice. Require exact equality between `raw[char_start:char_end]` and the displayed quotation. A quotation can be a partial sentence.
3. For paragraph evidence, require sorted, unique, consecutive sentence positions. They must equal the sentences intersecting the span, with both endpoints inside the first and last selected sentences. Use separate items for disconnected spans. Captions and headings use source offsets directly without paragraph or sentence IDs.
4. For legacy paragraph records without offsets, match only inside the selected sentences. Whitespace normalization may locate candidates, but only a unique match mapped back to raw text can acquire a verified locator. Preserve ambiguous records as unverified. Reject unsupported locators in new responses.
5. Verify the claim separately. A matching quotation establishes provenance alone.

In the example, sentence 0 with the quotation from sentence 1 must fail. Today's API checks membership across the whole paragraph and would accept it.

### Compatibility boundary

The current API accepts only paragraph evidence with `section`, `paragraph_id`, `sentence_ids` and `quote`. For a paragraph, project `source_id` to `paragraph_id`. Keep version, offsets and typed evidence in a separate record linked to the answer version and evidence position until the shared schema explicitly supports them. Pydantic currently discards unknown fields on serialization. Never fabricate paragraph IDs or silently drop a claim's only citation. If a claim depends on a heading or caption, withhold that claim from the current API. Report unsupported evidence coverage separately. Introduce typed API variants only after reader, validator and evaluator support is agreed.

## 3. AnswerRecord

Current wire example

```json
{
  "question_id": "user-demo-1",
  "doc_id": "demo-1",
  "answer": "Training lasted ten epochs.",
  "answer_type": "extractive",
  "status": "supported",
  "evidence": [
    {
      "section": "Methods",
      "paragraph_id": "demo-1:s0:p2",
      "sentence_ids": [1],
      "quote": "Training lasted ten epochs."
    }
  ],
  "clarifications": []
}
```

| Field | Contract for new responses |
|---|---|
| `question_id`, `doc_id` | Nonempty strings. Use the requested document and a unique interactive question ID. |
| `answer_type` | `extractive`, `abstractive`, `yes_no` or `unanswerable`. |
| `status` | `supported` for direct support, `inferred` for a labelled inference, `not_in_paper` for insufficient evidence. |
| `answer` | Nonblank text. For yes/no use exactly `Yes` or `No`. Keep explanations separate. |
| `evidence` | Require validated evidence for supported and inferred responses. Every factual claim must resolve to its evidence. |
| `clarifications` | Suggested questions on refusal. Pair `not_in_paper` with `unanswerable` and empty evidence. |

Proposed optional fields include `explanation`, `claims[]` with text, support status and zero-based evidence indexes, `model`, `prompt_version`, `retrieval_strategy`, `latency_ms`, `tokens_in`, `tokens_out` and `cost_usd`. Omit unknown measurements. Record model pricing and whether cost is estimated in the run manifest. Update Pydantic and round-trip tests before relying on these fields. Preserve existing saved turns. Use separate comparison records containing per-document claims.

## 4. Backend boundary

Keep the existing AnswerBackend protocol and mock mode. The proposed real adapter target is `paperpilot.core.service`. The current default import `paperpilot_core` needs changing when the service exists.

| Synchronous call | Result |
|---|---|
| `list_papers()` | A list of available papers in summary form. |
| `get_paper(doc_id)` | A Paper mapping, or None / KeyError for unknown papers. |
| `answer(question, doc_id, history)` | An AnswerRecord mapping for this paper. History is an ordered list of question and serialized answer mappings. |

Part 2 scopes the service to available papers before lookup. Pass prior accepted turns only, in order, within the same document version. Bound history and selected evidence by the context budget. Validate schema and provenance before persisting a turn. Retry must preserve previous successful answers and avoid concurrent duplicate requests.

Follow the error mapping in [Part 2 application](part2-application.md). Unknown paper → 404, malformed output → 502, rate limit → 429, provider authentication failure → 503, timeout → 504, unexpected failure → 500. Use a provider deadline below the API deadline including retries. The default API timeout is 60 seconds. A failed provider call is an error, never a factual refusal.

The core returns ordinary Python mappings. A successful response must round-trip through the current Pydantic models. The adapter passes history as a list of `{"question": str, "answer": AnswerRecord}` mappings without session metadata. First turns receive an empty list. A missing document may return None from `get_paper` or raise KeyError from either lookup or answering. Reserve lookup exceptions for absent documents. Do not mask an internal indexing error as a missing paper.

The API error envelope is `{"error":{"code":str,"message":str,"retryable":bool}}`. Current retryable errors are `llm_timeout`, `rate_limited`, `malformed_output` and `invalid_citation`. Non-retryable errors include `invalid_request` (400), `not_found`, `empty_retrieval` (422), `auth_failed`, `backend_unavailable` and `internal_error`. Apply a total client budget, for example 45 seconds within a 60-second API timeout. Reduce it with the API setting. The API cannot cancel work already running in its thread pool.

## 5. Evaluation boundary and acceptance

Part 3 assigns the original QASPER question ID to an evaluation copy. Convert via `from_answer_record` and `paragraph_lookup` in PR #2. Keep the original raw paragraph for official scoring even if the UI shows one sentence. Map refusals to `Unanswerable` with no evidence. Count unknown IDs and exclude them from evidence credit. Record failed or missing predictions. Use the same splitter for sentence metrics when gold spans permit alignment.

| AnswerRecord type | Official reference type | Prediction text |
|---|---|---|
| `extractive` | `extractive` | Selected answer text |
| `abstractive` | `abstractive` | Generated answer text |
| `yes_no` | `boolean` | Exactly `Yes` or `No` |
| `unanswerable` | `none` | `Unanswerable` with an empty evidence list |

The official evaluator derives type from the gold annotation. Never use a gold label to select the model response. Join predictions by original question ID, rejecting duplicate or missing assignments. Retain the interactive ID separately. The current converter deduplicates raw paragraphs and copies status, latency and token counts when present. Keep model and prompt versions in the run manifest. It cannot score typed heading or caption locators directly.

Use the Part 1 loader and development papers for tuning. Keep the held-out and regression manifests and official evaluator unchanged. Exclude uploads from QASPER runs.

Before switching to the real backend, verify these cases together.

- A paper with empty paragraphs and repeated headings round-trips through extraction, the API, the reader and evaluation with stable locators.
- A wrong sentence, empty quote, stale version or cross-document reference is rejected before saving.
- A supported answer, inference, yes/no answer and refusal survive serialization and convert to expected predictions.
- A follow-up uses the intended session. Timeout, invalid output and retry leave no partial turn.
- The mock backend still works. A deliberately missing module returns the existing availability error. A real service can list, open and answer against a synthetic paper offline.

Part 1 uses the heuristic splitter `punctuation-v3`. It keeps numbered references such as `no. 3` and `Figs. S1–S3` together and treats `etc.` before a lowercase word as a continuation. Ambiguous capitalization and numbers starting a new sentence can still produce incorrect boundaries. Retain the original version for saved evidence. Storage of source versions and the rollout of typed heading and caption evidence remain open.

## 6. Offline verification

Run `python -m pytest -q -rs tests/integration/test_interfaces.py` from the repository root. The first two tests check the documented examples and exercise FastAPI with an injected service. The third uses synthetic annotations to compare Part 3 predictions and official reference types. It skips when the evaluation package from PR #2 is absent. No dataset download, held-out labels or model credentials are needed. Passing examples do not establish that production segmentation, version storage or typed citation resolution exists.
