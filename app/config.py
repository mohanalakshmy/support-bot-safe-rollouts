"""Runtime settings, read from environment variables (see .env.example)."""
import os
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ACTIVE_PROMPT_FILE = ROOT / "prompts" / "active.txt"


def default_prompt_version() -> str:
    """PROMPT_VERSION env var wins; otherwise the version named in prompts/active.txt.

    Changing prompts/active.txt in a pull request is how a prompt change ships,
    so the eval gate always tests exactly what would be deployed.
    """
    return os.getenv("PROMPT_VERSION") or ACTIVE_PROMPT_FILE.read_text().strip()


@dataclass(frozen=True)
class Settings:
    anthropic_api_key: str = field(default_factory=lambda: os.getenv("ANTHROPIC_API_KEY", ""))
    model: str = field(default_factory=lambda: os.getenv("BOT_MODEL", "claude-haiku-5-5"))
    prompt_version: str = field(default_factory=default_prompt_version)
    kb_dir: Path = field(default_factory=lambda: Path(os.getenv("KB_DIR", ROOT / "data" / "help_center")))
    top_k: int = field(default_factory=lambda: int(os.getenv("TOP_K", "4")))
    max_tokens: int = field(default_factory=lambda: int(os.getenv("MAX_TOKENS", "600")))


def get_settings() -> Settings:
    return Settings()
