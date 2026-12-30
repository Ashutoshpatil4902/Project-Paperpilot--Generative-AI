"""Offline checks that a repair only ever points a real quote at its own sentence."""

import pytest

from paperpilot.evaluation.citation_repair import ARMS, classify, repair

SENTENCES = {"s0": "They used BERT.", "s1": "It reached 94% accuracy.", "s2": "Same.", "s3": "Same."}


def draft(*citations):
    return {"answer": "x", "citations": [{"id": i, "quote": q} for i, q in citations]}


@pytest.mark.parametrize("citation,cause,by_id,by_part", [
    (("s0", "It reached 94% accuracy."), "exact sentence, wrong id", "s1", "s1"),
    (("s9", "It reached 94% accuracy."), "exact sentence, wrong id", "s1", "s1"),
    (("s1", "94% accuracy"), "part of the cited sentence", None, "s1"),
    (("s0", "94% accuracy"), "part of another sentence", None, "s1"),
    (("s0", "They used  BERT."), "whitespace only", None, None),
    (("s0", "They used BERT. It reached 94% accuracy."), "spans several sentences", None, None),
    (("s1", "It reached 95% accuracy."), "nearly exact", None, None),
    (("s0", "SVM won every single task."), "reworded or invented", None, None),
    (("s0", "Same."), "exact sentence, wrong id", None, None),  # Two candidates: do not guess.
])
def test_causes_and_repairs(citation, cause, by_id, by_part):
    original = draft(citation)
    assert classify(original["citations"][0], SENTENCES) == cause
    for arm, target in zip(ARMS, (None, by_id, by_part)):
        expected = original if target is None else draft((target, SENTENCES[target]))
        assert repair(original, SENTENCES, arm) == expected
    assert original == draft(citation)


def test_valid_citations_stay_and_repaired_duplicates_collapse():
    good = ("s1", SENTENCES["s1"])
    for arm in ARMS:
        assert repair(draft(good, ("s3", "Same.")), SENTENCES, arm) == draft(good, ("s3", "Same."))
    assert repair(draft(good, ("s0", SENTENCES["s1"])), SENTENCES, "id") == draft(good)


def test_malformed_drafts_pass_through_for_the_core_to_reject():
    for bad in ({}, {"citations": None}, {"citations": ["s0"]}, {"citations": [{"id": ["s0"], "quote": "Same."}]}):
        assert repair(bad, SENTENCES, "id+part") == bad
    with pytest.raises(ValueError):
        repair(draft(), SENTENCES, "guess")
