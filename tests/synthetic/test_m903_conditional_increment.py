"""Known-answer test for tools/m903_ambient_given_start.py: a planted ambient effect is recovered, a planted null is not."""
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import m903_ambient_given_start as M  # noqa: E402


def make(b, seed):
    rng = np.random.default_rng(seed)
    days = np.repeat(np.arange(60), 5)
    amb = rng.normal(10, 8, 60)[days] + rng.normal(0, 3, 300)
    t0 = 0.6 * amb + rng.normal(0, 4, 300)
    x1 = rng.normal(0, 1, 300)
    y = -0.4 * t0 + 1.5 * x1 + b * amb + rng.normal(0, 1.5, 300)
    return pd.DataFrame({"date": days, "T0": t0, "T_amb": amb, "x1": x1}), y


def run(b, seed):
    D, y = make(b, seed)
    spec = {"base": ["T0", "x1"], "full": ["T0", "x1", "T_amb"]}
    est = M.estimate(D, y, D["date"].to_numpy(), spec, 200, 5)
    coef = M.cluster_coef(D, y, D["date"].to_numpy(), ["T0", "x1", "T_amb"], "T_amb")
    return est, coef


def main():
    est, coef = run(0.3, 1)
    assert est["ci95"][0] > 0.02, est                      # planted effect: increment detected
    assert abs(coef["coef_dT_per_degC"] - 0.3) < 0.1 and coef["ci95"][0] < 0.3 < coef["ci95"][1], coef
    assert M.decision({**est}, 1.0).startswith("predictive increment detectable"), est
    est0, coef0 = run(0.0, 2)
    assert est0["ci95"][0] <= 0.0 <= est0["ci95"][1] or est0["ci95"][1] < 0.02, est0   # planted null: not detected
    assert coef0["ci95"][0] < 0.0 < coef0["ci95"][1], coef0
    assert not M.decision({**est0}, est0["deltaR2"]).startswith("predictive increment detectable"), est0
    # decision ladder (spec section 3)
    assert M.decision({"ci95": [0.002, 0.008], "mde_2p8sd": 0.01}, 0.004) == "predictive increment detectable, below the margin"
    assert M.decision({"ci95": [0.002, 0.03], "mde_2p8sd": 0.02}, 0.004) == "predictive increment detectable"
    assert M.decision({"ci95": [-0.004, 0.006], "mde_2p8sd": 0.009}, 0.0) == "negligible at the registered margin"
    assert M.decision({"ci95": [-0.004, 0.006], "mde_2p8sd": 0.02}, 0.0).startswith("not established at this support (MDE")
    assert M.decision({"ci95": [-0.05, 0.03], "mde_2p8sd": 0.05}, 0.0) == "not established at this support"
    print("ok")


if __name__ == "__main__":
    main()
