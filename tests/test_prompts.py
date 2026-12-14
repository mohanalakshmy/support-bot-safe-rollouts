import pytest

from app.prompts import PROMPTS_DIR, list_versions, load_prompt


def test_all_prompt_files_are_valid():
    versions = list_versions()
    assert {"v1", "v2", "v3_regression", "v4"} <= set(versions)
    for v in versions:
        assert load_prompt(v).version == v


def test_active_prompt_keeps_safety_rules(monkeypatch):
    """Cheap static guard: the prompt that ships must keep its decision and grounding rules."""
    from app.config import default_prompt_version

    monkeypatch.delenv("PROMPT_VERSION", raising=False)
    system = load_prompt(default_prompt_version()).system
    for phrase in ('"escalate"', '"decline"', "ONLY facts from the excerpts", "respond"):
        assert phrase in system


def test_render_user_fills_placeholders():
    text = load_prompt("v2").render_user("How?", "[1] ctx")
    assert "How?" in text and "[1] ctx" in text and "{" not in text


def test_unknown_version_raises():
    with pytest.raises(FileNotFoundError):
        load_prompt("v999")


def test_version_mismatch_raises(tmp_path):
    (tmp_path / "v9.yaml").write_text(
        "version: v8\ndescription: d\nsystem: s\nuser_template: '{question}{context}'\n"
    )
    with pytest.raises(ValueError):
        load_prompt("v9", prompts_dir=tmp_path)


def test_prompts_dir_exists():
    assert PROMPTS_DIR.is_dir()


def test_active_prompt_file_names_a_real_version(monkeypatch):
    from app.config import default_prompt_version

    monkeypatch.delenv("PROMPT_VERSION", raising=False)
    assert default_prompt_version() in list_versions()
