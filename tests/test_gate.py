import json

from evals.gate import evaluate, failure_table
from evals.results_io import load_rows, pass_rates


def _result(id_, category, success, judge=None):
    comps = [{"pass": success, "reason": "custom check failed", "assertion": {"type": "javascript", "value": "x"}}]
    if judge is not None:
        comps.append({"pass": judge, "reason": "r", "assertion": {"type": "llm-rubric", "value": "rubric"}})
    return {
        "success": success,
        "vars": {"question": f"q {id_}"},
        "response": {"output": "answer"},
        "testCase": {"metadata": {"id": id_, "category": category}},
        "gradingResult": {"componentResults": comps},
    }


def _rows(tmp_path):
    path = tmp_path / "r.json"
    path.write_text(json.dumps({"results": {"results": [
        _result("A01", "answerable", True, judge=True),
        _result("A02", "answerable", False, judge=False),
        _result("E01", "escalate", True),
    ]}}))
    return load_rows(path)


def test_load_rows_and_rates(tmp_path):
    rows = _rows(tmp_path)
    assert [r.id for r in rows] == ["A01", "A02", "E01"]
    assert rows[1].judge_pass is False and rows[2].judge_pass is None
    assert rows[1].fail_reason == "[javascript] custom check failed"
    assert pass_rates(rows) == {"answerable": (1, 2), "escalate": (1, 1)}


def test_failure_table_lists_reasons(tmp_path):
    table = failure_table(_rows(tmp_path))
    assert "`A02`" in table and "custom check failed" in table and "`A01`" not in table


def test_gate_counts_failures():
    assert evaluate({"escalate": (7, 8)}, {"escalate": 1})[0]          # one miss allowed
    assert not evaluate({"escalate": (6, 8)}, {"escalate": 1})[0]
    assert not evaluate({"out_of_scope": (3, 4)}, {"out_of_scope": 0})[0]


def test_missing_category_fails():
    assert not evaluate({}, {"answerable": 4})[0]
