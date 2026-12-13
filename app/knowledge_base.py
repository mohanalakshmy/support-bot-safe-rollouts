"""Load help-center articles and retrieve the most relevant sections with BM25."""
import re
from dataclasses import dataclass
from pathlib import Path

from rank_bm25 import BM25Okapi

TOKEN_RE = re.compile(r"[a-z0-9]+")
STOPWORDS = {
    "a", "an", "the", "is", "are", "to", "of", "and", "or", "in", "on", "for", "my",
    "i", "how", "do", "can", "what", "you", "your", "it", "with", "be", "this", "that",
}


@dataclass(frozen=True)
class Section:
    title: str
    url: str
    text: str


def tokenize(text: str) -> list[str]:
    return [t for t in TOKEN_RE.findall(text.lower()) if t not in STOPWORDS]


def parse_article(raw: str) -> tuple[str, str, str]:
    """Return (title, url, body) from an article saved by scripts/fetch_help_center.py."""
    title, url, body = "", "", raw
    if raw.startswith("---"):
        _, header, body = raw.split("---", 2)
        for line in header.strip().splitlines():
            key, _, value = line.partition(":")
            if key.strip() == "title":
                title = value.strip()
            elif key.strip() == "url":
                url = value.strip()
    return title, url, body.strip()


def split_sections(title: str, url: str, body: str, max_words: int = 350) -> list[Section]:
    """Split an article on '## ' headings, then cap each piece at max_words."""
    sections: list[Section] = []
    for block in re.split(r"\n(?=## )", body):
        heading = block.splitlines()[0].lstrip("# ").strip() if block.startswith("## ") else ""
        words = block.split()
        for i in range(0, max(len(words), 1), max_words):
            chunk = " ".join(words[i : i + max_words]).strip()
            if chunk:
                name = f"{title} > {heading}" if heading else title
                sections.append(Section(title=name, url=url, text=chunk))
    return sections


class KnowledgeBase:
    def __init__(self, sections: list[Section]):
        if not sections:
            raise ValueError("Knowledge base is empty. Run `make fetch` first.")
        self.sections = sections
        self._bm25 = BM25Okapi([tokenize(s.title + " " + s.text) for s in sections])

    @classmethod
    def from_dir(cls, kb_dir: Path) -> "KnowledgeBase":
        sections: list[Section] = []
        for path in sorted(Path(kb_dir).glob("*.md")):
            sections.extend(split_sections(*parse_article(path.read_text(encoding="utf-8"))))
        return cls(sections)

    def search(self, query: str, k: int = 4) -> list[Section]:
        scores = self._bm25.get_scores(tokenize(query))
        ranked = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)
        return [self.sections[i] for i in ranked[:k] if scores[i] > 0]


def format_context(sections: list[Section]) -> str:
    if not sections:
        return "(no relevant help-center articles found)"
    return "\n\n".join(
        f"[{i}] {s.title}\nURL: {s.url}\n{s.text}" for i, s in enumerate(sections, start=1)
    )
