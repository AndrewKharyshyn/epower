"""M850 known-answer tests (analyses/M850_spec.md Rev 3): pre-registered constants, the link rule (R1), gap strata, episode chaining and payload consistency."""
import json, os, sys
import numpy as np
import pandas as pd
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, REPO); sys.path.insert(0, os.path.join(REPO, "tools"))
import m850_soc_episodes as M

# fixed in the frozen spec before any result
assert (M.L_PRIMARY, M.L_GRID, M.RISE_PP, M.ODO_TOL_KM, M.HEAD_S) == (2.0, (1.0, 3.0), 0.5, 0.2, 10)
assert (M.NULL_DAYS, M.NULL_MIN, M.FLOOR_PAIRS, M.FLOOR_DAYS, M.NB, M.SEED) == (30, 20, 10, 5, 4000, 42)
assert M.GAP_LABELS == ["<= 0.5 h", "0.5-12 h", "12-24 h", "1-3 d", "> 3 d"]

# gap strata edges are right-inclusive
assert list(M.strat([0.1, 0.5, 0.51, 12.0, 12.1, 24.0, 24.1, 72.0, 72.1, 500.0])) == [0, 0, 1, 1, 2, 2, 3, 3, 4, 4]

# R1: the rise test acts on the OBSERVED step, the drop test on the residual. expect = -(jump + slope*gap)
jump, slope = 0.96, 0.105
step = np.array([0.0, 0.5, 0.6, -1.0, -3.0, -3.1, -2.96])      # gap 0 h: expect = -0.96
resid = step - (-(jump + slope * 0.0))
lm = M.link_mask(step, resid, 2.0)
# a zero step stays linked (its residual +0.96 is a rise only relative to the expectation, which is not tested); 0.5 inclusive; 0.6 broken-rise;
# residual of -3.0 is -2.04 (broken-drop); -2.96 gives residual -2.0 (tie passes)
assert list(lm) == [True, True, False, True, False, False, True], list(lm)

# episodes: maximal chains of linked consecutive pairs; excluded drives start new episodes
d = pd.DataFrame({"incl": [True, True, True, False, True, True], "soc_min": [40.0, 41, 42, 50, 30, 31], "soc_max": [60.0, 61, 62, 55, 50, 51],
                  "soc_start": [50.0] * 6, "soc_end": [45.0] * 6, "day": ["d1"] * 6, "throughputPp": [1.0] * 6, "loggedS": [3600] * 6,
                  "ts_full": pd.to_datetime(["2026-01-01 00:00"] * 6), "te_full": pd.to_datetime(["2026-01-01 01:00"] * 6)})
P = pd.DataFrame({"i": np.arange(5), "j": np.arange(1, 6)})
linked = np.array([True, True, False, False, True])
eps = M.episodes(d, P, linked)
assert eps == [[0, 1, 2], [4, 5]], eps
ES = M.episode_stats(d, eps)
assert list(ES["k"]) == [3, 2] and abs(ES["swing"].iloc[0] - (62 - 40)) < 1e-9 and abs(ES["maxConstSwing"].iloc[0] - 20) < 1e-9
assert abs((ES["swing"] - ES["maxConstSwing"]).iloc[0] - 2) < 1e-9          # E: episode swing 22 minus largest single-drive swing 20

# clustered mean: one cluster per day, a constant series has a degenerate interval
cm = M.clustered_mean([2.0] * 6, ["a", "a", "b", "b", "c", "c"], nb=200)
assert cm["mean"] == 2.0 and cm["ci95"] == [2.0, 2.0] and cm["nDays"] == 3

# payload consistency (skipped before the splice)
A = json.load(open(os.path.join(REPO, "summary_arrays.json"), encoding="utf-8"))
V = A.get("socEpisodes")
if V:
    assert V["control"]["everyDriveOnce"] is True and V["control"]["reproducesMaster"] is True
    assert V["nIncluded"] == V["control"]["nIncluded"] == V["control"]["nDrivesInEpisodes"]
    P2 = V["configs"]["outOfDay_L2.0"]
    o = P2["outcomes"]
    assert o["linked"] + o["brokenRise"] + o["brokenDrop"] == o["nEligible"] == V["pairOutcomes"]["eligible"]
    assert sum(V["pairOutcomes"].values()) == V["nPairsTotal"]
    for lab, r in P2["nullTable"].items():
        if lab == "_meta" or r.get("status") == "not testable" and not r.get("nPairs"):
            continue
        assert r["status"] in ("informative", "not distinguishable from chance", "not testable")
        if r["status"] == "informative":
            assert r["diffCi95"][0] > 0                                   # the pre-registered informative rule
    # Director R6: the informative-strata table contains no link over 24 h; the longest-episode block is written for both tables
    assert P2["episodesInformativeStrataOnly"]["_maxLinkGapH"] <= 24.0
    assert P2["episodesAllStrata"]["_longest"]["spanH"] >= P2["episodesInformativeStrataOnly"]["_longest"]["spanH"]
    import hashlib
    assert V["masterMd5"] == hashlib.md5(open(os.path.join(REPO, "drive_master.csv"), "rb").read()).hexdigest()
    assert V["specSha256"] == hashlib.sha256(open(os.path.join(REPO, "analyses", "M850_spec.md"), "rb").read()).hexdigest()
print("OK test_m850_soc_episodes")
