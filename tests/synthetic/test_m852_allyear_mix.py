"""M852 known-answer tests for tools/allyear_mix.py (synthetic data only; no corpus result is read)."""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import allyear_mix as A


def synth(month, km_by_type, ndays=12, drives_per_day=2, year=2026):
    """km_by_type: dict drive_type -> total km in the month, spread evenly over ndays x drives_per_day drives."""
    rows = []
    types = list(km_by_type)
    k = 0
    for d in range(1, ndays + 1):
        for j in range(drives_per_day):
            t = types[k % len(types)]; k += 1
            rows.append({"file": f"{year}{month:02d}{d:02d}_{j}.csv", "date": f"{year}-{month:02d}-{d:02d}", "drive_type": t,
                         "distance_km": 0.0, "ens_outlier_v2": False})
    df = pd.DataFrame(rows)
    for t in types:
        m = df["drive_type"] == t
        df.loc[m, "distance_km"] = km_by_type[t] / m.sum()
    return df


def test_largest_remainder_owner_example():
    r = A.largest_remainder({"city": 63.5, "mixed": 3.8, "highway": 32.7})
    assert r == {"city": 63, "mixed": 4, "highway": 33} and sum(r.values()) == 100


def test_largest_remainder_tie_order():
    r = A.largest_remainder({"city": 33.5, "mixed": 33.0, "highway": 33.5})
    assert sum(r.values()) == 100 and r["city"] == 34 and r["highway"] == 33


def test_kyiv_series_and_seasons():
    m = A.kyiv_monthly_means()
    assert len(m) == 12 and abs(m[0] - (-2.9)) < 0.06 and abs(m[6] - 21.5) < 0.06
    s = A.month_seasons(m)
    cnt = {k: sum(1 for v in s.values() if v == k) for k in A.SEASONS}
    assert cnt == {"cold": 5, "shoulder": 2, "warm": 5}
    assert s[4] == "shoulder" and s[10] == "shoulder" and s[9] == "warm" and s[11] == "cold"


def test_month_mix_equal_weight_not_km_weighted():
    # month 6: 1000 km, mix 80/10/10; month 7: 150 km, mix 40/10/50; both warm
    d = pd.concat([synth(6, {"urban": 800, "mixed": 100, "highway": 100}), synth(7, {"urban": 60, "mixed": 15, "mixed_highway": 25, "highway": 50})])
    e = A.eligible(d)
    sup = A.support_table(e)
    assert sup[6]["supported"] and sup[7]["supported"]
    seasons = A.month_seasons(A.kyiv_monthly_means())
    mats = {m: A._month_matrix(e[e["month"] == m]) for m in (6, 7)}
    mm = {m: A._mix(M.sum(0)) for m, M in mats.items()}
    assert np.allclose(mm[6], [80, 10, 10]) and np.allclose(mm[7], [40, 10, 50])
    comp = A.compose(mm, sup, seasons)
    assert np.allclose(comp["seasonMix"]["warm"], [60, 10, 30])          # equal weight, not km weighted
    assert np.allclose(comp["allYear"], comp["seasonMix"]["warm"])           # only warm observed -> renormalised
    assert abs(comp["unobservedCalendarShare"] - 10 / 12) < 1e-12      # 2 of 12 months supported


def test_support_floor_and_all_year_weights():
    thin = synth(11, {"urban": 50}, ndays=3, drives_per_day=2)
    d = pd.concat([synth(6, {"urban": 600, "highway": 400}), synth(10, {"urban": 500, "mixed": 500}), synth(12, {"highway": 900, "urban": 100}), thin])
    e = A.eligible(d)
    sup = A.support_table(e)
    assert not sup[11]["supported"] and sup[6]["supported"] and sup[10]["supported"] and sup[12]["supported"]
    seasons = A.month_seasons(A.kyiv_monthly_means())
    mm = {m: A._mix(A._month_matrix(e[e["month"] == m]).sum(0)) for m in (6, 10, 12)}
    c = A.compose(mm, sup, seasons)
    exp = (5 * mm[6] + 2 * mm[10] + 5 * mm[12]) / 12                         # calendar counts 5 / 2 / 5
    assert np.allclose(c["allYear"], exp) and abs(c["unobservedCalendarShare"] - 9 / 12) < 1e-12


def test_ineligible_rows_dropped():
    d = synth(6, {"urban": 100, "highway": 100})
    d.loc[0, "ens_outlier_v2"] = True
    d.loc[1, "drive_type"] = "unknown"
    d.loc[2, "distance_km"] = 0.0
    assert len(A.eligible(d)) == len(d) - 3


def test_bootstrap_deterministic_and_covers_point():
    d = pd.concat([synth(6, {"urban": 600, "highway": 400}, ndays=30), synth(7, {"urban": 500, "mixed": 100, "highway": 300}, ndays=30)])
    out1 = A.build(d, a1_means=A.kyiv_monthly_means())
    out2 = A.build(d, a1_means=A.kyiv_monthly_means())
    assert out1 == out2
    ay = out1["allYear"]
    for c in A.CLASSES:
        lo, hi = ay["ci95"][c]
        assert lo <= ay["exactPct"][c] <= hi
    assert ay["headlineRangeOnly"] is True and ay["monthsObserved"] == 2 and sum(ay["roundedPct"].values()) == 100
    lo = out1["allYear"]["bracketPct"]["lo"]; hi = out1["allYear"]["bracketPct"]["hi"]
    assert all(lo[c] <= ay["exactPct"][c] + 1e-6 <= hi[c] + 2e-6 for c in A.CLASSES)


def test_s1_real_km_weights_known_answer():
    mm = {6: np.array([80.0, 10.0, 10.0]), 7: np.array([40.0, 10.0, 50.0])}
    s1 = A.s1_real_km_mix(mm, {6: 3000.0, 7: 1000.0})
    assert np.allclose(s1, [70.0, 10.0, 20.0])                       # 3:1 km weights
    assert A.s1_real_km_mix(mm, {}) is None


def test_cloud_snapshot_pinned():
    km = A.real_km_by_month()
    assert km[6] > 0 and set(km) >= {5, 6, 7}


def test_s1_decomposition_known_answer():
    seasons = A.month_seasons(A.kyiv_monthly_means())
    mm = {6: np.array([80.0, 10.0, 10.0]), 7: np.array([40.0, 10.0, 50.0]), 11: np.array([100.0, 0.0, 0.0])}
    rk = {6: 3000.0, 7: 1000.0, 11: 1000.0}
    dec = A.s1_decomposition(mm, {m: {"supported": True} for m in mm}, seasons, rk, {6: 0.0, 7: 0.0, 11: 500.0})
    # within warm: (3000*80 + 1000*40)/4000 = 70 ; cold = 100 ; calendar warm 5 / cold 5 -> 85
    assert abs(dec["S1a_kmWithinSeasonCalendarBetween"]["city"] - 85.0) < 1e-9
    assert abs(dec["S1b_kmPooledAllSupportedMonths"]["city"] - (3000 * 80 + 1000 * 40 + 1000 * 100) / 5000) < 1e-9
    assert dec["unloggedKmBoundOnS1b"]["allCity"]["city"] >= dec["S1b_kmPooledAllSupportedMonths"]["city"]
    assert dec["unloggedKmBoundOnS1b"]["allHighway"]["highway"] > dec["S1b_kmPooledAllSupportedMonths"]["highway"]
    assert abs(dec["unloggedShareOfRealKmByMonth"]["11"] - 0.5) < 1e-12


def test_month_in_two_years_is_pooled_to_one_month():
    import json, tempfile
    j = {"exportSpanKyiv": ["2026-05-01T00:00:00+03:00", "2027-05-31T00:00:00+03:00"],
         "months": [{"month": "2026-05", "obdKm": 10.0, "cloudOutsideKm": 2.0}, {"month": "2027-05", "obdKm": 30.0, "cloudOutsideKm": 4.0}, {"month": "2026-06", "obdKm": 7.0, "cloudOutsideKm": 1.0}]}
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as f:
        json.dump(j, f)
    km, outside = A.real_km_by_month(f.name, check=False), A.cloud_outside_by_month(f.name, check=False)
    assert abs(km[5] - 23.0) < 1e-9 and abs(outside[5] - 3.0) < 1e-9      # summed 46 km over 62 in-window days, rescaled to 31 days
    assert abs(km[6] - 8.0) < 1e-9                                        # a month seen once is unchanged


if __name__ == "__main__":
    n = 0
    for k, v in sorted(globals().items()):
        if k.startswith("test_") and callable(v):
            v(); n += 1
    print(f"OK test_m852_allyear_mix ({n} tests)")
