"""Small, dependency-free statistics used by the research scripts."""
import math
import random


def cohens_kappa(a: list[bool], b: list[bool]) -> float:
    """Agreement between two binary raters, corrected for chance."""
    n = len(a)
    if n == 0 or n != len(b):
        raise ValueError("need two equal-length, non-empty label lists")
    observed = sum(x == y for x, y in zip(a, b)) / n
    pa, pb = sum(a) / n, sum(b) / n
    expected = pa * pb + (1 - pa) * (1 - pb)
    return 1.0 if expected == 1 else (observed - expected) / (1 - expected)


def bootstrap_ci(a: list[bool], b: list[bool], stat=cohens_kappa, n_boot: int = 2000,
                 alpha: float = 0.05, seed: int = 0) -> tuple[float, float]:
    rng = random.Random(seed)
    idx = range(len(a))
    values = []
    for _ in range(n_boot):
        sample = [rng.choice(idx) for _ in idx]
        try:
            values.append(stat([a[i] for i in sample], [b[i] for i in sample]))
        except ZeroDivisionError:
            continue
    values.sort()
    lo = values[int(alpha / 2 * len(values))]
    hi = values[int((1 - alpha / 2) * len(values)) - 1]
    return lo, hi


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact McNemar p-value. b = pass->fail flips, c = fail->pass flips."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * tail)
