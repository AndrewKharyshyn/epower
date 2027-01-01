"""Known-answer test of the M1020 circuit-model estimator and its scoring (spec analyses/M1020_spec.md Rev 1)."""
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
import m1020_ecm as E                             # noqa: E402

R0, R1 = 0.120, 0.045                             # ohm


def synthetic_channels(seed=1, gap=False, noise=0.05):
    rng = np.random.default_rng(seed)
    t = np.arange(0.0, 1500.0, 0.5)
    if gap:
        t = t[(t < 600) | (t > 640)]
    cur = np.repeat(rng.uniform(-40, 30, 400), 10)[:len(t)] + rng.normal(0, 1.0, len(t))
    q = E.charge_ah(t, cur)
    v = 360.0 + 8.0 * q + R0 * cur + R1 * E.lowpass(t, cur, E.TAU) + rng.normal(0, noise, len(t))
    ch = {"I": (t, cur), "V": (t, v), "soc": (t, np.full(len(t), 65.0))}
    ch.update({f"T{k}": (t, np.full(len(t), 22.0)) for k in (1, 2, 3, 4)})
    return ch


def check_drive():
    for gap in (False, True):
        r = E.fit_channels(synthetic_channels(gap=gap))
        assert r["reason"] == "", r
        assert abs(r["R"] - 1000 * R0) < 1.0, r["R"]
        assert abs(r["R1"] - 1000 * R1) < 2.0, r["R1"]
        assert abs(r["R0_a"] - r["R0_b"]) < 3.0
        assert r["R_static"] > r["R"] + 5        # a static fit absorbs the RC term
    short = {k: (t[:200], v[:200]) for k, (t, v) in synthetic_channels().items()}
    assert E.fit_channels(short)["reason"] == "short"
    flat = synthetic_channels()
    flat["I"] = (flat["I"][0], np.full(len(flat["I"][0]), -10.0))
    assert E.fit_channels(flat)["reason"] == "rank_deficient"
    # the 30 s after a current gap are not used
    assert E.fit_channels(synthetic_channels(gap=True))["n_samples"] < E.fit_channels(synthetic_channels())["n_samples"] - 130


def panel(n_days, first_day, per_day, shift, seed):
    rng = np.random.default_rng(seed)
    rows = []
    for d in range(n_days):
        date = (pd.Timestamp(first_day) + pd.Timedelta(days=d)).strftime("%Y-%m-%d")
        day_effect = rng.normal(0, 0.01)
        for _ in range(per_day):
            T = rng.uniform(5, 35)
            R = 130 * np.exp(2.0 * (1000 / (T + 273.15) - 1000 / 298.15) + day_effect + shift + rng.normal(0, 0.02))
            rows.append({"file": f"{date}_{len(rows)}", "date": date, "time_start": "12:00:00", "reason": "", "eligible": True,
                         "R": R, "R_2rc": R * 0.99, "R_static": R * 1.2, "T": T, "soc": rng.uniform(58, 72),
                         "lnrms": rng.uniform(2.6, 3.4), "dt": rng.choice([0.75, 1.6]) + rng.normal(0, 0.01),
                         "bracket": rng.uniform(0.8, 1.6)})
    df = pd.DataFrame(rows)
    df["month"] = (pd.to_datetime(df["date"]) - pd.Timestamp(E.M.START)).dt.days / E.M.DPM
    return df


def check_scoring():
    dev = panel(120, "2026-05-11", 5, 0.0, 2)
    X, _ = E.M.design(dev, ["dt"])
    beta = E.M.wls(X, np.log(dev["R"].to_numpy(float)), E.M.day_weights(dev["date"]))
    frz = {"terms": ["dt"], "heldMonth": E.M.held_month(dev), "support": E.M.support_limits(dev), "coefficients": list(beta)}
    when = pd.Timestamp("2027-01-05 00:00:00")
    flat = E.score_tables(frz, dev, panel(60, "2027-01-10", 4, 0.0, 3), when)["sets"]["primary"]["outcome"]
    assert flat["outcome"] not in ("higher than the frozen map", "lower than the frozen map"), flat
    up = E.score_tables(frz, dev, panel(60, "2027-01-10", 4, 0.15, 3), when)["sets"]["primary"]
    assert up["outcome"]["outcome"] == "higher than the frozen map", up
    assert up["outcome"]["ci95pct"][0] < 100 * (np.exp(0.15) - 1) < up["outcome"]["ci95pct"][1] + 3, up["outcome"]
    assert set(up["sensitivities"]) == {"S1_noMonth", "S2_fast", "S2_slow", "S3_twoRC", "S4_static", "S5_weekClusters"}
    few = E.score_tables(frz, dev, panel(5, "2027-01-10", 2, 0.0, 4), when)["sets"]["primary"]["outcome"]
    assert few["outcome"] == "not attainable", few


if __name__ == "__main__":
    check_drive()
    check_scoring()
    print("PASS test_m1020_ecm")
