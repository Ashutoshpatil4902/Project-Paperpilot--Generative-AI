"""Opt-in paired prompt diagnostic. The default command only checks validation IDs."""

import argparse
import hashlib
import json
import os
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from ..app import errors
from ..app.answer_backend import validate_record
from ..app.schemas import Paper
from ..evaluation.metrics import from_answer_record
from ..evaluation.official_qasper_evaluator import normalize_answer
from .dataset import load_qasper
from .documents import from_qasper
from .generation import GENERATE, VERIFY, InvalidCitation, InvalidOutput, _context, generate
from .provider import LocalChat, RateLimitError
from .retrieval import Scope
from .retrieval.hybrid import Hybrid
from .retrieval.semantic import REVISION, load_encoder

RESULTS = Path(__file__).resolve().parents[3] / "results"
SEED = 17
PROMPTS = {
    "A": GENERATE,
    "B": GENERATE + """
For a question asking whether something is true, choose yes_no before extractive
when the supplied evidence explicitly confirms or contradicts the proposition.
Return Yes for confirmation and No for contradiction. Abstain if unclear.
These illustrative examples are not evidence. Use only the current input IDs and text.
Question: Did the trial use random assignment?
Evidence: s0 = The trial used random assignment.
{"answer_type":"yes_no","answer":"Yes","status":"supported","citations":[{"id":"s0","quote":"The trial used random assignment."}]}
Question: Did the trial use random assignment?
Evidence: s0 = The trial did not use random assignment.
{"answer_type":"yes_no","answer":"No","status":"supported","citations":[{"id":"s0","quote":"The trial did not use random assignment."}]}""",
}


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def select(rows):
    """Stable ordering across dataset row orders. Gold is used only for sampling/scoring."""
    eligible = {}
    seen = set()
    for i, row in enumerate(rows):
        qas = row["qas"]
        for j, (qid, group) in enumerate(zip(qas["question_id"], qas["answers"], strict=True)):
            if not isinstance(qid, str) or not qid.strip() or qid in seen:
                raise ValueError("Missing or repeated question ID")
            seen.add(qid)
            refs = group["answer"]
            if len(refs) < 2 or any(
                type(a.get("yes_no")) is not bool or a.get("unanswerable")
                or a.get("extractive_spans") or a.get("free_form_answer")
                for a in refs
            ):
                continue
            if len({a["yes_no"] for a in refs}) == 1:
                eligible[qid] = (i, j, refs[0]["yes_no"])
    ordered = sorted(eligible, key=lambda qid: digest([SEED, qid]))
    selected = {}
    for label in (True, False):
        group = [qid for qid in ordered if eligible[qid][2] == label]
        if len(group) < 10:
            raise ValueError("Insufficient unanimous validation labels")
        selected.update((qid, eligible[qid]) for qid in group[:10])
    return {qid: eligible[qid] for qid in ordered if qid in selected}


def manifest(sample):
    return {"split": "validation", "seed": SEED, "question_ids": list(sample),
            "labels_sha256": digest({key: value[2] for key, value in sample.items()})}


class Probe:
    """Observe parsed provider objects before Draft validation. Retain no free text."""

    def __init__(self, model, variant):
        self.model = model
        self.variant = variant
        self.stage = "retrieval"
        self.attempt = None
        self.polarity = None
        self.rejected = False

    def complete(self, instruction, data):
        if instruction == GENERATE:
            self.stage = "generation"
            raw = self.model.complete(PROMPTS[self.variant], data)
            if isinstance(raw, dict):
                answer = raw.get("answer")
                token = normalize_answer(answer) if isinstance(answer, str) else ""
                self.polarity = token if token in ("yes", "no") else None
                self.attempt = raw.get("answer_type") == "yes_no" or bool(self.polarity)
            return raw
        if instruction != VERIFY:
            raise ValueError("Unexpected generation stage")
        self.stage = "verification"
        result = self.model.complete(VERIFY, data)
        self.rejected = isinstance(result, dict) and result.get("verified") is False
        return result


def paired(doc, index, scope, model, qid, question, label, order=("A", "B")):
    spans, sentences = _context(doc, index, scope, question)
    fingerprint = digest([doc.document_version, [vars(loc) for loc in spans.values()], sentences])
    paper = Paper.model_validate(doc.to_paper())

    def frozen(*args):
        return spans.copy(), sentences.copy()

    expected = "yes" if label else "no"
    for variant in order:
        probe = Probe(model, variant)
        correct = abstained = False
        try:
            record = generate(doc, index, scope, question, probe, context=frozen)
            validate_record(record, doc.doc_id, paper)
            prediction = from_answer_record(dict(record, question_id=qid), doc.paragraph_lookup())
            abstained = record["status"] == "not_in_paper"
            correct = normalize_answer(prediction["predicted_answer"]) == expected
            outcome = "abstention" if abstained else "answered"
            if probe.rejected:
                outcome = "verification_rejection"
            elif not sentences:
                outcome = "empty_retrieval"
        except (InvalidOutput, errors.MalformedOutput):
            outcome = "parse_error"
        except (InvalidCitation, errors.InvalidCitation):
            outcome = "citation_rejection"
        except (TimeoutError, RateLimitError):
            outcome = "provider_error"
        yield dict(question_id=qid, variant=variant, context_sha256=fingerprint,
                   stage=probe.stage, raw_boolean_attempt=probe.attempt,
                   raw_correct=None if probe.polarity is None else probe.polarity == expected,
                   outcome=outcome, abstained=abstained, correct=correct)


def summarize(traces):
    summary = {}
    for variant in PROMPTS:
        items = [t for t in traces if t["variant"] == variant]
        if len(items) != 20 or len({t["question_id"] for t in items}) != 20:
            raise ValueError("Incomplete paired run")
        summary[variant] = {
            "outcomes": dict(Counter(t["outcome"] for t in items)),
            "attempts": sum(t["raw_boolean_attempt"] is True for t in items),
            "unobserved_drafts": sum(t["raw_boolean_attempt"] is None for t in items),
            "abstentions": sum(t["abstained"] for t in items),
            "accuracy": sum(t["correct"] for t in items) / len(items),
        }
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-local", action="store_true", help="Enable both local model arms")
    args = parser.parse_args()
    rows = load_qasper("validation")
    sample = select(rows)
    frozen = json.loads((RESULTS / "yesno_validation_ids.json").read_text())
    if manifest(sample) != frozen:
        raise ValueError("Validation IDs or labels differ from the frozen sample")
    if not args.run_local:
        print("Verified 10 Yes and 10 No validation IDs. No inference requested.")
        return
    reference = json.loads((RESULTS / "baseline_hybrid.json").read_text())
    if (os.getenv("LLM_MODEL") != reference["model"]
            or os.getenv("LLM_MODEL_VERSION") != reference["model_version"]):
        parser.error("Confirm the baseline LLM_MODEL and LLM_MODEL_VERSION before running")
    if hashlib.sha256((GENERATE + VERIFY).encode()).hexdigest()[:12] != reference["prompt_version"]:
        parser.error("Production prompt differs from the baseline")
    model = LocalChat(reference["model"], port=int(os.getenv("LLM_PORT", "11434")),
                      api_key=os.getenv("LLM_API_KEY", ""), timeout=reference["timeout_seconds"])
    encoder = load_encoder(offline=True)
    folder = RESULTS / "raw" / datetime.now(timezone.utc).strftime("yesno-%Y%m%dT%H%M%S%fZ")
    folder.mkdir(parents=True, exist_ok=False)
    metadata = dict(frozen, model=reference["model"], model_version=reference["model_version"],
                    temperature=0, encoder_revision=REVISION, dataset_fingerprint=rows._fingerprint,
                    timeout_seconds=reference["timeout_seconds"], retrieval="hybrid-paragraph-top5",
                    prompts={k: digest([v, VERIFY]) for k, v in PROMPTS.items()})
    (folder / "metadata.json").write_text(json.dumps(metadata, indent=2))
    traces = []
    with (folder / "trace.jsonl").open("x") as log:
        for n, (qid, (i, j, label)) in enumerate(sample.items()):
            row = rows[i]
            doc = from_qasper(row)
            scope = Scope("yesno-validation", doc.doc_id, doc.document_version)
            index = Hybrid(doc, scope=scope, encoder=encoder)
            order = ("B", "A") if n % 2 else ("A", "B")
            for trace in paired(doc, index, scope, model, qid, row["qas"]["question"][j], label, order):
                print(json.dumps(trace), file=log, flush=True)
                traces.append(trace)
    print(json.dumps(summarize(traces), indent=2))


if __name__ == "__main__":
    main()
