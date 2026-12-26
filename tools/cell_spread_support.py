#!/usr/bin/env python3
"""M924 (spec analyses/M924_spec.md Rev 2): cell-spread support floors, timing diagnostics (inverted extrema) and denominators, shown BESIDE the existing Records rows and Health sentence.
Master columns, the legacy Records leaves and the published slope are not touched.

Pairing (the producers' rule, pinned by unit tests): LEFT-keyed on Vmax samples (range [2.0, 5.0] V, sorted by time); the Vmin sample is the nearest within 300 ms INCLUSIVE (pandas merge_asof
direction=nearest; an exact tie takes the backward sample; a Vmin sample may be reused); spread = (Vmax - Vmin) x 1000 mV; the HV current is the nearest sample within 1500 ms of the Vmax time
(artifact gate |I| < 900 A); a pair whose current is missing is not loaded; LOADED = |I| > 50 A, LOW-CURRENT = |I| < 5 A. The matched Vmin / current timestamps are carried so the skews are measured.
Two producers exist (v6 per-drive: _series / _asof; arrays pooled: _pidser, float32, np.percentile): both are reproduction targets (layer R), and the gap between them is reported.
Diagnostics per drive (loaded pairs): n, p95 (linear), max and its clock time, n inverted (spread < 0), p95 / n without inverted pairs, load events (consecutive loaded pairs belong to one event while the gap
is at most 5 s; 10 s as a sensitivity; the median pair interval is reported beside), maximum Vmax-Vmin and current skews, S2 'tight' subset (Vmax-Vmin skew <= 100 ms, current skew <= 500 ms and the last
gated current sample at or before the pair time and the first after it within 5 A of each other; either missing -> not tight), support class (thin < 20, limited 20-49, supported >= 50).
Intervals: day-clustered percentile bootstrap (seed 42, 4000 draws) on per-day histograms (0.1 mV bins, negatives kept) with exact linear order-statistic quantiles; calendar day = _day_key. No interval on a
record extremum (a sampled extremum; stated deviation). Modes: --check (writes analyses/M924_result.json) | --splice. Usage: python tools/cell_spread_support.py --check|--splice [--sample N]"""
import hashlib, inspect, json, os, sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SPREAD_TOL, I_TOL = pd.Timedelta("300ms"), pd.Timedelta("1500ms")
LOADED_A, LOW_A, I_GATE = 50.0, 5.0, 900.0
EVENT_GAP_S, EVENT_GAP2_S = 5.0, 10.0
S2_VSKEW_MS, S2_ISKEW_MS, S2_DI_A = 100.0, 500.0, 5.0
FLOORS = (20, 50)
SEED, DRAWS, MIN_DAYS = 42, 4000, 5
OUT = os.path.join(ROOT, "analyses", "M924_result.json")
CACHE = os.path.join(ROOT, "probe_cache")
ARR = os.path.join(ROOT, "summary_arrays.json")
KEY = "cellSpreadSupport"


def _series(t, v, lo=None, hi=None):
    d = pd.DataFrame({"t": pd.to_datetime(t), "v": pd.to_numeric(v, errors="coerce")}).dropna()
    if lo is not None:
        d = d[(d["v"] >= lo) & (d["v"] <= hi)]
    return d.sort_values("t", kind="stable").reset_index(drop=True)


def build_pairs(t, vcmax, vcmin, cur):
    """Returns the pair frame (t, spread_mv, I, vskew_ms, iskew_ms, Ib, Ia) or None. cur may be None."""
    vx, vn = _series(t, vcmax, 2.0, 5.0), _series(t, vcmin, 2.0, 5.0)
    if not len(vx) or not len(vn):
        return None
    vn = vn.rename(columns={"v": "vmin"}).assign(tmin=vn["t"])
    p = pd.merge_asof(vx.rename(columns={"v": "vmax"}), vn, on="t", direction="nearest", tolerance=SPREAD_TOL).dropna().reset_index(drop=True)
    if not len(p):
        return None
    p["spread_mv"] = (p["vmax"] - p["vmin"]) * 1000.0
    p["vskew_ms"] = (p["t"] - p["tmin"]).abs().dt.total_seconds() * 1000.0
    if cur is None:
        return None
    Ir = _series(t, cur, -I_GATE, I_GATE)
    Ir = Ir[Ir["v"].abs() < I_GATE].reset_index(drop=True)
    if not len(Ir):
        return None
    Ir2 = Ir.rename(columns={"v": "I"}).assign(tI=Ir["t"])
    p = pd.merge_asof(p, Ir2, on="t", direction="nearest", tolerance=I_TOL).dropna(subset=["I"]).reset_index(drop=True)
    if not len(p):
        return None
    p["iskew_ms"] = (p["t"] - p["tI"]).abs().dt.total_seconds() * 1000.0
    ti = Ir["t"].to_numpy("datetime64[ns]").astype("int64")
    vi = Ir["v"].to_numpy(float)
    tp = p["t"].to_numpy("datetime64[ns]").astype("int64")
    ib = np.searchsorted(ti, tp, side="right") - 1          # last sample at or before the pair time
    ia = np.searchsorted(ti, tp, side="right")              # first sample after it
    ok = (ib >= 0) & (ia < len(ti))
    dI = np.full(len(p), np.inf)
    dI[ok] = np.abs(vi[ib[ok]] - vi[ia[ok]])
    p["dI_adj"] = dI
    return p[["t", "spread_mv", "I", "vskew_ms", "iskew_ms", "dI_adj"]]


def _events(tsec, gap):
    if len(tsec) == 0:
        return 0
    return int(1 + (np.diff(tsec) > gap).sum())


def drive_stats(p):
    """sufficient statistics of one drive from its pair frame (loaded and low-current pairs)."""
    if p is None or not len(p):
        return None
    ai = p["I"].abs()
    ld = p[ai > LOADED_A].sort_values("t", kind="stable")
    lo = int((ai < LOW_A).sum())
    out = {"nPairs": int(len(p)), "nLowCurrent": lo, "nLoaded": int(len(ld))}
    if not len(ld):
        return out
    s = ld["spread_mv"].to_numpy(float)
    ts = ld["t"].to_numpy("datetime64[ns]").astype("int64") / 1e9
    inv = s < 0
    k = int(np.argmax(s))
    tight = (ld["vskew_ms"].to_numpy() <= S2_VSKEW_MS) & (ld["iskew_ms"].to_numpy() <= S2_ISKEW_MS) & (ld["dI_adj"].to_numpy() <= S2_DI_A)
    gaps = np.diff(ts)
    out.update(p95=float(np.quantile(s, 0.95)), max=float(s.max()), maxClockNs=int(ld["t"].iloc[k].value), nInverted=int(inv.sum()),
               p95NoInv=float(np.quantile(s[~inv], 0.95)) if (~inv).any() else None, nNoInv=int((~inv).sum()),
               nEvents5=_events(ts, EVENT_GAP_S), nEvents10=_events(ts, EVENT_GAP2_S), medianPairIntervalS=float(np.median(gaps)) if len(gaps) else None,
               maxVSkewMs=float(ld["vskew_ms"].max()), maxISkewMs=float(ld["iskew_ms"].max()), nTight=int(tight.sum()),
               spread=[round(float(x), 3) for x in s], tightMask=[int(x) for x in tight])
    return out


def support_class(n):
    return "thin" if n < 20 else ("limited" if n < 50 else "supported")


def _src_hash():
    from drive_raw_cache import quarantine_key
    return hashlib.sha256(("".join(inspect.getsource(f) for f in (_series, build_pairs, _events, drive_stats)) + quarantine_key()).encode()).hexdigest()[:16]  # M979: the frame loader quarantines out-of-range samples; its key is part of the cache key


# ---------------------------------------------------------------- intervals
def hist_quantile(counts, offset, q):
    """exact linear order-statistic quantile (numpy 'linear') of values rint(x*10)/10 held as a count histogram; offset = value (in tenths) of bin 0."""
    n = int(counts.sum())
    if n == 0:
        return None
    cs = np.cumsum(counts)
    h = (n - 1) * q
    lo, hi = int(np.floor(h)), int(np.ceil(h))
    vlo = (np.searchsorted(cs, lo + 1) + offset) / 10.0
    vhi = (np.searchsorted(cs, hi + 1) + offset) / 10.0
    return vlo + (vhi - vlo) * (h - lo)


def boot_hist_quantile(day_hists, q, offset):
    ud = sorted(day_hists)
    if len(ud) < MIN_DAYS:
        return {"ci95": None, "nDays": len(ud)}
    H = np.stack([day_hists[d] for d in ud])
    rng = np.random.default_rng(SEED)
    bs = np.array([hist_quantile(H[rng.integers(0, len(ud), len(ud))].sum(axis=0), offset, q) for _ in range(DRAWS)], dtype=float)
    lo, hi = np.quantile(bs, [0.025, 0.975])
    return {"ci95": [float(lo), float(hi)], "degenerate": bool(lo == hi), "nDays": len(ud)}


def boot_ratio(num_by_day, den_by_day):
    ud = sorted(den_by_day)
    n = np.array([num_by_day.get(d, 0) for d in ud], float)
    m = np.array([den_by_day[d] for d in ud], float)
    est = float(n.sum() / m.sum()) if m.sum() else None
    if len(ud) < MIN_DAYS or not m.sum():
        return {"estimate": est, "ci95": None, "nDays": len(ud)}
    rng = np.random.default_rng(SEED)
    idx = rng.integers(0, len(ud), size=(DRAWS, len(ud)))
    den_b = m[idx].sum(1)
    ok = den_b > 0
    bs = n[idx].sum(1)[ok] / den_b[ok]
    lo, hi = np.quantile(bs, [0.025, 0.975])
    return {"estimate": est, "ci95": [float(lo), float(hi)], "nDays": len(ud)}


# ---------------------------------------------------------------- corpus loop
def load_records(only=None):
    sys.path.insert(0, ROOT)
    import compute_summary_arrays as C
    import drive_raw_cache as drc
    from drive_raw_cache import fast_time as _ft
    dm = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), low_memory=False)
    cr = pd.read_csv(os.path.join(ROOT, "cadence_regime.csv"))[["file", "regime"]]
    cad = dict(zip(cr.file, cr.regime))
    bad = C._canonical_bad(dm)
    os.makedirs(CACHE, exist_ok=True)
    fl = drc.make_frame_loader()
    sh = _src_hash()
    rawdir = next((d for d in (os.environ.get("XT_RAW_DIR"), os.path.join(ROOT, "raw")) if d and os.path.isdir(d)), None)
    rawmap = {"".join(ch for ch in f if ch.isdigit()): os.path.join(rawdir, f) for f in os.listdir(rawdir) if f.lower().endswith(".csv")} if rawdir else {}
    recs, stats = [], {"cacheHits": 0, "extracted": 0, "noPairs": 0, "noRawFile": 0}
    for i, r in dm.iterrows():
        fn = r["file"]
        if only and fn not in only:
            continue
        p = rawmap.get("".join(ch for ch in str(fn) if ch.isdigit()))
        if p is None:
            stats["noRawFile"] += 1
        digest = hashlib.sha256(open(p, "rb").read()).hexdigest() if p and os.path.exists(p) else None
        cp = os.path.join(CACHE, f"m924_{digest}_{sh}.json") if digest else None
        if cp and os.path.exists(cp):
            rec = json.load(open(cp, encoding="utf-8")); stats["cacheHits"] += 1
        else:
            df = fl(fn)
            rec = None
            if df is not None:
                df, _ = C._apply_speed_priority(df)
                df = df.rename(columns={k: v for k, v in C.RAW_MAP.items() if k in df.columns})
                if "time" in df and "Vcmax" in df and "Vcmin" in df:
                    t = pd.Series(_ft(df["time"], mixed=True))
                    rec = drive_stats(build_pairs(t.values, df["Vcmax"].values, df["Vcmin"].values, df["I"].values if "I" in df else None))
            if rec is None:
                stats["noPairs"] += 1; rec = {"none": True}
            elif cp:
                json.dump(rec, open(cp, "w", encoding="utf-8"))
            stats["extracted"] += 1
        rec = dict(rec, file=fn, day=C._day_key(fn), canonClean=bool(not bad.iloc[i]), cadence=cad.get(fn) if isinstance(cad.get(fn), str) else "unknown", rawSha256=digest,
                   mN=None if pd.isna(r.get("n_loaded_spread_samples")) else int(r["n_loaded_spread_samples"]),
                   mP95=None if pd.isna(r.get("cell_spread_loaded_p95_mv")) else float(r["cell_spread_loaded_p95_mv"]),
                   mMax=None if pd.isna(r.get("cell_spread_loaded_max_mv")) else float(r["cell_spread_loaded_max_mv"]))
        recs.append(rec)
    return recs, stats


def _clock(ns):
    return str(pd.Timestamp(int(ns)).strftime("%H:%M:%S")) if ns is not None else None


def _record(c):
    """c = sorted candidate list [(value, file, rec)] best first."""
    if not c:
        return None
    v, f, w = c[0]
    ru = next((x for x in c[1:] if x[2]["day"] != w["day"]), None)
    return {"value": round(v, 3), "drive": f, "day": w["day"], "clock": _clock(w.get("maxClockNs")), "nLoaded": w["nLoaded"], "supportClass": support_class(w["nLoaded"]), "nEvents5": w["nEvents5"], "nEvents10": w["nEvents10"],
            "medianPairIntervalS": w["medianPairIntervalS"], "maxVSkewMs": w["maxVSkewMs"], "maxISkewMs": w["maxISkewMs"], "nInverted": w["nInverted"], "canonicalClean": w["canonClean"],
            "nEligibleDrives": len(c), "runnerUpOtherDay": None if ru is None else {"value": round(ru[0], 3), "drive": ru[1], "marginMv": round(v - ru[0], 3)}}


def candidates(ld, floor):
    """drives with at least `floor` loaded pairs ranked by their per-drive p95, best first; ties by the earliest file (floor 1 = the legacy Records row population)."""
    return sorted(((r["p95"], r["file"], r) for r in ld if r["nLoaded"] >= floor), key=lambda x: (-x[0], x[1]))


def pooled(recs, which):
    """pooled loaded values for 'all' | 'noInv' | 'tight': (float array, per-day histograms in tenths, offset)."""
    vals, byday = [], {}
    for r in recs:
        s = np.array(r["spread"], dtype=float)
        if which == "noInv":
            s = s[s >= 0]
        elif which == "tight":
            s = s[np.array(r["tightMask"], dtype=bool)]
        if not len(s):
            continue
        vals.append(s)
        byday.setdefault(r["day"], []).append(s)
    allv = np.concatenate(vals) if vals else np.array([])
    off = int(np.rint(allv.min() * 10)) - 1 if len(allv) else 0
    nb = (int(np.rint(allv.max() * 10)) - off + 2) if len(allv) else 1
    dh = {d: np.bincount(np.rint(np.concatenate(v) * 10).astype(int) - off, minlength=nb) for d, v in byday.items()}
    return allv, dh, off


def build(recs, A):
    ok = [r for r in recs if not r.get("none")]
    ld = [r for r in ok if r["nLoaded"] > 0]
    res = {"denominators": {"drivesAnyPair": len(ok), "drivesLoaded": len(ld), "drivesLowCurrent": sum(1 for r in ok if r["nLowCurrent"] > 0),
                            "drivesLoadedOrLowCurrent": sum(1 for r in ok if r["nLoaded"] > 0 or r["nLowCurrent"] > 0), "nLoadedPairs": int(sum(r["nLoaded"] for r in ld))}}
    # R1: per drive against the master (v6) columns
    cmp1 = [r for r in recs if r.get("mN") not in (None, 0)]
    bad = []
    for r in cmp1:
        if r.get("none") or r.get("nLoaded", 0) != r["mN"] or abs(r["p95"] - r["mP95"]) > 0.1 + 1e-9 or abs(r["max"] - r["mMax"]) > 0.1 + 1e-9:
            bad.append(r)
    res["reproductionR1_master"] = {"nCompared": len(cmp1), "nMismatch": len(bad), "mismatchShare": round(len(bad) / len(cmp1), 5) if cmp1 else None, "stopForDirector": bool(cmp1 and len(bad) / len(cmp1) > 0.01),
                                    "examples": [{"file": r["file"], "extracted": r.get("nLoaded"), "master": r["mN"]} for r in bad[:20]]}
    # R2: pooled against the arrays path (float32, np.percentile, rounded to 0.1)
    allv, dh_all, off_all = pooled(ld, "all")
    v32 = allv.astype(np.float32)
    eb = A["eolBaselines"]["loaded"]
    res["reproductionR2_pooled"] = {"n": int(v32.size), "payloadN": eb["n"], "p95": round(float(np.percentile(v32, 95)), 1), "payloadP95": eb["p95Mv"], "median": round(float(np.percentile(v32, 50)), 1), "payloadMedian": eb["medianMv"],
                                    "masterLoadedDrives": len(cmp1), "extractedLoadedDrives": len(ld), "nSpreadFilesPayload": A["eolBaselines"]["nSpreadFiles"],
                                    "ok": bool(v32.size == eb["n"] and round(float(np.percentile(v32, 95)), 1) == eb["p95Mv"])}
    res["reproductionR2_pooled"]["stopForDirector"] = not res["reproductionR2_pooled"]["ok"]
    # ranked records: legacy (no floor), floors 20 and 50; ties by earliest file; legacy eligibility = every drive with a loaded p95
    cand = lambda floor: candidates(ld, floor)
    res["records"] = {"legacyNoFloor": _record(cand(1)), **{"floor%d" % f: _record(cand(f)) for f in FLOORS}}
    res["records"]["floor20EqualsFloor50"] = bool(res["records"]["floor20"] and res["records"]["floor50"] and res["records"]["floor20"]["drive"] == res["records"]["floor50"]["drive"])
    ss = sorted(((r["max"], r["file"], r) for r in ld), key=lambda x: (-x[0], x[1]))
    res["singleSample"] = _record(ss)
    res["supportClasses"] = {"nDrives": len(ld), **{c: sum(1 for r in ld if support_class(r["nLoaded"]) == c) for c in ("thin", "limited", "supported")}}
    # pooled variants with day-clustered intervals
    res["pooled"] = {}
    for name in ("all", "noInv", "tight"):
        v, dh, off = pooled(ld, name)
        days = sorted(dh)
        res["pooled"][name] = {"nPairs": int(v.size), "nDrives": int(sum(1 for r in ld if (r["nNoInv"] if name == "noInv" else (r["nTight"] if name == "tight" else r["nLoaded"])) > 0)), "nDays": len(days),
                               "p95": round(float(np.percentile(v.astype(np.float32), 95)), 1) if v.size else None, "median": round(float(np.percentile(v.astype(np.float32), 50)), 1) if v.size else None,
                               "p95Interval": boot_hist_quantile(dh, 0.95, off) if v.size else None, "medianInterval": boot_hist_quantile(dh, 0.50, off) if v.size else None}
    # inversion rate pooled and by cadence stratum (per-stratum rates only, no contrast)
    def rate(sub):
        return boot_ratio({d: sum(r["nInverted"] for r in sub if r["day"] == d) for d in {r["day"] for r in sub}}, {d: sum(r["nLoaded"] for r in sub if r["day"] == d) for d in {r["day"] for r in sub}})
    res["inversion"] = {"pooled": {**rate(ld), "nInverted": int(sum(r["nInverted"] for r in ld)), "nLoadedPairs": int(sum(r["nLoaded"] for r in ld)), "nDrivesWithInversion": sum(1 for r in ld if r["nInverted"] > 0)},
                        "byCadence": {c: {**rate([r for r in ld if r["cadence"] == c]), "nLoadedPairs": int(sum(r["nLoaded"] for r in ld if r["cadence"] == c)), "nDrives": sum(1 for r in ld if r["cadence"] == c)}
                                      for c in sorted({r["cadence"] for r in ld})}}
    res["tightByStratum"] = {c: {"nTight": int(sum(r["nTight"] for r in ld if r["cadence"] == c)), "nLoaded": int(sum(r["nLoaded"] for r in ld if r["cadence"] == c))} for c in sorted({r["cadence"] for r in ld})}
    return res


def block_from(res):
    return {"_provenance": "GENERATED by tools/cell_spread_support.py (M924, spec analyses/M924_spec.md Rev 2). Do not hand-edit.", "schemaVersion": 1,
            "basis": "app-reported BMS cell-voltage extrema (Vmax, Vmin) paired by nearest sample within 300 ms and the HV current within 1500 ms; raw/ = sha256-verified originals (M366); beside the legacy Records rows, master columns unchanged",
            "inputs": {"driveMasterMd5": res["masterMd5"], "rawListSha256": res["rawListSha256"]},
            "rule": {"pairToleranceMs": 300, "currentToleranceMs": 1500, "loadedAboveA": 50, "lowCurrentBelowA": 5, "floors": list(FLOORS), "supportClasses": {"thin": "< 20", "limited": "20-49", "supported": ">= 50"},
                     "eventGapS": EVENT_GAP_S, "eventGapSensitivityS": EVENT_GAP2_S, "tight": {"vSkewMsMax": S2_VSKEW_MS, "iSkewMsMax": S2_ISKEW_MS, "adjacentCurrentWithinA": S2_DI_A}, "seed": SEED, "draws": DRAWS, "clusteringUnit": "calendar day"},
            "denominators": res["denominators"], "reproduction": {"master": {k: res["reproductionR1_master"][k] for k in ("nCompared", "nMismatch", "mismatchShare")}, "pooled": res["reproductionR2_pooled"]},
            "records": res["records"], "singleSample": res["singleSample"], "supportClasses": res["supportClasses"], "pooled": res["pooled"], "inversion": res["inversion"], "tightByStratum": res["tightByStratum"],
            "limits": ["pairing is keyed on the Vmax samples: each takes the nearest Vmin sample within 300 ms (inclusive, an exact tie takes the earlier sample) and a Vmin sample may be used by more than one pair; pairs of one drive are serially correlated, so pooled values treat them as exchangeable only within the day-clustered interval",
                       "a ranked per-drive p95 and a single-sample maximum are sampled extrema: they carry counts, support and a runner-up and no interval",
                       "an inverted pair (Vmax below Vmin) is a timing artefact of asynchronous polling, not a measurement error of the cells and not a correction of the data",
                       "the load-event count is a diagnostic (5 s gap, 10 s sensitivity) and is never used as a floor; its value depends on the logger cadence",
                       "|I| < 5 A is a low-current condition, not electrochemical rest",
                       "cell-voltage samples outside [2.0, 5.0] V are dropped by the producers without a data_health record (roadmap 5c)"],
            "extractorSourceHash": res["extractorSourceHash"]}


def splice(res):
    import copy, datetime
    block = json.loads(json.dumps(block_from(res), default=float))
    A2 = json.load(open(ARR, encoding="utf-8"))
    before = {k: json.dumps(v, sort_keys=True) for k, v in A2.items() if k not in (KEY, "_artifactStamps")}
    stamps_before = {k: json.dumps(v, sort_keys=True) for k, v in A2["_artifactStamps"].items() if k != KEY}
    A2[KEY] = block
    st = copy.deepcopy(A2["_artifactStamps"]["fuelContract"])
    st.update(corpusHash=block["inputs"]["driveMasterMd5"], generatedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(), computationStatus="computed",
              computationStatusNote="M924: computed by tools/cell_spread_support.py from the pipeline frame cache; additive, no published value recomputed; not M299-reproducible.", upstreamHashes=dict(block["inputs"]))
    st.pop("carriedForward", None)
    st["includedInReleaseAt"] = st["computedAt"] = st["generatedAt"]
    A2["_artifactStamps"][KEY] = st
    assert before == {k: json.dumps(v, sort_keys=True) for k, v in A2.items() if k not in (KEY, "_artifactStamps")}
    assert stamps_before == {k: json.dumps(v, sort_keys=True) for k, v in A2["_artifactStamps"].items() if k != KEY}
    with open(ARR, "w", encoding="utf-8", newline="\n") as f:
        json.dump(A2, f, ensure_ascii=False, indent=1)
    print(json.dumps({KEY: "written"}))


def main():
    only = None
    if "--sample" in sys.argv:
        n = int(sys.argv[sys.argv.index("--sample") + 1])
        dm = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), usecols=["file"])
        only = set(dm["file"].iloc[:: max(1, len(dm) // n)])
    recs, stats = load_records(only)
    A = json.load(open(ARR, encoding="utf-8"))
    res = build(recs, A)
    res.update(milestone="M924", spec="analyses/M924_spec.md Rev 2", stats=stats, extractorSourceHash=_src_hash(), seed=SEED, draws=DRAWS, pandasVersion=pd.__version__,
               masterMd5=hashlib.md5(open(os.path.join(ROOT, "drive_master.csv"), "rb").read()).hexdigest(),
               rawListSha256=hashlib.sha256(json.dumps(sorted((r["file"], r["rawSha256"]) for r in recs)).encode()).hexdigest(),
               toolSha256=hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest())
    path = OUT if not only else OUT.replace(".json", "_sample.json")
    json.dump(res, open(path, "w", encoding="utf-8"), indent=1, default=float)
    stop = res["reproductionR1_master"]["stopForDirector"] or (res["reproductionR2_pooled"]["stopForDirector"] and not only)
    print(json.dumps({"ok": not stop, "out": os.path.relpath(path, ROOT), "stats": stats, "denominators": res["denominators"], "R1": {k: res["reproductionR1_master"][k] for k in ("nCompared", "nMismatch", "mismatchShare")},
                      "R2": {k: res["reproductionR2_pooled"][k] for k in ("n", "payloadN", "p95", "payloadP95", "ok")}}, default=float))
    if stop:
        print(json.dumps({"STOP": "reproduction layer R failed (provenance sensitivity until shown otherwise)"})); sys.exit(2)
    if "--splice" in sys.argv and not only:
        splice(res)


if __name__ == "__main__":
    main()
