"""M954 known-answer test (analyses/M954_spec.md Rev 1): the thermal fuel-penalty bootstrap counts a day drawn k times k times."""
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
import compute_summary_arrays as C  # noqa: E402

DAYS = ["d1", "d2", "d3"]
rng = np.random.default_rng(7)
rows = []
# cell "a": plenty of rows on d1 and d2; cell "b": 8 warm-up rows on d3 only, so it passes the >= 15 rule only when d3 is counted twice; d2 has no row in cell "b"
for day, cell, state, n in [("d1", "a", "warmup", 40), ("d1", "a", "warm", 40), ("d2", "a", "warmup", 20), ("d2", "a", "warm", 30),
                            ("d3", "b", "warmup", 8), ("d3", "b", "warm", 8), ("d3", "a", "warm", 5)]:
    rows += [(day, cell, state, float(v)) for v in rng.uniform(0.5, 2.0, n)]
raw = pd.DataFrame(rows, columns=["day", "cell", "state", "v"])
agg = raw.groupby(["day", "cell", "state"])["v"].agg(["sum", "count"]).reset_index()


def concat(weights):
    return pd.concat([raw[raw.day == d] for d, k in zip(DAYS, weights) for _ in range(int(k))])


def ref_comb(weights):
    d, num, den = concat(weights), 0.0, 0.0
    for _, s in d.groupby("cell"):
        w, m = s[s.state == "warmup"].v, s[s.state == "warm"].v
        if len(w) >= 15 and len(m) >= 15:
            num += w.mean() / m.mean() * len(m)
            den += len(m)
    return num / den if den else np.nan


def ref_duty(weights):
    d = concat(weights)
    w, m = d[d.state == "warmup"].v, d[d.state == "warm"].v
    return w.mean() / m.mean() if len(w) and len(m) else np.nan


S, N = C._of_day_matrices(agg, DAYS, ["cell"])
dS, dN = C._of_day_matrices(raw.groupby(["day", "state"])["v"].agg(["sum", "count"]).reset_index(), DAYS, [])
for weights in ([1, 1, 1], [2, 0, 1], [0, 1, 2], [3, 0, 0], [0, 0, 3]):
    w = np.array(weights, float)
    for got, want in ((C._of_comb_ratio(S, N, w), ref_comb(weights)), (C._of_duty_ratio(dS, dN, w), ref_duty(weights))):
        assert (np.isnan(got) and np.isnan(want)) or abs(got - want) < 1e-12, (weights, got, want)
assert N[:, 1, 0].sum() == 8 and abs(C._of_comb_ratio(S, N, np.array([1.0, 1.0, 2.0])) - C._of_comb_ratio(S, N, np.ones(3))) > 1e-6, "cell b enters only through multiplicity"
assert abs(C._of_comb_ratio(S, N, np.array([2.0, 1.0, 0.0])) - C._of_comb_ratio(S, N, np.array([1.0, 1.0, 0.0]))) > 1e-9, "a repeated day changes the value (the old isin draw did not)"
boot = C._of_day_bootstrap(C._of_duty_ratio, dS, dN, DAYS, np.random.default_rng(42), n_boot=50)
ref_rng = np.random.default_rng(42)
for value in boot:
    picks = ref_rng.choice(DAYS, len(DAYS), replace=True)
    want = ref_duty([list(picks).count(d) for d in DAYS])
    assert (np.isnan(value) and np.isnan(want)) or abs(value - want) < 1e-12
print("test_m954_day_bootstrap: OK")
