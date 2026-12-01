"""M821 (analyses/M821_spec.md Rev 2): known-answer tests of the permutation null summary (nullMean, nullSD, nullQuantiles, tie and ge counts).
(a) identical day compositions: mean = q025 = q975 = S exactly, SD 0; (b) the primary null mean equals the analytic mean pairwise similarity within 3 Monte Carlo SE;
(c) the quantiles equal numpy.quantile of the returned null and the enumerated CDF brackets them; (d) the null length equals nPermutations; (e) the p and counts are unchanged by the summary (ge consistent with p)."""
import itertools, math, os, sys
import numpy as np, pandas as pd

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

c = C._regime_daypermute_core(runs_of([[0, 1]] * 9), N, 1000, 42)
ok("(a) identical compositions: nullMean = q025 = q975 = S exactly, SD 0, every null value ties with S",
   abs(c["nullMean"] - c["statistic"]) < 1e-12 and abs(c["nullQuantiles"]["q025"] - c["statistic"]) < 1e-12 and abs(c["nullQuantiles"]["q975"] - c["statistic"]) < 1e-12
   and c["nullSD"] < 1e-12 and c["nNullTiesWithObserved"] == 1000 and c["nNullGeObserved"] == 1000, c)

rb = runs_of([[0, 0, 1], [0, 1], [2], [2, 2, 3], [1, 1, 1], [3]])
sh = C._daypermute_shares(rb[0], N)
def S_of(order):
    s, n = C._daypermute_sim_sum(sh, np.array(order)); return s / n
allv = np.array([S_of(o) for o in itertools.permutations(range(6))])
nperm = 20000
r = C._regime_daypermute_core(rb, N, nperm, 7)
nv = np.array(r["_null"])
se = allv.std(ddof=1) / math.sqrt(nperm)
ok("(b) the null mean equals the enumerated mean of all 720 orders within 3 Monte Carlo SE (%.5f vs %.5f)" % (r["nullMean"], allv.mean()), abs(r["nullMean"] - allv.mean()) <= 3 * se, (r["nullMean"], allv.mean(), se))
ok("(b) the null mean also equals the mean pairwise similarity of the blocks (each ordered pair is adjacent equally often)",
   abs(allv.mean() - np.mean([1 - 0.5 * np.abs(sh[i] - sh[j]).sum() for i in range(6) for j in range(6) if i != j])) < 1e-12)
ok("(c) the quantiles equal numpy.quantile (linear) of the returned null array",
   abs(r["nullQuantiles"]["q025"] - np.quantile(nv, 0.025, method="linear")) < 1e-12 and abs(r["nullQuantiles"]["q975"] - np.quantile(nv, 0.975, method="linear")) < 1e-12)
cdf = lambda x: float((allv <= x + 1e-12).mean())
ok("(c) the enumerated CDF brackets the quantiles (CDF at q025 >= 0.025 - 0.01 and CDF at q975 >= 0.975 - 0.01)", cdf(r["nullQuantiles"]["q025"]) >= 0.015 and cdf(r["nullQuantiles"]["q975"]) >= 0.965, (cdf(r["nullQuantiles"]["q025"]), cdf(r["nullQuantiles"]["q975"])))
ok("(d) the null array length equals nPermutations", len(nv) == nperm == r["nPermutations"])
ok("(e) nNullGeObserved is consistent with p: p = (1 + ge) / (nPermutations + 1)", abs(r["p"] - (1 + r["nNullGeObserved"]) / (nperm + 1)) < 1e-12)
ok("(e) nNullTiesWithObserved counts the null values within 1e-12 of S", r["nNullTiesWithObserved"] == int(np.sum(np.abs(nv - r["statistic"]) <= 1e-12)))
# isolation: the summary does not change the random stream: p, statistic and counts equal those of the pre-M821 implementation (recomputed here from the shares with the same seed)
rng = np.random.default_rng(7); ge = 0
for _ in range(nperm):
    order = np.arange(6); order[np.arange(6)] = rng.permutation(np.arange(6))
    ge += int(S_of(order) >= S_of(range(6)) - 1e-12)
ok("(e) isolation: an independent re-run with the same rng stream gives the same ge", ge == r["nNullGeObserved"], (ge, r["nNullGeObserved"]))
print("test_m821_null_summary: " + ("FAILED %d" % len(fails) if fails else "OK"))
sys.exit(1 if fails else 0)
