import pytest

from app.knowledge_base import KnowledgeBase, format_context, parse_article, split_sections, tokenize

ARTICLE = """---
title: Adding a new SSH key
url: https://docs.github.com/en/ssh
---
Intro text.

## Adding a key

Open Settings and click SSH and GPG keys.

## Removing a key

Click Delete next to the key.
"""


def test_parse_article_reads_front_matter():
    title, url, body = parse_article(ARTICLE)
    assert title == "Adding a new SSH key"
    assert url == "https://docs.github.com/en/ssh"
    assert body.startswith("Intro text.")


def test_split_sections_on_headings():
    sections = split_sections(*parse_article(ARTICLE))
    assert [s.title for s in sections] == [
        "Adding a new SSH key",
        "Adding a new SSH key > Adding a key",
        "Adding a new SSH key > Removing a key",
    ]


def test_split_sections_caps_length():
    body = "## Long\n" + " ".join(["word"] * 1000)
    assert len(split_sections("T", "u", body, max_words=300)) == 4


def test_tokenize_drops_stopwords():
    assert tokenize("How do I add an SSH key?") == ["add", "ssh", "key"]


def test_search_ranks_relevant_section_first(kb):
    assert kb.search("add ssh key", k=1)[0].url == "https://docs.example/ssh"


def test_search_returns_nothing_for_unrelated_query(kb):
    assert kb.search("pizza recipe") == []


def test_empty_kb_raises():
    with pytest.raises(ValueError):
        KnowledgeBase([])


def test_from_dir(tmp_path):
    (tmp_path / "a.md").write_text(ARTICLE)
    assert len(KnowledgeBase.from_dir(tmp_path).sections) == 3


def test_format_context_numbers_sections(kb):
    ctx = format_context(kb.sections[:2])
    assert ctx.startswith("[1] Adding a new SSH key") and "[2] Creating a GitHub Pages site" in ctx
    assert "no relevant" in format_context([])
