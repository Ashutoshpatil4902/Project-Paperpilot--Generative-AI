"""Offline checks of the compared systems, the token meter and the paired comparison."""

import importlib.util
import io
import json
from pathlib import Path

import httpx
import numpy as np
import pytest

from paperpilot.core.baseline import SentenceBaseline
from paperpilot.core.documents import from_qasper
from paperpilot.core.provider import LocalChat
from paperpilot.evaluation.baselines import SYSTEMS, ContextExceeded, Meter, make_service


def load_script(name):
    path = Path(__file__).resolve().parents[2] / "scripts" / f"{name}.py"
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# More paragraphs than the top five retrieved ones.
PARAGRAPHS = [f"Filler text number {i} about nothing. It continues here." for i in range(9)]
TARGET = "The corpus contains ninety annotated dialogues."


def paper():
    answer = {"unanswerable": False, "extractive_spans": [TARGET], "yes_no": None,
              "free_form_answer": "", "evidence": [TARGET], "highlighted_evidence": [TARGET]}
    return {"id": "p", "title": "", "abstract": "",
            "full_text": {"section_name": ["A", "B"], "paragraphs": [PARAGRAPHS, [TARGET]]},
            "figures_and_tables": {"caption": ["Never citable."], "file": [""]},
            "qas": {"question_id": ["q1"],
                    "question": ["How many annotated dialogues does the corpus contain?"],
                    "answers": [{"answer": [answer]}]}}


class Encoder:
    def encode(self, texts):
        return np.ones((len(texts), 2))


class NoEncoder:
    def encode(self, texts):
        raise AssertionError("This baseline must not use embeddings")


class Recorder(SentenceBaseline):
    def __init__(self):
        self.prompts = []

    def complete(self, instruction, data):
        self.prompts.append((instruction, data))
        return super().complete(instruction, data)


def test_systems_differ_only_in_the_supplied_sentences():
    doc, seen = from_qasper(paper()), {}
    for system in SYSTEMS:
        model = Recorder()
        encoder = Encoder() if system == "hybrid" else NoEncoder()
        service = make_service(system, doc, encoder=encoder, model=model)
        record = service.answer("How many annotated dialogues does the corpus contain?", "p", [])
        assert record["answer"] == TARGET and record["evidence"][0]["paragraph_id"] == "p:s1:p0"
        seen[system] = model.prompts
    assert len({prompts[0][0] for prompts in seen.values()}) == 1
    assert len(seen["bm25"][0][1]["sentences"]) < 19
    assert list(seen["whole-paper"][0][1]["sentences"].values()) == [
        text for p in PARAGRAPHS for text in (p[:-19], p[-18:])] + [TARGET]


def server(status, body):
    return LocalChat("m", transport=Meter(httpx.MockTransport(
        lambda request: httpx.Response(status, json=body))))


def test_meter_adds_up_calls_until_reset():
    model = server(200, {"choices": [{"finish_reason": "stop", "message": {"content": "{}"}}],
                         "usage": {"prompt_tokens": 7, "completion_tokens": 2}})
    meter = model._transport
    model.complete("", {}), model.complete("", {})
    assert (meter.tokens_in, meter.tokens_out) == (14, 4)
    meter.reset()
    assert (meter.tokens_in, meter.tokens_out) == (0, 0)


def test_oversized_prompt_is_logged_with_its_cost_and_does_not_stop_the_run():
    model = server(400, {"error": {"type": "exceed_context_size_error", "message": "too long"}})
    with pytest.raises(ContextExceeded):
        model.complete("", {})
    failed = io.StringIO()
    _, predictions, failures = load_script("evaluate_generation").run(
        [paper()], model, Encoder(), io.StringIO(), failed, None, "whole-paper", model._transport)
    logged = json.loads(failed.getvalue())
    assert not predictions and failures == {"context_exceeded": 1}
    assert logged["question_id"] == "q1" and logged["tokens_in"] == 0 and "latency_ms" in logged


def test_paired_difference_counts_missing_predictions_as_zero():
    script = load_script("compare_systems")
    gold = {"p": script.to_official_gold([paper()])["p"]}
    right = {"question_id": "q1", "predicted_answer": TARGET, "predicted_evidence": [TARGET]}
    a, b = script.question_scores(gold, [right]), script.question_scores(gold, [])
    assert a == {"p": [(1.0, 1.0)]} and b == {"p": [(0.0, 0.0)]}
    assert script.paired_difference(a, b, 0, 100, 1) == {"difference": 1.0, "ci95": [1.0, 1.0]}
    assert script.paired_difference(a, a, 1, 100, 1)["difference"] == 0


def test_questions_outside_the_sample_are_not_scored_as_zero():
    script = load_script("compare_systems")
    asked, never = paper(), dict(paper(), id="other")
    never["qas"] = dict(never["qas"], question_id=["q2"])
    gold = script.to_official_gold([asked, never])
    right = {"question_id": "q1", "predicted_answer": TARGET, "predicted_evidence": [TARGET]}
    diluted = [script.question_scores(gold, p) for p in ([right], [])]
    sampled = [script.question_scores(gold, p, {"q1"}) for p in ([right], [])]
    assert script.paired_difference(*diluted, 0, 100, 1)["difference"] == 0.5
    assert script.paired_difference(*sampled, 0, 100, 1)["difference"] == 1.0
    assert sampled[1] == {"p": [(0.0, 0.0)]}  # Asked but missing still counts.
