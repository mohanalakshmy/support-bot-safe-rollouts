"""RQ1: How well does the LLM judge agree with human labels?

Step 1 - make a blind labelling sheet (the judge's verdict is NOT shown):
    python -m research.judge_agreement template evals/results/latest.json research/labels/me.csv
Step 2 - fill in the human_pass column with 1 (correct) or 0 (wrong) for each row.
Step 3 - compare:
    python -m research.judge_agreement compare evals/results/latest.json research/labels/me.csv
"""
import argparse
import csv
import sys
from pathlib import Path

from evals.results_io import load_rows
from research.stats import bootstrap_ci, cohens_kappa

FIELDS = ["id", "category", "question", "rubric", "bot_answer", "human_pass", "notes"]


def make_template(results: Path, out: Path) -> int:
    rows = [r for r in load_rows(results) if r.judge_pass is not None]
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=FIELDS)
        writer.writeheader()
        for r in rows:
            writer.writerow({"id": r.id, "category": r.category, "question": r.question,
                             "rubric": r.rubric, "bot_answer": r.output, "human_pass": "", "notes": ""})
    print(f"wrote {len(rows)} rows to {out}. Fill in human_pass with 1 or 0.")
    return 0


def compare(results: Path, labels: Path) -> int:
    judge = {r.id: r for r in load_rows(results) if r.judge_pass is not None}
    with labels.open(encoding="utf-8") as fh:
        human = {row["id"]: row["human_pass"].strip() == "1"
                 for row in csv.DictReader(fh) if row["human_pass"].strip() in ("0", "1")}
    ids = sorted(set(judge) & set(human))
    if len(ids) < 5:
        print(f"Only {len(ids)} labelled rows overlap; label more first.")
        return 1
    j = [judge[i].judge_pass for i in ids]
    h = [human[i] for i in ids]
    agree = sum(x == y for x, y in zip(j, h)) / len(ids)
    kappa = cohens_kappa(h, j)
    lo, hi = bootstrap_ci(h, j)
    tp = sum(x and y for x, y in zip(h, j))
    fp = sum(y and not x for x, y in zip(h, j))  # judge passed, human failed: the dangerous case
    fn = sum(x and not y for x, y in zip(h, j))
    tn = len(ids) - tp - fp - fn
    print(f"n = {len(ids)} rubric-graded answers")
    print(f"raw agreement     = {agree:.1%}")
    print(f"Cohen's kappa     = {kappa:.2f}  (95% bootstrap CI {lo:.2f} to {hi:.2f})")
    print("confusion (rows = human, cols = judge):")
    print(f"              judge pass  judge fail\n  human pass  {tp:>10}  {fn:>10}\n  human fail  {fp:>10}  {tn:>10}")
    print(f"judge false-pass rate (lenient errors) = {fp / max(fp + tn, 1):.1%}")
    for i in ids:
        if judge[i].judge_pass != human[i]:
            print(f"  disagree {i}: human={int(human[i])} judge={int(judge[i].judge_pass)} :: {judge[i].judge_reason[:120]}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("template"); t.add_argument("results", type=Path); t.add_argument("out", type=Path)
    c = sub.add_parser("compare"); c.add_argument("results", type=Path); c.add_argument("labels", type=Path)
    args = parser.parse_args()
    return make_template(args.results, args.out) if args.cmd == "template" else compare(args.results, args.labels)


if __name__ == "__main__":
    sys.exit(main())
