"""M949 known-answer test: a synthetic raw drive with known rest and load parts; synthetic reference and spring panels for every outcome."""
import datetime as dt
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
import m949_spread as S  # noqa: E402

WARM_BD, COLD_BD = 0.10, 0.16


def raw_drive(rest=9.0, bd=0.15, bc=0.05, n=900):
    """Current held in 8 s blocks (steady inside a block); cell voltages polled 0.1 and 0.15 s after it."""
    rng = np.random.default_rng(3)
    blocks = rng.choice([-60.0, -35.0, -2.0, 25.0], size=n // 8 + 1)
    head = ["time", "[BMS] HV Battery Current (A)", "[BMS] HV State of charge (%)", "[BMS] Max Cell Voltage (V)", "[BMS] Min Cell Voltage (V)"]
    head += [f"[BMS] HV Battery Temperature Sensor {i} (℃)" for i in (1, 2, 3, 4)]
    lines = [",".join(f'"{h}"' for h in head)]
    t0 = dt.datetime(2026, 6, 1, 10, 0, 0)
    stamp = lambda s: (t0 + dt.timedelta(seconds=float(s))).strftime("%H:%M:%S.%f")[:-3]
    for i in range(n):
        I = blocks[i // 8]
        spread = (rest + bd * max(-I, 0) + bc * max(I, 0)) / 1000.0
        lines.append(f"{stamp(i)},{I:.3f},60,,,22,22,23,23")
        lines.append(f"{stamp(i + 0.10)},,,{3.700 + spread:.6f},,,,,")
        lines.append(f"{stamp(i + 0.15)},,,,3.700000,,,,")
    return "\n".join(lines).encode("utf-8")


def panel(start, n_days, bd_level, seed, per_day=4, rest=9.0, dta=10.0, slope_dta=0.0, T=(15.0, 25.0)):
    """One row per drive; bd depends on temperature, the period level and (optionally) pack-minus-ambient."""
    rng = np.random.default_rng(seed)
    rows = []
    for d in range(n_days):
        date = dt.date.fromisoformat(start) + dt.timedelta(days=d)
        eff = rng.normal(0, 0.004)
        for k in range(per_day):
            temp = rng.uniform(*T)
            gap = dta + rng.normal(0, 2)
            bd = bd_level + slope_dta * (gap - 10.0) - 0.0005 * (temp - 20) + eff + rng.normal(0, 0.008)
            row = {"file": f"{date}_{k}", "date": str(date), "time_start": "12:00:00", "eligible": True, "ens_ok": True, "reason": "", "soakStart": k == 0,
                   "ambient": temp - gap}
            base = {"bd": bd, "rest": rest + rng.normal(0, 0.4), "bc": 0.05, "se_bd": 0.01, "se_rest": 0.4, "T": temp,
                    "soc": rng.uniform(55, 65), "lnrms": rng.normal(3.0, 0.15), "dt": rng.uniform(0.9, 1.3), "n": 300}
            row.update(base)
            for v in ("all", "soak"):
                row.update({f"{v}_{key}": val for key, val in base.items()})
                row[f"{v}_reason"] = ""
            rows.append(row)
    return S.finish(pd.DataFrame(rows))


def dev_panel(cold_bd=COLD_BD, **kw):
    return pd.concat([panel("2026-05-12", 100, WARM_BD, 1, **kw), panel("2026-11-01", 44, cold_bd, 2, **kw)], ignore_index=True)


def run(spring_bd, cold_bd=COLD_BD, **kw):
    dev = dev_panel(cold_bd)
    new = panel("2027-03-01", 60, spring_bd, 5, **kw)
    res = S.score_tables({"terms": {"bd": [], "rest": []}}, dev, new, pd.Timestamp("2026-12-30"))
    return res["endpoints"]["bd"]


def test_extraction_recovers_rest_and_load_parts():
    out = S.drive_features(raw_drive())["steady"]
    assert out["reason"] == "", out
    assert abs(out["bd"] - 0.15) < 0.003 and abs(out["rest"] - 9.0) < 0.3 and abs(out["bc"] - 0.05) < 0.005, out


def test_outcomes():
    full = run(WARM_BD)
    assert full["outcome"]["outcome"] == "mostly returned", full["outcome"]
    assert full["counts"]["nSupported"] == full["outcome"]["nDrives"] and 0 <= full["counts"]["excludedShare"] < 1
    assert run(COLD_BD)["outcome"]["outcome"] == "mostly retained"
    assert run((WARM_BD + COLD_BD) / 2)["outcome"]["outcome"] == "not resolved"
    low = run(WARM_BD - 0.05)["outcome"]
    assert low["outcome"] == "mostly returned" and low["also"] == "below the warm reference"
    high = run(COLD_BD + 0.05)["outcome"]
    assert high["outcome"] == "mostly retained" and high["also"] == "above the cold reference"
    assert run(WARM_BD, cold_bd=WARM_BD)["outcome"]["outcome"] == "no development rise to test"
    assert set(full["sensitivities"]) == {"S1_packMinusAmbient", "S2_allSamples", "S3_soakStarts", "S4_fast", "S4_slow", "S5_inverseVariance",
                                          "S6_noAmbientSupport", "S7_commonCellReferences", "S8_weekClusters"}


def test_cold_march_is_not_read_as_retained():
    """A spread driven by pack-minus-ambient: warm drives have dTa about 10, cold ones 18; a cold March (18) must be unsupported, not 'mostly retained'."""
    dev = pd.concat([panel("2026-05-12", 100, WARM_BD, 1, dta=10.0, slope_dta=0.0075), panel("2026-11-01", 44, WARM_BD, 2, dta=18.0, slope_dta=0.0075)],
                    ignore_index=True)
    new = panel("2027-03-01", 60, WARM_BD, 5, dta=18.0, slope_dta=0.0075)
    res = S.score_tables({"terms": {"bd": [], "rest": []}}, dev, new, pd.Timestamp("2026-12-30"))
    assert res["endpoints"]["bd"]["outcome"]["outcome"] == "not attainable", res["endpoints"]["bd"]["outcome"]


def test_window_and_floor():
    dev = dev_panel()
    res = S.score_tables({"terms": {"bd": [], "rest": []}}, dev, panel("2027-01-01", 30, COLD_BD, 5), pd.Timestamp("2026-12-30"))
    assert res["nIngested"] == 0 and res["endpoints"]["bd"]["outcome"]["outcome"] == "not attainable"


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
