"""Offline lexical ranking, scope and source provenance regressions."""

import math
from dataclasses import replace

import pytest

from paperpilot.core.documents import from_qasper, from_upload
from paperpilot.core.evidence import reconstruct, to_api_items
from paperpilot.core.retrieval import Retriever, Scope
from paperpilot.core.retrieval.bm25 import BM25, BM25Config, tokenize


def paper(paragraphs, *, heading="Methods", captions=()):
    doc = from_qasper({
        "id": "test:paper",
        "full_text": {"section_name": [heading], "paragraphs": [paragraphs]},
        "figures_and_tables": {"caption": captions},
    })
    return doc, Scope("lab", doc.doc_id, doc.document_version)


def test_scientific_tokenization():
    assert tokenize("BERT–base/F1_score α‑β 3.14e-2 C++ C# ＧＰＵ…🧪") == [
        "bert", "base", "f1", "score", "α", "β", "3.14e-2", "c++", "c#", "gpu"
    ]
    assert tokenize("Café") == tokenize("cafe\u0301")


def test_hand_calculated_scores_and_length_normalization():
    doc, scope = paper(["a a", "a b", "b c"])
    index: Retriever = BM25(doc, scope=scope)
    hits = index.search("a", scope=scope)
    assert [hit.rank for hit in hits] == [1, 2]
    idf = math.log(1 + 1.5 / 2.5)
    assert [hit.score for hit in hits] == pytest.approx([idf * 4.4 / 3.2, idf])
    doc, scope = paper(["beta one two three", "beta"])
    assert BM25(doc, scope=scope).search("beta", scope=scope)[0].source.raw == "beta"
    flat = BM25(doc, scope=scope, config=BM25Config(k1=2, b=0))
    assert flat.search("beta", scope=scope)[0].source.raw == "beta one two three"


def test_repeated_passages_stable_order_and_top_k_prefix():
    doc, scope = paper(["beta alpha", "", "beta alpha", "alpha beta"])
    index = BM25(doc, scope=scope)
    full = index.search("alpha beta", scope=scope, top_k=99)
    assert [h.source.source_id for h in full] == [f"test:paper:s0:p{i}" for i in (0, 2, 3)]
    assert index.search("beta ALPHA alpha", scope=scope, top_k=2) == full[:2]
    assert BM25(doc, scope=scope).search("alpha beta", scope=scope) == full
    assert index.search("alpha", scope=scope, top_k=0) == []


@pytest.mark.parametrize("query", ["", "  ", "—!?...🧪", "unseen", "___"])
def test_empty_and_unknown_queries_never_pad_results(query):
    doc, scope = paper(["alpha"])
    assert BM25(doc, scope=scope).search(query, scope=scope) == []


@pytest.mark.parametrize("paragraphs", [[], [" "], ["..."]])
def test_empty_index(paragraphs):
    doc, scope = paper(paragraphs)
    assert BM25(doc, scope=scope).search("Methods", scope=scope) == []


def test_typed_sources_and_raw_quote():
    raw = "  βeta\ttrial.\r\nNext.  "
    doc, scope = paper([raw], heading="Trial", captions=["", "Trial outcomes"])
    hits = BM25(doc, scope=scope).search("trial", scope=scope)
    assert len(hits) == 1
    hit = hits[0]
    assert hit.strategy == "bm25" and hit.source.raw == raw
    assert hit.locator.document_version == doc.document_version
    assert hit.locator.doc_id == doc.doc_id
    assert reconstruct(doc, hit.locator) == raw.strip()
    assert to_api_items(doc, hit.locator)[0]["sentence_ids"] == [0, 1]
    scope = replace(scope, source_types=frozenset({"paragraph", "caption", "heading"}))
    typed = BM25(doc, scope=scope).search("trial", scope=scope)
    assert {r.source.source_id for r in typed} == {
        "test:paper:s0", "test:paper:s0:p0", "test:paper:f1"
    }
    for result in typed:
        assert reconstruct(doc, result.locator) == result.source.raw.strip()


@pytest.mark.parametrize("change", [
    {"doc_id": "unrelated"}, {"document_version": "stale"}, {"workspace_id": "other"},
    {"source_types": frozenset({"paragraph", "caption"})},
])
def test_scope_checked_before_scoring(change):
    doc, scope = paper(["sensitive"])
    index = BM25(doc, scope=scope)
    with pytest.raises(PermissionError):
        index.search("", scope=replace(scope, **change), top_k=0)
    if "doc_id" in change or "document_version" in change:
        with pytest.raises(PermissionError):
            BM25(doc, scope=replace(scope, **change))


def test_invalid_scope():
    with pytest.raises(ValueError):
        Scope("", "id", "v")
    with pytest.raises(ValueError):
        Scope("lab", "id", "v", frozenset({"all"}))


@pytest.mark.parametrize("k", [-1, 2.5, True])
def test_bad_limit(k):
    doc, scope = paper(["data"])
    with pytest.raises(ValueError):
        BM25(doc, scope=scope).search("data", scope=scope, top_k=k)


@pytest.mark.parametrize("k1,b", [(0, 0), (-1, 1), (math.inf, 1), (1, math.nan), (1, 1.1)])
def test_bad_parameters(k1, b):
    with pytest.raises(ValueError):
        BM25Config(k1=k1, b=b)


def test_long_document_rare_term_in_last_paragraph():
    doc, scope = paper(["common"] * 3000 + ["common " * 2000 + "marker"])
    hits = BM25(doc, scope=scope).search("marker common", scope=scope, top_k=3)
    assert [r.source.source_id for r in hits] == [
        "test:paper:s0:p3000", "test:paper:s0:p0", "test:paper:s0:p1"
    ]


def test_upload_indexes_isolate_documents_and_revisions_with_shared_local_positions():
    def build(key, text):
        doc = from_upload(
            key, title="Experiment", abstract="", sections=[("Results", [text])],
            parser_version="demo", source_bytes=text.encode(),
        )
        scope = Scope("lab", doc.doc_id, doc.document_version)
        return doc, scope, BM25(doc, scope=scope)

    original, scope, index = build("one", "  Protein A.  ")
    other, other_scope, other_index = build("two", "Protein B.")
    revision, new_scope, new_index = build("one", "Protein C.")
    assert original.doc_id == revision.doc_id != other.doc_id
    assert original.document_version != revision.document_version
    for doc, allowed, current in [
        (original, scope, index), (other, other_scope, other_index), (revision, new_scope, new_index)
    ]:
        hit, = current.search("protein", scope=allowed)
        assert hit.source.source_id == f"{doc.doc_id}:s0:p0"
        assert hit.locator.document_version == doc.document_version
        assert reconstruct(doc, hit.locator) == hit.source.raw.strip()
        for denied in (scope, other_scope, new_scope):
            if denied != allowed:
                with pytest.raises(PermissionError):
                    current.search("protein", scope=denied)
    assert index.search("C", scope=scope) == []
    with pytest.raises(ValueError, match="version"):
        reconstruct(revision, index.search("protein", scope=scope)[0].locator)
