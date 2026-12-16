"""Offline RRF regressions with real lexical ranking and controlled embeddings."""

from dataclasses import replace

import numpy as np
import pytest

from paperpilot.core.documents import from_qasper
from paperpilot.core.evidence import reconstruct
from paperpilot.core.retrieval import Retriever, Scope
from paperpilot.core.retrieval.bm25 import BM25
from paperpilot.core.retrieval.hybrid import Hybrid, _fuse


class Encoder:
    def encode(self, sentences):
        vectors = {"car": [1, 0], "car car": [-1, 0], "car road": [1, 1],
                   "automobile": [1, 0], "unknown": [0, 0]}
        return np.array([vectors[text.strip()] for text in sentences])


def paper(paragraphs):
    doc = from_qasper({
        "id": "p",
        "full_text": {"section_name": ["car"], "paragraphs": [paragraphs]},
        "figures_and_tables": {"caption": ["automobile"]},
    })
    return doc, Scope("lab", doc.doc_id, doc.document_version)


def test_shared_second_place_wins_and_single_method_candidates_survive():
    doc, scope = paper(["car car", "  car road\t", "automobile"])
    index: Retriever = Hybrid(doc, scope=scope, encoder=Encoder())
    hits = index.search("car", scope=scope)
    assert [h.source.source_id for h in hits] == ["p:s0:p1", "p:s0:p0", "p:s0:p2"]
    assert [h.score for h in hits] == pytest.approx([2/62, 1/61, 1/61])
    assert [h.rank for h in hits] == [1, 2, 3]
    assert index.search("car", scope=scope, top_k=1) == hits[:1]
    assert hits[0].strategy == "hybrid" and hits[0].source.raw == "  car road\t"
    assert hits[0].locator.document_version == doc.document_version
    assert reconstruct(doc, hits[0].locator) == "car road"


def test_stop_word_matches_do_not_bury_the_best_semantic_hit():
    class Paraphrase:
        def encode(self, sentences):
            return np.array([[1, 0] if text in ("what is the car", "automobile") else [0.1, 1]
                             for text in sentences])

    doc, scope = paper(["automobile"] + [f"the filler {i}" for i in range(40)])
    hits = Hybrid(doc, scope=scope, encoder=Paraphrase()).search("what is the car", scope=scope)
    assert hits[0].source.source_id == "p:s0:p0"


class Flat:
    """Every text gets the same vector, so only the lexical ranking can decide."""

    def encode(self, sentences):
        return np.ones((len(sentences), 2))


@pytest.mark.parametrize("query,target", [
    ("Which model did not converge?", "One run did not finish."),
    ("Is there no improvement?", "We saw no gain."),
    ("What is the effect of NO?", "NO relaxes the vessel wall."),
])
def test_negation_and_nitric_oxide_stay_searchable(query, target):
    doc, scope = paper(["Filler text one.", "Filler text two.", target])
    hits = Hybrid(doc, scope=scope, encoder=Flat()).search(query, scope=scope)
    assert hits[0].source.raw == target


@pytest.mark.parametrize("query", ["What is it?", "the", "How did they do this?"])
def test_query_with_only_stop_words_returns_nothing(query):
    doc, scope = paper(["What is it? They did this.", "the"])
    assert Hybrid(doc, scope=scope, encoder=Flat()).search(query, scope=scope) == []


def test_duplicate_ids_count_once_per_list_and_ties_use_document_order():
    doc, scope = paper(["car", "car"])
    a, b = BM25(doc, scope=scope).search("car", scope=scope)
    order = {a.source.source_id: 0, b.source.source_id: 1}
    lists = ([replace(b, rank=1), replace(a, rank=2), replace(b, rank=3)], [a, b])
    hits = _fuse(lists, scope, order, 5)
    assert hits == _fuse(lists[::-1], scope, order, 5)
    assert [h.locator for h in hits] == [a.locator, b.locator]
    assert [h.score for h in hits] == pytest.approx([1/61 + 1/62] * 2)
    assert _fuse(([], [a]), scope, order, 1)[0].score == pytest.approx(1/61)
    stale = replace(a, locator=replace(a.locator, document_version="stale"))
    with pytest.raises(PermissionError):
        _fuse(([a], [stale]), scope, order, 1)


@pytest.mark.parametrize("change", [{"workspace_id": "x"}, {"doc_id": "x"},
                                    {"document_version": "x"}, {"source_types": frozenset({"caption"})}])
def test_isolation_precedes_encoding(change):
    doc, scope = paper(["car"])
    wrong = replace(scope, **change)
    with pytest.raises(PermissionError):
        Hybrid(doc, scope=scope, encoder=Encoder()).search("unencodable", scope=wrong)
    if "doc_id" in change or "document_version" in change:
        with pytest.raises(PermissionError):
            Hybrid(doc, scope=wrong, encoder=Encoder())


def test_empty_inputs_typed_sources_and_limits():
    doc, scope = paper([])
    assert Hybrid(doc, scope=scope, encoder=Encoder()).search("car", scope=scope) == []
    typed = replace(scope, source_types=frozenset({"heading", "caption"}))
    index = Hybrid(doc, scope=typed, encoder=Encoder())
    assert [r.source.source_type for r in index.search("car", scope=typed)] == ["heading", "caption"]
    for query in ("", "?!", "unknown"):
        assert index.search(query, scope=typed) == []
    assert index.search("car", scope=typed, top_k=0) == []
    for invalid in (-1, True, 1.5):
        with pytest.raises(ValueError):
            index.search("car", scope=typed, top_k=invalid)
