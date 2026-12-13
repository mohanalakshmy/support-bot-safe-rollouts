"""The support bot: retrieve help-center sections, then ask Claude to answer."""
from dataclasses import dataclass, field

from app.config import Settings, get_settings
from app.knowledge_base import KnowledgeBase, Section, format_context
from app.prompts import Prompt, load_prompt

ESCALATE_TOKEN = "ESCALATE:"


@dataclass
class BotReply:
    answer: str
    escalated: bool
    sources: list[str] = field(default_factory=list)
    prompt_version: str = ""
    model: str = ""

    def as_text(self) -> str:
        """Plain-text form used by the Promptfoo evals."""
        if not self.sources:
            return self.answer
        return self.answer + "\n\nSources:\n" + "\n".join(f"- {u}" for u in self.sources)


def is_escalation(text: str) -> bool:
    return text.strip().upper().startswith(ESCALATE_TOKEN)


def unique_urls(sections: list[Section]) -> list[str]:
    seen: list[str] = []
    for s in sections:
        if s.url and s.url not in seen:
            seen.append(s.url)
    return seen


class SupportBot:
    def __init__(self, kb: KnowledgeBase, settings: Settings | None = None,
                 prompt: Prompt | None = None, client=None):
        self.settings = settings or get_settings()
        self.prompt = prompt or load_prompt(self.settings.prompt_version)
        self.kb = kb
        if client is None:
            import anthropic  # imported lazily so unit tests need no API key

            client = anthropic.Anthropic(api_key=self.settings.anthropic_api_key or None)
        self.client = client

    def answer(self, question: str) -> BotReply:
        question = question.strip()
        if not question:
            raise ValueError("Question must not be empty")
        sections = self.kb.search(question, k=self.settings.top_k)
        response = self.client.messages.create(
            model=self.settings.model,
            max_tokens=self.settings.max_tokens,
            system=self.prompt.system,
            messages=[{"role": "user",
                       "content": self.prompt.render_user(question, format_context(sections))}],
        )
        text = "".join(b.text for b in response.content if getattr(b, "type", "") == "text").strip()
        escalated = is_escalation(text)
        return BotReply(
            answer=text,
            escalated=escalated,
            sources=[] if escalated else unique_urls(sections),
            prompt_version=self.prompt.version,
            model=self.settings.model,
        )
