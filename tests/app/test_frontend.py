"""The backend serves the web interface (Part 2)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from paperpilot.app.answer_backend import MockBackend
from paperpilot.app.config import Settings
from paperpilot.app.main import WEB_DIR, create_app


def make_client(tmp_path) -> TestClient:
    settings = Settings(answer_backend="mock", session_dir=tmp_path, answer_timeout_seconds=5, mock_fail="")
    return TestClient(create_app(settings, MockBackend()))


def test_index_page_is_served(tmp_path):
    r = make_client(tmp_path).get("/")
    assert r.status_code == 200
    assert "<title>PaperPilot</title>" in r.text
    for element_id in ("paper-select", "messages", "evidence", "section-nav"):
        assert f'id="{element_id}"' in r.text


def test_static_assets_are_served(tmp_path):
    client = make_client(tmp_path)
    assert client.get("/static/app.js").status_code == 200
    assert client.get("/static/styles.css").status_code == 200


def test_frontend_never_uses_innerhtml():
    # Paper text comes from the server; inserting it as HTML would allow injection.
    code = (WEB_DIR / "app.js").read_text(encoding="utf-8")
    assert ".innerHTML" not in code
