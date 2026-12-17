#!/usr/bin/env python3
"""M886 (analyses/M886_spec.md, N-11 family 7 part 4c): decimation resolution bracket b for the fuel warm-up block `fuelWarmup`.
The released tools/fuel_analytics2.py source is executed from its own text with exactly ONE inserted capture statement (before the --no-write return) and main() is run; the module name `pd` in fuel_analytics2 and recon_engine is replaced by a shim whose
read_csv(path, usecols=...) thins (tools/powerduration_decimation.thin_frame, every non-GPS column, non-missing samples numbered k per column, kept iff k mod f = p, all rows kept, time untouched) the raw file of a drive in the thinned stratum and counts the hit.
A PARTIAL bracket. b = max over f of the mean over phases of |S(native) - S(f, phase)|; fast F={2,3}, slow F={2}. Intervals are not bracketed. Never a correction, never a cadence effect.
Modes: --cadence OUT.json | --run OUT.json [--workers 4] | --splice OUT.json.  Every open() passes encoding="utf-8"."""
import concurrent.futures as cf, copy, hashlib, json, os, sys, time, types
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
os.environ.setdefault("XT_RAW_DIR", os.path.join(ROOT, "raw"))
import numpy as np, pandas as pd
import powerduration_decimation as PDD

SPEC = os.path.join(ROOT, "analyses", "M886_spec.md")
PREMECH = os.path.join(ROOT, "analyses", "M886_premechanism.json")
ERRATUM = os.path.join(ROOT, "analyses", "M886_erratum.md")
SRC = os.path.join(ROOT, "tools", "fuel_analytics2.py")
KEY, LEAF = "fuelWarmup", "decimationBracket"
VARIANTS = {"fast": PDD.VARIANTS_FAST, "slow": PDD.VARIANTS_SLOW}
ANCHOR = "    if nowrite:\n        return\n"
INSERT = "    if nowrite:\n        _CAPTURE.update(fuelStates=out3, fuelWarmup=out2)\n        return\n"
EST_L, EST_IV = 0.005, 0.5


def kind_of(path):
    last = path.split("|")[-1]
    if last == "est":
        return "litresPerHundredKm" if "|iv|" in path else "litres"
    return "supportOnly"


def tier_of(k, strs):
    """native support tier of the point / interval a leaf belongs to (spec R7): pointwise CI / points only / no trips / top-level"""
    if not k.startswith("g|"):
        return "top"
    base = k.rsplit("|", 1)[0]
    s = strs.get(base + "|status")
    return s.split("|")[0] if s else "unknown"


def flatten(w):
    nums, strs = {}, {}
    for k in ("nAnalysis", "nCurves"):
        nums["top|%s" % k] = w[k]
    for k, v in w["excluded"].items():
        nums["top|excluded|%s" % k] = v
    for b, d in w["constantPopulationCounts"].items():
        for k, v in d.items():
            nums["top|pop|%s|%s" % (b, k)] = v
    for ax, d in w["censoring"].items():
        for k, v in d.items():
            nums["top|censor|%s|%s" % (ax, k)] = v
    for gname, g in w["groups"].items():
        nums["g|%s|nTrips" % gname] = g["nTrips"]; nums["g|%s|nDays" % gname] = g["nDays"]
        for sname, s in g["sets"].items():
            for key, pts in s.items():
                for pt in pts:
                    base = "g|%s|%s|%s|%g" % (gname, sname, key, pt["pos"])
                    strs[base + "|status"] = "%s|ci=%s" % (pt.get("support"), pt.get("ci95") is not None)
                    nums[base + "|n"] = pt["n"]; nums[base + "|days"] = pt.get("days", 0)
                    if pt.get("est") is not None:
                        nums[base + "|est"] = pt["est"]
        for iv in g["intervalConsumption"]:
            base = "g|%s|iv|%g" % (gname, iv["fromKm"])
            strs[base + "|status"] = "%s|ci=%s" % (iv.get("support"), iv.get("ci95") is not None)
            nums[base + "|n"] = iv["n"]; nums[base + "|days"] = iv.get("days", 0)
            if iv.get("est") is not None:
                nums[base + "|est"] = iv["est"]
    return nums, strs


class _Shim:
    """stands in for `pd` inside fuel_analytics2 and recon_engine: a raw channel read (usecols given) of a file of the tested stratum is thinned and counted; every other read is pandas' (pass-through usecols reads are counted separately)."""
    def __init__(self, paths, f, p):
        self.paths, self.f, self.p, self.hits, self.passthrough = set(os.path.normcase(os.path.abspath(x)) for x in paths), f, p, {}, 0
    def __getattr__(self, name):
        return getattr(pd, name)
    def read_csv(self, path, *a, **k):
        df = pd.read_csv(path, *a, **k)
        key = os.path.normcase(os.path.abspath(str(path)))
        if self.f > 1 and "usecols" in k and key in self.paths:
            th = PDD.thin_frame(df, self.f, self.p)
            if "time" in df.columns and not th["time"].equals(df["time"]):
                raise SystemExit("STOP: thin_frame changed the time column of %s" % path)
            if len(th) != len(df):
                raise SystemExit("STOP: row count changed for %s" % path)
            self.hits[key] = self.hits.get(key, 0) + 1
            return th
        if "usecols" in k:
            self.passthrough += 1
        return df


def _attempted(files):
    """stratum trips attempted by main(): non-reset trips of fuelAnalytics present in raw/ (spec R1); returns {file name in raw: master file}"""
    import fuel_analytics as fa
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    ok_ids = {x["id"] for x in A.get("fuelAnalytics", {}).get("trips", []) if not x["reset"]}
    names = {fa.key_digits(n): n for n in os.listdir("raw") if fa.key_digits(n)}
    out = {}
    for fn in files:
        k = fa.key_digits(fn)
        if k in ok_ids and k in names:
            out[names[k]] = fn
    return out


def _run_main(shim, rec=None):
    """exec the released source (compiled with its real path) with the one capture statement; patches pd in the exec namespace and in recon_engine; wraps RE.load_drive and load_trip to RECORD (restored in finally)"""
    src = open(SRC, encoding="utf-8").read()
    if src.count(ANCHOR) != 1:
        raise SystemExit("STOP: the capture anchor does not match exactly once")
    mod = types.ModuleType("fa2_patched"); mod.__file__ = SRC; mod._CAPTURE = {}
    exec(compile(src.replace(ANCHOR, INSERT), SRC, "exec"), mod.__dict__)
    import recon_engine as RE
    orig_pd, orig_repd, orig_ld, orig_lt = mod.pd, RE.pd, RE.load_drive, mod.load_trip
    saved = sys.argv
    if shim is not None:
        mod.pd, RE.pd = shim, shim
    if rec is not None:
        def ld(f, off, *a, **k):
            g = orig_ld(f, off, *a, **k)
            if g is None:
                rec["ld_none"].add(f)
            return g
        def lt(raw, off, *a, **k):
            T = orig_lt(raw, off, *a, **k)
            if T is None:
                rec["lt_none"].add(raw)
            else:
                g = T["g"]
                rec["traces"][raw] = {"t": g["t"].values.astype("datetime64[ns]").astype("int64"),
                                      "nan": {c: np.isnan(g[c].values.astype(float)) for c in ("rpm", "coolant", "oil", "spd")},
                                      "sumcap": float(np.minimum(T["rawDt"], 5.0).sum()), "spdSrc": T["spdSrc"]}
            return T
        RE.load_drive, mod.load_trip = ld, lt
    sys.argv = ["x", "--no-write"]
    try:
        import io, contextlib
        with contextlib.redirect_stdout(io.StringIO()):
            mod.main()
    finally:
        mod.pd, RE.pd, RE.load_drive, mod.load_trip = orig_pd, orig_repd, orig_ld, orig_lt
        sys.argv = saved
    w = json.loads(json.dumps(mod._CAPTURE["fuelWarmup"], default=float))
    spd = {r["id"]: r["spdSrc"] for r in mod._CAPTURE["fuelStates"]["tripRows"]}
    return w, hashlib.sha256(src.encode("utf-8")).hexdigest(), spd


def _variant(a):
    files, f, p, tag, force = a[:5]
    ff = 1 if force else f
    t0 = time.time()
    att = _attempted(files)
    rawdir = os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw")
    shim = _Shim([os.path.join(rawdir, n) for n in att], ff, p) if (force or ff > 1) else None
    rec = {"ld_none": set(), "lt_none": set(), "traces": {}}
    w, srcsha, spd = _run_main(shim, rec)
    nums, strs = flatten(w)
    hits = dict(shim.hits) if shim is not None else {}
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    again, _, _ = _run_main(None)                            # restore check in the SAME worker: an unthinned run equals the stored block
    stored = {k: v for k, v in A[KEY].items() if k != LEAF}
    restored = json.dumps(again, sort_keys=True) == json.dumps(stored, sort_keys=True)
    hitcheck = None
    if shim is not None and ff > 1:
        exp_files = {os.path.normcase(os.path.abspath(os.path.join(rawdir, n))) for n in att}
        exp2 = len(att) - len(rec["ld_none"] & set(att))
        hitcheck = {"attempted": len(att), "filesHit": len(hits), "hitFilesEqualAttempted": set(hits) == exp_files, "hit2": sum(1 for v in hits.values() if v == 2), "expectedHit2": exp2,
                    "allHitsOneOrTwo": all(v in (1, 2) for v in hits.values()), "passthroughUsecolsReads": shim.passthrough}
        hitcheck["ok"] = bool(hitcheck["hitFilesEqualAttempted"] and hitcheck["hit2"] == exp2 and hitcheck["allHitsOneOrTwo"])
    trips = {r["id"]: r for r in w["tripRows"]}
    return {"tag": tag, "f": f, "p": p, "nums": nums, "strs": strs, "w": w, "trips": trips, "spd": spd, "hitcheck": hitcheck, "restoreOk": bool(restored), "srcSha": srcsha,
            "ldNone": sorted(rec["ld_none"]), "ltNone": sorted(rec["lt_none"]), "traces": rec["traces"], "seconds": round(time.time() - t0)}


def check_merge(nat, var, files):
    """spec R5 / R6 STOP-able facts for the stratum files: per drive the sum of min(dt, 5) of the thinned windowed clock <= native; at a surviving flow time a channel NaN natively is NaN after thinning (same speed source only)"""
    bad5, bad6 = [], []
    for raw, a in nat["traces"].items():
        b = var["traces"].get(raw)
        if raw not in files or b is None:
            continue
        if b["sumcap"] > a["sumcap"] + 1e-6:
            bad5.append(raw)
        _, ia, ib = np.intersect1d(a["t"], b["t"], return_indices=True)
        for c in ("rpm", "coolant", "oil", "spd"):
            if c == "spd" and a["spdSrc"] != b["spdSrc"]:
                continue
            if np.any(a["nan"][c][ia] & ~b["nan"][c][ib]):
                bad6.append((raw, c))
    return bad5, bad6


def _bracket(per, native):
    byf = {}
    for (f, p), v in per.items():
        if isinstance(v, (int, float)) and isinstance(native, (int, float)):
            byf.setdefault(f, []).append(abs(native - v))
    return None if not byf else float(max(np.mean(x) for x in byf.values()))


def _fingerprints():
    def fp(d):
        if not d or not os.path.isdir(d):
            return None
        h = hashlib.sha256()
        for n in sorted(os.listdir(d)):
            s = os.stat(os.path.join(d, n)); h.update(("%s|%d|%d\n" % (n, s.st_size, s.st_mtime_ns)).encode("utf-8"))
        return h.hexdigest()
    sha = lambda x: hashlib.sha256(open(x, "rb").read()).hexdigest()
    return {"masterMd5": hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest(), "rawDir": fp(os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw")),
            "seasonalMasterSha256": sha("seasonal_drive_master.csv"), "configSha256": sha("summary_config.json"), "arraysSha256": sha("summary_arrays.json")}


def cadence(out_path):
    """pre-registered measurement (spec section 5): per stratum the native inter-sample interval of the flow series, the fraction of native gaps over 5 s and, at f = 1, 2, 3 (all phases pooled), the same on the kept flow samples"""
    import recon_engine as RE
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    cr = pd.read_csv("cadence_regime.csv", keep_default_na=False)
    reg = {r["file"]: (r["regime"] or None) for r in cr.to_dict("records")}
    import project_paths as PP
    rawlook = PP.assert_raw_lookup(dm["file"])   # M918: stop on any unresolved / ambiguous / non-canonical key (resolve_raw missed 367 of 878)
    acc = {}; n_skip_ch = 0
    for fn in dm["file"]:
        pth = PP.resolve_raw_any(fn)
        s = reg.get(fn) if reg.get(fn) in ("fast", "slow") else "unknown"
        hd = pd.read_csv(pth, nrows=0, encoding="utf-8").columns
        fc = RE.CH["flow"] if RE.CH["flow"] in hd else RE.FLOW_ALIAS
        if fc not in hd:
            n_skip_ch += 1
            continue
        df = pd.read_csv(pth, usecols=lambda c, fc=fc: c in ("time", fc), low_memory=False)
        t = RE._parse_time(df["time"]); v = pd.to_numeric(df[fc], errors="coerce"); ok = v.notna().to_numpy()
        ts = t.to_numpy().astype("datetime64[ns]").astype("int64")[ok] / 1e9
        for f in (1, 2, 3):
            for ph in range(f):
                kept = ts[ph::f]
                if len(kept) > 1:
                    acc.setdefault((s, f), []).append(np.diff(kept))
    out = {}
    for (s, f), lst in acc.items():
        g = np.concatenate(lst)
        out.setdefault(s, {})["f%d" % f] = {"nGaps": int(len(g)), "medianS": float(np.median(g)), "p90S": float(np.percentile(g, 90)), "shareOver5s": float((g > 5.0).mean())}
    json.dump({"note": "per stratum: inter-sample interval of the fuel-flow series (non-missing cells) of the kept samples (all phases pooled) and the share of gaps over the 5 s cap; measured on the stratum drives before any thinned run", "rawLookup": dict(rawlook, nSkippedMissingChannel=n_skip_ch, nExaminedWithChannels=int(len(dm) - n_skip_ch)), "strata": out}, open(out_path, "w", encoding="utf-8"), indent=1)
    print(json.dumps(out)[:400]); return 0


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
    jobs = [([], 1, 0, "native", False), (list(dm["file"]), 1, 0, "wrapped_1", True)] + [(st[s], f, p, "%s_%d_%d" % (s, f, p), False) for s in ("fast", "slow") for f, p in VARIANTS[s]]
    res = []
    with cf.ProcessPoolExecutor(max_workers=workers) as ex:
        for k, r in enumerate(ex.map(_variant, jobs, chunksize=1), 1):
            res.append(r); print(k, "of", len(jobs), round(time.time() - t0), "s", r["tag"], r["seconds"], flush=True)
    fp_after = _fingerprints()
    get = lambda tag: next(r for r in res if r["tag"] == tag)
    nat, w1 = get("native"), get("wrapped_1")
    stored = {k: v for k, v in A[KEY].items() if k != LEAF}
    g2a = json.dumps(nat["w"], sort_keys=True) == json.dumps(stored, sort_keys=True)
    g1 = [k for k in nat["nums"] if nat["nums"][k] != w1["nums"].get(k)] + [k for k in nat["strs"] if nat["strs"][k] != w1["strs"].get(k)]
    hitchecks = {r["tag"]: r["hitcheck"] for r in res if r["hitcheck"] is not None}
    gates = {"G2a": {"passed": bool(g2a)}, "G1": {"passed": not g1, "misses": g1[:6]}, "controls": {"passed": fp_before == fp_after, "before": fp_before, "after": fp_after},
             "restoreInWorkers": {r["tag"]: r["restoreOk"] for r in res}, "hitAccounting": {"passed": all(h["ok"] for h in hitchecks.values()), "perVariant": hitchecks},
             "sourceSha256": nat["srcSha"], "sourceSha256AllWorkersEqual": len({r["srcSha"] for r in res}) == 1}
    out = {"milestone": "M886", "block": "fuelWarmup", "specSha256": hashlib.sha256(open(SPEC, "rb").read()).hexdigest(), "masterMd5": fp_after["masterMd5"],
           "premechanismSha256": hashlib.sha256(open(PREMECH, "rb").read()).hexdigest(),
           "nativeLeafSha256": hashlib.sha256(json.dumps(nat["nums"], sort_keys=True).encode("utf-8")).hexdigest(),
           "scriptSha256": {fn: hashlib.sha256(open(os.path.join(ROOT, "tools", fn), "rb").read()).hexdigest()[:16] for fn in ("fuel_warmup_decimation.py", "powerduration_decimation.py")},
           "population": {k: len(v) for k, v in st.items()}, "strata": {}}
    escalate, stops = [], []
    natc = nat["w"]["nCurves"]
    for s in ("fast", "slow"):
        vs = {(f, p): get("%s_%d_%d" % (s, f, p)) for f, p in VARIANTS[s]}
        att = set(_attempted(st[s]))
        for fp, r in vs.items():                                   # spec 3 STOP-able facts (R5, R6)
            b5, b6 = check_merge(nat, r, att)
            if b5 or b6:
                stops.append({"stratum": s, "variant": "%d,%d" % fp, "sumCapGreaterThanNative": b5[:5], "nanToValue": b6[:5]})
        leaves = {}
        for k, v in nat["nums"].items():
            per = {fp: vs[fp]["nums"].get(k) for fp in vs}
            kd = kind_of(k)
            c = {"native": v, "kind": kd, "tier": tier_of(k, nat["strs"]), "perVariant": {"%d,%d" % fp: per[fp] for fp in vs}, "b": _bracket(per, v)}
            if kd == "litres":
                c["flag"] = bool(c["b"] is not None and c["b"] >= EST_L)
            elif kd == "litresPerHundredKm":
                c["flag"] = bool(c["b"] is not None and c["b"] >= EST_IV)
            else:
                c["flag"] = None
            leaves[k] = c
        gained = {k: {"%d,%d" % fp: vs[fp]["nums"][k] for fp in vs if k in vs[fp]["nums"]} for fp in vs for k in vs[fp]["nums"] if k not in nat["nums"] and k.endswith("|est")}
        lost = {k: [("%d,%d" % fp) for fp in vs if k not in vs[fp]["nums"]] for k in nat["nums"] if k.endswith("|est") and any(k not in vs[fp]["nums"] for fp in vs)}
        sflip = {k: {"%d,%d" % fp: vs[fp]["strs"].get(k) for fp in vs} for k, v in nat["strs"].items() if any(vs[fp]["strs"].get(k) != v for fp in vs)}
        for k in gained:
            escalate.append({"stratum": s, "leaf": k, "reason": "est gained (presence flip)"})
        for k in lost:
            escalate.append({"stratum": s, "leaf": k, "reason": "est lost (presence flip)", "variants": lost[k]})
        for k, vv in sflip.items():
            escalate.append({"stratum": s, "leaf": k, "reason": "support / ci95 presence change", "variants": vv})
        for fp, r in vs.items():
            if natc and abs(r["w"]["nCurves"] - natc) / natc > 0.05:
                escalate.append({"stratum": s, "leaf": "top|nCurves", "variant": "%d,%d" % fp, "reason": "nCurves changes by more than 5 percent"})
            for gname, g in r["w"]["groups"].items():
                if abs(g["nTrips"] - nat["w"]["groups"][gname]["nTrips"]) > 5:
                    escalate.append({"stratum": s, "leaf": "g|%s|nTrips" % gname, "variant": "%d,%d" % fp, "reason": "group nTrips changes by more than 5"})
            for ax, d in nat["w"]["censoring"].items():
                for kk, vv in d.items():
                    if natc and abs(r["w"]["censoring"][ax][kk] - vv) > 0.10 * natc:
                        escalate.append({"stratum": s, "leaf": "top|censor|%s|%s" % (ax, kk), "variant": "%d,%d" % fp, "reason": "censoring count changes by more than 10 percent of the curves"})
        diag = {}
        for fp, r in vs.items():
            enter = leave = 0
            for tid, a_ in nat["trips"].items():
                b_ = r["trips"].get(tid)
                if b_ is None:
                    continue
                if (a_.get("excluded") is None) != (b_.get("excluded") is None):
                    if b_.get("excluded") is None:
                        enter += 1
                    else:
                        leave += 1
            bandchg = sum(1 for tid, a_ in nat["trips"].items() if tid in r["trips"] and a_.get("tempSource") != r["trips"][tid].get("tempSource"))
            tempshift = [abs((r["trips"][tid].get("tempC") or 0) - (a_.get("tempC") or 0)) for tid, a_ in nat["trips"].items() if tid in r["trips"] and a_.get("tempC") is not None and r["trips"][tid].get("tempC") is not None]
            t0shift = [r["trips"][tid]["preT0S"] - a_["preT0S"] for tid, a_ in nat["trips"].items() if tid in r["trips"] and "preT0S" in a_ and "preT0S" in r["trips"][tid]]
            spdsw = sum(1 for tid, v in nat["spd"].items() if tid in r["spd"] and r["spd"][tid] != v)
            diag["%d,%d" % fp] = {"enteredCurves": enter, "leftCurves": leave, "tempSourceChanged": bandchg, "initialTempShiftMedianC": float(np.median(tempshift)) if tempshift else None,
                                  "initialTempShiftP95C": float(np.percentile(tempshift, 95)) if tempshift else None,
                                  "t0ShiftMedianS": float(np.median(t0shift)) if t0shift else None, "t0ShiftP95AbsS": float(np.percentile(np.abs(t0shift), 95)) if t0shift else None,
                                  "speedSourceSwitches": spdsw, "droppedFlowLt10": len([x for x in r["ldNone"] if x in att]), "droppedAfterLoad": len([x for x in r["ltNone"] if x in att]),
                                  "nativeDroppedFlowLt10": len([x for x in nat["ldNone"] if x in att]), "nativeDroppedAfterLoad": len([x for x in nat["ltNone"] if x in att]),
                                  "hitcheck": r["hitcheck"], "restoreOk": r["restoreOk"]}
        out["strata"][s] = {"nDrives": len(st[s]), "leaves": leaves, "estGained": gained, "estLost": lost, "statusFlips": sflip, "diagnostics": diag, "flagged": [k for k, c in leaves.items() if c.get("flag")]}
    out["gates"] = gates; out["escalate"] = escalate; out["stops"] = stops; out["timing"] = {"seconds": round(time.time() - t0)}
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, separators=(",", ":"), default=float)
    ok = gates["G1"]["passed"] and gates["G2a"]["passed"] and gates["controls"]["passed"] and all(gates["restoreInWorkers"].values()) and gates["sourceSha256AllWorkersEqual"] and gates["hitAccounting"]["passed"] and not stops
    print("wrote", out_path, json.dumps({"G1": gates["G1"]["passed"], "G2a": gates["G2a"]["passed"], "controls": gates["controls"]["passed"], "restore": all(gates["restoreInWorkers"].values()), "hits": gates["hitAccounting"]["passed"], "nStops": len(stops), "nEscalate": len(escalate)}))
    return 0 if ok else 3


def summarize(v):
    """compact stratum summary for the leaf (spec R8): the full table stays in the result file"""
    tiers, bykey = {}, {}
    for k, c in v["leaves"].items():
        if c["kind"] in ("litres", "litresPerHundredKm"):
            tr = tiers.setdefault(c["tier"], {"nLeaves": 0, "nFlagged": 0, "maxB": 0.0, "nBZero": 0})
            tr["nLeaves"] += 1; tr["nFlagged"] += 1 if c["flag"] else 0
            tr["maxB"] = max(tr["maxB"], c["b"] or 0.0); tr["nBZero"] += 1 if (c["b"] == 0) else 0
            pre = k.rsplit("|", 1)[0].rsplit("|", 1)[0]
            bk = bykey.setdefault(pre, {"nLeaves": 0, "nFlagged": 0, "maxB": 0.0})
            bk["nLeaves"] += 1; bk["nFlagged"] += 1 if c["flag"] else 0; bk["maxB"] = max(bk["maxB"], c["b"] or 0.0)
    for d in list(tiers.values()) + list(bykey.values()):
        d["maxB"] = round(d["maxB"], 6)
    top = {k: {kk: c[kk] for kk in ("native", "perVariant", "b")} for k, c in v["leaves"].items() if k.startswith("top|")}
    return {"nDrives": v["nDrives"], "topLevel": top, "estLeavesByNativeTier": tiers, "estLeavesByGroupSetKey": bykey,
            "nEstGained": len(v["estGained"]), "estGainedByNativeTier": {"no trips": len(v["estGained"])}, "nEstLost": len(v["estLost"]), "nStatusFlips": len(v["statusFlips"]), "diagnostics": v["diagnostics"], "nFlagged": len(v["flagged"])}


def leaf_from(res, result_path):
    sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
    reasons = {}
    for e in res["escalate"]:
        reasons[e["reason"]] = reasons.get(e["reason"], 0) + 1
    out = {"_provenance": "GENERATED by tools/fuel_warmup_decimation.py (M886, spec analyses/M886_spec.md). Do not hand-edit. A decimation resolution bracket on data already seen: the released fuel_analytics2 main() run on raw reads thinned for one cadence stratum; never applied to a displayed value, never a correction, never a cadence effect.",
           "covers": ["fuelWarmup"],
           "wording": "decimation resolution bracket (thinned), partial bracket on the logged (app-calculated) fuel rate, engine rpm, coolant / oil temperature and speed, descriptive: integrated litres are estimated from the logged rate; cohort, drive type, distance and the temperature-band thresholds are fixed; litres are integrated with the 5 s cap, which acts on the sparser thinned series; intervals (ci95) are not bracketed; a presence flip is reported, never averaged",
           "definition": "b = max over f of the mean over phases of |S(native) - S(f, phase)|; fast f = 2, 3 (all phases), slow f = 2; the raw channel reads of one stratum are thinned (every column), all others stay native",
           "gates": res["gates"], "population": res["population"], "strata": {s: summarize(v) for s, v in res["strata"].items()},
           "escalate": {"status": "escalated; ruled by the Director on 2026-12-10, record analyses/M886_decision.json: payload-only, not displayed, no article use", "nItems": len(res["escalate"]), "byReason": reasons, "first20": res["escalate"][:20]},
           "stops": res["stops"], "fullTable": {"file": os.path.relpath(result_path, ROOT).replace(os.sep, "/"), "sha256": sha(result_path), "flipTablePointers": ["/strata/fast/statusFlips", "/strata/slow/statusFlips", "/strata/fast/estGained", "/strata/slow/estGained", "/escalate"]},
           "basis": {"masterMd5": res["masterMd5"], "analyzerSha256": sha(SRC), "reconEngineSha256": sha(os.path.join(ROOT, "recon_engine.py")), "specSha256": res["specSha256"],
                     "erratumSha256": sha(ERRATUM) if os.path.exists(ERRATUM) else None, "nativeLeafSha256": res["nativeLeafSha256"], "premechanismSha256": res["premechanismSha256"]},
           "provenance": {"masterMd5": res["masterMd5"], "specSha256": res["specSha256"], "scriptSha256": res["scriptSha256"], "timing": res["timing"]},
           "displayStatus": "not displayed; surfacing is an open owner decision (M882 spec 8.12); needs a second blind audit including the censoring counts and the cold interval leaves",
           "wordingNotes": "estimated litres, integrated from the logged, app-calculated rate; censoring shifts come from the fixed 5 s gap rule acting on a sparser series, not an error; t0 shift is thinned minus native; 0.005 L and 0.5 L/100 km are reporting conventions, not significance thresholds"}
    return out


def splice(result_path):
    res = json.load(open(result_path, encoding="utf-8"))
    g = res["gates"]
    if not (g["G1"]["passed"] and g["G2a"]["passed"] and g["controls"]["passed"] and all(g["restoreInWorkers"].values()) and g["sourceSha256AllWorkersEqual"] and g["hitAccounting"]["passed"]) or res["stops"]:
        raise SystemExit("STOP: a gate of the result failed")
    if res["masterMd5"] != hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest():
        raise SystemExit("STOP: the result is not keyed to the current master MD5")
    if res["specSha256"] != hashlib.sha256(open(SPEC, "rb").read()).hexdigest():
        raise SystemExit("STOP: the result was built under a different spec text")
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    if not isinstance(A.get(KEY), dict):
        raise SystemExit("STOP: the parent block fuelWarmup is not a dict")
    old = copy.deepcopy(A)
    A[KEY][LEAF] = leaf_from(res, result_path)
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
