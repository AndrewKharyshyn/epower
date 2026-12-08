"""M852 known-answer tests for tools/allyear_exposure.py (synthetic data only)."""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import allyear_exposure as X
import allyear_mix as AM


def synth(month, ndays=12, per_day=2, km=10.0, gross=3.0, fce=0.5, tpack=20.0, dur=1200.0, year=2026):
    rows = []
    for d in range(1, ndays + 1):
        for j in range(per_day):
            rows.append({"date": f"{year}-{month:02d}-{d:02d}", "drive_type": "urban", "distance_km": km, "gross_throughput_kwh": gross,
                         "fce": fce, "T_pack_mean_avg": tpack, "duration_s": dur, "ens_outlier_v2": False, "month": month})
    return pd.DataFrame(rows)


def test_per_day_known_answers():
    d = synth(6)
    tabs = X.day_tables(d, "2026-06-01", "2026-06-30")
    t = tabs[6]
    assert len(t) == 30 and t["km"].sum() == 240.0
    v = X.per_day_vector(t.values.sum(0), 30)
    assert abs(v["km"] - 8.0) < 1e-12 and abs(v["kWh"] - 2.4) < 1e-12 and abs(v["fce"] - 0.4) < 1e-12
    assert abs(v["driveH"] - 8.0 / 30) < 1e-12 and abs(v["h_10to25"] - 8.0 / 30) < 1e-12 and v["h_lt10"] == 0 and v["h_ge35"] == 0


def test_short_drive_excluded_from_rates_but_not_from_km():
    d = pd.concat([synth(6), synth(6, ndays=1, per_day=1, km=0.5, gross=9.0, fce=9.0).assign(date="2026-06-20")])
    t = X.day_tables(d, "2026-06-01", "2026-06-30")[6]
    assert abs(t["km"].sum() - 240.5) < 1e-9 and abs(t["km1"].sum() - 240.0) < 1e-9 and abs(t["gross1"].sum() - 72.0) < 1e-9


def test_stress_index_weights():
    h = {"h_lt10": 0.0, "h_10to25": 1.0, "h_25to35": 1.0, "h_ge35": 0.0}
    assert abs(X.stress(h, 2.0, 2.0) - 1.0) < 1e-12
    h = {"h_lt10": 1.0, "h_10to25": 1.0, "h_25to35": 0.0, "h_ge35": 2.0}
    assert abs(X.stress(h, 2.0, 2.5) - (2.0 + 1.0 + 5.0) / 4.0) < 1e-12


def test_band_edges():
    d = pd.concat([synth(6, tpack=10.0), synth(7, tpack=35.0), synth(8, tpack=9.99)])
    tabs = X.day_tables(d, "2026-06-01", "2026-08-31")
    assert tabs[6]["b_10to25"].sum() > 0 and tabs[6]["b_lt10"].sum() == 0          # 10.0 belongs to 10-25
    assert tabs[7]["b_ge35"].sum() > 0 and tabs[7]["b_25to35"].sum() == 0          # 35.0 belongs to >= 35
    assert tabs[8]["b_lt10"].sum() > 0


def test_annual_single_month_and_bracket():
    d = synth(6)
    res = X.build(d, "2026-06-01", "2026-06-30", a1_means=AM.kyiv_monthly_means())
    a = res["annual"]
    assert abs(a["km"]["point"] - 365 * 8.0) < 1e-6 and abs(a["kWh"]["point"] - 365 * 2.4) < 1e-6 and abs(a["fce"]["point"] - 365 * 0.4) < 1e-6
    assert abs(a["km"]["bracket"][0] - 2920.0) < 1e-6 and abs(a["km"]["bracket"][1] - 2920.0) < 1e-6
    assert res["gap"]["headlineRangeOnly"] is True and res["gap"]["monthsSupported"] == 1
    assert abs(res["stressIndex"]["mid"]["point"] - 1.0) < 1e-12


def test_equal_month_weight_in_season():
    # June 240 km / 30 d = 8 km/day, July 480 km / 31 d (both warm): equal-weight season mean -> annual (all warm scaled) 365 * mean
    d = pd.concat([synth(6), synth(7, km=20.0, gross=6.0, fce=1.0, dur=2400.0)])
    res = X.build(d, "2026-06-01", "2026-07-31", a1_means=AM.kyiv_monthly_means())
    assert abs(res["annual"]["km"]["point"] - 365 * (8.0 + 480.0 / 31) / 2) < 1e-6
    lo, hi = res["annual"]["km"]["bracket"]
    assert lo < res["annual"]["km"]["point"] < hi


def test_deterministic():
    d = synth(6)
    a = X.build(d, "2026-06-01", "2026-06-30", a1_means=AM.kyiv_monthly_means())
    b = X.build(d, "2026-06-01", "2026-06-30", a1_means=AM.kyiv_monthly_means())
    assert a == b


if __name__ == "__main__":
    n = 0
    for k, v in sorted(globals().items()):
        if k.startswith("test_") and callable(v):
            v(); n += 1
    print(f"OK test_m852_allyear_exposure ({n} tests)")
