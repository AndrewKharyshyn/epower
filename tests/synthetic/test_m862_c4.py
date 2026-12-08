"""M862 known-answer tests (synthetic native rpm samples and synthetic event tables; no corpus number is read)."""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import c4_rpm_rise as C4


def test_native_event_planted_ramp():
    t = np.arange(0.0, 20.0, 1.0)
    r = np.zeros(20); r[10], r[11], r[12:] = 600.0, 1100.0, 1500.0
    e = C4.native_event(t, r, 10.0)
    assert e["drop"] is None and e["tOnset"] == 10.0 and e["rpmPre"] == 0.0 and e["rpmPost"] == 1500.0
    assert abs(e["R1"] - 1500.0 / 4.0) < 1e-9 and e["dtElapsed"] == 4.0                         # PRE t=9, POST t=13
    assert abs(e["R2"] - 600.0) < 1e-9 and e["R2step"] == 1.0                                    # largest native step 0 -> 600 over 1 s
    assert e["plateauBin"] == 1500.0 and e["resolved"] is True                                   # samples at t=10, 11 lie between the PRE sample and the first plateau


def test_unresolved_when_ramp_inside_one_step():
    t = np.arange(0.0, 20.0, 1.0)
    r = np.zeros(20); r[10:] = 1500.0
    e = C4.native_event(t, r, 10.0)
    assert e["drop"] is None and e["plateauBin"] == 1500.0 and e["resolved"] is False             # the ramp completed within one native step


def test_drop_rules():
    t = np.array([0.0, 5.0, 10.0, 11.0, 12.0, 13.0]); r = np.array([0.0, 0.0, 600.0, 1100.0, 1400.0, 1500.0])
    assert C4.native_event(t, r, 10.0)["drop"] == "noPreSample"                                    # last sample before the onset is 5 s earlier
    t2 = np.array([0.0, 1.0, 2.0, 3.0, 9.0, 10.0, 11.0]); r2 = np.array([0.0, 0.0, 0.0, 0.0, 0.0, 700.0, 900.0])
    assert C4.native_event(t2, r2, 10.0)["drop"] == "noPostSample"                                 # no native sample inside [onset + 3, onset + 4]
    assert C4.native_event(np.arange(5.0), np.zeros(5), 2.0)["drop"] == "noNativeOnset"


def table(n_days=40, effect=100.0, seed=3, resolved=True):
    rng = np.random.default_rng(seed)
    rows = []
    for d in range(n_days):
        day = f"2026-07-{1 + d % 28:02d}" if d < 28 else f"2026-08-{1 + d % 28:02d}"
        for k in range(8):
            hi = k % 2 == 0
            base = 300.0 + rng.normal(0, 40)
            rows.append({"drop": np.nan, "thr": int(C4.ONSET_RPM), "file": f"f{d}_{k // 3}.csv", "day": day, "gridOnsetS": 100 + 50 * k, "keyOnS": 500.0, "medRpmIntervalS": 1.0, "cadence": "fast",
                         "thermal": "warm", "motored": False, "inReverse": False, "speed": 32.0 + (k % 2) * 0.1, "soc": 60.0 + rng.normal(0, 0.3), "coolant": 85.0, "accMax2": 1.2 if hi else 0.2,
                         "accMax3": 1.2 if hi else 0.2, "accMax5": 1.2 if hi else 0.2, "accPre3": 1.2 if hi else 0.2, "R1": base + (effect if hi else 0.0), "R2": base * 1.5, "plateauBin": 1500.0,
                         "resolved": resolved, "boostCov5s": 1.0})
    return pd.DataFrame(rows)


def test_matching_calipers_and_same_day_first():
    ev = table(n_days=6)
    e, counts = C4._filters(ev)
    assert counts["withSpeedAndSoc"] == len(ev) and counts["eligibleAfterCovariates"] == len(ev)
    e = e.copy(); e["tAbs"] = pd.to_datetime(e["day"]).astype("int64") // 10**9 + e["gridOnsetS"]
    hi = C4._flag(e)
    pairs, nH, nP = C4.match(e, pd.Series(hi, index=e.index))
    assert nH == int(hi.sum()) and nP == nH
    for h, c in pairs:
        assert e.loc[h, "day"] == e.loc[c, "day"] and abs(e.loc[h, "soc"] - e.loc[c, "soc"]) <= C4.SOC_CALIPER and np.floor(e.loc[h, "speed"] / 10) == np.floor(e.loc[c, "speed"] / 10)
    assert len({c for _, c in pairs}) == len(pairs)                                                 # without replacement
    far = e.copy(); far["soc"] = np.where(~hi, far["soc"] + 5.0, far["soc"])                        # no comparison within the 2 point caliper
    assert C4.match(far, pd.Series(hi, index=far.index))[2] == 0


def test_planted_effect_recovered_and_ladder():
    ev = table(effect=100.0)
    e, _ = C4._filters(ev)
    s = C4.summarise(e)
    assert s["status"] == "estimated" and abs(s["medianPairDiffR1"] - 100.0) < 15.0 and s["ci95"][0] > 0 and s["signTest"]["p"] < 0.05 and s["resolvedShare"] == 1.0
    sens = {k: C4.summarise(e, **kw) for k, kw in {"a": {"thr": 0.7}, "b": {"thr": 1.5}, "c": {"win": 2}, "d": {"win": 5}, "e": {"same_day_only": True}, "f": {"pre_only": True}, "g": {}}.items()}
    assert C4.ladder(s, sens, None)["verdict"] == "observed (descriptive)"
    null = C4.summarise(C4._filters(table(effect=0.0, seed=9))[0])
    assert C4.ladder(null, {}, None)["verdict"] in ("difference not established", "mixed")
    unres = C4.summarise(C4._filters(table(effect=100.0, resolved=False))[0])
    assert C4.ladder(unres, sens, None)["verdict"] == "not resolved"


def test_floors_and_filters():
    ev = table(n_days=3)
    s = C4.summarise(C4._filters(ev)[0])
    assert s["status"].startswith("not estimable")
    ev2 = table(n_days=10); ev2.loc[ev2.index[:5], "keyOnS"] = 10.0; ev2.loc[ev2.index[5:9], "motored"] = True; ev2.loc[ev2.index[9:12], "inReverse"] = True; ev2.loc[ev2.index[12:14], "medRpmIntervalS"] = 2.0
    e, c = C4._filters(ev2)
    assert c["afterKeyOn60s"] == len(ev2) - 5 and c["afterReverseMask"] == c["afterKeyOn60s"] - 3 and c["afterResolutionGate"] == c["afterReverseMask"] - 2 and c["afterMotoredExcluded"] == c["afterResolutionGate"] - 4


def test_rev3_pre_age_native_versus_grid():
    t = np.array([0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.2, 10.4, 11.4, 12.4, 13.4, 14.4]); r = np.zeros(len(t)); r[9:] = [600.0, 1100.0, 1500.0, 1500.0, 1500.0]
    e = C4.native_event(t, r, 10.0)                                                              # native onset sample at 10.4 s, PRE at 8.2 s
    assert e["drop"] == "noPreSample" and e["preOkNative"] is False and e["preOkGrid"] is True    # 2.2 s from the native onset, 1.8 s from the grid second


def test_rev3_equal_timestamps_keep_the_later_sample():
    tn, rn = C4.dedupe_native(np.array([3000, 2000, 2000, 1000]), np.array([30.0, 20.0, 25.0, 10.0]))
    assert list(tn) == [1.0, 2.0, 3.0] and list(rn) == [10.0, 25.0, 30.0]            # file order kept for the duplicate: the LAST row (25) wins; then sorted


def test_rev3_plateau_runs_by_native_samples_and_resolved_count():
    t = np.arange(0.0, 20.0, 1.0); r = np.zeros(20); r[10], r[11], r[12], r[13], r[14], r[15:] = 700.0, 1000.0, 1000.0, 1000.0, 1000.0, 1000.0
    e = C4.native_event(t, r, 10.0)
    assert e["plateauBin"] == 1000.0 and e["resolved"] is True                                    # bins 3 (700), then 4 (1000, a run of >= 3 s from t=11): onset sample lies between PRE and the plateau
    t2 = np.arange(0.0, 20.0, 1.0); r2 = np.zeros(20); r2[10:] = 900.0
    assert C4.native_event(t2, r2, 10.0)["resolved"] is False                                     # the onset sample already starts the plateau: nothing strictly between


def test_rev3_same_bin_versus_caliper_reading():
    ev = table(n_days=6)
    ev.loc[ev["accMax3"] > 1.0, "speed"] = 39.5                                                    # high-demand events in the 30 km/h bin
    ev.loc[ev["accMax3"] <= 1.0, "speed"] = 40.5                                                   # comparison events in the 40 km/h bin, 1 km/h away
    e, _ = C4._filters(ev)
    e = e.copy(); e["tAbs"] = pd.to_datetime(e["day"]).astype("int64") // 10**9 + e["gridOnsetS"]; hi = pd.Series(C4._flag(e), index=e.index)
    assert C4.match(e, hi)[2] == 0 and C4.match(e, hi, speed_caliper=True)[2] == int(hi.sum())


def test_rev3_tie_break_file_then_offset():
    ev = table(n_days=2)
    e, _ = C4._filters(ev); e = e.copy(); e["tAbs"] = pd.to_datetime(e["day"]).astype("int64") // 10**9 + e["gridOnsetS"]
    hi = pd.Series(C4._flag(e), index=e.index)
    p1 = C4.match(e, hi)[0]; p2 = C4.match(e.sample(frac=1.0, random_state=1), hi.reindex(e.sample(frac=1.0, random_state=1).index))[0]
    assert sorted((e.loc[a, "file"], e.loc[a, "gridOnsetS"], e.loc[b, "file"], e.loc[b, "gridOnsetS"]) for a, b in p1) == sorted((e.loc[a, "file"], e.loc[a, "gridOnsetS"], e.loc[b, "file"], e.loc[b, "gridOnsetS"]) for a, b in p2)


def test_rc_bins_half_up_and_onset_window_and_search_stop():
    t = np.arange(0.0, 14.0, 1.0); r = np.zeros(14); r[6:] = 625.0                                  # 625 / 250 = 2.5: half up -> bin 3 (750), not half-to-even bin 2
    e = C4.native_event(t, r, 6.0)
    assert e["plateauBin"] == 750.0
    assert C4.native_event(t, r, 4.5)["drop"] == "noNativeOnset"                                   # the first sample above the constant (t=6) is outside [4.5, 5.5)
    assert C4.native_event(t, r, 6.0)["drop"] is None and C4.native_event(t, r, 5.5)["drop"] is None  # inclusive lower bound g <= t < g + 1
    t2 = np.arange(0.0, 14.0, 1.0); r2 = np.zeros(14); r2[6:8] = 900.0; r2[8:10] = 300.0; r2[10:] = 1200.0   # the engine drops to <= the constant at t=8: the search stops, no plateau, unresolved
    e2 = C4.native_event(t2, r2, 6.0)
    assert e2["resolved"] is False and np.isnan(e2["plateauBin"])


def test_rc_missing_covariates_are_ineligible_and_counted():
    ev = table(n_days=4)
    ev.loc[ev.index[:2], "coolant"] = np.nan
    ev.loc[ev.index[2:3], "thermal"] = "unknown"
    e, c = C4._filters(ev)
    assert c["withSpeedAndSoc"] - c["eligibleAfterCovariates"] == 3 and len(e) == c["eligibleAfterCovariates"]


if __name__ == "__main__":
    n = 0
    for k, v in sorted(globals().items()):
        if k.startswith("test_") and callable(v):
            v(); n += 1
    print(f"OK test_m862_c4 ({n} tests)")
