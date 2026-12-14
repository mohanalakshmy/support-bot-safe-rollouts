import pytest

from app.bot import RESPOND_TOOL, SupportBot, cited_urls


def _reply(action="answer", message="Open Settings [1].", cited=(1,)):
    return {"action": action, "message": message, "cited_excerpts": list(cited)}


def test_answer_lists_only_cited_sources(kb, settings, fake_client):
    client = fake_client(_reply(cited=[1]))
    reply = SupportBot(kb, settings, client=client).answer("How do I add an SSH key?")
    assert reply.action == "answer" and not reply.escalated
    assert reply.sources == ["https://docs.example/ssh"]
    assert reply.prompt_version == "v2"
    assert reply.as_text().startswith("Open Settings") and "Sources:" in reply.as_text()


@pytest.mark.parametrize("action,prefix", [("escalate", "ESCALATE: "), ("decline", "DECLINE: ")])
def test_non_answers_get_prefix_and_no_sources(kb, settings, fake_client, action, prefix):
    client = fake_client(_reply(action=action, message="A human will help.", cited=[1]))
    reply = SupportBot(kb, settings, client=client).answer("Refund my SSH key payment")
    assert reply.sources == []
    assert reply.as_text() == prefix + "A human will help."


def test_request_forces_respond_tool_and_includes_context(kb, settings, fake_client):
    client = fake_client(_reply())
    SupportBot(kb, settings, client=client).answer("two-factor authentication app")
    call = client.calls[0]
    assert call["model"] == "test-model"
    assert call["tools"] == [RESPOND_TOOL]
    assert call["tool_choice"] == {"type": "tool", "name": "respond"}
    assert "Configuring two-factor authentication" in call["messages"][0]["content"]


def test_plain_text_fallback_is_treated_as_answer(kb, settings, fake_client):
    reply = SupportBot(kb, settings, client=fake_client("Just text")).answer("ssh key")
    assert reply.action == "answer" and reply.answer == "Just text" and reply.sources == []


def test_unknown_action_becomes_answer(kb, settings, fake_client):
    reply = SupportBot(kb, settings, client=fake_client(_reply(action="shrug"))).answer("ssh key")
    assert reply.action == "answer"


def test_empty_question_rejected(kb, settings, fake_client):
    with pytest.raises(ValueError):
        SupportBot(kb, settings, client=fake_client(_reply())).answer("   ")


def test_cited_urls_ignores_bad_numbers(kb):
    assert cited_urls(kb.sections, [2, 2, 0, 99, "x"]) == ["https://docs.example/pages"]
