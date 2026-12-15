"""Offline semantic ranking tests with an injected, deterministic encoder."""

from dataclasses import replace
from functools import partial

import numpy as np
import pytest

from paperpilot.core.documents import from_qasper
from paperpilot.core.evidence import reconstruct, to_api_items
from paperpilot.core.retrieval import Retriever, Scope
from paperpilot.core.retrieval.benchmark import evaluate, TYPES
from paperpilot.core.retrieval.semantic import Semantic


class Encoder:
    def encode(self, sentences):
        vectors = {"car": [1, 0], "automobile": [2, 0], "road": [20, 20],
                   "opposite": [-1, 0], "unknown": [0, 0]}
        return np.array([vectors[text.strip()] for text in sentences])


def row(paragraphs):
    return {
        "id": "test",
        "full_text": {"section_name": ["road"], "paragraphs": [paragraphs]},
        "figures_and_tables": {"caption": ["car"]},
    }


def setup_index(paragraphs, *, types=frozenset({"paragraph"})):
    doc = from_qasper(row(paragraphs))
    scope = Scope("lab", doc.doc_id, doc.document_version, types)
    index: Retriever = Semantic(doc, scope=scope, encoder=Encoder())
    return doc, scope, index


def test_cosine_synonyms_ties_and_exact_locations():
    doc, scope, index = setup_index(["road", "  automobile\t", "", "automobile",
                                     "unknown", "opposite"])
    hits = index.search("car", scope=scope)
    assert [h.source.source_id for h in hits] == [f"test:s0:p{i}" for i in (1, 3, 0)]
    assert [h.score for h in hits] == pytest.approx([1, 1, 2 ** -0.5])
    assert [h.rank for h in hits] == [1, 2, 3]
    assert index.search("car", scope=scope, top_k=1) == hits[:1]
    first = hits[0]
    assert first.strategy == "semantic" and first.source.raw == "  automobile\t"
    assert first.locator.document_version == doc.document_version
    assert reconstruct(doc, first.locator) == "automobile"
    assert to_api_items(doc, first.locator)[0]["sentence_ids"] == [0]


def test_typed_sources_and_benchmark():
    doc, scope, index = setup_index(["automobile"], types=TYPES)
    hits = index.search("car", scope=scope)
    assert {h.source.source_type for h in hits} == TYPES
    for hit in hits:
        assert reconstruct(doc, hit.locator) == hit.source.raw
    data = row(["automobile"])
    data["qas"] = {"question_id": ["q1"], "question": ["car"],
                   "answers": [{"answer": [{"evidence": ["automobile"]}]}]}
    factory = partial(Semantic, encoder=Encoder())
    result = evaluate([data], index_factory=factory)
    assert result["recall@1"] == result["mrr"] == 1
    assert result["ranking_sha256"] == evaluate([data], index_factory=factory)["ranking_sha256"]


@pytest.mark.parametrize("change", [{"doc_id": "other"}, {"workspace_id": "other"},
                                    {"document_version": "other"}, {"source_types": TYPES}])
def test_scope_checked_before_encoding(change):
    doc, scope, index = setup_index(["road"])
    wrong = replace(scope, **change)
    with pytest.raises(PermissionError):
        index.search("unencodable", scope=wrong)
    if "doc_id" in change or "document_version" in change:
        with pytest.raises(PermissionError):
            Semantic(doc, scope=wrong, encoder=Encoder())


def test_empty_inputs_and_limits():
    _, scope, empty = setup_index(["", "!!!"])
    assert empty.search("car", scope=scope) == []
    _, scope, index = setup_index(["road"])
    for query in ("", "  ", "!!!", "unknown"):
        assert index.search(query, scope=scope) == []
    assert index.search("car", scope=scope, top_k=0) == []
    for invalid in (-1, True, 1.5):
        with pytest.raises(ValueError):
            index.search("car", scope=scope, top_k=invalid)


@pytest.mark.parametrize("bad", [[[np.nan]], [[np.inf]], [[]], [], [[1], [2]]])
def test_invalid_embeddings_rejected(bad):
    class Broken:
        def encode(self, sentences):
            return np.array(bad)

    doc, scope, _ = setup_index(["road"])
    with pytest.raises(ValueError):
        Semantic(doc, scope=scope, encoder=Broken())
