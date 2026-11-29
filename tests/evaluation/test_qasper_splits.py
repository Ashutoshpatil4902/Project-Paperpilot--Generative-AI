"""Offline tests for paperpilot.evaluation.qasper_splits (no dataset download needed)."""
from paperpilot.evaluation import qasper_splits as mod


def _ans(**kw):
    base = {"unanswerable": False, "extractive_spans": [], "yes_no": None,
            "free_form_answer": "", "evidence": [], "highlighted_evidence": []}
    base.update(kw)
    return base


FAKE_PAPER = {
    "id": "paper-1",
    "qas": {
        "question": ["Q1", "Q2", "Q3"],
        "answers": [
            {"answer": [_ans(extractive_spans=["BERT"], evidence=["p1"],
                             highlighted_evidence=["s1"]),
                        _ans(yes_no=True, evidence=["p2"])]},
            {"answer": [_ans(unanswerable=True)]},
            {"answer": []},
        ],
    },
}


def test_answer_type_labels():
    assert mod.answer_type(_ans(unanswerable=True)) == "unanswerable"
    assert mod.answer_type(_ans(extractive_spans=["x"])) == "extractive"
    assert mod.answer_type(_ans(free_form_answer="x")) == "abstractive"
    assert mod.answer_type(_ans(yes_no=False)) == "yes_no"
    assert mod.answer_type(_ans()) == "empty"


def test_summarize_split_counts():
    r = mod.summarize_split([FAKE_PAPER])
    assert r["papers"] == 1
    assert r["questions"] == 3
    assert r["answers"] == 3
    assert r["questions_without_answers"] == 1
    assert r["answers_with_evidence"] == 2
    assert r["answer_types"] == {"extractive": 1, "yes_no": 1, "unanswerable": 1}
    assert r["has_public_labels"] is True


def test_split_without_labels_is_flagged():
    unlabelled = {"id": "p", "qas": {"question": ["Q"], "answers": [{"answer": [_ans()]}]}}
    assert mod.summarize_split([unlabelled])["has_public_labels"] is False


def test_markdown_table_has_one_row_per_split():
    r = mod.summarize_split([FAKE_PAPER])
    table = mod.to_markdown({"train": r, "test": r})
    assert table.count("\n") == 3  # header + separator + 2 rows


def test_row_wise_layout_gives_same_counts():
    """The Parquet copy may store qas as a list of question records."""
    columnar = FAKE_PAPER["qas"]
    row_wise = [
        {"question": q, "answers": a}
        for q, a in zip(columnar["question"], columnar["answers"])
    ]
    row_wise_paper = {"id": "paper-1", "qas": row_wise}
    assert mod.summarize_split([row_wise_paper]) == mod.summarize_split([FAKE_PAPER])


def test_row_wise_list_of_answer_records():
    qas = [{"question": "Q", "answers": [{"answer": _ans(yes_no=True, evidence=["p"])}]}]
    r = mod.summarize_split([{"id": "p", "qas": qas}])
    assert r["questions"] == 1 and r["answer_types"] == {"yes_no": 1}
