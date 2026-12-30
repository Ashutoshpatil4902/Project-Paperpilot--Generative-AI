"""CORE_PAPER_IDS chooses exactly which QASPER papers the AI core loads (Part 2).

The QASPER loader is replaced with a few made-up rows, so no download is needed.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from paperpilot.app import main
from paperpilot.app.config import MAX_CORE_PAPER_IDS, Settings, load_settings
from paperpilot.app.main import create_configured_app, papers_by_id
from paperpilot.core import bootstrap, dataset, documents
from paperpilot.core.documents import from_upload

ROWS = [{"id": paper_id, "title": f"Paper {paper_id}"}
        for paper_id in ("1605.06083", "1704.06194", "1811.00001", "2002.01664", "1909.00002")]


class Encoder:
    def encode(self, texts):
        import numpy as np

        return np.ones((len(texts), 2))


@pytest.fixture
def qasper(monkeypatch):
    """Records each split loaded and each row read, and fails if the count path is used."""
    seen = {"splits": [], "rows": 0}

    def load_qasper(split):
        seen["splits"].append(split)
        for row in ROWS:
            seen["rows"] += 1
            yield row

    def from_qasper(row):
        text = f"This is {row['title']}."
        return from_upload(row["id"], title=row["title"], abstract="", parser_version="v1",
                           source_bytes=text.encode(), sections=[("Introduction", [text])])

    monkeypatch.setattr(dataset, "load_qasper", load_qasper)
    monkeypatch.setattr(documents, "from_qasper", from_qasper)
    monkeypatch.setattr(bootstrap, "cached_encoder", lambda: Encoder())
    monkeypatch.setattr(bootstrap, "development_papers",
                        lambda *_: pytest.fail("CORE_PAPERS was used although IDs were given"))
    return seen


def settings(tmp_path, ids) -> Settings:
    return Settings("core", tmp_path / "sessions", 5, "", core_paper_ids=ids)


def test_the_named_papers_are_loaded_in_the_order_given(tmp_path, qasper):
    ids = ("2002.01664", "1605.06083")
    api = TestClient(create_configured_app(settings(tmp_path, ids)))
    assert api.get("/api/health").json() == {"status": "ok", "backend": "core"}
    # The fake builds papers with from_upload, which prefixes its IDs with "upload:".
    assert [p["doc_id"] for p in api.get("/api/papers").json()] == [f"upload:{i}" for i in ids]
    assert qasper["splits"] == ["validation"]
    assert qasper["rows"] == 4  # stops reading once every paper is found


def test_a_missing_paper_stops_the_core_with_its_id_in_the_log(tmp_path, qasper, caplog):
    api = TestClient(create_configured_app(settings(tmp_path, ("1605.06083", "2101.99999"))))
    r = api.get("/api/papers")
    assert r.status_code == 503 and r.json()["error"]["code"] == "backend_unavailable"
    assert "2101.99999" not in r.text  # details stay in the server log
    assert "2101.99999" in caplog.text and "validation split" in caplog.text


def test_the_held_out_split_is_never_read(qasper):
    with pytest.raises(ValueError, match="CORE_SPLIT"):
        papers_by_id("test", ("1605.06083",))
    assert qasper["splits"] == []


def test_without_ids_the_paper_count_is_still_used(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(bootstrap, "development_papers",
                        lambda split, n: calls.append((split, n)) or [])
    monkeypatch.setattr(main, "papers_by_id", lambda *_: pytest.fail("IDs path used"))
    create_configured_app(Settings("core", tmp_path, 5, "", core_papers=3))
    assert calls == [("validation", 3)]


@pytest.mark.parametrize(("raw", "ids"), [
    ("", ()),
    ("   ", ()),
    ("1605.06083", ("1605.06083",)),
    (" 1605.06083 , 1704.06194 ", ("1605.06083", "1704.06194")),
    ("1909.00002,1605.06083", ("1909.00002", "1605.06083")),
])
def test_paper_ids_are_read_from_the_environment(monkeypatch, raw, ids):
    monkeypatch.setenv("CORE_PAPER_IDS", raw)
    assert load_settings().core_paper_ids == ids


@pytest.mark.parametrize("raw", [
    "1605.06083,", "1605.06083,,1704.06194", "paper-1", "1605.060831", "16050.6083",
    "1605.06083;1704.06194", "../1605.06083", "1605.06083,1605.06083",
    ",".join(f"1605.{n:05d}" for n in range(MAX_CORE_PAPER_IDS + 1)),
])
def test_bad_paper_ids_are_rejected(monkeypatch, raw):
    monkeypatch.setenv("CORE_PAPER_IDS", raw)
    with pytest.raises(ValueError, match="CORE_PAPER_IDS"):
        load_settings()
