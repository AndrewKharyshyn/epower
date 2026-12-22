"""PF stream: micro-benchmarks with equivalence checks (read-only on the tree given).
Usage: python micro_bench.py WORK OUT_JSON
B1 day-clustered median bootstrap: the production nested `dayboot` pattern of compute_summary_arrays.py (copied verbatim below,
   e.g. the copy at the 'dayboot' defined inside _buffer_debt_recovery) vs a vectorised variant that consumes the SAME random
   stream (one rng.integers call of shape (nb, nDays) == nb sequential rng.choice calls; verified) and computes each draw's median
   from per-day multiplicities over the value-sorted pool. Equivalence: bitwise equality of ci95 and of all 4000 draw medians.
B2 JSON (de)serialisation of summary_arrays.json (json.load / json.dumps indent=1) - per-operation cost.
B3 raw CSV parse: pd.read_csv of the full-width file vs reading only SLIM_COLS (usecols) on the same files; equality of the slim frame.
Each timing = median of R repeats (perf_counter), single process, no other load intended."""
import io, json, statistics, sys, time
from pathlib import Path
import numpy as _np
import pandas as pd

W = Path(sys.argv[1]).resolve(); OUT = Path(sys.argv[2]); R = 5
sys.path.insert(0, str(W))
res = {"python": sys.version, "numpy": _np.__version__, "pandas": pd.__version__, "repeats": R}


def tmed(fn, r=R):
    ts = []
    for _ in range(r):
        t0 = time.perf_counter(); out = fn(); ts.append(time.perf_counter() - t0)
    return statistics.median(ts), out


# ---------------- B1
def dayboot(vals, dates, nb=4000, seed=42):          # verbatim copy of the production nested helper (hash group 631a916f)
    v = _np.asarray(vals, float)
    dts = _np.asarray(dates)
    m = _np.isfinite(v)
    v, dts = v[m], dts[m]
    if v.size < 3:
        return None
    uniq = _np.unique(dts)
    by = {d: v[dts == d] for d in uniq}
    rng = _np.random.default_rng(seed)
    meds = []
    for _ in range(nb):
        s = rng.choice(uniq, len(uniq), replace=True)
        meds.append(_np.median(_np.concatenate([by[d] for d in s])))
    return {'bootMedian': round(float(_np.median(v)), 3),
            'ci95': [round(float(_np.percentile(meds, 2.5)), 3),
                     round(float(_np.percentile(meds, 97.5)), 3)],
            'nDrives': int(v.size), 'nDays': int(uniq.size)}, _np.asarray(meds)


def dayboot_vec(vals, dates, nb=4000, seed=42):
    v = _np.asarray(vals, float); dts = _np.asarray(dates); m = _np.isfinite(v); v, dts = v[m], dts[m]
    if v.size < 3:
        return None
    uniq, inv = _np.unique(dts, return_inverse=True)
    D = uniq.size
    rng = _np.random.default_rng(seed)
    idx = rng.integers(0, D, size=(nb, D))                      # == nb x rng.choice(uniq, D, replace=True) (index stream)
    cnt = _np.zeros((nb, D), _np.int64)
    _np.add.at(cnt, (_np.repeat(_np.arange(nb), D), idx.ravel()), 1)
    order = _np.argsort(v, kind="stable"); vs = v[order]; ds = inv[order]
    w = cnt[:, ds]                                               # (nb, N) multiplicity of each sorted value in each draw
    cw = _np.cumsum(w, axis=1); T = cw[:, -1]
    k_lo = (T - 1) // 2; k_hi = T // 2
    i_lo = (cw > k_lo[:, None]).argmax(axis=1); i_hi = (cw > k_hi[:, None]).argmax(axis=1)
    a, b = vs[i_lo], vs[i_hi]
    meds = _np.where(T % 2 == 1, a, (a + b) / 2)
    return {'bootMedian': round(float(_np.median(v)), 3),
            'ci95': [round(float(_np.percentile(meds, 2.5)), 3), round(float(_np.percentile(meds, 97.5)), 3)],
            'nDrives': int(v.size), 'nDays': int(D)}, meds


dm = pd.read_csv(W / "drive_master.csv", low_memory=False)
b1 = []
rng_check = []
g = _np.random.default_rng(42); seqd = _np.concatenate([g.choice(_np.arange(121), 121, replace=True) for _ in range(50)])
g = _np.random.default_rng(42); onecall = g.integers(0, 121, size=(50, 121)).ravel()
res["B1_streamIdentity"] = bool((seqd == onecall).all())
for col in ("engine_on_pct", "speed_mean", "cell_spread_loaded_p95_adj_mv", "net_draw_per100km_corr2p"):
    t1, (o1, m1) = tmed(lambda: dayboot(dm[col], dm["date"]), 3)
    t2, (o2, m2) = tmed(lambda: dayboot_vec(dm[col], dm["date"]), 3)
    b1.append({"column": col, "nDrives": o1["nDrives"], "nDays": o1["nDays"], "orig_s": round(t1, 4), "vec_s": round(t2, 4), "speedup": round(t1 / t2, 1),
               "ci95_orig": o1["ci95"], "ci95_vec": o2["ci95"], "resultEqual": o1 == o2, "allDrawMediansBitwiseEqual": bool(_np.array_equal(m1, m2))})
res["B1_dayboot"] = b1

# ---------------- B2
p = W / "summary_arrays.json"
txt = p.read_text(encoding="utf-8")
tl, obj = tmed(lambda: json.loads(txt))
td, s2 = tmed(lambda: json.dumps(obj, indent=1, ensure_ascii=False))
tr, _ = tmed(lambda: p.read_text(encoding="utf-8"))
res["B2_json"] = {"bytes": p.stat().st_size, "topLevelKeys": len(obj), "read_s": round(tr, 4), "loads_s": round(tl, 4), "dumps_indent1_s": round(td, 4),
                  "roundTripEqualBytes": s2.encode() == p.read_bytes() or (s2 + "\n").encode() == p.read_bytes()}

# ---------------- B3
import drive_raw_cache as drc
raws = sorted((W / "raw").glob("*.csv"))
pick = [raws[i] for i in range(0, len(raws), max(1, len(raws) // 12))][:12]
rows = []
for f in pick:
    b = f.read_bytes()
    t_full, df = tmed(lambda: pd.read_csv(io.BytesIO(b), low_memory=False), 3)
    hdr = pd.read_csv(io.BytesIO(b), nrows=0).columns
    keep = [c for c in drc.SLIM_COLS if c in hdr]
    t_slim, ds = tmed(lambda: pd.read_csv(io.BytesIO(b), usecols=keep, low_memory=False)[keep], 3)
    eq = df[keep].equals(ds) and all(df[c].dtype == ds[c].dtype for c in keep)
    rows.append({"file": f.name, "MB": round(len(b) / 1e6, 2), "nCols": len(hdr), "nSlim": len(keep), "full_s": round(t_full, 4), "usecols_s": round(t_slim, 4), "slimFrameEqual": bool(eq)})
res["B3_csv"] = {"files": rows, "sumFull_s": round(sum(r["full_s"] for r in rows), 3), "sumUsecols_s": round(sum(r["usecols_s"] for r in rows), 3),
                 "allEqual": all(r["slimFrameEqual"] for r in rows), "MB": round(sum(r["MB"] for r in rows), 1)}
# ---------------- B4 cluster-bootstrap Sen slope (production: tools/soak_tau.boot_slopes + compute_summary_arrays._sen_slope)
def _sen_slope(x, y):                                  # verbatim body of compute_summary_arrays._sen_slope
    dx = x[:, None] - x[None, :]
    dy = y[:, None] - y[None, :]
    iu = _np.triu_indices(len(x), k=1)
    dxu, dyu = dx[iu], dy[iu]
    v = dxu != 0
    return float(_np.median(dyu[v] / dxu[v]))


def boot_orig(x, y, cl, b, seed=42):                   # verbatim cluster branch of soak_tau.boot_slopes
    rng = _np.random.default_rng(seed); out = _np.empty(b); uniq = _np.unique(cl); by = {u: _np.where(cl == u)[0] for u in uniq}
    for i in range(b):
        picks = rng.choice(uniq, size=len(uniq), replace=True)
        ii = _np.concatenate([by[u] for u in picks]); out[i] = _sen_slope(x[ii], y[ii])
    return out


def boot_pairs(x, y, cl, b, seed=42):
    """precompute every distinct-x pair slope once (sorted); a draw's multiset of pair slopes is the same pairs with weight c_i*c_j
    (c = how often the draw contains observation i); the median is read from cumulative weights. Same draws (same rng.choice calls)."""
    rng = _np.random.default_rng(seed); uniq, inv = _np.unique(cl, return_inverse=True); D = uniq.size; n = len(x)
    i, j = _np.triu_indices(n, k=1); dx = x[j] - x[i]; keep = dx != 0
    i, j = i[keep], j[keep]; s = (y[j] - y[i]) / dx[keep]
    o = _np.argsort(s, kind="stable"); s, i, j = s[o], i[o], j[o]
    # pairs within the same observation never exist (i<j); a drive drawn twice gives copies whose mutual pairs have dx == 0 (excluded), as in the original
    out = _np.empty(b)
    for k in range(b):
        picks = rng.choice(uniq, size=D, replace=True)
        cd = _np.bincount(_np.searchsorted(uniq, picks), minlength=D)
        c = cd[inv].astype(_np.int64)
        w = c[i] * c[j]; cw = _np.cumsum(w); T = int(cw[-1])
        lo = int(_np.searchsorted(cw, (T - 1) // 2, side="right")); hi = int(_np.searchsorted(cw, T // 2, side="right"))
        out[k] = s[lo] if T % 2 == 1 else (s[lo] + s[hi]) / 2
    return out


sub = dm[["date", "cell_spread_loaded_p95_adj_mv"]].dropna()
xx = (pd.to_datetime(sub["date"]) - pd.Timestamp("2026-01-01")).dt.days.to_numpy(float) + _np.arange(len(sub)) * 1e-3
yy = sub["cell_spread_loaded_p95_adj_mv"].to_numpy(float); cc = sub["date"].to_numpy()
b4 = {}
for nsub in (150, 576):
    xs, ys, cs = xx[:nsub], yy[:nsub], cc[:nsub]
    t1, o1 = tmed(lambda: boot_orig(xs, ys, cs, 100), 3)
    t2, o2 = tmed(lambda: boot_pairs(xs, ys, cs, 100), 3)
    b4[str(nsub)] = {"n": int(nsub), "nDays": int(_np.unique(cs).size), "draws": 100, "orig_s": round(t1, 4), "pairs_s": round(t2, 4), "speedup": round(t1 / t2, 1),
                     "bitwiseEqualAllDraws": bool(_np.array_equal(o1, o2)), "maxAbsDiff": float(_np.nanmax(_np.abs(o1 - o2)))}
res["B4_senSlopeClusterBoot"] = {"note": "x = day offset + 1e-3 * row index (distinct x within a day, like a continuous time axis); y = cell_spread_loaded_p95_adj_mv; cluster = date", "runs": b4}
OUT.write_text(json.dumps(res, indent=1), encoding="utf-8")
print(json.dumps(res)[:4000])
