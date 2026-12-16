"""Offline tests for gold conversion, metrics and the held-out split (no download)."""
import json
import random

import pytest

from paperpilot.evaluation import official_qasper_evaluator as official
from paperpilot.evaluation.gold import (
    iter_questions, paragraph_lookup, to_official_gold, to_official_paper,
)
from paperpilot.evaluation.metrics import evaluate, from_answer_record
from paperpilot.evaluation.splits import (
    build_split, ids_hash, majority_type, stratified_sample, verify_split,
)


def ans(**kw):
    base = {"unanswerable": False, "extractive_spans": [], "yes_no": None,
            "free_form_answer": "", "evidence": [], "highlighted_evidence": []}
    base.update(kw)
    return base


P1, P2, P3 = "We use BERT as encoder.", "Results improve by 2 points.", "Table 1 shows scores."


def paper(pid="p1"):
    """A tiny paper in the Parquet (columnar) layout."""
    return {
        "id": pid,
        "full_text": {"section_name": ["Intro", "Results"],
                      "paragraphs": [[P1, ""], [P2, P3]]},
        "qas": {
            "question_id": [f"{pid}-q1", f"{pid}-q2", f"{pid}-q3", f"{pid}-q4"],
            "question": ["Which encoder?", "Does it improve?", "GPU count?", "Main gain?"],
            "answers": [
                {"answer": [ans(extractive_spans=["BERT"], evidence=[P1])]},
                {"answer": [ans(yes_no=True, evidence=[P2]), ans(yes_no=True, evidence=[P2, P3])]},
                {"answer": [ans(unanswerable=True), ans(unanswerable=True)]},
                {"answer": [ans(free_form_answer="two points better", evidence=[P2])]},
            ],
        },
    }


GOLD = to_official_gold([paper()])
PREDS = [
    {"question_id": "p1-q1", "predicted_answer": "BERT", "predicted_evidence": [P1]},
    {"question_id": "p1-q2", "predicted_answer": "Yes", "predicted_evidence": [P2, P3]},
    {"question_id": "p1-q3", "predicted_answer": "Unanswerable", "predicted_evidence": []},
    {"question_id": "p1-q4", "predicted_answer": "improves by 2", "predicted_evidence": [P1, P2]},
]


# ---------- gold conversion ----------

def test_iter_questions_same_for_both_layouts():
    columnar = paper()
    row_wise = dict(columnar, qas=[
        {"question_id": qid, "question": q, "answers": a}
        for qid, q, a in zip(columnar["qas"]["question_id"], columnar["qas"]["question"],
                             columnar["qas"]["answers"])])
    assert list(iter_questions(columnar)) == list(iter_questions(row_wise))


def test_official_reference_types():
    refs = official.get_answers_and_evidence(GOLD, text_evidence_only=False)
    assert [r["type"] for r in refs["p1-q1"]] == ["extractive"]
    assert [r["answer"] for r in refs["p1-q2"]] == ["Yes", "Yes"]
    assert refs["p1-q3"][0] == {"answer": "Unanswerable", "evidence": [], "type": "none"}


def test_paragraph_lookup_uses_part1_ids_and_skips_empty():
    lookup = paragraph_lookup(paper())
    assert lookup == {"p1:s0:p0": P1, "p1:s1:p0": P2, "p1:s1:p1": P3}


# ---------- metrics ----------

def test_official_numbers_are_unchanged_by_wrapper():
    """Our evaluate() must report exactly what the official evaluator reports."""
    ours = evaluate(GOLD, PREDS)
    refs = official.get_answers_and_evidence(GOLD, False)
    theirs = official.evaluate(refs, {p["question_id"]: {"answer": p["predicted_answer"],
                                                         "evidence": p["predicted_evidence"]}
                                      for p in PREDS})
    for key in ("Answer F1", "Answer F1 by type", "Evidence F1", "Missing predictions"):
        assert ours[key] == theirs[key]


def test_official_equivalence_on_random_predictions():
    rng = random.Random(0)
    words = ["BERT", "yes", "no", "two", "points", "Unanswerable", "encoder", "the"]
    for _ in range(50):
        preds = [{"question_id": f"p1-q{i}",
                  "predicted_answer": " ".join(rng.choices(words, k=rng.randint(0, 4))),
                  "predicted_evidence": rng.sample([P1, P2, P3], rng.randint(0, 3))}
                 for i in range(1, 5) if rng.random() > 0.2]
        refs = official.get_answers_and_evidence(GOLD, False)
        theirs = official.evaluate(refs, {p["question_id"]: {"answer": p["predicted_answer"],
                                                             "evidence": p["predicted_evidence"]}
                                          for p in preds})
        ours = evaluate(GOLD, preds)
        assert ours["Answer F1"] == theirs["Answer F1"]
        assert ours["Evidence F1"] == theirs["Evidence F1"]


def test_extra_metrics():
    r = evaluate(GOLD, PREDS)
    assert r["Questions"] == 4
    assert r["Yes/no accuracy"] == 1.0 and r["Yes/no questions"] == 1
    assert r["Unanswerable precision"] == 1.0 and r["Unanswerable recall"] == 1.0
    # q4 cites P1 (wrong) and P2 (right): precision 0.5, recall 1.0
    assert r["Evidence precision"] == pytest.approx((1 + 1 + 1 + 0.5) / 4)
    assert r["Evidence recall"] == pytest.approx(1.0)


def test_missing_predictions_score_zero():
    r = evaluate(GOLD, PREDS[:1])
    assert r["Missing predictions"] == 3
    assert r["Unanswerable recall"] == 0.0
    # Missing predictions get no evidence credit, matching official Evidence F1.
    assert r["Evidence precision"] == r["Evidence recall"] == r["Evidence F1"] == 0.25


def test_false_unanswerable_is_counted():
    preds = [dict(PREDS[0], predicted_answer="unanswerable.")] + PREDS[1:]
    assert evaluate(GOLD, preds)["Unanswerable precision"] == 0.5


def test_from_answer_record_drops_invented_citations():
    lookup = paragraph_lookup(paper())
    record = {"question_id": "p1-q1", "answer": "BERT", "status": "supported",
              "evidence": [{"paragraph_id": "p1:s0:p0", "quote": "BERT"},
                           {"paragraph_id": "p1:s9:p9", "quote": "invented"},
                           {"paragraph_id": "p1:s0:p0", "quote": "duplicate"}],
              "latency_ms": 1200}
    pred = from_answer_record(record, lookup)
    assert pred["predicted_evidence"] == [P1]
    assert pred["unknown_citations"] == 1
    assert pred["latency_ms"] == 1200


def test_not_in_paper_becomes_unanswerable():
    record = {"question_id": "p1-q3", "answer": "The paper does not say.",
              "status": "not_in_paper", "evidence": [{"paragraph_id": "p1:s0:p0"}]}
    pred = from_answer_record(record, paragraph_lookup(paper()))
    assert pred["predicted_answer"] == "Unanswerable" and pred["predicted_evidence"] == []


def test_latency_summary():
    preds = [dict(p, latency_ms=ms) for p, ms in zip(PREDS, [100, 200, 300, 400])]
    lat = evaluate(GOLD, preds)["Latency ms"]
    assert lat["n"] == 4 and lat["p50"] == 250


# ---------- split ----------

def test_majority_type_tie_break_is_fixed():
    assert majority_type([ans(extractive_spans=["x"]), ans(yes_no=True)]) == "extractive"
    assert majority_type([ans(unanswerable=True), ans(unanswerable=True), ans(yes_no=False)]) == "none"


def test_stratified_sample_is_deterministic_and_proportional():
    qs = {f"q{i}": ("extractive" if i < 60 else "boolean" if i < 90 else "none") for i in range(100)}
    a, b = stratified_sample(qs, 10, seed=1), stratified_sample(qs, 10, seed=1)
    assert a == b and len(a) == 10
    types = [qs[q] for q in a]
    assert types.count("extractive") == 6 and types.count("boolean") == 3 and types.count("none") == 1
    assert stratified_sample(qs, 10, seed=2) != a


def test_build_and_verify_split():
    split = build_split([paper("t1"), paper("t2")], [paper("d1")], small_size=3, seed=7)
    assert split["heldout"]["papers"] == ["t1", "t2"]
    assert len(split["heldout"]["questions"]) == 8
    assert split["heldout_small"]["size"] == 3
    assert split["development"]["papers"] == ["d1"]
    verify_split(json.loads(json.dumps(split)))  # survives a JSON round-trip


def test_split_rejects_overlap_and_hand_edits():
    with pytest.raises(ValueError):
        build_split([paper("x")], [paper("x")], small_size=1)
    split = build_split([paper("t1")], [paper("d1")], small_size=2)
    split["heldout_small"]["questions"][0] = "edited"
    with pytest.raises(ValueError):
        verify_split(split)


def test_ids_hash_ignores_order():
    assert ids_hash(["b", "a"]) == ids_hash(["a", "b"])
