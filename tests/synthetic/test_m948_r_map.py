"""M948 known-answer test: synthetic raw drive with sample skew; synthetic panel with a known activation energy, day effects,
a development trend confounded with temperature, and a planted level change in the scoring set."""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
import m948_r_map as M  # noqa: E402


def raw_drive(R=0.150, skew=0.12, n=600):
    """Current polled `skew` seconds before voltage; V follows the current AT the voltage time stamp
    (logged sign: negative current is discharge)."""
    rng = np.random.default_rng(1)
    base = np.arange(n + 2) * 1.0
    knots = rng.uniform(-60, 60, n + 2)
    current = lambda t: np.interp(t, base, knots)
    head = ["time", "[BMS] HV Battery Current (A)", "[BMS] HV Battery voltage (V)", "[BMS] HV State of charge (%)"]
    head += [f"[BMS] HV Battery Temperature Sensor {i} (℃)" for i in (1, 2, 3, 4)]
    lines = [",".join(f'"{h}"' for h in head)]
    t0 = dt.datetime(2026, 6, 1, 23, 55, 0)
    stamp = lambda s: (t0 + dt.timedelta(seconds=float(s))).strftime("%H:%M:%S.%f")[:-3]
    for i in range(n):
        ti, tv = i + 0.0, i + skew
        lines.append(f"{stamp(ti)},{current(ti):.6f},,60,20,20,21,21")
        lines.append(f"{stamp(tv)},,{360 + R * current(tv):.6f},,,,,")
    return "\n".join(lines).encode("utf-8")


def panel(step=0.0, trend=0.01, seed=7, n_days=150, per_day=5, start_day=0, t_hi=38.0, t_lo=8.0):
    """ln R = c + Ea*iT + trend*month + step + day effect + noise; temperature falls with time (confounded)."""
    rng = np.random.default_rng(seed)
    rows = []
    for d in range(n_days):
        date = M.START + dt.timedelta(days=start_day + d)
        T_day = t_hi - (t_hi - t_lo) * d / n_days + rng.normal(0, 4)
        eff = rng.normal(0, 0.02)
        for k in range(per_day):
            T = T_day + rng.normal(0, 2)
            month = (start_day + d) / M.DPM
            iT = 1000.0 / (T + 273.15) - 1000.0 / 298.15
            lnR = np.log(120.0) + 2.0 * iT + trend * month + step + eff + rng.normal(0, 0.03)
            rows.append({"file": f"{date}_{k}.csv", "date": str(date), "time_start": "12:00:00", "R": np.exp(lnR), "T": T,
                         "soc": rng.uniform(50, 70), "lnrms": rng.normal(3.0, 0.2), "dt": rng.uniform(0.8, 1.4),
                         "bracket": rng.uniform(0.8, 1.4), "month": month, "eligible": True, "ens_ok": True,
                         "reason": "", "ambient": T - 5.0, "vreg": np.exp(lnR), "vreg_T": T})
    return pd.DataFrame(rows)


def test_extraction_recovers_resistance_despite_skew():
    out = M.drive_features(raw_drive())
    assert out["reason"] == "", out
    assert abs(out["R"] - 150.0) < 1.5, out["R"]
    assert abs(out["T"] - 20.5) < 1e-9


def test_quarantined_samples_do_not_reach_the_fit():
    data = raw_drive().decode("utf-8").split("\n")
    parts = data[11].split(",")
    parts[1] = "1050"                                  # outside the current bound
    data[11] = ",".join(parts)
    ch = M.read_channels("\n".join(data).encode("utf-8"))
    assert np.abs(ch["I"][1]).max() <= 500.0


def test_scoring_recovers_planted_change_and_s1_is_biased():
    dev = panel(trend=0.03)
    m0 = float(np.average(dev["month"], weights=M.day_weights(dev["date"])))
    terms, _, _, _ = M.choose_terms(dev)
    sc = panel(step=0.05, trend=0.0, seed=11, n_days=60, start_day=200, t_hi=12.0, t_lo=8.0)
    sc["R"] = sc["R"] * np.exp(0.03 * m0)              # scoring level = development level at the held month, plus the planted 5 % step
    main = M.score_D(dev, sc, terms, m0)
    assert abs(main["D"] - 0.05) < 0.015, main["D"]
    lo, hi = np.percentile(main["draws"], [2.5, 97.5])
    assert lo < 0.05 < hi and lo > 0
    s1 = M.score_D(dev, sc, terms, m0, with_month=False)
    assert abs(s1["D"] - 0.05) > abs(main["D"] - 0.05) + 0.005, (s1["D"], main["D"])


def test_outcome_classes_and_floor():
    draws = np.random.default_rng(0).normal(0.0, 0.002, 4000)
    res = {"D": 0.0, "draws": draws, "nDrives": 100, "nDays": 50}
    assert M.outcome(res, 6.0)["outcome"] == "within the margin"
    assert M.outcome(dict(res, draws=draws + 0.1), 6.0)["outcome"] == "higher than the frozen map"
    assert M.outcome(dict(res, nDays=19), 6.0)["outcome"] == "not attainable"


def test_score_tables_end_to_end(tmp_path=None):
    dev = panel(trend=0.0)
    m0 = float(np.average(dev["month"], weights=M.day_weights(dev["date"])))
    X, _ = M.design(dev, ["dt"])
    frz = {"terms": ["dt"], "heldMonth": m0, "splineBoundaryC": [float(dev["T"].min()), float(dev["T"].max())],
           "support": M.support_limits(dev),
           "coefficients": [float(v) for v in M.wls(X, np.log(dev["R"].to_numpy(float)), M.day_weights(dev["date"]))]}
    new = panel(step=0.08, trend=0.0, seed=23, n_days=60, start_day=300, t_hi=25.0, t_lo=12.0)
    interim = M.score_tables(frz, dev, new, pd.Timestamp("2026-12-30"), final=False)
    if interim["status"] == "interim, no verdict":
        assert set(interim["sets"]["primary"]["outcome"]) <= {"nDrives", "nDays", "Dpct"}
        assert all("outcome" not in o for o in interim["sets"]["primary"]["sensitivities"].values())
    res = M.score_tables(frz, dev, new, pd.Timestamp("2026-12-30"), final=True)
    prim = res["sets"]["primary"]
    assert res["status"] == "formal scoring"
    assert prim["outcome"]["outcome"] == "higher than the frozen map", prim["outcome"]
    assert abs(prim["outcome"]["Dpct"] - 8.3) < 2.0, prim["outcome"]
    assert set(prim["sensitivities"]) == {"S1_noMonth", "S2_packMinusAmbient", "S3_linearT", "S4_spline", "S5_fast", "S5_slow",
                                          "S6_vreg", "S7_allTerms", "S8_weekClusters"}
    assert res["sets"]["secondary"]["outcome"]["outcome"] == "not attainable"
    early = M.score_tables(frz, dev, new, pd.Timestamp("2028-01-01"), final=True)
    assert early["sets"]["primary"]["outcome"]["outcome"] == "not attainable"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
