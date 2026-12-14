from types import SimpleNamespace

import pytest

from app.config import Settings
from app.knowledge_base import KnowledgeBase, Section


class FakeClient:
    """Stands in for anthropic.Anthropic so unit tests never call the API.

    reply: a dict -> returned as a `respond` tool call; a str -> returned as plain text.
    """

    def __init__(self, reply):
        self.reply = reply
        self.calls: list[dict] = []
        self.messages = self

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if isinstance(self.reply, dict):
            block = SimpleNamespace(type="tool_use", name="respond", input=self.reply)
        else:
            block = SimpleNamespace(type="text", text=self.reply)
        return SimpleNamespace(content=[block])


@pytest.fixture
def kb() -> KnowledgeBase:
    return KnowledgeBase([
        Section("Adding a new SSH key", "https://docs.example/ssh",
                "Copy the SSH public key, open Settings, click SSH and GPG keys, then New SSH key."),
        Section("Creating a GitHub Pages site", "https://docs.example/pages",
                "Create a repository, add an index file, then enable Pages under Settings."),
        Section("Configuring two-factor authentication", "https://docs.example/2fa",
                "Use a TOTP app, a security key or passkey as your second factor."),
    ])


@pytest.fixture
def settings() -> Settings:
    return Settings(anthropic_api_key="test", model="test-model", prompt_version="v2", top_k=2)


@pytest.fixture
def fake_client():
    return FakeClient
