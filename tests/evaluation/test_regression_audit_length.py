"""Offline tests for the regression set, citation audit tools and paper-length counts."""
import csv

import pytest

from paperpilot.evaluation import audit, context_length, regression
from paperpilot.evaluation.splits import ids_hash


def ans(**kw):
    base = {"unanswerable": False, "extractive_spans": [], "yes_no": None,
            "free_form_answer": "", "evidence": [], "highlighted_evidence": []}
    base.update(kw)
    return base


def make_paper(pid, kinds):
    """A paper whose questions have the given answer kinds."""
    make = {
        "extractive": lambda: ans(extractive_spans=["x"], evidence=["text"]),
        "abstractive": lambda: ans(free_form_answer="x", evidence=["text"]),
        "boolean": lambda: ans(yes_no=True, evidence=["text"]),
        "none": lambda: ans(unanswerable=True),
        "table_only": lambda: ans(extractive_spans=["x"], evidence=["FLOAT SELECTED: Table 1"]),
    }
    return {
        "id": pid,
        "title": f"Paper {pid}",
        "abstract": "An abstract.",
        "full_text": {"section_name": ["Intro"], "paragraphs": [["One two three.", ""]]},
        "figures_and_tables": {"caption": ["Table 1: scores"], "file": ["t1.png"]},
        "qas": {
            "question_id": [f"{pid}-{i}" for i in range(len(kinds))],
            "question": [f"q{i}" for i in range(len(kinds))],
            "answers": [{"answer": [make[k]()]} for k in kinds],
        },
    }


PAPERS = [make_paper(f"p{i}", ["extractive", "abstractive", "boolean", "none", "table_only"])
          for i in range(30)]


# ---------- regression set ----------

def test_regression_selection_quota_and_one_question_per_paper():
    reg = regression.select(PAPERS)
    qs = reg["questions"]
    assert len(qs) == 20
    assert {t: sum(q["answer_type"] == t for q in qs) for t in regression.QUOTAS} == regression.QUOTAS
    assert len({q["paper_id"] for q in qs}) == 20
    regression.verify(reg)


def test_regression_is_deterministic():
    assert regression.select(PAPERS) == regression.select(list(reversed(PAPERS)))


def test_table_only_evidence_is_not_eligible():
    pool = regression.candidates([make_paper("x", ["table_only"])])
    assert all(not v for v in pool.values())


def test_regression_rejects_edits_and_heldout_leaks():
    reg = regression.select(PAPERS)
    with pytest.raises(ValueError):
        regression.verify(reg, heldout_question_ids=[reg["questions"][0]["question_id"]])
    reg["questions"][0]["question_id"] = "edited"
    with pytest.raises(ValueError):
        regression.verify(reg)


def test_regression_fails_loudly_if_too_few_candidates():
    with pytest.raises(ValueError):
        regression.select(PAPERS[:3])


# ---------- citation audit ----------

def test_kappa_known_values():
    # Perfect agreement with both labels used -> 1.
    assert audit.cohen_kappa(["supported", "unsupported"] * 5,
                             ["supported", "unsupported"] * 5) == 1.0
    # Textbook example: 20 items, po = 0.7, pe = 0.5 -> kappa = 0.4.
    a = ["supported"] * 10 + ["unsupported"] * 10
    b = ["supported"] * 7 + ["unsupported"] * 3 + ["supported"] * 3 + ["unsupported"] * 7
    assert audit.cohen_kappa(a, b) == pytest.approx(0.4)


def test_kappa_undefined_when_only_one_label_used():
    assert audit.cohen_kappa(["supported"] * 4, ["supported"] * 4) is None


def test_auditable_skips_answers_without_evidence():
    records = [{"question_id": "q1", "status": "supported", "evidence": [{"paragraph_id": "a"}]},
               {"question_id": "q2", "status": "not_in_paper", "evidence": []},
               {"question_id": "q3", "status": "inferred", "evidence": []}]
    keep, skipped = audit.auditable(records)
    assert [r["question_id"] for r in keep] == ["q1"] and skipped == 2


def test_sample_is_seeded_and_order_independent():
    records = [{"question_id": f"q{i:03d}", "evidence": [{}]} for i in range(300)]
    s1 = audit.sample(records, 100, seed=1)
    s2 = audit.sample(list(reversed(records)), 100, seed=1)
    assert s1 == s2 and len(s1) == 100


def test_csv_round_trip_and_score(tmp_path):
    records = [{"question_id": f"q{i}", "doc_id": "d", "status": "supported", "answer": "x",
                "evidence": [{"paragraph_id": f"d:s0:p{i}", "quote": "y"}]} for i in range(4)]
    rows = audit.template_rows(records)
    for who, labels in (("A", ["supported", "supported", "unsupported", "unsupported"]),
                        ("B", ["supported", "unsupported", "unsupported", "unsupported"])):
        for row, label in zip(rows, labels):
            row["label"] = label
        audit.write_csv(tmp_path / f"{who}.csv", rows)
    result = audit.score(audit.read_labels(tmp_path / "A.csv"), audit.read_labels(tmp_path / "B.csv"))
    assert result["n"] == 4 and result["disagreements"] == ["A002"]
    assert result["unsupported_rate_labeller_b"] == 0.75
    assert result["cohen_kappa"] == pytest.approx(0.5)


def test_blank_label_is_rejected(tmp_path):
    audit.write_csv(tmp_path / "A.csv", audit.template_rows(
        [{"question_id": "q", "evidence": [{"paragraph_id": "p"}]}]))
    with pytest.raises(ValueError):
        audit.read_labels(tmp_path / "A.csv")


# ---------- paper length ----------

def test_paper_text_includes_all_parts_and_skips_empty():
    text = context_length.paper_text(PAPERS[0])
    for part in ("Paper p0", "An abstract.", "Intro", "One two three.", "Table 1: scores"):
        assert part in text
    assert "\n\n\n\n" not in text


def test_summarize_counts_papers_over_each_limit():
    lengths = {"a": 1_000, "b": 7_600, "c": 20_000, "d": 200_000}
    s = context_length.summarize(lengths, limits=(8_000, 128_000), overhead=500)
    assert s["papers"] == 4 and s["tokens"]["max"] == 200_000
    assert s["exceeding_limit"]["8000"] == {"papers": 3, "share": 0.75}   # 7,600 + 500 > 8,000
    assert s["exceeding_limit"]["128000"]["papers"] == 1


def test_count_lengths_uses_given_tokenizer():
    lengths = context_length.count_lengths(PAPERS[:2], lambda t: len(t.split()))
    assert set(lengths) == {"p0", "p1"} and all(v > 0 for v in lengths.values())
