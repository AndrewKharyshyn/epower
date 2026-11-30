"""M815 (analyses/M815_spec.md Rev 2): known-answer tests of tools/pm_peakmin_diagnostic.py.

(a) a gap longer than the forward fill leaves one-sensor seconds: under the all-four variant the peak can only fall and the minimum can only rise (one-directional), and the registered rule keeps them;
(b) half-up against ties-to-even rounding at exact halves, including negative values (-2.5 -> -2 and -2.5 under both, -3.5 -> -4 against -3);
(c) the tie census; (d) origin='start' bins against whole-second bins with a hand-computed result; (e) 500 ms offset bins; (f) the complete-grid identity (A equals R); (g) the summary counts and the cold subset; (h) the static consumer census.
"""
import os, sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
os.chdir(ROOT)
import pm_peakmin_diagnostic as D  # noqa: E402

fails = []
def ok(name, cond, extra=""):
    print(("  ok: " if cond else "FAIL: ") + name + ((" | " + str(extra)) if (extra and not cond) else ""))
    if not cond:
        fails.append(name)

T0 = pd.Timestamp("2026-05-01 10:00:00")
def frame(samples):
    """samples: list of (seconds offset float, {sensor: value})."""
    idx, rows = [], []
    for s, d in samples:
        idx.append(T0 + pd.Timedelta(seconds=s)); rows.append(d)
    return pd.DataFrame(rows, index=pd.DatetimeIndex(idx))

S = ["s1", "s2", "s3", "s4"]
# (a) the other three sensors are logged at seconds 0 to 2 only; s1 is logged every second and reads 40 at second 7 (their forward fill ends after second 5)
samples = [(k, {"s1": 20.0, "s2": 20.0, "s3": 20.0, "s4": 20.0}) for k in range(3)] + [(k, {"s1": 20.0}) for k in range(3, 7)] + [(7, {"s1": 40.0}), (8, {"s1": 10.0})]
g = frame(samples)
R = D.quantities(D.series(g, S, "R")); A = D.quantities(D.series(g, S, "A"))
ok("(a) registered peak includes the one-sensor second (40) and the minimum includes the one-sensor 10 (registered ends with the last grid second)", R["pm_peak"] == 40 and R["pm_min"] == 10 and R["pm_end"] == 10, R)
ok("(a) all-four variant: peak falls to 20, minimum is 20 (one-directional: A peak <= R peak and A min >= R min)", A["pm_peak"] == 20 and A["pm_min"] == 20 and A["pm_peak"] <= R["pm_peak"] and A["pm_min"] >= R["pm_min"], A)

# (b) rounding at exact halves
pm = pd.Series([20.5, 21.5, -2.5, -3.5])
q_e, q_h = D.quantities(pm, "even"), D.quantities(pm, "half_up")
ok("(b) ties-to-even: start 20.5 -> 20, end -3.5 -> -4, peak 21.5 -> 22, min -3.5 -> -4", q_e == {"pm_start": 20, "pm_end": -4, "pm_peak": 22, "pm_min": -4}, q_e)
ok("(b) half-up (floor(x+0.5)): start 21, end -3, peak 22, min -3; -2.5 -> -2 (toward +infinity)", q_h == {"pm_start": 21, "pm_end": -3, "pm_peak": 22, "pm_min": -3} and D.round_half_up(-2.5) == -2 and D.round_half_up(2.5) == 3, q_h)

# (c) tie census: 4 exact halves; the even floors are 20 (yes), -3 (no: floor(-3.5) = -4, even -> yes), 21 (no), -4 (yes) -> floors 20, -4, 21, -4
t, e = D.tie_census(pm)
ok("(c) tie census: four exact halves; three have an even floor (20, -4, -4)", t == 4 and e == 3, (t, e))
ok("(c) a non-tie value is not counted", D.tie_census(pd.Series([20.25, 20.75]))[0] == 0)

# (d) origin='start': samples at 0.9 s (10) and 1.1 s (30) fall in two whole-second bins but in ONE bin starting at the first sample's phase
g1 = frame([(0.9, {"s1": 10.0}), (1.1, {"s1": 30.0})])
r_ws, r_or = D.quantities(D.series(g1, ["s1"], "R")), D.quantities(D.series(g1, ["s1"], "P0"))
ok("(d) whole-second bins: start 10, end 30; origin='start': one bin, start = end = 20", r_ws["pm_start"] == 10 and r_ws["pm_end"] == 30 and r_or["pm_start"] == 20 and r_or["pm_end"] == 20, (r_ws, r_or))

# (e) 500 ms offset: samples at 0.4 s (10) and 0.6 s (30) share one whole-second bin but fall in two offset bins
g2 = frame([(0.4, {"s1": 10.0}), (0.6, {"s1": 30.0})])
r0, r5 = D.quantities(D.series(g2, ["s1"], "R")), D.quantities(D.series(g2, ["s1"], "P5"))
ok("(e) whole-second bins: one bin (start = end = 20); 500 ms offset: two bins (start 10, end 30)", r0["pm_start"] == 20 and r0["pm_end"] == 20 and r5["pm_start"] == 10 and r5["pm_end"] == 30, (r0, r5))

# (f) complete grid: every grid second carries all four sensors, so A equals R and grid_complete is True; the gap frame is not complete
g3 = frame([(k, {"s1": 20.0 + k, "s2": 21.0, "s3": 22.0, "s4": 23.0}) for k in range(6)])
ok("(f) complete grid: grid_complete is True and the all-four variant equals the registered one", D.grid_complete(g3, S) and D.quantities(D.series(g3, S, "A")) == D.quantities(D.series(g3, S, "R")))
ok("(f) the gap frame is not complete; fewer than four sensors is never complete", (not D.grid_complete(g, S)) and (not D.grid_complete(g3, S[:3])))
ok("(f) the all-four variant is undefined (empty) with fewer than four sensors", D.quantities(D.series(g3, S[:3], "A")) is None)

# (g) summary counts and the cold subset
rows = [("d1", {"pm_start": 5, "pm_end": 6, "pm_peak": 40, "pm_min": 3}, {"pm_start": 5, "pm_end": 6, "pm_peak": 38, "pm_min": 3}),
        ("d2", {"pm_start": 25, "pm_end": 26, "pm_peak": 40, "pm_min": 20}, {"pm_start": 25, "pm_end": 26, "pm_peak": 39, "pm_min": 21}),
        ("d3", {"pm_start": 25, "pm_end": 26, "pm_peak": 40, "pm_min": 20}, {"pm_start": 25, "pm_end": 26, "pm_peak": 40, "pm_min": 20})]
sm = D.summarise(rows, "A")
pk = sm["pm_peak"]
ok("(g) peak: 2 of 3 changed (-2 and -1), one change of 2 C or more listed with its signed difference, largest 2", pk["nCompared"] == 3 and pk["nChanged"] == 2 and pk["byAbsDiff"] == {"1": 1, "2": 1, "3+": 0} and pk["changes2COrMore"] == [{"id": "d1", "diff": -2}] and pk["largestAbs"] == 2 and pk["nNegative"] == 2 and pk["nPositive"] == 0, pk)
ok("(g) cold subset (pm_start below 10 C): one drive compared, its peak changed", pk["coldSubset_pmStartBelow10C"] == {"nCompared": 1, "nChanged": 1}, pk["coldSubset_pmStartBelow10C"])
ok("(g) minimum under A moves up (+1) and the share of 2 C or more is 0 for it", sm["pm_min"]["nPositive"] == 1 and sm["pm_min"]["share2COrMore"] == 0.0)

# (h) static consumer census
cc = D.consumer_census(os.path.join(ROOT, "compute_summary_arrays.py"))
names = {c["function"] for c in cc}
ok("(h) the census names the trajectory builder and at least one consumer, with the keys they use", "_battery_temp_traj" in names and len(names) >= 3 and all(c["uses"] and c["lines"] for c in cc), sorted(names)[:8])

print("test_pm_peakmin_diagnostic: " + ("FAILED %d" % len(fails) if fails else "OK"))
sys.exit(1 if fails else 0)
