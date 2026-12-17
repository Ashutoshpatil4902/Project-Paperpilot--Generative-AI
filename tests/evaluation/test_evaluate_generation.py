"""Offline checks that one bad reply cannot discard an evaluation run."""

import importlib.util
import io
import json
from pathlib import Path

import numpy as np
import pytest

from paperpilot.app import errors
from paperpilot.core.provider import AuthenticationError, ProviderUnavailable, RateLimitError
from paperpilot.evaluation.metrics import evaluate

PATH = Path(__file__).resolve().parents[2] / "scripts" / "evaluate_generation.py"
spec = importlib.util.spec_from_file_location("evaluate_generation", PATH)
script = importlib.util.module_from_spec(spec)
spec.loader.exec_module(script)

TEXT = "The model training used ten trials."


class Encoder:
    def encode(self, texts):
        return np.ones((len(texts), 2))


class FailsOnSecond(script.SentenceBaseline):
    def __init__(self, failure):
        self.failure = failure

    def complete(self, instruction, data):
        reply = super().complete(instruction, data)
        if "second" in data["question"]:
            if isinstance(self.failure, Exception):
                raise self.failure
            return self.failure(reply)
        return reply


def row():
    answer = {"unanswerable": False, "extractive_spans": [TEXT], "yes_no": None,
              "free_form_answer": "", "evidence": [TEXT], "highlighted_evidence": [TEXT]}
    ids = ["q1", "q2", "q3"]
    return {"id": "p", "title": "", "abstract": "",
            "full_text": {"section_name": ["Methods"], "paragraphs": [[TEXT]]},
            "figures_and_tables": {"caption": [], "file": []},
            "qas": {"question_id": ids,
                    "question": [f"The {n} question: how many model training trials?"
                                 for n in ("first", "second", "third")],
                    "answers": [{"answer": [answer]} for _ in ids]}}


def execute(failure):
    files = io.StringIO(), io.StringIO()
    try:
        result = script.run([row()], FailsOnSecond(failure), Encoder(), *files)
    except errors.AppError as exc:
        result = exc
    return result, *([json.loads(x) for x in f.getvalue().splitlines()] for f in files)


def inexact(reply):
    return dict(reply, citations=[{"id": "s0", "quote": TEXT + " "}])


@pytest.mark.parametrize("failure,code", [
    (inexact, "invalid_citation"), (lambda reply: {"bad": 1}, "malformed_output"),
    (TimeoutError(), "llm_timeout"), (RateLimitError(), "rate_limited"),
])
def test_bad_reply_is_logged_and_scored_as_missing(failure, code):
    (gold, predictions, failures), saved, logged = execute(failure)
    assert [p["question_id"] for p in saved] == ["q1", "q3"] and saved == predictions
    assert logged == [{"question_id": "q2", "error": code}] and failures == {code: 1}
    metrics = evaluate(gold, predictions)
    assert metrics["Missing predictions"] == 1 and metrics["Questions"] == 3
    assert metrics["Answer F1"] == pytest.approx(2 / 3)
    assert metrics["Status counts"] == {"supported": 2}


def test_resumed_run_asks_only_the_missing_questions():
    complete, _, logged = execute(lambda reply: {"bad": 1})
    files = io.StringIO(), io.StringIO()
    earlier = [p for p in complete[1] if p["question_id"] == "q1"], logged
    _, predictions, failures = script.run([row()], script.SentenceBaseline(), Encoder(), *files,
                                          earlier=earlier)
    assert predictions == complete[1] and failures == complete[2]
    assert [json.loads(x)["question_id"] for x in files[0].getvalue().splitlines()] == ["q3"]
    assert not files[1].getvalue()


def test_sample_is_reproducible_and_scores_only_selected_questions():
    rows = [row()]
    wanted = script.sample_questions(rows, 2, 17)
    assert wanted == script.sample_questions(rows, 2, 17) and len(wanted) == 2
    assert script.sample_questions(rows, 99, 17) == {"q1", "q2", "q3"}
    gold, predictions, failures = script.run(
        rows, script.SentenceBaseline(), Encoder(), io.StringIO(), io.StringIO(), wanted)
    metrics = evaluate(gold, predictions)
    assert {p["question_id"] for p in predictions} == wanted and not failures
    assert metrics["Questions"] == 2 and metrics["Missing predictions"] == 0


@pytest.mark.parametrize("failure,error", [(ProviderUnavailable(), errors.BackendUnavailable),
                                           (AuthenticationError(), errors.AuthError)])
def test_provider_outage_stops_the_run_but_keeps_saved_answers(failure, error):
    result, saved, logged = execute(failure)
    assert isinstance(result, error)
    assert [p["question_id"] for p in saved] == ["q1"] and not logged
