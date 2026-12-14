"""Read a Promptfoo results file into simple per-test rows.

Shared by the release gate (evals/gate.py) and the research scripts.
"""
import json
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Row:
    id: str
    category: str
    question: str
    output: str
    passed: bool
    judge_pass: bool | None  # verdict of the llm-rubric (LLM-as-judge) check, if any
    judge_reason: str
    rubric: str
    fail_reason: str = ""   # first failing check, or the provider error


def _metadata(r: dict) -> dict:
    return (r.get("testCase") or {}).get("metadata") or r.get("metadata") or {}


def load_rows(path: str | Path) -> list[Row]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    results = data.get("results", data)
    results = results.get("results", results) if isinstance(results, dict) else results
    rows: list[Row] = []
    for r in results:
        meta = _metadata(r)
        judge_pass, judge_reason, rubric = None, "", ""
        fail_reason = r.get("error") or ""
        for comp in (r.get("gradingResult") or {}).get("componentResults") or []:
            assertion = comp.get("assertion") or {}
            if not comp.get("pass") and not fail_reason:
                fail_reason = f"[{assertion.get('type', '?')}] {comp.get('reason', '')}"
            if assertion.get("type") == "llm-rubric":
                judge_pass = bool(comp.get("pass"))
                judge_reason = comp.get("reason", "")
                rubric = assertion.get("value", "")
        rows.append(Row(
            id=meta.get("id", ""),
            category=meta.get("category", "unknown"),
            question=(r.get("vars") or {}).get("question", ""),
            output=str((r.get("response") or {}).get("output", "")),
            passed=bool(r.get("success")),
            judge_pass=judge_pass,
            judge_reason=judge_reason,
            rubric=rubric,
            fail_reason=" ".join(str(fail_reason).split()),
        ))
    return sorted(rows, key=lambda x: x.id)


def pass_rates(rows: list[Row]) -> dict[str, tuple[int, int]]:
    """category -> (passed, total)"""
    out: dict[str, tuple[int, int]] = {}
    for row in rows:
        p, t = out.get(row.category, (0, 0))
        out[row.category] = (p + row.passed, t + 1)
    return out
