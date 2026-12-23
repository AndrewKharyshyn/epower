"""M950 known-answer test: the rules on hand-computed intervals, noise rectification against Monte Carlo, thinning invariance and the synthetic cell."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
import m950_integration as S  # noqa: E402


def test_crossing_interval():
    r = S.rules(np.array([10.0, -10.0]), np.array([1.0]))
    assert r["R0"] == (2.5, 2.5) and r["C1"] == (5.0, 5.0) and r["H"] == (10.0, 0.0), r


def test_same_sign_and_net_identity():
    r = S.rules(np.array([2.0, 4.0]), np.array([2.0]))
    assert r["R0"] == r["C1"] == (6.0, 0.0)
    P = np.random.default_rng(1).normal(-1, 15, 5000)
    d = np.random.default_rng(2).uniform(0.8, 1.5, 4999)
    r = S.rules(P, d)
    assert abs((r["C1"][0] - r["C1"][1]) - (r["R0"][0] - r["R0"][1])) < 1e-6
    assert r["C1"][0] >= r["R0"][0] and r["C1"][1] >= r["R0"][1]


def test_thinned_duration_is_not_capped_again():
    d = np.full(99, 4.0)
    out = S.thinned(np.full(100, 3.0), d)
    for k in S.THIN:
        assert abs(out[f"k{k}_C1_thin"] / out[f"k{k}_C1_full"] - 1) < 0.05, out


def test_rectification_matches_monte_carlo():
    e = np.random.default_rng(0).standard_normal(2_000_000) * 0.5
    for observed in (0.0, 1.3, 4.0):
        x = max(observed - 1.0, 0.0)
        mc = float(np.abs(x + e).mean() - x)
        assert abs(float(S.rectification(np.array([observed]), 0.5)[0]) - mc) < 0.002


def test_excess_units():
    """one hour of zero current at 400 V, sigma 1 A: the excess is 1 A x sqrt(2/pi) x 400 V x 1 h."""
    s = {"P": np.zeros(3601), "d": np.ones(3600), "cur": np.zeros(3601), "volt": np.full(3601, 400.0), "gap": np.ones(3600)}
    _, w = S.drive_row(s)
    assert abs(S.excess_kwh(s["cur"], s["volt"] * w / 1000.0, 1.0) - 0.4 * np.sqrt(2 / np.pi)) < 1e-9


def test_synthetic_cell():
    cells = S.synthetic({"fast": (0.0, 15.0), "slow": (0.0, 15.0)}, 0.03, 0.05, block=60, rep_max=60, signals=("ou1",), intervals=(1.1,))
    clean = next(c for c in cells if c["variant"] == "clean")
    assert abs(clean["bias_pct"]["C1"]) < 0.5 and clean["bias_pct"]["R0"] < -2, clean["bias_pct"]
    assert S.t1_gate(cells)["pass"]


def test_noise_estimate():
    x = np.round(np.random.default_rng(0).normal(0, 0.2, 20000) / 0.1) * 0.1
    n = S.noise(np.diff(x))
    assert abs(n["q_A"] - 0.1) < 1e-9 and 0.12 < n["sigma_A"] < 0.28, n


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
