"""M822 (analyses/M822_spec.md Rev 2): known-answer tests of the day-clustered interval estimator in tools/s1_delta_interval.py.
(a) the point estimates equal numpy.percentile of the pooled rows exactly; (b) constant gap: degenerate interval reported as it is, not widened; (c) the lossless histogram draw equals
an exact per-draw numpy.percentile for the same draws (reference loop); (d) a day-weighted sensitivity differs from the pooled median when one day has most rows; (e) determinism;
(f) more days at the same spread give a narrower interval; (g) the builder carries the same function (parity: the builder leaf is produced by tools/s1_delta_interval.day_clustered)."""
import os, sys
import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools")); sys.path.insert(0, ROOT); os.chdir(ROOT)
import s1_delta_interval as S  # noqa: E402

fails = []
def ok(name, cond, extra=""):
    print(("  ok: " if cond else "FAIL: ") + name + ((" | " + str(extra)) if (extra and not cond) else ""))
    if not cond:
        fails.append(name)

rng = np.random.default_rng(1)
days = ["2026-01-%02d" % d for d in range(1, 21)]
arrs, ds = [], []
for i, d in enumerate(days):
    for k in range(1 + i % 3):
        n = int(rng.integers(50, 400)); arrs.append((np.round(rng.normal(2.5 + 0.05 * i, 0.8, n) * 4) / 4).astype(np.float32)); ds.append(d)
r = S.day_clustered(arrs, ds, n_boot=500)
pool = np.concatenate(arrs).astype(np.float64)
ok("(a) the point estimates equal numpy.percentile of the pooled rows exactly", r["median"]["point"] == float(np.percentile(pool, 50)) and r["p90"]["point"] == float(np.percentile(pool, 90)), (r["median"], np.percentile(pool, 50)))
ok("(a) counts: rows, files, days", r["nRows"] == len(pool) and r["nFiles"] == len(arrs) and r["nDays"] == 20)
# (c) reference: the same draws with an exact numpy.percentile per draw
ref = np.random.default_rng(42); dsort = sorted(set(ds)); by_day = {d: np.concatenate([a for a, x in zip(arrs, ds) if x == d]).astype(np.float64) for d in dsort}
med = []; p90 = []
for _ in range(500):
    w = ref.integers(0, len(dsort), len(dsort)); v = np.concatenate([by_day[dsort[j]] for j in w]); med.append(np.percentile(v, 50)); p90.append(np.percentile(v, 90))
ok("(c) the lossless draw equals an exact per-draw numpy.percentile (median interval)", abs(r["median"]["lo"] - np.percentile(med, 2.5)) < 1e-12 and abs(r["median"]["hi"] - np.percentile(med, 97.5)) < 1e-12, (r["median"], np.percentile(med, [2.5, 97.5])))
ok("(c) the lossless draw equals an exact per-draw numpy.percentile (p90 interval)", abs(r["p90"]["lo"] - np.percentile(p90, 2.5)) < 1e-12 and abs(r["p90"]["hi"] - np.percentile(p90, 97.5)) < 1e-12)
ok("the interval contains the point estimate", r["median"]["lo"] <= r["median"]["point"] <= r["median"]["hi"] and r["p90"]["lo"] <= r["p90"]["point"] <= r["p90"]["hi"])
# (b) constant gap
cst = S.day_clustered([np.full(100, 2.5, dtype=np.float32)] * 6, ["2026-02-%02d" % d for d in range(1, 7)], n_boot=200)
ok("(b) constant gap: the interval is degenerate [2.5, 2.5] and is not widened", cst["median"]["lo"] == cst["median"]["hi"] == 2.5 and cst["p90"]["lo"] == cst["p90"]["hi"] == 2.5)
# (d) one dominant day
big = [np.full(10000, 1.0, dtype=np.float32), np.full(10, 5.0, dtype=np.float32), np.full(10, 5.0, dtype=np.float32), np.full(10, 5.0, dtype=np.float32)]
dd = S.day_clustered(big, ["2026-03-01", "2026-03-02", "2026-03-03", "2026-03-04"], n_boot=200)
ok("(d) pooled median 1.0, median of day medians 5.0 when one day holds almost all rows", dd["median"]["point"] == 1.0 and dd["daySensitivity"]["medianOfDayMedians"]["point"] == 5.0, dd["daySensitivity"])
# (e) determinism, (f) more days narrower
ok("(e) the same input gives the same output", S.day_clustered(arrs, ds, n_boot=200) == S.day_clustered(arrs, ds, n_boot=200))
narrow = []
for ndays in (8, 64):
    a = [(np.round(np.random.default_rng(10 + j).normal(2.5 + np.random.default_rng(900 + j).normal(0, 1.0), 0.3, 200) * 4) / 4).astype(np.float32) for j in range(ndays)]
    q = S.day_clustered(a, ["d%03d" % j for j in range(ndays)], n_boot=400); narrow.append(q["median"]["hi"] - q["median"]["lo"])
ok("(f) 64 days give a narrower median interval than 8 days (%.3f vs %.3f)" % (narrow[1], narrow[0]), narrow[1] < narrow[0])
src = open("compute_summary_arrays.py", encoding="utf-8").read()
ok("(g) the builder leaf comes from tools/s1_delta_interval.day_clustered (one estimator)", "s1_delta_interval" in src and "day_clustered(" in src)
# (h) runtime parity: a bare accumulator finalised by the builder gives the same leaf as the shared estimator (tool leaf == builder leaf, byte for byte)
import json
import compute_summary_arrays as C  # noqa: E402
acc = C._RawAccum()
r2 = np.random.default_rng(3)
a6 = [(np.round(r2.normal(2, 1, 100) * 4) / 4).astype(np.float32) for _ in range(6)]
f6 = ["20260101_080000.csv", "20260101_120000.csv", "20260102_080000.csv", "20260103_080000.csv", "20260104_080000.csv", "20260104_090000.csv"]
acc.eol_s1d = a6; acc.eol_s1d_fn = f6; acc.eol_temp_files = 6
leaf = acc.finalize()["eolBaselines"]["s1Delta"]["dayClustered"]
ok("(h) the builder leaf equals the shared estimator's leaf byte for byte", json.dumps(leaf, sort_keys=True) == json.dumps(S.day_clustered(a6, [C._day_key(f) for f in f6]), sort_keys=True))
ok("(h) the day key groups the two files of 2026-01-01 and of 2026-01-04 (4 days)", leaf["nDays"] == 4 and leaf["nFiles"] == 6)
print("test_s1_delta_interval: " + ("FAILED %d" % len(fails) if fails else "OK"))
sys.exit(1 if fails else 0)
