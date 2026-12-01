"""M822 (analyses/M822_spec.md Rev 2): day-clustered interval for eolBaselines.s1Delta (Sensor 1 minus the four-probe mean of the same row).

`day_clustered(arrays, days)` is the shared estimator (the builder `_RawAccum.finalize` and this script call the same function, so the tool leaf equals the builder leaf).
Estimand: the pooled-row median and 90th percentile (the published estimand). Interval: day-clustered percentile bootstrap, days sorted ascending, default_rng(42),
rng.integers(0, nDays, nDays) per draw, 4000 draws, numpy.percentile 2.5 and 97.5. Each draw takes the exact numpy 'linear' order-statistic value from the cumulative counts of the
drawn days (lossless: unique values, no binning). Sensitivity: the median of per-day medians with the same draws. A degenerate interval is reported as it is.

Script mode (python tools/s1_delta_interval.py [--dry-run]): replays the pooled accumulation through the unmodified _RawAccum.add with the category_B frame loader, takes the per-file
slice as the growth of len(eol_s1d), checks V1 (exact pooled array against the published s1Delta) and the day key, closes the 717 / 709 accounting and splices ONLY
eolBaselines.s1Delta.dayClustered into summary_arrays.json (deep diff confined to that leaf)."""
import json, os, sys, copy
import numpy as np

SEED, NBOOT = 42, 4000


def _pct_from_counts(uniq, cum, n, p):
    """numpy.percentile(method='linear') of the multiset given by cumulative counts."""
    h = (n - 1) * p / 100.0
    lo = int(np.floor(h)); hi = min(lo + 1, n - 1); fr = h - lo
    a = uniq[np.searchsorted(cum, lo, side="right")]
    b = uniq[np.searchsorted(cum, hi, side="right")]
    return float(a + (b - a) * fr) if fr else float(a)


def day_clustered(arrays, days, seed=SEED, n_boot=NBOOT):
    """arrays: list of per-file 1-D gap arrays; days: list of day keys (one per array). Returns the dayClustered leaf (unrounded values) or None."""
    if not arrays:
        return None
    ds = sorted(set(days)); di = {d: i for i, d in enumerate(ds)}
    allv = np.concatenate([np.asarray(a, dtype=np.float64) for a in arrays])
    uniq, inv = np.unique(allv, return_inverse=True)
    off = 0
    H = np.zeros((len(ds), len(uniq)), dtype=np.int64)
    day_med = np.zeros(len(ds))
    per_day_vals = [[] for _ in ds]
    for a, d in zip(arrays, days):
        n = len(a); idx = inv[off:off + n]; off += n
        H[di[d]] += np.bincount(idx, minlength=len(uniq))
        per_day_vals[di[d]].append(np.asarray(a, dtype=np.float64))
    for i in range(len(ds)):
        day_med[i] = float(np.median(np.concatenate(per_day_vals[i])))
    def pt(counts):
        cum = np.cumsum(counts); n = int(cum[-1])
        return _pct_from_counts(uniq, cum, n, 50), _pct_from_counts(uniq, cum, n, 90)
    m0, p0 = pt(H.sum(axis=0))
    dm0 = float(np.median(day_med))
    rng = np.random.default_rng(seed)
    med = np.empty(n_boot); p90 = np.empty(n_boot); dmed = np.empty(n_boot)
    for b in range(n_boot):
        w = np.bincount(rng.integers(0, len(ds), len(ds)), minlength=len(ds))
        med[b], p90[b] = pt(w @ H)
        dmed[b] = float(np.median(np.repeat(day_med, w)))
    ci = lambda v: [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))]
    r1 = lambda x: round(float(x), 1)
    mk = lambda point, v: {"point": float(point), "lo": ci(v)[0], "hi": ci(v)[1], "pointR1": r1(point), "loR1": r1(ci(v)[0]), "hiR1": r1(ci(v)[1])}
    return {"estimand": "pooled-row median and 90th percentile of Sensor 1 minus the four-probe mean of the same row (rows weighted by logging cadence); not a sensor measurement uncertainty",
            "interval": "day-clustered percentile bootstrap, 95%%, seed %d, %d draws; the interval is reported as computed (a degenerate or lattice-valued interval is not widened)" % (seed, n_boot),
            "nRows": int(len(allv)), "nFiles": int(len(arrays)), "nDrives": int(len(arrays)), "nDays": int(len(ds)), "nUniqueValues": int(len(uniq)),
            "median": mk(m0, med), "p90": mk(p0, p90), "daySensitivity": {"medianOfDayMedians": mk(dm0, dmed), "nDays": int(len(ds))},
            "sourceSpec": "analyses/M822_spec.md Rev 2"}


def _main():
    ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
    os.chdir(ROOT); sys.path.insert(0, ROOT)
    import pandas as pd
    import compute_summary_arrays as C
    import drive_raw_cache as drc
    dry = "--dry-run" in sys.argv
    ARR = "summary_arrays.json"
    A = json.load(open(ARR, encoding="utf-8"))
    pub = A["eolBaselines"]["s1Delta"]
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    fl = drc.make_frame_loader()
    dates = dict(zip(dm["file"], dm["date"].astype(str)))
    acc = C._RawAccum()
    arrays, days, skipped = [], [], {"loaderNone": [], "exception": [], "duplicateFile": [], "noAllFourRow": []}
    seen = set()
    dist = dict(zip(dm["file"], dm["distance_km"])); cond = dict(zip(dm["file"], dm["drive_type"]))
    for fn in dm["file"]:
        if fn in seen:
            skipped["duplicateFile"].append(fn); continue
        seen.add(fn)
        try:
            df = fl(fn)
        except Exception:
            skipped["exception"].append(fn); continue
        if df is None:
            skipped["loaderNone"].append(fn); continue
        before = len(acc.eol_s1d)
        acc.add(df, dist.get(fn), cond.get(fn), None, fn)
        if len(acc.eol_s1d) == before:
            skipped["noAllFourRow"].append(fn); continue
        arrays.append(acc.eol_s1d[-1]); days.append(dates[fn])
        if C._day_key(fn) != dates[fn]:
            sys.exit("STOP day key mismatch: %s: _day_key %s vs master date %s" % (fn, C._day_key(fn), dates[fn]))
    pooled = np.concatenate(arrays).astype(np.float64)
    ok = (len(pooled) == pub["nSamples"] and len(arrays) == pub["nFiles"] and round(float(np.percentile(pooled, 50)), 1) == pub["medianC"]
          and round(float(np.percentile(pooled, 90)), 1) == pub["p90C"] and round(float(pooled.max()), 1) == pub["maxC"])
    if not ok:
        sys.exit("STOP V1 failed: replay (%d rows, %d files, median %.4f, p90 %.4f, max %.4f) against published %s" % (len(pooled), len(arrays), np.percentile(pooled, 50), np.percentile(pooled, 90), pooled.max(), pub))
    n_total = len(dm); n_skip = sum(len(v) for v in skipped.values())
    if len(arrays) + n_skip != n_total:
        sys.exit("STOP accounting does not close: %d + %d != %d" % (len(arrays), n_skip, n_total))
    blk = day_clustered(arrays, days)
    exact = {"median": float(np.percentile(pooled, 50)), "p90": float(np.percentile(pooled, 90))}
    if abs(blk["median"]["point"] - exact["median"]) > 0 or abs(blk["p90"]["point"] - exact["p90"]) > 0:
        sys.exit("STOP V1b histogram point differs from the exact point: %s vs %s" % (blk, exact))
    blk["accounting"] = {"masterRows": int(n_total), "filesWithAllFourRows": int(len(arrays)), "skipped": {k: len(v) for k, v in skipped.items()}}
    B = copy.deepcopy(A); B["eolBaselines"]["s1Delta"]["dayClustered"] = blk
    def diff(x, y, p=""):
        if isinstance(x, dict) and isinstance(y, dict):
            return [q for k in set(x) | set(y) for q in diff(x.get(k), y.get(k), p + "/" + k)]
        return [] if x == y else [p]
    dd = diff(A, B)
    if dd != ["/eolBaselines/s1Delta/dayClustered"]:
        sys.exit("STOP deep diff outside the new leaf: %s" % dd[:5])
    print("V1 ok; accounting %s; median %s; p90 %s; day-weighted %s" % (blk["accounting"], blk["median"], blk["p90"], blk["daySensitivity"]["medianOfDayMedians"]))
    if not dry:
        with open(ARR, "w", encoding="utf-8", newline="\n") as f:
            json.dump(B, f, ensure_ascii=False, indent=1)
        print("spliced", ARR)


if __name__ == "__main__":
    _main()
