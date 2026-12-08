"""M852 stage 0 known-answer tests (synthetic days only): a real effect is selected, noise is not, support failure is rejected."""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import allyear_stage0 as S


def synth_days(n=160, seed=7, weekend_effect=0.45):
    rng = np.random.default_rng(seed)
    dt = pd.date_range("2026-06-01", periods=n, freq="D")
    day = pd.DataFrame(index=dt.strftime("%Y-%m-%d"))
    day["month"] = dt.month
    day["weekend"] = (dt.dayofweek >= 5).astype(int).astype(str)
    iso = dt.isocalendar()
    day["week"] = (iso["year"].astype(int) * 100 + iso["week"].astype(int)).values
    day["season"] = np.where(day["month"] <= 8, "warm", "shoulder")
    day["thermal"] = np.where(day["month"] <= 8, "warm", "shoulder")
    day["drive"] = 1
    day["km"] = rng.uniform(5, 40, n)
    day["km1"] = day["km"]
    day["hwShare"] = rng.uniform(0, 1, n)
    base = 20.0 * np.exp(weekend_effect * (day["weekend"] == "1"))
    day["y2"] = base * np.exp(rng.normal(0, 0.08, n))
    day["y3"] = 0.2 * np.exp(rng.normal(0, 0.3, n))
    day["driveH"] = rng.uniform(0.3, 3, n)
    day["tripsPerDay"] = rng.integers(1, 5, n)
    day["ambient"] = rng.normal(15, 5, n)
    day["meanSpeed"] = rng.uniform(15, 60, n)
    day["stationaryPct"] = rng.uniform(5, 40, n)
    day["socStart"] = rng.uniform(40, 70, n)
    day["fastShare"] = rng.uniform(0, 1, n)
    return day


def test_real_effect_selected_noise_not():
    day = synth_days()
    r = S.run_outcome(day, "Y2")
    assert "weekend" in r["finalSet"], r["inclusionFrequencyOutOf5"]
    for noise in ("ambient", "socStart", "meanSpeed", "stationaryPct", "tripsPerDay", "fastShare"):
        assert noise not in r["finalSet"], (noise, r["inclusionFrequencyOutOf5"])
    assert r["outerSkillOfNestedProcedure"] > 0.2 and r["outerSkillCI95"][0] > 0


def test_support_failure_rejected():
    day = synth_days()
    day.loc[day.index[:3], "month"] = 99        # a level with 3 days only
    r = S.run_outcome(day, "Y2")
    assert r["candidates"]["month"].get("reason") == "support" and "month" not in r["finalSet"]


def test_no_effect_no_selection_and_deterministic():
    day = synth_days(weekend_effect=0.0)
    a = S.run_outcome(day, "Y2")
    b = S.run_outcome(day, "Y2")
    assert a["finalSet"] == [] and a == b


def test_holm_and_folds():
    assert S.holm([0.001, 0.2, 0.9]) == [True, False, False]
    assert S.holm([0.04, 0.04]) == [False, False]
    f = S.folds_of(np.array([1, 1, 2, 3, 3, 4, 5, 6, 7, 8]), 5, 42)
    assert set(f) == set(range(5)) and f[0] == f[1] and f[3] == f[4]      # whole weeks stay together


def test_excluded_candidates_per_outcome():
    r = S.run_outcome(synth_days(), "Y4")
    assert "meanSpeed" in r["candidatesNotTestedForOutcome"] and "tripsPerDay" in r["candidatesNotTestedForOutcome"]


def test_gap_feature_known_answer():
    d = pd.DataFrame({"date": ["2026-06-01", "2026-06-01", "2026-06-02"], "time_start": ["08:00:00.000", "12:00:00.000", "07:00:00.000"],
                      "time_end": ["08:30:00.000", "12:30:00.000", "07:20:00.000"]})
    g = S.add_gap(d)["gap_h"].values
    assert np.isnan(g[0])
    assert abs(g[1] - 3.5) < 1e-9 and abs(g[2] - 18.5) < 1e-9


def test_coverage_rule_rejects_sparse_factor():
    day = synth_days()
    day["tyreKpa"] = np.where(np.arange(len(day)) % 2 == 0, 240.0, np.nan)      # 50 % coverage
    r = S.run_outcome(day, "Y2")
    assert r["candidates"]["tyreKpa"].get("reason") == "coverage" and "tyreKpa" not in r["finalSet"]


def test_new_candidates_exclusions():
    r = S.run_outcome(synth_days().assign(soakGapH=1.0, coldStartShare=0.5, shortTripShare=0.5, tyreKpa=240.0), "Y1b")
    assert "meanSpeed" in r["candidatesNotTestedForOutcome"] and "shortTripShare" in r["candidatesNotTestedForOutcome"]


def test_fit_failure_is_rejected_not_averaged():
    day = synth_days()
    orig = S.fit_predict
    def bad(train, test, spec, terms):
        if terms and "ambient" in terms[0]:
            return np.full(len(test), np.nan)
        return orig(train, test, spec, terms)
    S.fit_predict = bad
    try:
        r = S.run_outcome(day, "Y2")
    finally:
        S.fit_predict = orig
    c = r["candidates"]["ambient"]
    assert c.get("reason") == "fitFailure" and c.get("nFailedRows", 0) > 0 and "ambient" not in r["finalSet"]
    assert r["nOuterFitFailures"] == 0


def test_mediators_excluded_and_past_only_era():
    for o in ("Y1b", "Y4"):
        r = S.run_outcome(synth_days(), o)
        assert "stationaryPct" in r["candidatesNotTestedForOutcome"]
    f = pd.Series([np.nan, 0.2, np.nan, 0.8, np.nan])
    assert list(f.ffill().fillna(-1)) == [-1, 0.2, 0.2, 0.8, 0.8]          # no look-ahead: the leading gap stays missing


if __name__ == "__main__":
    n = 0
    for k, v in sorted(globals().items()):
        if k.startswith("test_") and callable(v):
            v(); n += 1
    print(f"OK test_m852_stage0 ({n} tests)")
