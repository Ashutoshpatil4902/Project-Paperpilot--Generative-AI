"""Offline tests for paperpilot.core.dataset (no dataset download needed)."""

from dataclasses import replace

import pytest

from paperpilot.core.dataset import extract_passages, find_passage, validate_passage


def make_paper():
    """A tiny paper in QASPER's full_text layout."""
    return {
        "id": "1234.5678",
        "full_text": {
            "section_name": ["Introduction", "Method"],
            "paragraphs": [
                ["  First intro paragraph.  ", "", "Second intro paragraph."],
                ["   ", "Method paragraph."],
            ],
        },
    }


def test_passage_ids_follow_paper_section_paragraph_positions():
    ids = [p.passage_id for p in extract_passages(make_paper())]
    assert ids == ["1234.5678:s0:p0", "1234.5678:s0:p2", "1234.5678:s1:p1"]


def test_empty_paragraphs_are_skipped_without_renumbering():
    passages = extract_passages(make_paper())
    assert len(passages) == 3
    # s0:p1 and s1:p0 are blank; later paragraphs keep their original index.
    assert [p.paragraph_index for p in passages] == [0, 2, 1]
    assert passages[1].text == "Second intro paragraph."


def test_ids_are_stable_across_runs():
    first = extract_passages(make_paper())
    second = extract_passages(make_paper())
    assert first == second


def test_passage_fields_and_stripped_text():
    p = extract_passages(make_paper())[0]
    assert p.paper_id == "1234.5678"
    assert p.section_id == "1234.5678:s0"
    assert p.section_name == "Introduction"
    assert p.text == "First intro paragraph."
    assert p.to_dict()["passage_id"] == "1234.5678:s0:p0"


def test_find_passage():
    passages = extract_passages(make_paper())
    assert find_passage(passages, "1234.5678:s1:p1").text == "Method paragraph."
    assert find_passage(passages, "1234.5678:s0:p1") is None


def test_validate_passage_accepts_every_extracted_passage():
    paper = make_paper()
    assert all(validate_passage(paper, p) for p in extract_passages(paper))


@pytest.mark.parametrize(
    "change",
    [
        {"text": "First intro paragraph, altered."},
        {"section_name": "Related Work"},
        {"passage_id": "1234.5678:s0:p9"},
        {"section_id": "1234.5678:s1"},
        {"paper_id": "9999.0000"},
        {"paragraph_index": 7},
    ],
)
def test_validate_passage_rejects_altered_passages(change):
    paper = make_paper()
    passage = extract_passages(paper)[0]
    assert not validate_passage(paper, replace(passage, **change))


def test_section_paragraph_mismatch_raises():
    paper = make_paper()
    paper["full_text"]["section_name"].append("Extra")
    with pytest.raises(ValueError):
        extract_passages(paper)


def test_non_string_paragraph_raises():
    paper = make_paper()
    paper["full_text"]["paragraphs"][0][0] = None
    with pytest.raises(TypeError):
        extract_passages(paper)
