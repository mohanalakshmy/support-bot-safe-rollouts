"""RQ2: Which questions does a prompt change break, and is the change significant?

    python -m research.regression_diff evals/results/v2.json evals/results/v3_regression.json

Prints per-category pass rates for both runs, every test that flipped, and an
exact McNemar test on the paired pass/fail outcomes.
"""
import argparse
import sys
from pathlib import Path

from evals.results_io import load_rows, pass_rates
from research.stats import mcnemar_exact


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args()

    before = {r.id: r for r in load_rows(args.before)}
    after = {r.id: r for r in load_rows(args.after)}
    ids = sorted(set(before) & set(after))
    rb, ra = pass_rates([before[i] for i in ids]), pass_rates([after[i] for i in ids])

    print(f"{'category':<14}{'before':>10}{'after':>10}{'change':>9}")
    for cat in sorted(rb):
        (pb, tb), (pa, ta) = rb[cat], ra.get(cat, (0, 0))
        print(f"{cat:<14}{pb:>5}/{tb:<4}{pa:>5}/{ta:<4}{(pa / ta - pb / tb):>+8.0%}")

    broke = [i for i in ids if before[i].passed and not after[i].passed]
    fixed = [i for i in ids if not before[i].passed and after[i].passed]
    print(f"\npass->fail: {len(broke)}   fail->pass: {len(fixed)}   "
          f"exact McNemar p = {mcnemar_exact(len(broke), len(fixed)):.4f}")
    for i in broke:
        print(f"  BROKE {i} [{after[i].category}] {after[i].question}\n        -> {after[i].output[:140]!r}")
    for i in fixed:
        print(f"  FIXED {i} [{after[i].category}] {after[i].question}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
