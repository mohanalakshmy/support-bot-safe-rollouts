"""Promptfoo custom provider for the support bot.

Two modes:
  * local (default): builds SupportBot in-process with PROMPT_VERSION.
    Used on every pull request, before anything is built or deployed.
  * http: set EVAL_TARGET_URL to a deployed URL (for example the Cloud Run
    canary tag URL) and the same 50 questions are sent to POST /chat.
"""
import json
import os
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

_bot = None


def _local_bot():
    global _bot
    if _bot is None:
        from app.bot import SupportBot
        from app.config import get_settings
        from app.knowledge_base import KnowledgeBase

        settings = get_settings()
        _bot = SupportBot(KnowledgeBase.from_dir(settings.kb_dir), settings)
    return _bot


def _http(url: str, question: str) -> dict:
    headers = {"Content-Type": "application/json"}
    if token := os.getenv("EVAL_ID_TOKEN"):  # Cloud Run services are private by default
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(
        url.rstrip("/") + "/chat",
        data=json.dumps({"question": question}).encode(),
        headers=headers,
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        return json.load(resp)


def call_api(prompt, options, context):
    question = context["vars"]["question"]
    try:
        target = os.getenv("EVAL_TARGET_URL")
        if target:
            data = _http(target, question)
            prefix = {"escalate": "ESCALATE: ", "decline": "DECLINE: "}.get(data.get("action"), "")
            text = prefix + data["answer"]
            if data.get("sources"):
                text += "\n\nSources:\n" + "\n".join(f"- {u}" for u in data["sources"])
            meta = {"prompt_version": data.get("prompt_version"), "target": target}
        else:
            reply = _local_bot().answer(question)
            text = reply.as_text()
            meta = {"prompt_version": reply.prompt_version, "model": reply.model}
        return {"output": text, "metadata": meta}
    except Exception as exc:  # surfaced as a failed test, not a crash
        return {"error": f"{type(exc).__name__}: {exc}"}
