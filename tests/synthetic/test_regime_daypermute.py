"""M813 (analyses/M813_spec.md Rev 2): known-answer tests of the day-block permutation test of regime persistence across days.

(a) alternating pure days: statistic 0, p = 1 exactly; (b) two long pure stretches: statistic near 1, p at the analytic minimum; (c) identical day compositions: p = 1 exactly;
(d) invariance to the input row order of the drive table; (e) exact enumeration of a small case against the Monte Carlo p within 3 standard errors; (f) single-block runs and a mid-day chain break;
(g) strata are never crossed; (h) determinism.
"""
import itertools, math, os, sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import compute_summary_arrays as C  # noqa: E402

fails = []
def ok(name, cond, extra=""):
    print(("  ok: " if cond else "FAIL: ") + name + ((" | " + str(extra)) if (extra and not cond) else ""))
    if not cond:
        fails.append(name)

N = 4
def runs_of(days_labels, start="2026-01-01"):
    d0 = pd.Timestamp(start)
    return [[((d0 + pd.Timedelta(days=i)).strftime("%Y-%m-%d"), list(labs)) for i, labs in enumerate(days_labels)]]

# (a) alternating pure days: every consecutive pair has total variation distance 1, so the statistic is 0 and every permutation is at least as large
ra = runs_of([[0], [1]] * 8)
a = C._regime_daypermute_core(ra, N, 2000, 42)
ok("(a) alternating pure days: statistic is exactly 0 and p is exactly 1", abs(a["statistic"]) < 1e-12 and a["p"] == 1.0, a)

# (b) two long pure stretches: one change point; analytic probability of an ordering with at most one change = 2 / C(24, 12)
rb = runs_of([[0]] * 12 + [[1]] * 12)
b = C._regime_daypermute_core(rb, N, 5000, 42)
p_an = 2.0 / math.comb(24, 12)
ok("(b) two pure stretches: statistic 22/23 and p at the Monte Carlo minimum (analytic permutation probability %.2e)" % p_an, abs(b["statistic"] - 22 / 23) < 1e-12 and b["p"] <= 3 / 5001, b)

# (c) identical compositions: the statistic is 1 for every order, so p is exactly 1
rc = runs_of([[0, 1]] * 9)
c = C._regime_daypermute_core(rc, N, 1000, 42)
ok("(c) identical day compositions: statistic 1 and p exactly 1", abs(c["statistic"] - 1) < 1e-12 and c["p"] == 1.0, c)

# (e) exact enumeration of a small case (6 distinct blocks, 720 orders) against the Monte Carlo p
re_ = runs_of([[0, 0, 1], [0, 1], [2], [2, 2, 3], [1, 1, 1], [3]])
sh = C._daypermute_shares(re_[0], N)
def S_of(order):
    s, n = C._daypermute_sim_sum(sh, np.array(order)); return s / n
S_obs = S_of(range(6))
exact = sum(1 for o in itertools.permutations(range(6)) if S_of(o) >= S_obs - 1e-12) / 720.0
mc = C._regime_daypermute_core(re_, N, 20000, 7)
se = math.sqrt(exact * (1 - exact) / 20000) + 1 / 20000
ok("(e) the Monte Carlo p equals the exact enumeration within 3 standard errors (exact %.4f, Monte Carlo %.4f)" % (exact, mc["p"]), abs(mc["p"] - exact) <= 3 * se + 1 / 20001, (exact, mc["p"], se))
ok("(e) the statistic equals the hand-computed mean of 1 - TV over the five consecutive pairs", abs(mc["statistic"] - np.mean([1 - 0.5 * np.abs(sh[i + 1] - sh[i]).sum() for i in range(5)])) < 1e-12)

# (f) single-block runs and a mid-day chain break (wrapper on a small drive table)
def dm_of(rows):
    return pd.DataFrame(rows, columns=["date", "time_start", "time_end", "drive_type"])
rows = [("2026-03-01", "08:00:00.000", "08:20:00.000", "urban"), ("2026-03-01", "09:00:00.000", "09:20:00.000", "unknown"),
        ("2026-03-01", "10:00:00.000", "10:20:00.000", "highway"), ("2026-03-02", "08:00:00.000", "08:20:00.000", "highway"),
        ("2026-03-03", "08:00:00.000", "08:20:00.000", "urban"), ("2026-03-04", "08:00:00.000", "08:20:00.000", "urban")]
w = C._regime_transition_daypermute(dm_of(rows), n_perm=500, seed=42)
ok("(f) a drive of unknown type splits the day into two blocks of two runs; the second run has three day-blocks and the first run (one block) adds no pair",
   w is not None and w["nRuns"] == 2 and w["nDayBlocks"] == 5 and w["primary"]["nAcrossDayPairs"] == 3, w and (w["nRuns"], w["nDayBlocks"], w["primary"]["nAcrossDayPairs"]))
ok("(f) the descriptive across-day count equals the number of across-day pairs", w["descriptive"]["nAcrossDayPairs"] == w["primary"]["nAcrossDayPairs"])
only_single = C._regime_daypermute_core(runs_of([[0, 1, 2]]), N, 100, 42)
ok("(f) a single day-block gives no across-day pair and no statistic (None)", only_single is None)

# (d) invariance to the input row order of the drive table
rng = np.random.default_rng(3)
many = []
for k in range(12):
    day = (pd.Timestamp("2026-04-01") + pd.Timedelta(days=k)).strftime("%Y-%m-%d")
    for j in range(1 + k % 3):
        many.append((day, "%02d:00:00.000" % (7 + 2 * j), "%02d:30:00.000" % (7 + 2 * j), ["urban", "mixed", "highway", "mixed_highway"][int(rng.integers(0, 4))]))
sorted_dm = dm_of(many); shuffled_dm = sorted_dm.sample(frac=1.0, random_state=5).reset_index(drop=True)
w1 = C._regime_transition_daypermute(sorted_dm, 800, 42); w2 = C._regime_transition_daypermute(shuffled_dm, 800, 42)
ok("(d) the result does not depend on the row order of the drive table", w1 == w2)

# (g) strata are never crossed: week 1 holds only type-0 days and week 2 only type-1 days, so every within-week permutation leaves the statistic unchanged
rg = [[("2026-01-05", [0]), ("2026-01-06", [0]), ("2026-01-07", [0]), ("2026-01-12", [1]), ("2026-01-13", [1]), ("2026-01-14", [1])]]
g_run = C._regime_daypermute_core(rg, N, 2000, 42, None); g_wk = C._regime_daypermute_core(rg, N, 2000, 42, "week"); g_mo = C._regime_daypermute_core(rg, N, 2000, 42, "month")
ok("(g) week strata never move a block across a week: p = 1 exactly, two strata with at least two blocks; the whole-run null gives a small p", g_wk["p"] == 1.0 and g_wk["nStrataWithTwoOrMoreBlocks"] == 2 and g_run["p"] < 0.2 and g_mo["nStrataWithTwoOrMoreBlocks"] == 1, (g_run["p"], g_wk, g_mo))
ok("(g) ISO year-week keys handle the year boundary (2025-12-31 and 2026-01-01 share week 2026-W01)", C._daypermute_strata([("2025-12-31", [0]), ("2026-01-01", [0]), ("2026-01-05", [0])], "week") == ["2026-W01", "2026-W01", "2026-W02"])

# (h) determinism
ok("(h) the same input and seed give the same p and statistic", C._regime_daypermute_core(re_, N, 3000, 11) == C._regime_daypermute_core(re_, N, 3000, 11))

print("test_regime_daypermute: " + ("FAILED %d" % len(fails) if fails else "OK"))
sys.exit(1 if fails else 0)
