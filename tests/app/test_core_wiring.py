"""ANSWER_BACKEND=core starts Part 1's AI core from the normal app (Part 2).

No dataset download or model is needed: the QASPER loader and the encoder are replaced
with a small parsed paper and a fixed encoder.
"""

from __future__ import annotations

import numpy as np
import pytest
from fastapi.testclient import TestClient

from paperpilot.app.config import Settings, load_settings
from paperpilot.app.main import create_configured_app
from paperpilot.core import bootstrap
from paperpilot.core.documents import from_upload

TEXT = "The research team ran ten training trials."


class Encoder:
    def encode(self, texts):
        return np.ones((len(texts), 2))


def core_settings(tmp_path, **kwargs) -> Settings:
    return Settings("core", tmp_path / "sessions", 5, "", **kwargs)


@pytest.fixture
def fake_part1(monkeypatch):
    calls = []

    def development_papers(split, limit):
        calls.append((split, limit))
        return [from_upload("example", title="Example", abstract="", parser_version="v1",
                            source_bytes=TEXT.encode(), sections=[("Methods", [TEXT])])]

    monkeypatch.setattr(bootstrap, "development_papers", development_papers)
    monkeypatch.setattr(bootstrap, "cached_encoder", lambda: Encoder())
    return calls


def test_core_backend_answers_from_the_normal_app(tmp_path, fake_part1):
    api = TestClient(create_configured_app(core_settings(tmp_path, core_split="train", core_papers=3)))
    assert fake_part1 == [("train", 3)]
    assert api.get("/api/health").json()["backend"] == "core"
    doc_id = api.get("/api/papers").json()[0]["doc_id"]

    sid = api.post("/api/sessions", json={"doc_id": doc_id}).json()["session_id"]
    r = api.post(f"/api/sessions/{sid}/questions", json={"question": "How many training trials did the team run?"})
    assert r.status_code == 200
    record = r.json()
    assert record["status"] == "supported"
    assert record["evidence"][0]["quote"] == TEXT
    # Sessions for the real core are kept apart from mock sessions (Part 1 scopes them).
    assert list((tmp_path / "sessions" / "core").iterdir())


def test_core_that_cannot_start_gives_a_clear_503(tmp_path, monkeypatch):
    def no_data(split, limit):
        raise FileNotFoundError("QASPER validation split is not downloaded")

    monkeypatch.setattr(bootstrap, "development_papers", no_data)
    api = TestClient(create_configured_app(core_settings(tmp_path)))
    assert api.get("/api/health").status_code == 200  # the server still runs
    r = api.get("/api/papers")
    assert r.status_code == 503
    error = r.json()["error"]
    assert error["code"] == "backend_unavailable" and not error["retryable"]
    assert "not downloaded" in error["message"] and "ANSWER_BACKEND=mock" in error["message"]


def test_mock_is_still_the_default(tmp_path, fake_part1):
    api = TestClient(create_configured_app(Settings("mock", tmp_path, 5, "")))
    assert api.get("/api/health").json()["backend"] == "mock"
    assert fake_part1 == []  # Part 1 is not loaded at all


@pytest.mark.parametrize(
    ("name", "value"),
    [("CORE_SPLIT", "test"), ("CORE_PAPERS", "0"), ("CORE_PAPERS", "five"), ("CORE_MODEL", "gpt")],
)
def test_bad_core_settings_are_rejected(monkeypatch, name, value):
    # "test" is the held-out evaluation split, so the app must never load it.
    monkeypatch.setenv(name, value)
    with pytest.raises(ValueError, match=name):
        load_settings()
