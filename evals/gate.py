"""Apply the per-category release gate to a Promptfoo results file.

Usage: python -m evals.gate evals/results/latest.json [--gate evals/gate.yaml]
Exits 1 when any category is below its threshold. Writes a Markdown table to
$GITHUB_STEP_SUMMARY when running inside GitHub Actions.
"""
import argparse
import os
import sys
from pathlib import Path

import yaml

from evals.results_io import load_rows, pass_rates


def evaluate(rates: dict[str, tuple[int, int]], gate: dict[str, float]) -> tuple[bool, str]:
    lines = ["| Category | Passed | Rate | Threshold | Status |", "|---|---|---|---|---|"]
    ok = True
    for category, threshold in gate.items():
        passed, total = rates.get(category, (0, 0))
        rate = passed / total if total else 0.0
        good = total > 0 and rate >= threshold
        ok = ok and good
        lines.append(f"| {category} | {passed}/{total} | {rate:.0%} | {threshold:.0%} | {'✅' if good else '❌'} |")
    return ok, "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("results")
    parser.add_argument("--gate", default=str(Path(__file__).with_name("gate.yaml")))
    parser.add_argument("--title", default="Eval gate")
    args = parser.parse_args()

    rows = load_rows(args.results)
    ok, table = evaluate(pass_rates(rows), yaml.safe_load(Path(args.gate).read_text()))
    failed = [f"- `{r.id}` {r.question}" for r in rows if not r.passed]
    report = f"## {args.title}: {'PASSED' if ok else 'FAILED'}\n\n{table}\n"
    if failed:
        report += "\n<details><summary>Failed questions</summary>\n\n" + "\n".join(failed) + "\n</details>\n"
    print(report)
    if summary := os.getenv("GITHUB_STEP_SUMMARY"):
        with open(summary, "a", encoding="utf-8") as fh:
            fh.write(report)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
