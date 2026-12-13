import pytest

from research.stats import bootstrap_ci, cohens_kappa, mcnemar_exact


def test_kappa_perfect_and_chance():
    a = [True, False, True, False]
    assert cohens_kappa(a, a) == 1.0
    assert cohens_kappa([True, True, False, False], [True, False, True, False]) == 0.0


def test_kappa_known_value():
    # Classic textbook example: 20/5/10/15 table -> kappa = 0.4
    human = [True] * 25 + [False] * 25
    judge = [True] * 20 + [False] * 5 + [True] * 10 + [False] * 15
    assert cohens_kappa(human, judge) == pytest.approx(0.4)


def test_kappa_rejects_bad_input():
    with pytest.raises(ValueError):
        cohens_kappa([], [])


def test_bootstrap_ci_contains_point_estimate():
    human = [True] * 25 + [False] * 25
    judge = [True] * 20 + [False] * 5 + [True] * 10 + [False] * 15
    lo, hi = bootstrap_ci(human, judge, n_boot=500)
    assert lo < 0.4 < hi


def test_mcnemar():
    assert mcnemar_exact(0, 0) == 1.0
    assert mcnemar_exact(10, 0) == pytest.approx(2 / 1024)
    assert mcnemar_exact(3, 3) == 1.0
