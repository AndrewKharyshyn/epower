#!/usr/bin/env python3
"""M923 (spec analyses/M923_spec.md Rev 2): complete-set pack-probe temperature record, as a LABELLED SENSITIVITY beside the legacy record. The master columns are not changed.

Per drive (pure kernels, unit-tested on toy series; the corpus loop reads the raw frames through the project frame loader, like tools/probe_ranking.py):
  * union rule: anchors = sorted distinct valid probe sample times; probe j is VALID at an anchor when its nearest sample (ties to the earlier) is within tau inclusive;
    COMPLETE = all four valid; m_c = mean of the four nearest values; Mc = max m_c over complete anchors; Mp = max of the NaN-skipping mean over all anchors with >= 1 valid probe.
  * T1-anchored rule (the pipeline grid): base = the first probe present in T1..T4 order, the others attached with pd.merge_asof(nearest, 3 s); complete = all four present. The legacy
    values T_pack_mean_max / T_pack_mean_avg of the master are reproduced by the same code on all present probes (reproduction layer R).
  * gradient quantities on COMPLETE union observations: hot - m_c (D1 corpus maximum, pooled p99 from a fixed histogram, per-drive maximum for D3), per-drive separate peaks (D2).
Nothing is typed from the audit; the known-answer targets live in the spec for the blind auditor only. Range filter [-40, 90] C is the pipeline's own (no new bound).
Modes: --check (writes analyses/M923_result.json) | --splice (check + additive write of S.temperatureRecordComplete and its stamp). Usage: python tools/temp_complete_set.py --check|--splice [--sample N]"""
import hashlib, inspect, json, os, sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
PROBES = ["T1", "T2", "T3", "T4"]
LO, HI = -40.0, 90.0
TAUS = (1.0, 3.0, 10.0)
LEGACY_TAU = 3.0
HIST_STEP, HIST_N = 0.05, 600          # hot - m_c histogram, 0 .. 30 C


def _valid(t_ns, v):
    """valid samples of one probe, sorted by time (stable): (int64 ns, float)."""
    t_ns = np.asarray(t_ns, dtype="int64")
    v = np.asarray(v, dtype=float)
    m = np.isfinite(v) & (v >= LO) & (v <= HI)
    t_ns, v = t_ns[m], v[m]
    o = np.argsort(t_ns, kind="stable")
    return t_ns[o], v[o]


def nearest(anchor_ns, t_ns, v, tau_s):
    """for every anchor: value of the nearest sample (ties to the EARLIER sample) and |dt| in ns; NaN where no sample lies within tau inclusive."""
    n = len(anchor_ns)
    if len(t_ns) == 0:
        return np.full(n, np.nan), np.full(n, np.iinfo("int64").max)
    i = np.searchsorted(t_ns, anchor_ns, side="left")
    lo = np.clip(i - 1, 0, len(t_ns) - 1)
    hi = np.clip(i, 0, len(t_ns) - 1)
    dlo, dhi = np.abs(anchor_ns - t_ns[lo]), np.abs(t_ns[hi] - anchor_ns)
    pick_hi = dhi < dlo                     # strict: a tie keeps the earlier sample
    idx = np.where(pick_hi, hi, lo)
    d = np.where(pick_hi, dhi, dlo)
    ok = d <= int(round(tau_s * 1e9))
    return np.where(ok, v[idx], np.nan), d


def union_rule(series, tau_s):
    """series: {probe: (t_ns, v)} of VALID samples. Returns the per-anchor arrays for one tau."""
    allt = [s[0] for s in series.values() if len(s[0])]
    if not allt:
        return None
    anchors = np.unique(np.concatenate(allt))
    V = np.full((len(anchors), len(PROBES)), np.nan)
    A = np.zeros((len(anchors), len(PROBES)), dtype="int64")
    for j, p in enumerate(PROBES):
        t_ns, v = series.get(p, (np.array([], dtype="int64"), np.array([])))
        V[:, j], A[:, j] = nearest(anchors, t_ns, v, tau_s)
    return anchors, V, A


def drive_stats(series, tau_s, hist=False):
    r = union_rule(series, tau_s)
    if r is None:
        return None
    anchors, V, A = r
    n = len(anchors)
    nvalid = np.isfinite(V).sum(axis=1)
    comp = nvalid == len(PROBES)
    out = {"nAnchors": int(n), "nComplete": int(comp.sum()), "completeShare": round(float(comp.sum()) / n, 6) if n else None}
    with np.errstate(all="ignore"):
        mp = np.nanmean(V, axis=1)
    pm = np.isfinite(mp)
    out["Mp"] = float(np.max(mp[pm])) if pm.any() else None
    if comp.any():
        Vc = V[comp]
        mc = Vc.mean(axis=1)
        hot = Vc.max(axis=1)
        k = int(np.argmax(mc))              # first anchor at the maximum
        ai = np.where(comp)[0][k]
        out.update(Mc=float(mc[k]), McAnchorNs=int(anchors[ai]), McAgeS=float(A[ai].max()) / 1e9,
                   hotMax=float(hot.max()), hotMinusMeanMax=float((hot - mc).max()), D2=float(hot.max() - mc.max()))
        if hist:
            h = np.minimum(((hot - mc) / HIST_STEP).astype(int), HIST_N - 1)
            out["hist"] = np.bincount(h, minlength=HIST_N).tolist()
    else:
        out.update(Mc=None, McAnchorNs=None, McAgeS=None, hotMax=None, hotMinusMeanMax=None, D2=None)
    return out


def legacy_rule(series, tau="3s"):
    """The pipeline rule (compute_drive_summary_v6): base = the first probe present in T1..T4 order on its native timestamps; the others attached with merge_asof (nearest, tolerance 3 s);
    mean(axis=1) skips missing. Returns (max, avg, n_rows, n_complete_rows, complete max, complete avg); max / avg rounded to 0.1 like the master."""
    have = [p for p in PROBES if p in series and len(series[p][0])]
    if not have:
        return None
    merged = None
    for p in have:
        t_ns, v = series[p]
        f = pd.DataFrame({"t": pd.to_datetime(t_ns, unit="ns"), p: v})
        merged = f if merged is None else pd.merge_asof(merged, f, on="t", direction="nearest", tolerance=pd.Timedelta(tau))
    pm = merged[have].mean(axis=1)
    out = {"max": round(float(pm.max()), 1), "avg": round(float(pm.mean()), 1), "maxRaw": float(pm.max()), "avgRaw": float(pm.mean()), "nRows": int(len(merged)), "nProbes": len(have)}
    if len(have) == len(PROBES):
        full = merged[PROBES].notna().all(axis=1)
        out["nCompleteRows"] = int(full.sum())
        out["Mc_T1"] = float(pm[full].max()) if full.any() else None
        out["Ac"] = float(pm[full].mean()) if full.any() else None
    return out


def extract_core(t, raw):
    """t: datetime64 Series; raw: {probe: numeric Series} (the same preprocessing as the master producer up to the probe columns)."""
    tn = pd.to_datetime(t).astype("datetime64[ns]").astype("int64") if hasattr(t, "astype") else np.asarray(t, dtype="int64")
    tn = np.asarray(tn)
    series = {}
    for p in PROBES:
        if p in raw:
            m = np.asarray(raw[p].notna())
            series[p] = _valid(tn[m], np.asarray(raw[p], dtype=float)[m])
    if not any(len(s[0]) for s in series.values()):
        return None
    rec = {"nProbesPresent": int(sum(1 for s in series.values() if len(s[0])))}
    rec["legacy"] = legacy_rule(series)
    rec["tau"] = {str(int(ta)): drive_stats(series, ta, hist=(ta == LEGACY_TAU)) for ta in TAUS}
    return rec


def _src_hash():
    from drive_raw_cache import quarantine_key
    return hashlib.sha256(("".join(inspect.getsource(f) for f in (_valid, nearest, union_rule, drive_stats, legacy_rule, extract_core)) + quarantine_key()).encode()).hexdigest()[:16]  # M979: the frame loader quarantines out-of-range samples; its key is part of the cache key


# ---------------------------------------------------------------- corpus loop and aggregation
SEED, DRAWS, MIN_DAYS = 42, 4000, 5
CAP = 80.0                        # the legacy Records row: sane_max("T_pack_mean_max", 80)
OUT = os.path.join(ROOT, "analyses", "M923_result.json")
CACHE = os.path.join(ROOT, "probe_cache")


def _boot_stat(values, days, stat):
    """day-clustered percentile bootstrap of stat(values) (seed 42, 4000 draws); interval only with >= 5 days."""
    values = np.asarray(values, dtype=float)
    days = np.asarray(days)
    ud = sorted(set(days.tolist()))
    pt = float(stat(values)) if len(values) else None
    if len(ud) < MIN_DAYS or not len(values):
        return {"estimate": pt, "ci95": None, "nDrives": int(len(values)), "nDays": len(ud)}
    groups = [values[days == u] for u in ud]
    rng = np.random.default_rng(SEED)
    bs = []
    for _ in range(DRAWS):
        pick = rng.integers(0, len(ud), size=len(ud))
        bs.append(stat(np.concatenate([groups[i] for i in pick])))
    lo, hi = np.quantile(bs, [0.025, 0.975])
    return {"estimate": pt, "ci95": [float(lo), float(hi)], "nDrives": int(len(values)), "nDays": len(ud)}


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
    recs, stats = [], {"cacheHits": 0, "extracted": 0, "noProbeColumns": 0, "noRawFile": 0}
    for i, r in dm.iterrows():
        fn = r["file"]
        if only and fn not in only:
            continue
        p = rawmap.get("".join(ch for ch in str(fn) if ch.isdigit()))
        if p is None:
            stats["noRawFile"] += 1
        digest = hashlib.sha256(open(p, "rb").read()).hexdigest() if p and os.path.exists(p) else None
        cp = os.path.join(CACHE, f"m923_{digest}_{sh}.json") if digest else None
        if cp and os.path.exists(cp):
            rec = json.load(open(cp, encoding="utf-8")); stats["cacheHits"] += 1
        else:
            df = fl(fn)
            rec = None
            if df is not None:
                df, _ = C._apply_speed_priority(df)
                df = df.rename(columns={k: v for k, v in C.RAW_MAP.items() if k in df.columns})
                if "time" in df:
                    tt = _ft(df["time"], mixed=True)
                    rec = extract_core(tt, {pr: pd.to_numeric(df[pr], errors="coerce") for pr in PROBES if pr in df})
            if rec is None:
                stats["noProbeColumns"] += 1; rec = {"none": True}
            elif cp:
                json.dump(rec, open(cp, "w", encoding="utf-8"))
            stats["extracted"] += 1
        fs = str(fn)
        day = fs[:10] if "-" in fs[:5] else f"{fs[:4]}-{fs[4:6]}-{fs[6:8]}"
        rec = dict(rec, file=fn, day=day, canonClean=bool(not bad.iloc[i]), cadence=cad.get(fn) if isinstance(cad.get(fn), str) else "unknown", rawSha256=digest,
                   masterMax=None if pd.isna(r.get("T_pack_mean_max")) else float(r["T_pack_mean_max"]), masterAvg=None if pd.isna(r.get("T_pack_mean_avg")) else float(r["T_pack_mean_avg"]),
                   hasLoadedSpread=bool(pd.notna(r.get("cell_spread_loaded_p95_mv"))))
        recs.append(rec)
    return recs, stats


def legacy_record(pairs):
    """The legacy Records row: sane_max('T_pack_mean_max', 80) of compute_summary_arrays._records: the cap only (no canonical mask), the maximum of the master column; EVERY drive at the
    maximum is listed (ties). pairs = [(file, value or None)]."""
    v = [(x, f) for f, x in pairs if x is not None and x == x and x <= CAP]
    if not v:
        return None
    top = max(x for x, _ in v)
    return {"value": top, "drives": sorted(f for x, f in v if x == top), "n": len(v), "cap": CAP}


def _clock(ns):
    return str(pd.Timestamp(int(ns)).strftime("%H:%M:%S.%f"))[:-3] if ns is not None else None


def build(recs):
    ok = [r for r in recs if not r.get("none")]
    res = {"populations": {"drives": len(recs), "withAnyProbe": len(ok), "withAllFourProbes": sum(1 for r in ok if r["nProbesPresent"] == 4)}}
    # reproduction layer R: the pipeline rule re-implemented against the master columns
    tol = 0.1 + 1e-9
    cmpR = [r for r in ok if r["masterMax"] is not None and r["legacy"]]
    mm = [r for r in cmpR if abs(r["legacy"]["max"] - r["masterMax"]) > tol or (r["masterAvg"] is not None and abs(r["legacy"]["avg"] - r["masterAvg"]) > tol)]
    res["reproductionR"] = {"nCompared": len(cmpR), "nMismatch": len(mm), "mismatchShare": round(len(mm) / len(cmpR), 5) if cmpR else None,
                            "stopForDirector": bool(cmpR and len(mm) / len(cmpR) > 0.01),
                            "byMonth": {m: sum(1 for r in mm if r["day"][:7] == m) for m in sorted({r["day"][:7] for r in mm})},
                            "examples": [{"file": r["file"], "legacy": r["legacy"]["max"], "master": r["masterMax"]} for r in mm[:8]]}
    # record per tau (legacy Records population: the cap only; canonical-clean as a sensitivity)
    def pool(r, key, tau):
        s = r["tau"][tau]
        return s["Mc"] if s and s.get(key) is not None else None
    res["legacyRecord"] = legacy_record([(r["file"], r["masterMax"]) for r in recs])
    res["record"] = {}
    for tau in (str(int(x)) for x in TAUS):
        row = {}
        for label, sel in (("capOnly", lambda r: True), ("canonicalClean", lambda r: r["canonClean"])):
            c = sorted(((r["tau"][tau]["Mc"], r["file"], r) for r in ok if r["tau"][tau] and r["tau"][tau]["Mc"] is not None and r["tau"][tau]["Mc"] <= CAP and sel(r)), key=lambda x: (-x[0], x[1]))
            if not c:
                row[label] = None; continue
            w = c[0][2]
            ru = next((x for x in c[1:] if x[2]["day"] != w["day"]), None)
            row[label] = {"value": round(c[0][0], 3), "drive": c[0][1], "day": w["day"], "clock": _clock(w["tau"][tau]["McAnchorNs"]), "ageS": w["tau"][tau]["McAgeS"],
                          "nComplete": w["tau"][tau]["nComplete"], "completeShare": w["tau"][tau]["completeShare"], "nDrives": len(c), "nDays": len({x[2]["day"] for x in c}),
                          "runnerUpOtherDay": None if ru is None else {"value": round(ru[0], 3), "drive": ru[1], "marginC": round(c[0][0] - ru[0], 3)}}
        res["record"][tau] = row
    res["recordTauStable"] = len({(res["record"][t]["capOnly"] or {}).get("drive") for t in res["record"]}) == 1 and len({(res["record"][t]["capOnly"] or {}).get("clock") for t in res["record"]}) == 1
    # differences against the legacy per-drive value (T1-anchored complete rule: Mc_T1 <= legacy by construction; union rule has no fixed order)
    for tag, getter in (("union3", lambda r: r["tau"]["3"]["Mc"] if r["tau"]["3"] else None), ("t1Anchored", lambda r: r["legacy"].get("Mc_T1") if r["legacy"] else None)):
        pairs = [(r, r["legacy"]["maxRaw"], getter(r)) for r in ok if r["canonClean"] and r["legacy"] and getter(r) is not None]
        diff = np.array([a - b for _, a, b in pairs])
        days = [r["day"] for r, _, _ in pairs]
        res["legacyMinusComplete_" + tag] = {"nComparable": len(pairs),
                                             "ge0_5": _boot_stat((np.abs(diff) >= 0.5).astype(float), days, np.mean), "ge2": _boot_stat((np.abs(diff) >= 2.0).astype(float), days, np.mean),
                                             "maxAbs": float(np.abs(diff).max()) if len(diff) else None, "nLegacyHigher": int((diff > 1e-9).sum()), "nCompleteHigher": int((diff < -1e-9).sum()), "nEqual": int((np.abs(diff) <= 1e-9).sum())}
    prs = [(r, r["legacy"]["maxRaw"], r["tau"]["3"]["Mc"]) for r in ok if r["canonClean"] and r["legacy"] and r["tau"]["3"] and r["tau"]["3"]["Mc"] is not None]
    res["differenceByCadence"] = {c: {"nComparable": sum(1 for r, _, _ in prs if r["cadence"] == c), "nGe0_5": sum(1 for r, a, b in prs if r["cadence"] == c and abs(a - b) >= 0.5)}
                                  for c in sorted({r["cadence"] for r, _, _ in prs})}
    # averages for the T_pack_mean_avg consumers
    pa = [(r, r["legacy"]["avgRaw"], r["legacy"].get("Ac")) for r in ok if r["canonClean"] and r["legacy"] and r["legacy"].get("Ac") is not None]
    da = np.array([a - b for _, a, b in pa])
    res["avgDiff_t1Anchored"] = {"nComparable": len(pa), "ge0_5": int((np.abs(da) >= 0.5).sum()), "maxAbs": float(np.abs(da).max()) if len(da) else None}
    # consumer population diff (spec section 6 / C8): which per-drive column each consumer reads, and how many of its input values move by >= 0.5 C. Consumer-specific masks beyond
    # the canonical mask (and the loaded-spread availability for the spread model) are NOT replayed: the counts bound the change, they are not a refit.
    mx = {r["file"]: abs(a - b) >= 0.5 for r, a, b in prs}
    av = {r["file"]: bool(abs(d) >= 0.5) for (r, _, _), d in zip(pa, da)}
    spec = [("recordsPackMeanRow", "T_pack_mean_max", "relabel (legacy row stays; the new row is the sensitivity)", lambda r: True),
            ("tPeakPackMeanC and Records pack context", "T_pack_mean_max", "relabel: mean of the probes present", lambda r: True),
            ("powerFadeTemperatureCovariates", "T_pack_mean_max", "refit candidate (separate milestone)", lambda r: True),
            ("loadedSpreadAdjustedModel", "T_pack_mean_avg", "refit candidate (separate milestone)", lambda r: r["hasLoadedSpread"]),
            ("coldWarmBlock", "T_pack_mean_avg", "refit candidate (separate milestone)", lambda r: True),
            ("thermalExposure", "T_pack_mean_avg", "relabel unless a displayed value leaves its interval", lambda r: True),
            ("seasonalCharts", "T_pack_mean_avg", "relabel unless a displayed value leaves its interval", lambda r: True)]
    cons = []
    for name, col, action, mask in spec:
        d = mx if col == "T_pack_mean_max" else av
        pop = [r for r in ok if r["canonClean"] and r["file"] in d and mask(r)]
        cons.append({"consumer": name, "column": col, "population": len(pop), "nChangedGe0_5": sum(1 for r in pop if d[r["file"]]), "action": action})
    res["consumerDiff"] = cons
    # gradient quantities on complete union observations (tau = 3 s)
    st3 = [(r, r["tau"]["3"]) for r in ok if r["tau"]["3"] and r["tau"]["3"].get("hotMinusMeanMax") is not None]
    h = np.sum([np.array(s["hist"]) for _, s in st3 if "hist" in s], axis=0) if st3 else np.zeros(HIST_N)
    cs = np.cumsum(h)
    p99 = float((np.searchsorted(cs, 0.99 * cs[-1]) + 1) * HIST_STEP) if cs[-1] else None
    res["gradient"] = {"D1_maxHotMinusMeanC": max(s["hotMinusMeanMax"] for _, s in st3) if st3 else None, "pooledP99C": p99, "nObservations": int(cs[-1]),
                       "D3_medianPerDriveMax": _boot_stat([s["hotMinusMeanMax"] for _, s in st3], [r["day"] for r, _ in st3], np.median),
                       "D2_medianSeparatePeaks_nonSimultaneous": _boot_stat([s["D2"] for _, s in st3], [r["day"] for r, _ in st3], np.median)}
    # completeness per cadence stratum
    cad = {}
    for c in sorted({r["cadence"] for r in ok}):
        sub = [r["tau"]["3"] for r in ok if r["cadence"] == c and r["tau"]["3"]]
        tot = sum(s["nAnchors"] for s in sub)
        cad[c] = {"nDrives": len(sub), "pooledCompleteShare": round(sum(s["nComplete"] for s in sub) / tot, 4) if tot else None}
    res["completeShareByCadence"] = cad
    return res


ARR = os.path.join(ROOT, "summary_arrays.json")
KEY = "temperatureRecordComplete"


def block_from(res):
    """The additive payload block (every displayed number is read from here by the dashboard; nothing is typed)."""
    rec = res["record"]
    p = rec["3"]["capOnly"]
    lm = res["legacyMinusComplete_union3"]
    return {"_provenance": "GENERATED by tools/temp_complete_set.py (M923, spec analyses/M923_spec.md Rev 2). Do not hand-edit.", "schemaVersion": 1,
            "basis": "app-reported BMS pack probes 1-4 (logged, not measured), range [-40, 90] C, raw/ = sha256-verified originals (M366); a labelled sensitivity beside the legacy pack-mean record, master columns unchanged",
            "inputs": {"driveMasterMd5": res["masterMd5"], "rawListSha256": res["rawListSha256"]},
            "rule": {"primaryToleranceS": 3, "tolerancesS": [1, 3, 10], "anchors": "union of valid probe sample times", "complete": "all four probes within the tolerance (nearest sample, ties to the earlier)",
                     "legacy": "first present probe on its native timestamps, other probes nearest within 3 s, mean of the probes present", "seed": res["seed"], "draws": res["draws"]},
            "populations": res["populations"], "reproduction": {k: res["reproductionR"][k] for k in ("nCompared", "nMismatch", "mismatchShare")},
            "record": {"primary": p, "canonicalCleanPrimary": rec["3"]["canonicalClean"], "tauStable": res["recordTauStable"],
                       "byToleranceValueC": {k: (v["capOnly"] or {}).get("value") for k, v in rec.items()}},
            "legacyRecord": res["legacyRecord"],
            "differences": {"nComparable": lm["nComparable"], "nLegacyHigher": lm["nLegacyHigher"], "nEqual": lm["nEqual"], "nCompleteHigher": lm["nCompleteHigher"], "ge0_5": lm["ge0_5"], "ge2": lm["ge2"],
                            "byCadence": res["differenceByCadence"], "avg": res["avgDiff_t1Anchored"], "unionEqualsFirstProbeAnchored": res["legacyMinusComplete_union3"] == res["legacyMinusComplete_t1Anchored"]},
            "gradient": res["gradient"], "completeShareByCadence": res["completeShareByCadence"], "consumerDiff": res["consumerDiff"],
            "limits": ["an observed maximum of a four-probe mean under the stated rule, not a cell or battery temperature; a sampled extremum, so it carries counts and a runner-up and no interval",
                       "the difference to the legacy value is a definition difference: the legacy row averages the probes that are present",
                       "completeness depends on logger cadence (fast-polled drives have fewer complete anchors), so fast-polled drives have fewer chances at the maximum",
                       "the range filter [-40, 90] C is the pipeline's own and is not logged to data_health (roadmap 5c)",
                       "the separate-peaks median (D2) compares peaks that need not coincide in time"],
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
              computationStatusNote="M923: computed by tools/temp_complete_set.py from the pipeline frame cache; additive, no published value recomputed; not M299-reproducible.", upstreamHashes=dict(block["inputs"]))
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
    res = build(recs)
    res.update(milestone="M923", spec="analyses/M923_spec.md Rev 2", stats=stats, extractorSourceHash=_src_hash(), seed=SEED, draws=DRAWS,
               masterMd5=hashlib.md5(open(os.path.join(ROOT, "drive_master.csv"), "rb").read()).hexdigest(),
               rawListSha256=hashlib.sha256(json.dumps(sorted((r["file"], r["rawSha256"]) for r in recs)).encode()).hexdigest(),
               toolSha256=hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest())
    path = OUT if not only else OUT.replace(".json", "_sample.json")
    json.dump(res, open(path, "w", encoding="utf-8"), indent=1, default=float)
    if res["reproductionR"]["stopForDirector"]:
        print(json.dumps({"STOP": "reproduction layer R: more than 1 % of drives differ from the master (provenance sensitivity)", **res["reproductionR"]}, default=float)); sys.exit(2)
    print(json.dumps({"ok": True, "out": os.path.relpath(path, ROOT), "stats": stats, "populations": res["populations"], "reproductionR": {k: res["reproductionR"][k] for k in ("nCompared", "nMismatch", "mismatchShare", "stopForDirector")}}, default=float))
    if "--splice" in sys.argv and not only:
        splice(res)


if __name__ == "__main__":
    main()
