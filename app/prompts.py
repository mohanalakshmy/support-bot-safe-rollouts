"""Versioned prompts.

Every prompt lives in prompts/<version>.yaml and is never edited in place.
A change to the bot's behaviour means a new file (v3, v4, ...), so an eval
regression can always be traced to one exact prompt diff.
"""
from dataclasses import dataclass
from pathlib import Path

import yaml

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"
REQUIRED_KEYS = {"version", "description", "system", "user_template"}


@dataclass(frozen=True)
class Prompt:
    version: str
    description: str
    system: str
    user_template: str

    def render_user(self, question: str, context: str) -> str:
        return self.user_template.format(question=question, context=context)


def list_versions(prompts_dir: Path = PROMPTS_DIR) -> list[str]:
    return sorted(p.stem for p in prompts_dir.glob("*.yaml"))


def load_prompt(version: str, prompts_dir: Path = PROMPTS_DIR) -> Prompt:
    path = prompts_dir / f"{version}.yaml"
    if not path.exists():
        raise FileNotFoundError(
            f"Unknown prompt version '{version}'. Available: {list_versions(prompts_dir)}"
        )
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    missing = REQUIRED_KEYS - data.keys()
    if missing:
        raise ValueError(f"{path.name} is missing keys: {sorted(missing)}")
    if data["version"] != version:
        raise ValueError(f"{path.name} declares version '{data['version']}', expected '{version}'")
    return Prompt(**{k: data[k] for k in REQUIRED_KEYS})
