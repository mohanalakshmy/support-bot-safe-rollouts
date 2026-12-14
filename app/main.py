"""HTTP API for the support bot (this is what runs on Cloud Run)."""
from functools import lru_cache

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from app.bot import SupportBot
from app.config import get_settings
from app.knowledge_base import KnowledgeBase

app = FastAPI(title="Support Bot with Safe Rollouts")


class ChatRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


class ChatResponse(BaseModel):
    answer: str
    action: str
    escalated: bool
    sources: list[str]
    prompt_version: str
    model: str


@lru_cache
def get_bot() -> SupportBot:
    settings = get_settings()
    return SupportBot(KnowledgeBase.from_dir(settings.kb_dir), settings)


@app.get("/healthz")
def healthz() -> dict:
    s = get_settings()
    return {"status": "ok", "prompt_version": s.prompt_version, "model": s.model}


@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest) -> ChatResponse:
    try:
        reply = get_bot().answer(req.question)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:  # e.g. Claude API unreachable or bad API key
        raise HTTPException(status_code=502, detail=f"Model call failed: {type(exc).__name__}") from exc
    return ChatResponse(**reply.__dict__, escalated=reply.escalated)
