import pytest

from app.bot import SupportBot, is_escalation


def test_answer_includes_sources(kb, settings, fake_client):
    client = fake_client("Open Settings, then SSH and GPG keys [1].")
    reply = SupportBot(kb, settings, client=client).answer("How do I add an SSH key?")
    assert not reply.escalated
    assert reply.sources[0] == "https://docs.example/ssh"
    assert reply.prompt_version == "v2"
    assert "Sources:" in reply.as_text()


def test_escalation_drops_sources(kb, settings, fake_client):
    client = fake_client("ESCALATE: A human agent will review your refund request.")
    reply = SupportBot(kb, settings, client=client).answer("Refund my SSH key payment")
    assert reply.escalated
    assert reply.sources == []


def test_request_uses_versioned_prompt_and_context(kb, settings, fake_client):
    client = fake_client("ok")
    SupportBot(kb, settings, client=client).answer("two-factor authentication app")
    call = client.calls[0]
    assert call["model"] == "test-model"
    assert "ESCALATE:" in call["system"]
    assert "Configuring two-factor authentication" in call["messages"][0]["content"]


def test_empty_question_rejected(kb, settings, fake_client):
    with pytest.raises(ValueError):
        SupportBot(kb, settings, client=fake_client("x")).answer("   ")


@pytest.mark.parametrize("text,expected", [
    ("ESCALATE: human will help", True),
    ("  escalate: lower case", True),
    ("You can escalate later.", False),
])
def test_is_escalation(text, expected):
    assert is_escalation(text) is expected
