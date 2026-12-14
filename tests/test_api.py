from fastapi.testclient import TestClient

from app import main
from app.bot import SupportBot


def test_healthz_reports_prompt_version(monkeypatch):
    monkeypatch.setenv("PROMPT_VERSION", "v2")
    r = TestClient(main.app).get("/healthz")
    assert r.status_code == 200 and r.json()["prompt_version"] == "v2"


def test_chat_endpoint(monkeypatch, kb, settings, fake_client):
    bot = SupportBot(kb, settings, client=fake_client({"action": "answer", "message": "Use Settings [1].", "cited_excerpts": [1]}))
    monkeypatch.setattr(main, "get_bot", lambda: bot)
    r = TestClient(main.app).post("/chat", json={"question": "add ssh key"})
    assert r.status_code == 200
    assert r.json()["sources"][0] == "https://docs.example/ssh"


def test_chat_rejects_empty_body():
    assert TestClient(main.app).post("/chat", json={"question": ""}).status_code == 422


def test_chat_returns_502_when_model_fails(monkeypatch, kb, settings):
    class Broken:
        def __init__(self):
            self.messages = self

        def create(self, **kwargs):
            raise RuntimeError("down")

    bot = SupportBot(kb, settings, client=Broken())
    monkeypatch.setattr(main, "get_bot", lambda: bot)
    r = TestClient(main.app).post("/chat", json={"question": "add ssh key"})
    assert r.status_code == 502
