"""M854 known-answer tests for tools/c3_speed_contrast.py (synthetic person-period rows through the frozen M701 fitting code)."""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import c3_speed_contrast as C3
import start_hazard as SH


def synth(slope, n_days=60, per_day=300, seed=5, confound=False):
    d = C3.synth(slope, n_days=n_days, per_day=per_day, seed=seed, confound=confound)
    d["date"] = [f"2026-{7 + (i // 28):02d}-{1 + (i % 28):02d}" for i in d["date"].factorize()[0]]
    return d


def test_planted_effect_recovered_and_null_is_null():
    plant = C3.fit_view(synth(0.02), SH.F0, "planted")                 # log HR(50 vs 30) = 0.02 * 20 = 0.40
    assert plant["status"] == "estimated" and abs(plant["logHR"] - 0.40) < 0.20, plant["logHR"]
    assert plant["bothIntervalsAboveOne"] and plant["bandAveragedHR"] > 1.0
    assert plant["curve"]["shareIncreasing"] > 0.8
    null = C3.fit_view(synth(0.0), SH.F0, "null")
    assert null["status"] == "estimated" and abs(null["logHR"]) < 0.25, null["logHR"]
    assert not null["bothIntervalsAboveOne"]


def test_bands_and_midpoints():
    assert C3.LOW_BAND[0] == 20 and C3.LOW_BAND[-1] == 38 and C3.HIGH_BAND[0] == 40 and C3.HIGH_BAND[-1] == 60       # 40 belongs to the upper band
    assert (C3.S_LO, C3.S_HI) == (30.0, 50.0)


def test_support_floor_not_estimable():
    thin = synth(0.02, n_days=3)
    thin["file"] = "one.csv"
    r = C3.fit_view(thin, SH.F0, "thin")
    assert r["status"].startswith("not estimable")


def test_ladder_rule():
    ok = {"status": "estimated", "hr": 1.4, "bothIntervalsAboveOne": True, "bandAveragedBothIntervalsAboveOne": True, "bothIntervalsBelowOne": False}
    m0 = {"status": "estimated", "hr": 1.3, "bothIntervalsAboveOne": True, "bothIntervalsBelowOne": False}
    strata = {"a": {"status": "estimated", "hr": 1.2, "bothIntervalsBelowOne": False}, "b": {"status": "not estimable: x"}}
    mk = lambda n=8: {f"v{i}": {"status": "estimated", "hr": 1.2} for i in range(n)}
    variants = mk(); variants["primary"] = ok
    tert = {"M1_low": {"status": "estimated", "hr": 1.1, "bothIntervalsBelowOne": False}}
    assert C3.direction_ladder(ok, m0, strata, variants, tert)["direction"].startswith("observed")
    v2 = mk(); v2["primary"] = ok
    for k in ("v0", "v1", "v2"):
        v2[k]["hr"] = 0.9                                                       # 5 of 8 non-primary agree: below the rule
    assert not C3.direction_ladder(ok, m0, strata, v2, tert)["direction"].startswith("observed")
    m0_bad = dict(m0, bothIntervalsAboveOne=False)
    assert C3.direction_ladder(ok, m0_bad, strata, variants, tert)["direction"].startswith("mixed")                 # M1 and M0-all disagree
    bad1 = dict(ok, bothIntervalsAboveOne=False)
    assert C3.direction_ladder(bad1, m0_bad, strata, variants, tert)["direction"] == "ordering not observed"
    vac = {"a": {"status": "not estimable: x"}, "b": {"status": "not estimable: y"}}
    r = C3.direction_ladder(ok, m0, vac, variants, tert)
    assert r["parts"]["strataVacuous"] is True and not r["direction"].startswith("observed")                       # a vacuous strata condition is never agreement
    rev = {"M1_low": {"status": "estimated", "hr": 0.7, "bothIntervalsBelowOne": True}}
    assert C3.direction_ladder(ok, m0, strata, variants, rev)["direction"].startswith("mixed")                       # SoC-tertile reversal


def test_band_floor_and_tertiles():
    df = synth(0.02)
    b = C3.band_support(df)
    assert b["20-40"]["meetsFloor"] and b["40-60"]["meetsFloor"] and b["40-60"]["onsets"] > 0
    only_low = df[df["speed"] < 40].copy()
    r = C3.fit_view(only_low, SH.F0, "low only")
    assert r["status"].startswith("not estimable") and "speed band" in r["status"]
    t = C3.soc_tertiles(df, SH.F0, "syn")
    assert set(t) == {"low", "mid", "high", "cutPoints"} and t["cutPoints"][0] < t["cutPoints"][1] and t["mid"]["status"] == "estimated"


def test_confounded_soc_does_not_bias_e1_additive_model():
    # SoC falls as speed rises (correlation about -0.9): the additive model is unbiased but noisy (sandwich SE about 0.15 per fit); the mean of six fits tracks the planted 0.40
    est = [C3.fit_view(synth(0.02, confound=True, seed=s), SH.F0, "confounded")["logHR"] for s in range(5, 11)]
    assert abs(float(np.mean(est)) - 0.40) < 0.20, est


def test_carried_constants_and_nff_limit():
    assert C3.CARRIED["nDrives"] == 427 and C3.CARRIED["nDays"] == 73 and C3.CARRIED["nBlocks"] == 119663 and C3.CARRIED["nEvents"] == 2822
    assert C3.CARRIED_ROWS == 665 and C3.NO_FFILL_LIM == 1 and SH.ONSET_RPM == 400


if __name__ == "__main__":
    n = 0
    for k, v in sorted(globals().items()):
        if k.startswith("test_") and callable(v):
            v(); n += 1
    print(f"OK test_m854_c3 ({n} tests)")
