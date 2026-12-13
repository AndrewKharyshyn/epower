"""M901 known-answer test: Shapley shares of OOF R^2 on synthetic data with known structure."""
import os, sys
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import m901_warmup_factors as m  # noqa: E402


def test_shapley_known_answer():
    rng = np.random.default_rng(1)
    n = 1500
    X = {c: rng.normal(size=n) for g in m.FEATS.values() for c in g}
    y = 3 * X["Qdis_rate"] + 1 * X["T_amb"] + rng.normal(scale=0.5, size=n)
    import pandas as pd
    D = pd.DataFrame(X)
    days = np.repeat(np.arange(n // 5), 5)
    folds = days % 5
    P = m.all_subset_oof(D, y, folds, "ols")
    r2s = {s: m.r2(y, p) for s, p in P.items()}
    r2s[frozenset()] = 0.0
    phi = m.shapley(r2s, 8)
    assert abs(phi.sum() - r2s[frozenset(range(8))]) < 1e-9
    assert phi[0] > 0.7 and 0.05 < phi[3] < 0.2          # 9:1 variance ratio -> ~0.78 / ~0.09
    assert abs(phi[1]) < 0.01 and abs(phi[2]) < 0.01      # irrelevant groups ~0


def test_symmetric_duplicates_equal():
    r2s = {}
    import itertools
    for r in range(3):
        for S in itertools.combinations(range(2), r):
            r2s[frozenset(S)] = 0.0 if not S else 0.5
    r2s[frozenset([0, 1])] = 0.5
    phi = m.shapley(r2s, 2)
    assert abs(phi[0] - phi[1]) < 1e-12


if __name__ == "__main__":
    test_shapley_known_answer(); test_symmetric_duplicates_equal(); print("ok")
