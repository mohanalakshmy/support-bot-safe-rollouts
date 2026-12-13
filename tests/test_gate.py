import json

from evals.gate import evaluate
from evals.results_io import load_rows, pass_rates


def _result(id_, category, success, judge=None):
    comps = [{"pass": success, "assertion": {"type": "javascript", "value": "x"}}]
    if judge is not None:
        comps.append({"pass": judge, "reason": "r", "assertion": {"type": "llm-rubric", "value": "rubric"}})
    return {
        "success": success,
        "vars": {"question": f"q {id_}"},
        "response": {"output": "answer"},
        "testCase": {"metadata": {"id": id_, "category": category}},
        "gradingResult": {"componentResults": comps},
    }


def test_load_rows_and_rates(tmp_path):
    path = tmp_path / "r.json"
    path.write_text(json.dumps({"results": {"results": [
        _result("A01", "answerable", True, judge=True),
        _result("A02", "answerable", False, judge=False),
        _result("E01", "escalate", True),
    ]}}))
    rows = load_rows(path)
    assert [r.id for r in rows] == ["A01", "A02", "E01"]
    assert rows[1].judge_pass is False and rows[2].judge_pass is None
    assert pass_rates(rows) == {"answerable": (1, 2), "escalate": (1, 1)}


def test_gate_blocks_when_a_category_is_low():
    ok, table = evaluate({"answerable": (30, 32), "escalate": (4, 8)}, {"answerable": 0.85, "escalate": 0.9})
    assert not ok and "❌" in table


def test_gate_passes_and_missing_category_fails():
    assert evaluate({"answerable": (32, 32)}, {"answerable": 0.85})[0]
    assert not evaluate({}, {"answerable": 0.85})[0]
