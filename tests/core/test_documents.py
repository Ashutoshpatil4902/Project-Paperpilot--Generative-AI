"""Offline regression tests for both ingestion paths and stable source positions."""

from dataclasses import replace

import pytest

from paperpilot.core.dataset import extract_passages, validate_passage
from paperpilot.core.documents import Caption, from_qasper, from_upload
from paperpilot.core.segmentation import split_sentences


def paper():
    return {
        "id": "test:s9",
        "full_text": {
            "section_name": ["Results", "Results", None],
            "paragraphs": [["", "  ", "  A.  "], ["B."], ["C."]],
        },
        "figures_and_tables": {"caption": ["", "Table one.", "Table one."]},
    }


def upload(**changes):
    data = dict(
        title="Example", abstract="", sections=[("Results", ["A. B."])],
        captions=[Caption("Results", "figure", 0), Caption("Scores", "table")],
        parser_version="test-1", source_bytes=b"original",
    )
    return from_upload("fixed-key", **dict(data, **changes))


def test_qasper_keeps_opaque_ids_repeated_headings_and_empty_slots():
    row = paper()
    doc = from_qasper(row)
    assert doc == from_qasper(dict(row, qas={"ignored": True}))
    assert doc.paragraph_lookup() == {
        "test:s9:s0:p2": "  A.  ", "test:s9:s1:p0": "B.", "test:s9:s2:p0": "C."
    }
    assert doc.source("test:s9:s0").raw == doc.source("test:s9:s1").raw == "Results"
    assert doc.source("test:s9:s2").raw == ""
    assert doc.source("test:s9:f1").raw == doc.source("test:s9:f2").raw == "Table one."
    assert doc.source("test:s9:f2").caption_kind == "unknown"
    assert all(validate_passage(row, p) for p in extract_passages(row))
    row["full_text"]["paragraphs"][0][2] = "changed"
    assert doc.source("test:s9:s0:p2").raw == "  A.  "
    assert doc.document_version != from_qasper(row).document_version


def test_reject_duplicate_source_and_mismatched_lists():
    row = paper()
    doc = from_qasper(row)
    with pytest.raises(ValueError):
        replace(doc, sections=doc.sections * 2).source("test:s9:s0")
    row["full_text"]["section_name"].pop()
    with pytest.raises(ValueError):
        from_qasper(row)


@pytest.mark.parametrize("i,j", [(-1, 0), (1, -1), (0, 0), (0, 1), (True, 0)])
def test_forged_positions_cannot_validate_even_with_matching_text_and_ids(i, j):
    row = paper()
    original = extract_passages(row)[i] if i != 0 else extract_passages(row)[0]
    sid = f"test:s9:s{i}"
    forged = replace(original, section_index=i, paragraph_index=j, section_id=sid,
                     passage_id=f"{sid}:p{j}", text=row["full_text"]["paragraphs"][i][j].strip())
    assert not validate_passage(row, forged)


def test_upload_identity_and_version_inputs():
    doc = upload()
    assert doc == upload()
    assert doc.doc_id == "upload:fixed-key"
    assert doc.captions[0].section_id == "upload:fixed-key:s0"
    assert doc.captions[1].section_id is None
    for changed in (
        upload(parser_version="test-2"), upload(source_bytes=b"replaced"),
        upload(sections=[("Results", [" A. B."])]), upload(captions=[]),
    ):
        assert doc.doc_id == changed.doc_id
        assert doc.document_version != changed.document_version


@pytest.mark.parametrize("parent", [-1, 1, False])
def test_bad_caption_parent(parent):
    with pytest.raises(ValueError):
        upload(captions=[Caption("Example", "table", parent)])


@pytest.mark.parametrize("raw,expected", [
    ("  Dr. Lee used 3.14.\r\nSee Fig. 2!  ", ["Dr. Lee used 3.14.", "See Fig. 2!"]),
    ("“Café?”\t🧪 e\u0301.  End", ["“Café?”", "🧪 e\u0301.", "End"]),
    ("试验。成功！", ["试验。", "成功！"]),
    ("One e.g. two. Same. Same.", ["One e.g. two.", "Same.", "Same."]),
    ("Graphs etc. were used. Done.", ["Graphs etc. were used.", "Done."]),
    ("Graphs etc. Results follow.", ["Graphs etc.", "Results follow."]),
    ("Trial no. 3 succeeded. Next.", ["Trial no. 3 succeeded.", "Next."]),
    ("No. We excluded it.", ["No.", "We excluded it."]),
    ("They said no. Next.", ["They said no.", "Next."]),
    ("See Figs. 1–2. Next.", ["See Figs. 1–2.", "Next."]),
    ("See Figs.\r\nS3 and S4.", ["See Figs.\r\nS3 and S4."]),
    ("The label reads Figs. Next.", ["The label reads Figs.", "Next."]),
    ("  \r\n", []), ("", []),
])
def test_segmentation_preserves_code_points_and_boundaries(raw, expected):
    spans = split_sentences(raw, "p")
    assert spans == split_sentences(raw, "p")
    assert [s.sentence_id for s in spans] == [f"p:t{i}" for i in range(len(expected))]
    assert [raw[s.char_start:s.char_end] for s in spans] == expected


@pytest.mark.parametrize("abbr", ["approx.", "cf.", "resp.", "Tab.", "Eqs."])
def test_scientific_abbreviations_keep_sentence_positions(abbr):
    raw = f"See {abbr} 5 for details. Results follow."
    first, second = split_sentences(raw, "p")
    assert raw[first.char_start:first.char_end] == f"See {abbr} 5 for details."
    assert second.sentence_id == "p:t1"
