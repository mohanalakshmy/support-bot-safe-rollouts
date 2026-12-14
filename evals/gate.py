"""Apply the per-category release gate to a Promptfoo results file.

Usage: python -m evals.gate evals/results/latest.json [--gate evals/gate.yaml]
Exits 1 when any category has more failures than allowed. Writes a Markdown
report (with the reason each question failed) to $GITHUB_STEP_SUMMARY when
running inside GitHub Actions.
"""
import argparse
import os
import sys
from pathlib import Path

import yaml

from evals.results_io import Row, load_rows, pass_rates


def evaluate(rates: dict[str, tuple[int, int]], max_failures: dict[str, int]) -> tuple[bool, str]:
    lines = ["| Category | Passed | Failures | Allowed failures | Status |", "|---|---|---|---|---|"]
    ok = True
    for category, allowed in max_failures.items():
        passed, total = rates.get(category, (0, 0))
        failures = total - passed
        good = total > 0 and failures <= allowed
        ok = ok and good
        lines.append(f"| {category} | {passed}/{total} | {failures} | {allowed} | {'✅' if good else '❌'} |")
    return ok, "\n".join(lines)


def failure_table(rows: list[Row]) -> str:
    failed = [r for r in rows if not r.passed]
    if not failed:
        return ""
    lines = ["| Id | Question | Why it failed | Bot output (start) |", "|---|---|---|---|"]
    for r in failed:
        cell = lambda t, n: t[:n].replace("|", "\\|").replace("\n", " ")  # noqa: E731
        lines.append(f"| `{r.id}` | {cell(r.question, 80)} | {cell(r.fail_reason, 160)} | {cell(r.output, 160)} |")
    return "\n<details open><summary>Failed questions</summary>\n\n" + "\n".join(lines) + "\n</details>\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("results")
    parser.add_argument("--gate", default=str(Path(__file__).with_name("gate.yaml")))
    parser.add_argument("--title", default="Eval gate")
    args = parser.parse_args()

    rows = load_rows(args.results)
    ok, table = evaluate(pass_rates(rows), yaml.safe_load(Path(args.gate).read_text()))
    report = f"## {args.title}: {'PASSED' if ok else 'FAILED'}\n\n{table}\n{failure_table(rows)}"
    print(report)
    if summary := os.getenv("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write(report)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
