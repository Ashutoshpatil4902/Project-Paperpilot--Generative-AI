"""Small scoring examples with manually determined ranks."""

import pytest

from paperpilot.core.retrieval.benchmark import SPLITS, evaluate, evidence_keys, score


def test_recall_counts_unique_targets_and_mrr_is_not_truncated():
    ids = list(range(12))
    assert score(ids, [{1, 2}, {7}, set(), {11}]) == {
        "recall@1": 0, "recall@5": 0.25, "recall@10": 0.5, "mrr": 0.5
    }
    assert score(ids, [{11}])["mrr"] == pytest.approx(1 / 12)
    assert score([], [{"missing"}])["mrr"] == 0


def test_matching_and_split_policy():
    assert SPLITS == ("train", "validation")
    assert evidence_keys([
        {"evidence": ["A B", "  ", "FLOAT SELECTED: A B"]},
        {"evidence": ["A\tB", "a b"]},
        {"unanswerable": True, "evidence": ["other"]},
    ]) == {(False, "A B"), (True, "A B"), (False, "a b")}


def test_benchmark_repetition_missing_evidence_and_exclusions():
    row = {
        "id": "p",
        "full_text": {"section_name": ["Data"], "paragraphs": [["Echo", "Echo"]]},
        "figures_and_tables": {"caption": ["Score"]},
        "qas": {
            "question_id": ["1", "2", "3", "4"],
            "question": ["echo", "score", "missing", "no evidence"],
            "answers": [
                {"answer": [{"evidence": ["Echo"]}]},
                {"answer": [{"evidence": ["FLOAT SELECTED: Score"]}]},
                {"answer": [{"evidence": ["Not indexed"]}]},
                {"answer": [{"unanswerable": True}]},
            ],
        },
    }
    result = evaluate([row])
    assert result["ranking_sha256"] == evaluate([row])["ranking_sha256"]
    assert result["evaluated"] == 3 and result["excluded"] == 1
    assert result["ambiguous"] == result["unmatched"] == result["no_hit"] == 1
    assert result["recall@1"] == result["mrr"] == pytest.approx(2 / 3)
    paragraphs = evaluate([row], source_types=frozenset({"paragraph"}))
    assert paragraphs["recall@1"] == pytest.approx(1 / 3)
    assert paragraphs["no_hit"] == 2
