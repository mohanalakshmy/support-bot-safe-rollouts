"""The support bot: retrieve help-center sections, then ask Claude to answer.

Claude must reply through one forced tool call, `respond`, so the decision
(answer / escalate / decline) and the cited excerpts come back as structured
fields. Earlier versions asked for a text prefix like "ESCALATE:", which the
model sometimes wrapped in Markdown or put after a sentence, and the evals then
scored a correct decision as wrong.
"""
from dataclasses import dataclass, field

from app.config import Settings, get_settings
from app.knowledge_base import KnowledgeBase, Section, format_context
from app.prompts import Prompt, load_prompt

ACTIONS = ("answer", "escalate", "decline")
PREFIX = {"escalate": "ESCALATE: ", "decline": "DECLINE: ", "answer": ""}

RESPOND_TOOL = {
    "name": "respond",
    "description": (
        "Send your reply to the user. action='answer' for a help-center answer, "
        "'escalate' to hand the case to a human agent, 'decline' for requests that "
        "are not about GitHub at all."
    ),
    "input_schema": {
        "type": "object",
        "properties": {
            "action": {"type": "string", "enum": list(ACTIONS)},
            "message": {"type": "string", "description": "The text the user will see."},
            "cited_excerpts": {
                "type": "array",
                "items": {"type": "integer"},
                "description": "Numbers of the excerpts the answer relies on, e.g. [1, 3].",
            },
        },
        "required": ["action", "message", "cited_excerpts"],
    },
}


@dataclass
class BotReply:
    answer: str
    action: str
    sources: list[str] = field(default_factory=list)
    prompt_version: str = ""
    model: str = ""

    @property
    def escalated(self) -> bool:
        return self.action == "escalate"

    def as_text(self) -> str:
        """Plain-text form used by the Promptfoo evals: '<PREFIX>message' + sources."""
        text = PREFIX[self.action] + self.answer
        if self.sources:
            text += "\n\nSources:\n" + "\n".join(f"- {u}" for u in self.sources)
        return text


def cited_urls(sections: list[Section], cited: list[int]) -> list[str]:
    """URLs of the excerpts the model cited (1-based), de-duplicated, in order."""
    urls: list[str] = []
    for n in cited:
        if isinstance(n, int) and 1 <= n <= len(sections):
            url = sections[n - 1].url
            if url and url not in urls:
                urls.append(url)
    return urls


def parse_response(response) -> dict:
    for block in response.content:
        if getattr(block, "type", "") == "tool_use" and block.name == "respond":
            data = dict(block.input)
            if data.get("action") not in ACTIONS:
                data["action"] = "answer"
            return data
    # Fallback: the model answered in plain text instead of calling the tool.
    text = "".join(getattr(b, "text", "") for b in response.content).strip()
    return {"action": "answer", "message": text, "cited_excerpts": []}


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
            tools=[RESPOND_TOOL],
            tool_choice={"type": "tool", "name": "respond"},
            messages=[{"role": "user",
                       "content": self.prompt.render_user(question, format_context(sections))}],
        )
        data = parse_response(response)
        action = data["action"]
        return BotReply(
            answer=str(data.get("message", "")).strip(),
            action=action,
            sources=cited_urls(sections, data.get("cited_excerpts") or []) if action == "answer" else [],
            prompt_version=self.prompt.version,
            model=self.settings.model,
        )
