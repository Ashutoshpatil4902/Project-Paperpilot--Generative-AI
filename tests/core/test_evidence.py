"""Exact citation checks against immutable synthetic sources."""

import json
from dataclasses import asdict, replace
from importlib.util import find_spec

import pytest

from paperpilot.app.answer_backend import validate_record
from paperpilot.app.schemas import Paper
from paperpilot.core.documents import Caption, from_qasper, from_upload
from paperpilot.core.evidence import (
    EvidenceLocator, locate, reconstruct, resolve_api_evidence, to_api_evidence,
    to_api_items, validate_quote,
)

RAW = "  🧪 Results.\r\nCafé   wins. Next step.  "
PID = "demo:s1:p1"
ROW = {
    "id": "demo", "title": "Experiment",
    "full_text": {
        "section_name": ["Results", "Results", ""],
        "paragraphs": [["Other."], [" ", RAW], []],
    },
    "figures_and_tables": {"caption": ["", "Table 1. Accuracy"]},
}


@pytest.fixture
def doc():
    return from_qasper(ROW)


def citation(doc):
    return locate(doc, PID, RAW.index("Café"), RAW.index(" Next"))


def test_exact_unicode_and_multisentence_round_trip(doc):
    locator = citation(doc)
    assert locator.sentence_ids == (1,)
    assert validate_quote(doc, locator, "Café   wins.")
    assert not validate_quote(doc, locator, "Café wins.")
    assert not validate_quote(doc, locator, "Cafe\u0301   wins.")
    span = locate(doc, PID, RAW.index("Results"), RAW.index("   wins"))
    assert span.sentence_ids == (0, 1)
    assert reconstruct(doc, span) == "Results.\r\nCafé"
    assert resolve_api_evidence(doc, doc.document_version, to_api_evidence(doc, span)) == span


@pytest.mark.parametrize("updates", [
    {"doc_id": "other"}, {"document_version": ""}, {"source_type": "caption"},
    {"source_id": "demo:s1:p0"}, {"section_id": "demo:s0"}, {"caption_kind": "table"},
    {"sentence_ids": ()}, {"sentence_ids": (0,)}, {"sentence_ids": (1, 1)},
    {"sentence_ids": (True,)}, {"sentence_ids": (-1,)}, {"sentence_ids": (0, 2)},
    {"sentence_ids": (2, 1)}, {"sentence_ids": (99,)}, {"char_start": -1},
    {"char_end": len(RAW) + 1}, {"char_end": True},
])
def test_tampered_locators(doc, updates):
    bad = replace(citation(doc), **updates)
    assert not validate_quote(doc, bad, "Café   wins.")
    with pytest.raises(ValueError):
        reconstruct(doc, bad)


@pytest.mark.parametrize("start,end", [(0, 1), (0, 7), (2, len(RAW)), (3, 3), (6, 2)])
def test_invalid_or_whitespace_endpoints(doc, start, end):
    with pytest.raises(ValueError):
        locate(doc, PID, start, end)


def test_no_fallback_to_new_version(doc):
    newer = from_qasper(dict(ROW, title="Revision"))
    with pytest.raises(ValueError, match="version"):
        reconstruct(newer, citation(doc))
    with pytest.raises(ValueError, match="version"):
        resolve_api_evidence(newer, doc.document_version, to_api_evidence(doc, citation(doc)))


def test_heading_and_caption_locators_do_not_become_paragraphs(doc):
    for source_id, start, end, quote in [
        ("demo:s1", 0, 7, "Results"), ("demo:f1", 9, 17, "Accuracy")
    ]:
        locator = locate(doc, source_id, start, end)
        assert not locator.sentence_ids
        assert reconstruct(doc, locator) == quote
        with pytest.raises(ValueError, match="paragraph"):
            to_api_evidence(doc, locator)
    for blank in ("demo:s2", "demo:f0"):
        with pytest.raises(ValueError):
            locate(doc, blank, 0, 1)


def test_uploaded_caption_kind_and_section():
    doc = from_upload("k", title="Example", abstract="", sections=[("A", [])],
                      captions=[Caption("Scores", "table", 0)],
                      source_bytes=b"source", parser_version="v1")
    locator = locate(doc, "upload:k:f0", 0, 6)
    assert (locator.caption_kind, locator.section_id) == ("table", "upload:k:s0")
    assert not validate_quote(doc, replace(locator, caption_kind="figure"), "Scores")


@pytest.mark.parametrize("change", [
    {"sentence_ids": [0]}, {"sentence_ids": []}, {"sentence_ids": [-1]},
    {"sentence_ids": [0, 1]}, {"sentence_ids": [1, 1]}, {"quote": " "},
    {"section": "Wrong"}, {"paragraph_id": "demo:s0:p0"},
])
def test_reject_incorrect_legacy_citations(doc, change):
    evidence = to_api_evidence(doc, citation(doc))
    with pytest.raises(ValueError):
        resolve_api_evidence(doc, doc.document_version, dict(evidence, **change))


def test_legacy_quote_must_be_unique_inside_the_selected_sentence():
    doc = from_qasper({"id": "a", "full_text": {
        "section_name": ["S"], "paragraphs": [["Same same same. Same."]]}})
    item = locate(doc, "a:s0:p0", 5, 9)
    assert reconstruct(doc, item) == "same"
    with pytest.raises(ValueError, match="ambiguous"):
        resolve_api_evidence(doc, doc.document_version, to_api_evidence(doc, item))


def record(doc):
    return validate_record({
        "question_id": "q1", "doc_id": doc.doc_id, "answer": "Café",
        "status": "supported", "answer_type": "extractive",
        "evidence": [to_api_evidence(doc, citation(doc))],
    }, doc.doc_id, Paper.model_validate(doc.to_paper())).model_dump()


def test_fastapi_projection_retains_original_id_and_sentence(doc):
    evidence, = record(doc)["evidence"]
    assert evidence == {"paragraph_id": PID, "sentence_ids": [1],
                        "section": "Results", "quote": "Café   wins."}
    assert resolve_api_evidence(doc, doc.document_version, evidence) == citation(doc)


@pytest.mark.skipif(find_spec("paperpilot.evaluation.metrics") is None, reason="Requires PR #2")
def test_part3_scores_raw_paragraph_from_projected_citation(doc):
    from paperpilot.evaluation.gold import paragraph_lookup
    from paperpilot.evaluation.metrics import from_answer_record

    assert doc.paragraph_lookup() == paragraph_lookup(ROW)
    result = from_answer_record(record(doc), doc.paragraph_lookup())
    assert result["predicted_evidence"] == [RAW]
    assert result["unknown_citations"] == 0


def test_locator_json_roundtrip_and_validation(doc):
    payload = json.loads(json.dumps(asdict(citation(doc))))
    restored = EvidenceLocator.from_dict(payload)
    assert restored == citation(doc)
    assert to_api_items(doc, restored) == [to_api_evidence(doc, restored)]
    payload["sentence_ids"] = [0]
    with pytest.raises(ValueError):
        reconstruct(doc, EvidenceLocator.from_dict(payload))


def test_adjacent_sentences_preserve_exact_text_in_fastapi():
    raw = "试验。成功！"
    doc = from_qasper({"id": "p", "full_text": {
        "section_name": ["方法"], "paragraphs": [[raw]]}})
    locator = locate(doc, "p:s0:p0", 0, len(raw))
    with pytest.raises(ValueError, match="separate"):
        to_api_evidence(doc, locator)
    items = to_api_items(doc, locator)
    assert [item["sentence_ids"] for item in items] == [[0], [1]]
    assert "".join(item["quote"] for item in items) == raw
    validate_record({
        "question_id": "q", "doc_id": "p", "answer": raw,
        "answer_type": "extractive", "status": "supported", "evidence": items,
    }, "p", Paper.model_validate(doc.to_paper()))
