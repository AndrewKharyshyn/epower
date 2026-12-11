#!/usr/bin/env python3
"""M884 (analyses/M884_spec.md, N-11 family 7 part 4a): decimation resolution bracket b for the master-column warm-up blocks `shortTripWarmup` (released _short_trip_warmup, unchanged) and `warmupPoints` (a replica of the inline loop of
the arrays builder, gated exactly against the stored list). The analyzer columns T_eng_coolant_max, T_intake, distance_km, duration_s of the stratum's drives are re-derived by the released compute_drive_summary_v6.analyze_bytes under a scoped
substitution of _prep_bytes by a wrapper returning (thin_frame(df, f, p), t) (the M873 pattern); every other drive keeps its master values. A PARTIAL bracket; never a correction, never a cadence effect.
b = max over f of the mean over phases of |S(native) - S(f, phase)|; fast F={2,3}, slow F={2}.
Modes: --run OUT.json [--workers 4] | --splice OUT.json.  Every open() passes encoding="utf-8"."""
import concurrent.futures as cf, copy, hashlib, json, os, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import powerduration_decimation as PDD
import heatsoak_delta_decimation as HDD

SPEC = os.path.join(ROOT, "analyses", "M884_spec.md")
KEY, LEAF = "shortTripWarmup", "decimationBracket"
VARIANTS = {"fast": PDD.VARIANTS_FAST, "slow": PDD.VARIANTS_SLOW}
COLS = ["T_eng_coolant_max", "T_intake", "distance_km", "duration_s"]
ROW_KEYS = COLS + ["odo_start", "odo_end"]
STP_KEYS = ("n", "nCrossed80", "pctCrossed80", "peakC", "crossedMedianDurMin", "cleanMedianDurMin", "cleanMaxC")
ESC_TRIPS, ESC_PCT_PP, ESC_PEAK_C = 5, 2.0, 1.0


def warmup_points(dm):
    """replica of the inline warmupPoints loop of the arrays builder (gated exactly against the stored list)."""
    import compute_summary_arrays as C
    wp = []
    for _, r in dm.iterrows():
        if pd.isna(r.get("distance_km")) or pd.isna(r.get("T_eng_coolant_max")) or r["distance_km"] <= 0:
            continue
        intake_below_30c = bool(r.get("T_intake", 99) < C.BATTERY_INTAKE_AIR_COLD_C) if not pd.isna(r.get("T_intake")) else False
        wp.append([round(float(r["distance_km"]), 2), round(float(r["T_eng_coolant_max"]), 0), intake_below_30c])
    return wp


def leaves_of(dm):
    import compute_summary_arrays as C
    stp = C._short_trip_warmup(dm) or {}
    wp = warmup_points(dm)
    nums = {"stp|%s" % k: stp[k] for k in STP_KEYS if isinstance(stp.get(k), (int, float)) and not isinstance(stp.get(k), bool)}
    t = np.array([p[1] for p in wp], float); d = np.array([p[0] for p in wp], float); cold = np.array([p[2] for p in wp], bool)
    nums["wp|nPoints"] = int(len(wp)); nums["wp|nCold"] = int(cold.sum()); nums["wp|nAtOrAbove80"] = int((t >= 80).sum()); nums["wp|nShortTrips"] = int((d < 5).sum())
    nums["wp|shareAtOrAbove80Pct"] = round(100.0 * float((t >= 80).mean()), 2) if len(t) else None
    nums["wp|shareAtOrAbove80ShortPct"] = round(100.0 * float((t[d < 5] >= 80).mean()), 2) if (d < 5).any() else None
    nums["wp|medianCoolantMaxC"] = float(np.median(t)) if len(t) else None
    nums["wp|unrounded|shareAtOrAbove80Pct"] = 100.0 * float((t >= 80).mean()) if len(t) else None
    nums["wp|unrounded|shareAtOrAbove80ShortPct"] = 100.0 * float((t[d < 5] >= 80).mean()) if (d < 5).any() else None
    sub_ = dm.loc[dm["distance_km"] < 5, ["duration_s", "T_eng_coolant_max"]].dropna()
    nums["stp|unrounded|pctCrossed80"] = 100.0 * float((sub_["T_eng_coolant_max"] >= 80).mean()) if len(sub_) else None
    return {k: v for k, v in nums.items() if v is not None}, wp, stp


def kind_of(path):
    last = path.split("|")[-1]
    if "|unrounded|" in path:
        return "other"
    if last in ("n", "nCrossed80", "nPoints", "nCold", "nAtOrAbove80", "nShortTrips"):
        return "supportOnly"
    if last in ("peakC", "cleanMaxC", "medianCoolantMaxC"):
        return "temperature"
    if last.endswith("Pct") or last.startswith("pct"):
        return "percent"
    if last.endswith("DurMin"):
        return "minutes"
    return "other"


COERCE_COLS = ("T_eng_coolant", "T_intake", "odo")


def coercion_and_exempt(dm, inv):
    """(R6) thin_frame at f = 1 returns the frame untouched (no to_numeric), so G1 cannot see coercion: for EVERY drive the to_numeric non-missing count must equal the raw non-missing count of the coolant, battery intake-air and distance-counter columns.
    (R3) drives for which 'odo_start is unchanged at p = 0' does NOT hold: the first non-missing odo cell is not the earliest timestamp of the non-missing odo samples, or has a tie / NaT (the series is sorted by time after the k numbering in raw row order)."""
    import compute_drive_summary_v6 as D
    bad, exempt, nonmono = [], [], []
    for fn in dm["file"]:
        pth = inv.get(fn)
        if not pth:
            continue
        df, t = D._prep_bytes(open(pth, "rb").read())
        for c in COERCE_COLS:
            if c in df.columns and int(pd.to_numeric(df[c], errors="coerce").notna().sum()) != int(df[c].notna().sum()):
                bad.append((fn, c))
        if "odo" in df.columns:
            o = pd.to_numeric(df["odo"], errors="coerce"); ok = o.notna().to_numpy()
            if ok.any():
                tt = pd.Series(t).reset_index(drop=True)[ok]
                first = tt.iloc[0]
                if tt.isna().any() or not (first <= tt.min()) or (tt == first).sum() > 1:
                    exempt.append(fn)
                v = o[ok].to_numpy()
                if len(v) > 1 and (np.diff(v) < 0).any():
                    nonmono.append(fn)
    return {"coercionMismatches": bad[:10], "nCoercionMismatches": len(bad), "odoStartExempt": sorted(exempt), "odoNonMonotone": sorted(nonmono)}


def cadence(out_path):
    """pre-registered measurement (spec section 5): per stratum the inter-sample interval and the value resolution of the coolant, battery intake-air and distance-counter channels, and the share of retained-sample gaps at f = 1, 2, 3; the phase-0 exemptions."""
    import compute_drive_summary_v6 as D
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    cr = pd.read_csv("cadence_regime.csv", keep_default_na=False)
    reg = {r["file"]: (r["regime"] or None) for r in cr.to_dict("records")}
    paths = HDD._raw_paths(list(dm["file"])); inv = {v: k for k, v in paths.items()}
    acc, res_acc = {}, {}
    for fn in dm["file"]:
        pth = inv.get(fn)
        if not pth:
            continue
        s = reg.get(fn) if reg.get(fn) in ("fast", "slow") else "unknown"
        df, t = D._prep_bytes(open(pth, "rb").read())
        ts_all = t.to_numpy().astype("datetime64[ns]").astype("int64") / 1e9
        for c in COERCE_COLS:
            if c not in df.columns:
                continue
            v = pd.to_numeric(df[c], errors="coerce"); ok = v.notna().to_numpy() & ~pd.isna(t).to_numpy()
            ts = ts_all[ok]; a = acc.setdefault((s, c), {1: [], 2: [], 3: []})
            for f in (1, 2, 3):
                for ph in range(f):
                    kept = ts[ph::f]
                    if len(kept) > 1:
                        a[f].append(np.diff(kept))
            u = np.unique(v[ok.astype(bool)].to_numpy(float)); u = u[np.isfinite(u)]
            if len(u) > 1:
                res_acc.setdefault((s, c), []).append(float(np.min(np.diff(u))))
    out = {}
    for (s, c), a in acc.items():
        for f, lst in a.items():
            g = np.concatenate(lst) if lst else np.array([])
            out.setdefault(s, {}).setdefault(c, {})["f%d" % f] = {"nGaps": int(len(g)), "medianS": float(np.median(g)) if len(g) else None, "p90S": float(np.percentile(g, 90)) if len(g) else None}
        rs = res_acc.get((s, c))
        out[s][c]["valueResolutionMedianOfMinStep"] = float(np.median(rs)) if rs else None
    ce = coercion_and_exempt(dm, inv)
    json.dump({"note": "per stratum: inter-sample interval of kept samples (all phases pooled) and the median over drives of the smallest value step of the coolant (T_eng_coolant), HV-battery intake-air (T_intake) and logged distance-counter (odo) channels; phase-0 exemptions and coercion check", "strata": out, **ce}, open(out_path, "w", encoding="utf-8"), indent=1)
    print(json.dumps({"nCoercionMismatches": ce["nCoercionMismatches"], "odoStartExempt": len(ce["odoStartExempt"]), "odoNonMonotone": len(ce["odoNonMonotone"])})); return 0


_CALLS = {"n": 0}


def _analyze(raw, fn, f, p):
    import compute_drive_summary_v6 as D
    orig = D._prep_bytes
    def thin(b, _op=orig, _f=f, _p=p):
        _CALLS["n"] += 1
        df, t = _op(b)
        th = PDD.thin_frame(df, _f, _p) if _f > 1 else df
        if "time" in df.columns and not th["time"].equals(df["time"]):
            raise SystemExit("STOP: thin_frame changed the time column of %s" % fn)
        if len(th) != len(df):
            raise SystemExit("STOP: row count changed for %s" % fn)
        return th, t
    D._prep_bytes = thin
    try:
        r = D.analyze_bytes(raw, fn)
    finally:
        D._prep_bytes = orig
    assert D._prep_bytes is orig
    return {k: r.get(k) for k in ROW_KEYS}


def _variant(a):
    files, f, p, tag, force = a[:5]
    override = a[5] if len(a) > 5 else {}
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    paths = HDD._raw_paths(list(dm["file"])); inv = {v: k for k, v in paths.items()}
    targets = list(dm["file"]) if tag in ("native", "wrapped_1") else list(files)
    import compute_drive_summary_v6 as D0
    op0 = D0._prep_bytes
    dm2 = dm.copy(); rows = {}; calls = 0; t0 = time.time(); _CALLS["n"] = 0
    for fn in targets:
        raw = open(inv[fn], "rb").read()
        r = _analyze(raw, fn, 1 if (force or tag == "native") else f, p)
        calls += 1
        if fn in override:
            r = dict(r); r["distance_km"] = override[fn]              # the master carries a post-processed distance for this drive (counter reset): kept in every variant
        rows[fn] = r
        i = dm2.index[dm2["file"] == fn][0]
        for c in COLS:
            dm2.at[i, c] = r.get(c) if r.get(c) is not None else np.nan
    nums, wp, stp = leaves_of(dm2)
    hit_ok = (_CALLS["n"] == len(targets) == calls)                          # wrapper calls == the drives re-derived; 0 for every other drive (they are not analysed)
    if not hit_ok:
        raise SystemExit("STOP: wrapper calls %d != drives re-derived %d" % (_CALLS["n"], len(targets)))
    restored = (D0._prep_bytes is op0)
    if targets:
        again = _analyze(open(inv[targets[0]], "rb").read(), targets[0], 1, 0)          # restore check in the SAME worker: an f = 1 run after the thinned runs equals the master's values
        mrow = dm[dm["file"] == targets[0]].iloc[0]
        restored = restored and all((again[c] is None and pd.isna(mrow[c])) or (again[c] is not None and not pd.isna(mrow[c]) and abs(float(again[c]) - float(mrow[c])) < 1e-9) for c in COLS)
    missing = {c: int(dm2[c].isna().sum()) for c in COLS}
    return {"tag": tag, "f": f, "p": p, "nums": nums, "rows": rows, "wp": wp, "stp": stp, "calls": calls, "restoreOk": bool(restored), "missingCounts": missing, "seconds": round(time.time() - t0)}


def _bracket(per, native):
    byf = {}
    for (f, p), v in per.items():
        if isinstance(v, (int, float)) and isinstance(native, (int, float)):
            byf.setdefault(f, []).append(abs(native - v))
    return None if not byf else float(max(np.mean(x) for x in byf.values()))


def _fingerprints():
    h = hashlib.sha256()
    raw_dir = os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw")
    for n in sorted(os.listdir(raw_dir)):
        s = os.stat(os.path.join(raw_dir, n)); h.update(("%s|%d|%d\n" % (n, s.st_size, s.st_mtime_ns)).encode("utf-8"))
    return {"masterMd5": hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest(), "rawDir": h.hexdigest(), "analyzerSha256": hashlib.sha256(open("compute_drive_summary_v6.py", "rb").read()).hexdigest()}


def run(out_path, workers=4):
    t0 = time.time()
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    cr = pd.read_csv("cadence_regime.csv", keep_default_na=False)
    reg = {r["file"]: (r["regime"] or None) for r in cr.to_dict("records")}
    st = {"fast": [], "slow": [], "unknown": []}
    for fn in dm["file"]:
        st[reg.get(fn) if reg.get(fn) in ("fast", "slow") else "unknown"].append(fn)
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    fp_before = _fingerprints()
    paths_ = HDD._raw_paths(list(dm["file"])); inv_ = {v: k for k, v in paths_.items()}
    ce = coercion_and_exempt(dm, inv_)
    if ce["nCoercionMismatches"]:
        raise SystemExit("STOP: numeric coercion changes the non-missing count of a thinned column: %s" % ce["coercionMismatches"][:4])
    exempt_odo = set(ce["odoStartExempt"])
    res = []
    phase1 = [([], 1, 0, "native", False), (list(dm["file"]), 1, 0, "wrapped_1", True)]
    with cf.ProcessPoolExecutor(max_workers=workers) as ex:
        for k, r in enumerate(ex.map(_variant, phase1, chunksize=1), 1):
            res.append(r); print("phase 1:", k, round(time.time() - t0), "s", r["tag"], r["seconds"], flush=True)
    mi0 = dm.set_index("file")
    override = {}
    for fn, r in next(x for x in res if x["tag"] == "native")["rows"].items():
        a_, b_ = r.get("distance_km"), mi0.at[fn, "distance_km"]
        if not ((a_ is None and pd.isna(b_)) or (a_ is not None and not pd.isna(b_) and abs(float(a_) - float(b_)) < 1e-9)):
            override[fn] = None if pd.isna(b_) else float(b_)
    jobs = [(st[s], f, p, "%s_%d_%d" % (s, f, p), False, override) for s in ("fast", "slow") for f, p in VARIANTS[s]]
    with cf.ProcessPoolExecutor(max_workers=workers) as ex:
        for k, r in enumerate(ex.map(_variant, jobs, chunksize=1), 1):
            res.append(r); print("phase 2:", k, "of", len(jobs), round(time.time() - t0), "s", r["tag"], r["seconds"], flush=True)
    fp_after = _fingerprints()
    get = lambda tag: next(r for r in res if r["tag"] == tag)
    nat, w1 = get("native"), get("wrapped_1")
    # G2a: analyzer columns equal the master for EVERY drive; replica equals the stored list; the released function equals the stored dict
    col_miss = []
    mi = dm.set_index("file")
    nat_master_nums, nat_master_wp, nat_master_stp = leaves_of(dm)
    for fn, r in nat["rows"].items():
        if fn in override:
            continue
        for c in COLS:
            a, b = r.get(c), mi.at[fn, c]
            if not ((a is None and pd.isna(b)) or (a is not None and not pd.isna(b) and abs(float(a) - float(b)) < 1e-9) or (a is not None and pd.isna(a) and pd.isna(b))):
                col_miss.append((fn, c, a, b)); break
    wp_ok = nat_master_wp == [list(x) for x in A["warmupPoints"]]
    stp_ok = nat_master_stp == {k: v for k, v in A[KEY].items() if k != LEAF}
    g1 = [k for k in nat["nums"] if nat["nums"][k] != w1["nums"].get(k)] + [fn for fn in nat["rows"] if nat["rows"][fn] != w1["rows"].get(fn)][:5]
    gates = {"G2a": {"passed": not col_miss and wp_ok and stp_ok, "columnMisses": col_miss[:6], "warmupPointsReplicaEqualsStored": wp_ok, "shortTripEqualsStored": stp_ok,
                       "masterDistanceOverrideDrives": {"n": len(override), "note": "drives whose analyzer distance differs from the master's post-processed value (a distance-counter reset): the master's value is kept in every variant; the other three columns are re-derived", "analyzerDistance": {fn: nat["rows"][fn].get("distance_km") for fn in override}, "masterDistance": override}}, "G1": {"passed": not g1, "misses": g1[:6]},
             "controls": {"passed": fp_before == fp_after, "before": fp_before, "after": fp_after}, "hitAccounting": {r["tag"]: r["calls"] for r in res}, "restoreInWorkers": {r["tag"]: r["restoreOk"] for r in res}, "coercion": {"nMismatches": ce["nCoercionMismatches"]}, "odoStartExempt": len(ce["odoStartExempt"]), "odoNonMonotone": len(ce["odoNonMonotone"]),
             "missingCounts": {r["tag"]: r["missingCounts"] for r in res}}
    out = {"milestone": "M884", "block": "shortTripWarmup + warmupPoints", "specSha256": hashlib.sha256(open(SPEC, "rb").read()).hexdigest(), "masterMd5": fp_after["masterMd5"], "analyzerSha256": fp_after["analyzerSha256"],
           "nativeLeafSha256": hashlib.sha256(json.dumps(nat_master_nums, sort_keys=True).encode("utf-8")).hexdigest(),
           "scriptSha256": {fn: hashlib.sha256(open(os.path.join(ROOT, "tools", fn), "rb").read()).hexdigest()[:16] for fn in ("warmup_points_decimation.py", "powerduration_decimation.py")},
           "population": {k: len(v) for k, v in st.items()}, "strata": {}}
    escalate = []
    natrow = {fn: dict(r) for fn, r in nat["rows"].items()}
    for fn, dv in override.items():
        natrow[fn]["distance_km"] = dv
    nat = dict(nat); nat["nums"] = nat_master_nums
    for s in ("fast", "slow"):
        vs = {(f, p): get("%s_%d_%d" % (s, f, p)) for f, p in VARIANTS[s]}
        leaves = {}
        for k, v in nat["nums"].items():
            per = {fp: vs[fp]["nums"].get(k) for fp in vs}
            kd = kind_of(k)
            c = {"native": v, "kind": kd, "perVariant": {"%d,%d" % fp: per[fp] for fp in vs}, "b": _bracket(per, v)}
            chg = [per[fp] - v for fp in vs if isinstance(per[fp], (int, float))]
            c["signedMeanChange"] = float(np.mean(chg)) if chg else None
            c["flag"] = None if (c["b"] is None or kd in ("supportOnly", "other")) else bool(c["b"] >= 0.5 if kd in ("temperature", "minutes") else c["b"] > 1.0)
            leaves[k] = c
            for fp in vs:
                x = per[fp]
                if isinstance(x, (int, float)) and v is not None:
                    if k.endswith("pctCrossed80") and abs(x - v) >= ESC_PCT_PP:
                        escalate.append({"stratum": s, "leaf": k, "variant": "%d,%d" % fp, "reason": "pctCrossed80 moves >= 2 pp"})
                    if k.endswith("peakC") and abs(x - v) >= ESC_PEAK_C:
                        escalate.append({"stratum": s, "leaf": k, "variant": "%d,%d" % fp, "reason": "peakC moves >= 1 C"})
        diag = {}
        for fp, r in vs.items():
            hist, viol_t, viol_dur, viol_dist, odo_p0 = {}, [], [], [], []
            drops_stay, cross_gone_with_set, short_in, short_out, cold_flip, near = 0, 0, 0, 0, 0, 0
            tint = []
            for fn, row in r["rows"].items():
                n_ = natrow[fn]
                tn, tv = n_.get("T_eng_coolant_max"), row.get("T_eng_coolant_max")
                if tn is not None and tv is not None:
                    d_ = int(round(tv)) - int(round(tn)); hist[str(max(-3, d_))] = hist.get(str(max(-3, d_)), 0) + 1
                    if tv > tn + 1e-9:
                        viol_t.append(fn)
                    if abs(tn - 80.0) <= 0.5:
                        near += 1
                if n_.get("duration_s") != row.get("duration_s"):
                    viol_dur.append(fn)
                if n_.get("distance_km") is not None and row.get("distance_km") is not None and row["distance_km"] > n_["distance_km"] + 1e-9:
                    viol_dist.append(fn)
                if fp[1] == 0 and n_.get("odo_start") != row.get("odo_start") and fn not in exempt_odo:
                    odo_p0.append(fn)
                dn, dv = n_.get("distance_km"), row.get("distance_km")
                short_n, short_v = (dn is not None and dn < 5), (dv is not None and dv < 5)
                short_in += int((not short_n) and short_v); short_out += int(short_n and (not short_v))
                cross_n = bool(short_n and tn is not None and tn >= 80); cross_v = bool(short_v and tv is not None and tv >= 80)
                if cross_n and not cross_v:
                    if short_v:
                        drops_stay += 1                       # a per-drive drop of the maximum below 80 C while the trip stays in the < 5 km set
                    else:
                        cross_gone_with_set += 1              # the trip left the < 5 km set (distance counter shrank)
                ti_n, ti_v = n_.get("T_intake"), row.get("T_intake")
                if ti_n is not None and ti_v is not None:
                    tint.append(ti_v - ti_n)
                    if (ti_n < 30) != (ti_v < 30):
                        cold_flip += 1
            if viol_t or viol_dur or odo_p0:
                raise SystemExit("STOP: code-implied fact violated (coolant max rises %s / duration changes %s / odo_start moves at p=0 for a non-exempt drive %s)" % (viol_t[:3], viol_dur[:3], odo_p0[:3]))
            if drops_stay > ESC_TRIPS:
                escalate.append({"stratum": s, "leaf": "tripCrossing", "variant": "%d,%d" % fp, "reason": "more than 5 per-drive drops of the coolant maximum below 80 C (trip stays in the < 5 km set)", "counts": {"dropsStayingInShortSet": drops_stay}})
            if short_in + short_out + cross_gone_with_set > 0:
                escalate.append({"stratum": s, "leaf": "tripSets", "variant": "%d,%d" % fp, "reason": "set entries / exits of the < 5 km set (expected from the code: the distance counter only shrinks); reported, a reading and not a failure", "counts": {"enteredShort": short_in, "leftShort": short_out, "crossedGoneWithSet": cross_gone_with_set}})
            diag["%d,%d" % fp] = {"nDrivesRederived": len(r["rows"]), "coolantMaxRoundedChangeHistogram": hist, "crossedDropsStayingInShortSet": drops_stay, "crossedGoneBecauseTripLeftShortSet": cross_gone_with_set, "enteredShortSet": short_in, "leftShortSet": short_out,
                                  "batteryIntakeAirCrossing30CFlips": cold_flip, "batteryIntakeAirMeanSignedChange": {"median": float(np.median(tint)) if tint else None, "p95abs": float(np.percentile(np.abs(tint), 95)) if tint else None},
                                  "nativeMaxWithin0p5COf80": near, "distanceCounterAboveNative": len(viol_dist), "missingCounts": r["missingCounts"], "restoreOk": r["restoreOk"], "calls": r["calls"]}
        out["strata"][s] = {"nDrives": len(st[s]), "leaves": leaves, "diagnostics": diag, "flagged": [k for k, c in leaves.items() if c.get("flag")]}
    out["gates"] = gates; out["escalate"] = escalate; out["timing"] = {"seconds": round(time.time() - t0)}
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1, default=float)
    ok = gates["G1"]["passed"] and gates["G2a"]["passed"] and gates["controls"]["passed"] and all(gates["restoreInWorkers"].values())
    print("wrote", out_path, json.dumps({"G1": gates["G1"]["passed"], "G2a": gates["G2a"]["passed"], "controls": gates["controls"]["passed"], "nEscalate": len(escalate)}))
    return 0 if ok else 3


def leaf_from(res):
    out = {"_provenance": "GENERATED by tools/warmup_points_decimation.py (M884, spec analyses/M884_spec.md). Do not hand-edit. A decimation resolution bracket on data already seen: the released analyzer re-derives the coolant maximum, battery intake-air mean, logged distance counter and duration under thinned frames for one cadence stratum; never applied to a displayed value, never a correction, never a cadence effect.",
           "covers": ["shortTripWarmup", "warmupPoints"],
           "wording": "decimation resolution bracket (thinned), partial bracket on logged engine-coolant maximum, HV-battery intake-air mean, logged (app-calculated) distance counter and duration, descriptive; the coolant maximum is an extreme statistic and cannot rise under thinning (one-sided per drive by construction); set-level leaves have no direction (the distance counter only shrinks, so drives enter the < 5 km set); logged at 1 C resolution, so a zero bracket is zero at the logged 1 C resolution, not invariance; the warmupPoints cold flag is the HV-battery intake-air mean below 30 C, not an engine cold start",
           "definition": "b = max over f of the mean over phases of |S(native) - S(f, phase)|; fast f = 2, 3 (all phases), slow f = 2; the analyzer frames of one stratum are thinned (every column), all others stay native",
           "gates": res["gates"], "population": res["population"], "strata": {}, "escalate": res["escalate"],
           "basis": {"masterMd5": res["masterMd5"], "analyzerSha256": res["analyzerSha256"], "specSha256": res["specSha256"], "nativeLeafSha256": res["nativeLeafSha256"]},
           "provenance": {"masterMd5": res["masterMd5"], "specSha256": res["specSha256"], "scriptSha256": res["scriptSha256"], "timing": res["timing"]},
           "displayStatus": "not displayed in this milestone (a later step after a rendered-text check and a second blind audit)"}
    for s, v in res["strata"].items():
        L1, L2 = {}, {}
        for k, c in v["leaves"].items():
            c = dict(c)
            if c.get("b") is not None:
                c["b"] = round(c["b"], 6)
            (L1 if k.startswith("stp|") else L2)[k] = c
        dg = {}
        nat_missing = (res["gates"].get("missingCounts") or {}).get("native", {}).get("T_eng_coolant_max")
        for tag_, d_ in v["diagnostics"].items():
            d2 = dict(d_)
            h = dict(d2["coolantMaxRoundedChangeHistogram"])
            if "-3" in h:
                h["<=-3"] = h.pop("-3")                                # pooled at -3 and below
            d2["coolantMaxRoundedChangeHistogram"] = h
            mc = (d2.get("missingCounts") or {}).get("T_eng_coolant_max")
            d2["noThinnedMax"] = (mc - nat_missing) if (mc is not None and nat_missing is not None) else None   # drives that have a native maximum and none after thinning
            dg[tag_] = d2
        out["strata"][s] = {"nDrives": v["nDrives"], "shortTripWarmup": L1, "warmupPointsAggregates": {"label": "tool-derived aggregates of the list (the list itself is not charted, M31)", "leaves": L2}, "diagnostics": dg, "flagged": v["flagged"]}
    return out


def splice(result_path):
    res = json.load(open(result_path, encoding="utf-8"))
    g = res["gates"]
    if not (g["G1"]["passed"] and g["G2a"]["passed"] and g["controls"]["passed"]):
        raise SystemExit("STOP: a gate of the result failed")
    if res["masterMd5"] != hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest():
        raise SystemExit("STOP: the result is not keyed to the current master MD5")
    if res["specSha256"] != hashlib.sha256(open(SPEC, "rb").read()).hexdigest():
        raise SystemExit("STOP: the result was built under a different spec text")
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    if not isinstance(A.get(KEY), dict):
        raise SystemExit("STOP: the parent block shortTripWarmup is not a dict")
    old = copy.deepcopy(A)
    A[KEY][LEAF] = leaf_from(res)
    changed = [k for k in A if json.dumps(A[k], sort_keys=True) != json.dumps(old.get(k), sort_keys=True)]
    assert changed == [KEY], changed
    sub = [k for k in A[KEY] if json.dumps(A[KEY][k], sort_keys=True) != json.dumps(old[KEY].get(k), sort_keys=True)]
    assert sub == [LEAF], sub
    with open("summary_arrays.json", "w", encoding="utf-8", newline=chr(10)) as f:
        json.dump(A, f, ensure_ascii=False, indent=1)
    print("spliced", changed, sub)


def main(argv):
    if "--cadence" in argv:
        return cadence(argv[argv.index("--cadence") + 1])
    if "--splice" in argv:
        splice(argv[argv.index("--splice") + 1]); return 0
    if "--run" in argv:
        wk = int(argv[argv.index("--workers") + 1]) if "--workers" in argv else 4
        return run(argv[argv.index("--run") + 1], workers=wk)
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
