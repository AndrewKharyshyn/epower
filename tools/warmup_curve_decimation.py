#!/usr/bin/env python3
"""M885 (analyses/M885_spec.md, N-11 family 7 part 4b): decimation resolution bracket b for the frame-derived warm-up blocks `warmupCurve` and `hvcEngine80C`.
The released compute_summary_arrays.category_B(dm, None, frame_loader) runs UNCHANGED with the cached-frame loader wrapped to thin (tools/powerduration_decimation.thin_frame, a COPY; the cached frame is hashed before and after) the frames of ONE cadence
stratum; two scoped capture hooks (_RawAccum.add, _RawAccum.finalize) only RECORD the per-drive rows and the accumulator and are restored in a finally. A PARTIAL bracket (class, distance, thresholds from the master / constants).
b = max over f of the mean over phases of |S(native) - S(f, phase)|; fast F={2,3}, slow F={2}. Never a correction, never a cadence effect.
Modes: --cadence OUT.json | --run OUT.json [--workers 4] | --splice OUT.json.  Every open() passes encoding="utf-8"."""
import concurrent.futures as cf, copy, hashlib, json, os, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import powerduration_decimation as PDD

SPEC = os.path.join(ROOT, "analyses", "M885_spec.md")
PREMECH = os.path.join(ROOT, "analyses", "M885_premechanism.json")
KEY, LEAF = "warmupCurve", "decimationBracket"
VARIANTS = {"fast": PDD.VARIANTS_FAST, "slow": PDD.VARIANTS_SLOW}
CLASSES = ("urban", "mixed", "mixed_highway", "highway")
GRID = [0.0, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0, 3.0, 4.0, 5.0, 6.0, 8.0]
ESC_SET, ESC_REACHED = 5, 5


HVC_CLASSES = CLASSES + ("highway_blend",)


def hvc_numerics(acc):
    """numerics of the released hvcEngine80C strings, tool-derived from the captured accumulator lists: n, reached % (rounded as in the string and unrounded), p25 / p75 minutes of the reached drives when >= 3 have a time (np.percentile; rounded and unrounded)."""
    out = {}
    for cls in HVC_CLASSES:
        L = (acc.hvc_warm["mixed_highway"] + acc.hvc_warm["highway"]) if cls == "highway_blend" else (acc.hvc_warm.get(cls) or [])
        if not L:
            continue
        n = len(L); reached_n = sum(1 for r, _ in L if r); pct = reached_n / n * 100
        out["hvc|%s|n" % cls] = n; out["hvc|%s|reached" % cls] = reached_n
        out["hvc|%s|reachedPct" % cls] = int(float("%.0f" % pct)); out["hvc|%s|unrounded|reachedPct" % cls] = pct
        times = [m for r, m in L if r and m is not None]
        if len(times) >= 3:
            lo, hi = np.percentile(times, [25, 75])
            out["hvc|%s|p25Min" % cls] = int(float("%.0f" % lo)); out["hvc|%s|p75Min" % cls] = int(float("%.0f" % hi))
            out["hvc|%s|unrounded|p25Min" % cls] = float(lo); out["hvc|%s|unrounded|p75Min" % cls] = float(hi)
    return out


def flatten(wc, hvc_nums):
    nums, strs = dict(hvc_nums), {}
    for cls in CLASSES:
        c = (wc.get("classes") or {}).get(cls)
        if not c:
            strs["present|wc|%s" % cls] = "False"; continue
        strs["present|wc|%s" % cls] = "True"
        nums["wc|%s|nDrives" % cls] = c["nDrives"]
        strs["present|wc|%s|crossKm" % cls] = str(c.get("crossKm") is not None)
        if c.get("crossKm") is not None:
            nums["wc|%s|crossKm" % cls] = c["crossKm"]
        have = {pt["km"]: pt for pt in c["points"]}
        for g in GRID:
            strs["present|wc|%s|km%g" % (cls, g)] = str(g in have)
            if g in have:
                for k in ("med", "p25", "p75", "n"):
                    nums["wc|%s|km%g|%s" % (cls, g, k)] = have[g][k]
    return nums, strs


def _cnt(xs):
    o = {}
    for x in xs:
        o[str(x)] = o.get(str(x), 0) + 1
    return o


def kind_of(path):
    last = path.split("|")[-1]
    if "|unrounded|" in path:
        return "other"
    if last in ("nDrives", "n", "reached"):
        return "supportOnly"
    if last in ("med", "p25", "p75"):
        return "temperature"
    if last == "crossKm":
        return "km"
    if last == "reachedPct":
        return "pct"
    if last in ("p25Min", "p75Min"):
        return "minutes"
    return "other"


def _resolved_cols(df):
    import compute_summary_arrays as C
    d, _ = C._apply_speed_priority(df)
    return d.rename(columns={k: v for k, v in C.RAW_MAP.items() if k in d.columns})


def rowlevel(C, fr):
    """row-level coolant facts of a frame (spec 3(d)): any gated (-40..150, after a forward fill of 15 rows) coolant row >= 80 C and the time in seconds from the first logged row of the first such row."""
    col = next((k for k, v in C.RAW_MAP.items() if v == "T_coolant" and k in fr.columns), None)
    if col is None or "time" not in fr.columns:
        return None
    s = pd.to_numeric(fr[col], errors="coerce").ffill(limit=15); s = s.where((s >= -40) & (s <= 150))
    tt = C._ft(fr["time"], mixed=True)
    idx = np.flatnonzero((s >= 80).to_numpy())
    return (bool(len(idx)), float((tt.iloc[idx[0]] - tt.iloc[0]).total_seconds()) if len(idx) else None)


def nowc_reason(C, df):
    """why a drive does not enter warm_curve (mimics the released steps: rename, row ffill 15 + gate -40..150, 1 s mean, grid ffill 15): none valid / first valid > 50 C / fewer than 3 valid grid seconds from the anchor"""
    d, _ = C._apply_speed_priority(df)
    d = d.rename(columns={k: v for k, v in C.RAW_MAP.items() if k in d.columns})
    if "time" not in d or "T_coolant" not in d.columns:
        return "noCoolantOrTime"
    t = C._ft(d["time"], mixed=True)
    s = pd.to_numeric(d["T_coolant"], errors="coerce").ffill(limit=15); s = s.where((s >= -40) & (s <= 150))
    g = pd.DataFrame({"t": t, "c": s.values}).dropna(subset=["t"]).set_index("t")
    hz = g.resample("1s").mean().ffill(limit=15)["c"].to_numpy()
    v = ~np.isnan(hz)
    if not v.any():
        return "noValidCoolant"
    i0 = int(np.argmax(v))
    if hz[i0] > 50.0:
        return "firstValidAbove50C"
    return "fewerThan3ValidGridSeconds" if v[i0:].sum() < 3 else "other"


class _AddFailure(BaseException):
    """raised by the wrapper: category_B swallows Exception from the loader, never BaseException"""


def _variant(a):
    files, f, p, tag, force = a[:5]
    import compute_summary_arrays as C
    import drive_raw_cache as drc
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    fs = set(files); ff = 1 if force else f
    fl0 = drc.make_frame_loader()
    hits, rowfacts, nadd = {}, {}, {"n": 0}
    def fl(fn):
        fr = fl0(fn)
        if fr is None or not (force or (ff > 1 and fn in fs)):
            return fr
        h0 = int(pd.util.hash_pandas_object(fr, index=True).sum())
        th = PDD.thin_frame(fr, ff, p)
        if "time" in fr.columns and not th["time"].equals(fr["time"]):
            raise SystemExit("STOP: thin_frame changed the time column of %s" % fn)
        if len(th) != len(fr):
            raise SystemExit("STOP: row count changed for %s" % fn)
        if int(pd.util.hash_pandas_object(fr, index=True).sum()) != h0:
            raise SystemExit("STOP: the cached frame of %s was mutated by the wrapper" % fn)
        hits[fn] = hits.get(fn, 0) + 1
        rowfacts[fn] = [rowlevel(C, fr), rowlevel(C, th)]
        return th
    orig_add, orig_fin = C._RawAccum.add, C._RawAccum.finalize
    cap, per = {}, {}
    def add(self, df, dist_km, cond_class=None, file_label=None, fn=None):
        nadd["n"] += 1
        nw = {k: len(v) for k, v in self.warm_curve.items()}; nh = {k: len(v) for k, v in self.hvc_warm.items()}
        _, fb = C._apply_speed_priority(df)
        r = orig_add(self, df, dist_km, cond_class, file_label, fn)
        rec = {"speedFallback": bool(fb)}
        for k in self.warm_curve:
            if len(self.warm_curve[k]) > nw[k]:
                rec["wc"] = [k, [None if (x != x) else float(x) for x in self.warm_curve[k][-1]]]
        for k in self.hvc_warm:
            if len(self.hvc_warm[k]) > nh[k]:
                rr, mm = self.hvc_warm[k][-1]; rec["hvc"] = [k, bool(rr), None if mm is None else float(mm)]
        if "wc" not in rec and "T_coolant" in {v for k, v in C.RAW_MAP.items() if k in df.columns}:
            rec["noWcReason"] = nowc_reason(C, df)
        per[fn] = rec
        return r
    def fin(self):
        cap["acc"] = self
        return orig_fin(self)
    t0 = time.time()
    C._RawAccum.add, C._RawAccum.finalize = add, fin
    try:
        out = C.category_B(dm, None, frame_loader=fl)
    finally:
        C._RawAccum.add, C._RawAccum.finalize = orig_add, orig_fin
    restored = (C._RawAccum.add is orig_add and C._RawAccum.finalize is orig_fin)
    # the captured per-drive rows, concatenated in call order, equal the accumulator lists
    for cls in CLASSES:
        cap_wc = [r_["wc"][1] for r_ in per.values() if "wc" in r_ and r_["wc"][0] == cls]
        acc_wc = [[None if (x != x) else float(x) for x in row] for row in cap["acc"].warm_curve[cls]]
        cap_h = [tuple(r_["hvc"][1:]) for r_ in per.values() if "hvc" in r_ and r_["hvc"][0] == cls]
        acc_h = [(bool(r_), None if m_ is None else float(m_)) for r_, m_ in cap["acc"].hvc_warm[cls]]
        if cap_wc != acc_wc or cap_h != acc_h:
            raise SystemExit("STOP: captured per-drive rows differ from the accumulator lists for class %s" % cls)
    nums, strs = flatten(out["warmupCurve"], hvc_numerics(cap["acc"]))
    # restore check in the SAME worker: an unthinned category_B run after the thinned run equals the stored blocks
    again = C.category_B(dm, None, frame_loader=fl0)
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    restored = restored and json.dumps(again["warmupCurve"], sort_keys=True, default=float) == json.dumps({k: v for k, v in A["warmupCurve"].items() if k != LEAF}, sort_keys=True, default=float)
    return {"tag": tag, "f": f, "p": p, "nums": nums, "strs": strs, "wc": out["warmupCurve"], "hvcStr": out["hvcEngine80C"], "per": per, "hits": len(hits), "nAdd": nadd["n"], "rowfacts": rowfacts, "restoreOk": bool(restored), "seconds": round(time.time() - t0)}


def _bracket(per, native):
    byf = {}
    for (f, p), v in per.items():
        if isinstance(v, (int, float)) and isinstance(native, (int, float)):
            byf.setdefault(f, []).append(abs(native - v))
    return None if not byf else float(max(np.mean(x) for x in byf.values()))


def _fingerprints():
    import drive_raw_cache as drc
    def fp(d):
        if not d or not os.path.isdir(d):
            return None
        h = hashlib.sha256()
        for n in sorted(os.listdir(d)):
            s = os.stat(os.path.join(d, n)); h.update(("%s|%d|%d\n" % (n, s.st_size, s.st_mtime_ns)).encode("utf-8"))
        return h.hexdigest()
    return {"masterMd5": hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest(), "rawDir": fp(os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw")), "cacheDir": fp(drc.CACHE_DIR),
            "configSha256": hashlib.sha256(open("summary_config.json", "rb").read()).hexdigest()}


def cadence(out_path):
    """pre-registered measurement (spec section 5): per stratum the inter-sample interval and value resolution of the coolant channel and the speed channel as resolved by _apply_speed_priority, the retained spacing at f = 1, 2, 3, the phase-0 exemption list and the cached-frame vs raw non-missing check."""
    import compute_summary_arrays as C
    import drive_raw_cache as drc
    import heatsoak_delta_decimation as HDD
    fl = drc.make_frame_loader()
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    cr = pd.read_csv("cadence_regime.csv", keep_default_na=False)
    reg = {r["file"]: (r["regime"] or None) for r in cr.to_dict("records")}
    paths = HDD._raw_paths(list(dm["file"])); inv = {v: k for k, v in paths.items()}
    acc, res_acc, exempt, nocool, mism, anchor_multi, vcm_near = {}, {}, [], [], [], [], []
    for fn in dm["file"]:
        fr = fl(fn)
        if fr is None or "time" not in fr.columns:
            continue
        s = reg.get(fn) if reg.get(fn) in ("fast", "slow") else "unknown"
        vcol = "[VCM] Vehicle Speed (km/h)"
        if vcol in fr.columns:
            nv = int(pd.to_numeric(fr[vcol], errors="coerce").notna().sum())
            if 20 <= nv < 60:
                vcm_near.append(fn)                                              # _apply_speed_priority switches on a VCM non-null count >= 20 counted on the (thinned) frame
        d = _resolved_cols(fr)
        t = C._ft(d["time"], mixed=True)
        ts_all = t.to_numpy().astype("datetime64[ns]").astype("int64") / 1e9
        for nm, c in (("coolant", "T_coolant"), ("speed", "speed")):
            if c not in d.columns:
                if nm == "coolant":
                    nocool.append(fn)
                continue
            v = pd.to_numeric(d[c], errors="coerce"); ok = v.notna().to_numpy() & ~pd.isna(t).to_numpy()
            ts = ts_all[ok]; a = acc.setdefault((s, nm), {1: [], 2: [], 3: []})
            for f in (1, 2, 3):
                for ph in range(f):
                    kept = ts[ph::f]
                    if len(kept) > 1:
                        a[f].append(np.diff(kept))
            u = np.unique(v[ok].to_numpy(float)); u = u[np.isfinite(u)]
            if len(u) > 1:
                res_acc.setdefault((s, nm), []).append(float(np.min(np.diff(u))))
            if nm == "coolant":
                first = v.dropna()
                if len(first) and not (-40 <= first.iloc[0] <= 150):
                    exempt.append(fn)
                elif len(first):
                    sec = np.floor(ts_all[ok])                                  # the first valid grid second holds a MEAN of its rows: >= 2 coolant cells in it can flip the 50 C qualification either way at p = 0
                    if int((sec == sec[0]).sum()) >= 2:
                        exempt.append(fn)
                        anchor_multi.append(fn)
        # cached frame vs raw non-missing counts (coolant raw column and speed raw column of the cached frame vs the raw file)
        pth = inv.get(fn)
        if pth:
            for rawcol in [k for k, v in C.RAW_MAP.items() if v in ("T_coolant",)] + [c for c in ("[VCM] Vehicle Speed (km/h)",)]:
                if rawcol in fr.columns:
                    raw = pd.read_csv(pth, usecols=lambda c, rc=rawcol: c == rc, low_memory=False)
                    if rawcol in raw.columns and int(pd.to_numeric(fr[rawcol], errors="coerce").notna().sum()) != int(pd.to_numeric(raw[rawcol], errors="coerce").notna().sum()):
                        mism.append((fn, rawcol))
    out = {}
    for (s, nm), a in acc.items():
        for f, lst in a.items():
            g = np.concatenate(lst) if lst else np.array([])
            out.setdefault(s, {}).setdefault(nm, {})["f%d" % f] = {"nGaps": int(len(g)), "medianS": float(np.median(g)) if len(g) else None, "p90S": float(np.percentile(g, 90)) if len(g) else None}
        rs = res_acc.get((s, nm))
        out[s][nm]["valueResolutionMedianOfMinStep"] = float(np.median(rs)) if rs else None
    json.dump({"note": "per stratum: inter-sample interval of kept samples (all phases pooled) and the median over drives of the smallest value step of the coolant (T_coolant) and speed (after _apply_speed_priority) channels of the cached frame; phase0Exempt = drives whose first non-missing coolant cell is outside -40..150 (the anchor rule of spec 3(a) is not asserted for them); noCoolant = drives without the channel; frameVsRawMismatch = cached frame non-missing count differs from the raw file", "strata": out,
               "phase0Exempt": sorted(set(exempt)), "anchorSecondHasMultipleCells": sorted(anchor_multi), "speedPriorityNearThreshold20to59": sorted(vcm_near), "noCoolant": sorted(nocool), "frameVsRawMismatch": mism[:20], "nFrameVsRawMismatch": len(mism)}, open(out_path, "w", encoding="utf-8"), indent=1)
    print(json.dumps({"exempt": len(exempt), "noCoolant": len(nocool), "mismatch": len(mism)})); return 0


def run(out_path, workers=4):
    t0 = time.time()
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    cr = pd.read_csv("cadence_regime.csv", keep_default_na=False)
    reg = {r["file"]: (r["regime"] or None) for r in cr.to_dict("records")}
    st = {"fast": [], "slow": [], "unknown": []}
    for fn in dm["file"]:
        st[reg.get(fn) if reg.get(fn) in ("fast", "slow") else "unknown"].append(fn)
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    pm = json.load(open(PREMECH, encoding="utf-8"))
    if pm.get("nFrameVsRawMismatch"):
        raise SystemExit("STOP: cached frame vs raw non-missing mismatch for %s" % pm["frameVsRawMismatch"][:4])
    exempt = set(pm["phase0Exempt"]) | set(pm["noCoolant"])
    fp_before = _fingerprints()
    jobs = [([], 1, 0, "native", False), (list(dm["file"]), 1, 0, "wrapped_1", True)] + [(st[s], f, p, "%s_%d_%d" % (s, f, p), False) for s in ("fast", "slow") for f, p in VARIANTS[s]]
    res = []
    with cf.ProcessPoolExecutor(max_workers=workers) as ex:
        for k, r in enumerate(ex.map(_variant, jobs, chunksize=1), 1):
            res.append(r); print(k, "of", len(jobs), round(time.time() - t0), "s", r["tag"], r["seconds"], flush=True)
    fp_after = _fingerprints()
    get = lambda tag: next(r for r in res if r["tag"] == tag)
    nat, w1 = get("native"), get("wrapped_1")
    stored_wc = {k: v for k, v in A[KEY].items() if k != LEAF}
    g2a_wc = json.dumps(nat["wc"], sort_keys=True, default=float) == json.dumps(stored_wc, sort_keys=True, default=float)
    g2a_hvc = json.dumps(nat["hvcStr"], sort_keys=True) == json.dumps(A["hvcEngine80C"], sort_keys=True)
    g1 = [k for k in nat["nums"] if nat["nums"][k] != w1["nums"].get(k)] + ([] if json.dumps(nat["per"], sort_keys=True) == json.dumps(w1["per"], sort_keys=True) else ["perDrive"]) + ([] if nat["hvcStr"] == w1["hvcStr"] else ["hvcStrings"])
    if any(r["nAdd"] != nat["nAdd"] for r in res):
        raise SystemExit("STOP: the number of add calls differs from native: %s" % {r["tag"]: r["nAdd"] for r in res})
    gates = {"G2a": {"passed": bool(g2a_wc and g2a_hvc), "warmupCurveEqualsStored": g2a_wc, "hvcEngine80CEqualsStored": g2a_hvc}, "G1": {"passed": not g1, "misses": g1[:6]},
             "controls": {"passed": fp_before == fp_after, "before": fp_before, "after": fp_after}, "restoreInWorkers": {r["tag"]: r["restoreOk"] for r in res},
             "hitAccounting": {r["tag"]: {"thinCalls": r["hits"], "addCalls": r["nAdd"]} for r in res}, "phase0Exempt": len(exempt), "frameVsRawMismatch": pm.get("nFrameVsRawMismatch", 0)}
    out = {"milestone": "M885", "block": "warmupCurve + hvcEngine80C", "specSha256": hashlib.sha256(open(SPEC, "rb").read()).hexdigest(), "masterMd5": fp_after["masterMd5"], "premechanismSha256": hashlib.sha256(open(PREMECH, "rb").read()).hexdigest(),
           "nativeLeafSha256": hashlib.sha256(json.dumps(nat["nums"], sort_keys=True).encode("utf-8")).hexdigest(),
           "scriptSha256": {fn: hashlib.sha256(open(os.path.join(ROOT, "tools", fn), "rb").read()).hexdigest()[:16] for fn in ("warmup_curve_decimation.py", "powerduration_decimation.py")},
           "population": {k: len(v) for k, v in st.items()}, "strata": {}}
    escalate = []
    for s in ("fast", "slow"):
        sset = set(st[s]); vs = {(f, p): get("%s_%d_%d" % (s, f, p)) for f, p in VARIANTS[s]}
        leaves = {}
        for k, v in nat["nums"].items():
            per = {fp: vs[fp]["nums"].get(k) for fp in vs}
            kd = kind_of(k)
            c = {"native": v, "kind": kd, "perVariant": {"%d,%d" % fp: per[fp] for fp in vs}, "b": _bracket(per, v)}
            chg = [per[fp] - v for fp in vs if isinstance(per[fp], (int, float))]
            c["signedMeanChange"] = float(np.mean(chg)) if chg else None
            if c["b"] is None or kd in ("supportOnly", "other"):
                c["flag"] = None
            elif kd in ("temperature", "minutes"):
                c["flag"] = bool(c["b"] >= 0.5)
            elif kd == "km":
                c["flag"] = bool(c["b"] >= 0.25)
            else:
                c["flag"] = bool(c["b"] > 1.0)                       # reachedPct: percentage points
            leaves[k] = c
            if k.endswith("crossKm"):
                for fp in vs:
                    if per[fp] != v:
                        escalate.append({"stratum": s, "leaf": k, "variant": "%d,%d" % fp, "reason": "class crossKm changes (the displayed crossing)"})
        flips = {k: {"%d,%d" % fp: vs[fp]["strs"].get(k) for fp in vs} for k, v in nat["strs"].items() if any(vs[fp]["strs"].get(k) != v for fp in vs)}
        for k, v in flips.items():
            escalate.append({"stratum": s, "leaf": k, "reason": "presence / support status change", "variants": v})
        natper = nat["per"]; diag = {}; natreason = nat.get("nowcReason", {})
        for fp, r in vs.items():
            enter = leave = flipF = flipT = later = earlier = spdflip = 0; viol = []; enterL, leaveL = [], []
            for fn, (rn, rt) in r["rowfacts"].items():
                if rt and rt[0] and not (rn and rn[0]):
                    viol.append((fn, "thinned has a gated row >= 80 C, native has none"))
                if rt and rt[0] and rn and rn[0] and rt[1] is not None and rn[1] is not None and rt[1] < rn[1] - 1e-9:
                    viol.append((fn, "thinned first row >= 80 C earlier than native"))
            for fn in sset:
                a_, b_ = natper.get(fn, {}), r["per"].get(fn, {})
                if a_.get("speedFallback") != b_.get("speedFallback"):
                    spdflip += 1
                if ("wc" in a_) != ("wc" in b_):
                    if "wc" in b_:
                        enter += 1; enterL.append([fn, a_.get("noWcReason")])
                    else:
                        leave += 1; leaveL.append([fn, b_.get("noWcReason")])
                    if fp[1] == 0 and fn not in exempt:
                        raise SystemExit("STOP: cold-start qualification changed at phase 0 for non-exempt %s" % fn)
                ha, hb = a_.get("hvc"), b_.get("hvc")
                if ha and hb:
                    if ha[1] and not hb[1]:
                        flipF += 1
                    if (not ha[1]) and hb[1]:
                        flipT += 1                                   # grid level: possible both ways (bin means of forward-filled rows); no direction stated
                    if ha[1] and hb[1] and ha[2] is not None and hb[2] is not None:
                        if hb[2] < ha[2] - 1e-9:
                            earlier += 1
                        elif hb[2] > ha[2] + 1e-9:
                            later += 1
                if ("wc" in a_) and ("wc" in b_) and fp[1] == 0 and fn not in exempt:
                    pass
            if viol:
                raise SystemExit("STOP: row-level fact violated: %s" % viol[:4])
            for cls in CLASSES:
                ncls = nat["nums"].get("wc|%s|nDrives" % cls); vcls = r["nums"].get("wc|%s|nDrives" % cls)
                if ncls is not None and vcls is not None and abs(vcls - ncls) > ESC_SET:
                    escalate.append({"stratum": s, "leaf": "wc|%s|nDrives" % cls, "variant": "%d,%d" % fp, "reason": "cold-start set changes by more than 5 drives"})
                nr, vr = nat["nums"].get("hvc|%s|reached" % cls), r["nums"].get("hvc|%s|reached" % cls)
                if nr is not None and vr is not None and abs(vr - nr) > ESC_REACHED:
                    escalate.append({"stratum": s, "leaf": "hvc|%s|reached" % cls, "variant": "%d,%d" % fp, "reason": "reached-80C count changes by more than 5 drives"})
            diag["%d,%d" % fp] = {"enteredWarmCurve": enter, "leftWarmCurve": leave, "reachedTrueToFalse": flipF, "reachedFalseToTrue": flipT, "minutesLater": later, "minutesEarlier": earlier, "speedChannelFlips": spdflip, "hits": r["hits"], "restoreOk": r["restoreOk"], "enteredReasonCounts": _cnt([x[1] for x in enterL]), "leftReasonCounts": _cnt([x[1] for x in leaveL]), "enteredDrives": sorted(x[0] for x in enterL), "leftDrives": sorted(x[0] for x in leaveL)}
        out["strata"][s] = {"nDrives": len(st[s]), "leaves": leaves, "statusFlips": flips, "diagnostics": diag, "flagged": [k for k, c in leaves.items() if c.get("flag")]}
    out["gates"] = gates; out["escalate"] = escalate; out["timing"] = {"seconds": round(time.time() - t0)}
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1, default=float)
    ok = gates["G1"]["passed"] and gates["G2a"]["passed"] and gates["controls"]["passed"] and all(gates["restoreInWorkers"].values())
    print("wrote", out_path, json.dumps({"G1": gates["G1"]["passed"], "G2a": gates["G2a"]["passed"], "controls": gates["controls"]["passed"], "restore": all(gates["restoreInWorkers"].values()), "nEscalate": len(escalate)}))
    return 0 if ok else 3


def leaf_from(res):
    out = {"_provenance": "GENERATED by tools/warmup_curve_decimation.py (M885, spec analyses/M885_spec.md). Do not hand-edit. A decimation resolution bracket on data already seen: the released category_B accumulator run on cached frames thinned for one cadence stratum; never applied to a displayed value, never a correction, never a cadence effect.",
           "covers": ["warmupCurve", "hvcEngine80C"],
           "wording": "decimation resolution bracket (thinned), partial bracket on logged engine-coolant and speed, descriptive: the class and the distance come from the master, the thresholds (50 C cold start, 80 C, grid, minimum n) are fixed; distance from the anchor is integrated logged speed (estimated), never a measured distance; coolant is logged at 1 C resolution, so a zero bracket is zero at the logged 1 C resolution, not invariance; the hvcEngine80C numerics are tool-derived from the accumulator lists (the released strings are compared for equality only)",
           "definition": "b = max over f of the mean over phases of |S(native) - S(f, phase)|; fast f = 2, 3 (all phases), slow f = 2; the cached frames of one stratum are thinned (every column), all others stay native",
           "gates": res["gates"], "population": res["population"], "strata": {}, "escalate": {"status": "escalated; Director M885: payload-only, not displayed", "items": res["escalate"], "note": "crossKm values are listed per variant and never averaged; the urban native median at km 5 is exactly 80.0 C at the 1 C logged resolution, so the urban crossing sits on the threshold and a 1 C change moves it a whole grid step (1 km at km 4-6, 2 km at km 6-8); mixed is a thin class (16 drives); at phase > 0 the bracket mixes changes in which drives qualify with changes in the curves; 'minutes later, none earlier' is observed, not pre-registered"},
           "basis": {"masterMd5": res["masterMd5"], "analyzerSha256": hashlib.sha256(open(os.path.join(ROOT, "compute_summary_arrays.py"), "rb").read()).hexdigest(), "specSha256": res["specSha256"], "erratumSha256": hashlib.sha256(open(os.path.join(ROOT, "analyses", "M885_erratum.md"), "rb").read()).hexdigest(), "nativeLeafSha256": res["nativeLeafSha256"], "premechanismSha256": res["premechanismSha256"]},
           "provenance": {"masterMd5": res["masterMd5"], "specSha256": res["specSha256"], "scriptSha256": res["scriptSha256"], "timing": res["timing"]},
           "displayStatus": "not displayed in this milestone (a later step after a rendered-text check and a second blind audit)"}
    for s, v in res["strata"].items():
        L = {}
        for k, c in v["leaves"].items():
            c = dict(c)
            if c.get("b") is not None:
                c["b"] = round(c["b"], 6)
            L[k] = c
        out["strata"][s] = {"nDrives": v["nDrives"], "leaves": L, "statusFlips": v["statusFlips"], "diagnostics": v["diagnostics"], "flagged": v["flagged"]}
    return out


def splice(result_path):
    res = json.load(open(result_path, encoding="utf-8"))
    g = res["gates"]
    if not (g["G1"]["passed"] and g["G2a"]["passed"] and g["controls"]["passed"] and all(g["restoreInWorkers"].values())):
        raise SystemExit("STOP: a gate of the result failed")
    if res["masterMd5"] != hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest():
        raise SystemExit("STOP: the result is not keyed to the current master MD5")
    if res["specSha256"] != hashlib.sha256(open(SPEC, "rb").read()).hexdigest():
        raise SystemExit("STOP: the result was built under a different spec text")
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    if not isinstance(A.get(KEY), dict):
        raise SystemExit("STOP: the parent block warmupCurve is not a dict")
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
