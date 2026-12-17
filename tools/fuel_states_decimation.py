#!/usr/bin/env python3
"""M888 (analyses/M888_spec.md, N-11 family 7 part 4e): decimation resolution bracket b for the fuel speed-state block `fuelStates`.
Same seam as M886 (tools/fuel_warmup_decimation.py: the released tools/fuel_analytics2.py source executed with ONE inserted capture statement; a `pd` shim thins usecols raw reads of ONE cadence stratum), capturing `fuelStates` (the sibling block of `fuelWarmup`).
A PARTIAL bracket. b = max over f of the mean over phases of |S(native) - S(f, phase)|; fast F={2,3}, slow F={2}. Intervals (ci95) are not bracketed. Never a correction, never a cadence effect.
Modes: --cadence OUT.json | --run OUT.json [--workers 4] | --splice OUT.json.  Every open() passes encoding="utf-8"."""
import concurrent.futures as cf, copy, hashlib, json, os, sys, time, types
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
os.environ.setdefault("XT_RAW_DIR", os.path.join(ROOT, "raw"))
import numpy as np, pandas as pd
import powerduration_decimation as PDD
import fuel_warmup_decimation as W6

SPEC = os.path.join(ROOT, "analyses", "M888_spec.md")
PREMECH = os.path.join(ROOT, "analyses", "M888_premechanism.json")
ERRATUM = os.path.join(ROOT, "analyses", "M888_erratum.md")
SRC = W6.SRC
KEY, LEAF = "fuelStates", "decimationBracket"
VARIANTS = W6.VARIANTS
FLAG_SHARE, FLAG_L, ESC_SHARE = 0.005, 0.5, 0.02


def flatten(b):
    nums, strs = {}, {}
    nums["top|nAnalysis"] = b["nAnalysis"]
    for g, e in b["groups"].items():
        for k in ("nTrips", "nDays", "litres"):
            nums["g|%s|%s" % (g, k)] = e[k]
        strs["g|%s|support" % g] = str(e.get("support"))
        for s in ("stationary", "moving", "unknown"):
            c = e.get(s + "Share")
            if c and c.get("est") is not None:
                nums["g|%s|%sShare|est" % (g, s)] = c["est"]
    for v, d in b["variants"].items():
        for s, x in d.items():
            if x is not None:
                nums["var|%s|%s" % (v, s)] = x
    for k in ("vcmOnlyStationary", "obdOnlyStationary", "hashPassStationary", "hashFailStationary"):
        c = b["strata"].get(k)
        if isinstance(c, dict) and c.get("est") is not None:
            nums["strata|%s|est" % k] = c["est"]
        elif isinstance(c, dict):
            strs["strata|%s|status" % k] = str(c.get("note"))
    for k in ("nVcm", "nObd"):
        nums["strata|%s" % k] = b["strata"][k]
    cs = b["chargingSubState"]
    for k in ("nTripsWithBatteryInputs", "nExcluded"):
        nums["chg|%s" % k] = cs[k]
    for db, d in cs["byDeadbandKw"].items():
        for basis, x in d.items():
            for s, v in x.items():
                nums["chg|%s|%s|%s" % (db, basis, s)] = v
    for k, v in b["coverage"].items():
        nums["cov|%s" % k] = v
    for k, v in b["speedResolutionKmh"].items():
        if v is not None:
            nums["spdres|%s" % k] = v
    nums["km|shareTripsAbove5pct"] = b["kmCheck"]["shareTripsAbove5pct"]
    for k, v in b["stopConditions"].items():
        strs["stop|%s" % k] = json.dumps(v, sort_keys=True)
    return nums, strs


def kind_of(path):
    last = path.split("|")[-1]
    if path.endswith("Share|est") or path.startswith("var|") or (path.startswith("strata|") and path.endswith("|est")):
        return "share"
    if path in ("cov|lostSecondsShare", "cov|lostLitresShare", "cov|integralOverCounter", "km|shareTripsAbove5pct"):
        return "share"
    if last == "litres" or path in ("cov|totalLitresIntegral", "cov|counterLitres") or (path.startswith("chg|db") and last in ("stationary", "moving")):
        return "litres"
    if path.startswith("spdres|"):
        return "resolution"
    if path == "cov|partitionMaxAbsErrL":
        return "partition"
    return "supportOnly"


def _run_main(shim, rec=None):
    """exec the released source (real path) with the one capture statement; returns the captured fuelStates and the speed sources; same patching rules as M886 (R2)"""
    src = open(SRC, encoding="utf-8").read()
    if src.count(W6.ANCHOR) != 1:
        raise SystemExit("STOP: the capture anchor does not match exactly once")
    mod = types.ModuleType("fa2_patched"); mod.__file__ = SRC; mod._CAPTURE = {}
    exec(compile(src.replace(W6.ANCHOR, W6.INSERT), SRC, "exec"), mod.__dict__)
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
    b = json.loads(json.dumps(mod._CAPTURE["fuelStates"], default=float))
    return b, hashlib.sha256(src.encode("utf-8")).hexdigest()


def _variant(a):
    files, f, p, tag, force = a[:5]
    ff = 1 if force else f
    t0 = time.time()
    att = W6._attempted(files)
    rawdir = os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw")
    shim = W6._Shim([os.path.join(rawdir, n) for n in att], ff, p) if (force or ff > 1) else None
    rec = {"ld_none": set(), "lt_none": set(), "traces": {}}
    b, srcsha = _run_main(shim, rec)
    nums, strs = flatten(b)
    hits = dict(shim.hits) if shim is not None else {}
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    again, _ = _run_main(None)
    stored = {k: v for k, v in A[KEY].items() if k != LEAF}
    restored = json.dumps(again, sort_keys=True) == json.dumps(stored, sort_keys=True)
    hitcheck = None
    if shim is not None and ff > 1:
        exp_files = {os.path.normcase(os.path.abspath(os.path.join(rawdir, n))) for n in att}
        exp2 = len(att) - len(rec["ld_none"] & set(att))
        hitcheck = {"attempted": len(att), "filesHit": len(hits), "hitFilesEqualAttempted": set(hits) == exp_files, "hit2": sum(1 for v in hits.values() if v == 2), "expectedHit2": exp2,
                    "allHitsOneOrTwo": all(v in (1, 2) for v in hits.values()), "passthroughUsecolsReads": shim.passthrough}
        hitcheck["ok"] = bool(hitcheck["hitFilesEqualAttempted"] and hitcheck["hit2"] == exp2 and hitcheck["allHitsOneOrTwo"])
    spd = {r["id"]: r["spdSrc"] for r in b["tripRows"]}
    return {"tag": tag, "f": f, "p": p, "nums": nums, "strs": strs, "b": b, "spd": spd, "trips": {r["id"]: r for r in b["tripRows"]}, "hitcheck": hitcheck, "restoreOk": bool(restored), "srcSha": srcsha,
            "ldNone": sorted(rec["ld_none"]), "ltNone": sorted(rec["lt_none"]), "traces": rec["traces"], "seconds": round(time.time() - t0)}


def cadence(out_path):
    """premechanism (written before the thinned run): per stratum the share of kept flow samples with a speed sample within 1.5 s at f = 1, 2, 3 (every phase; thinning by powerduration_decimation.thin_frame per column, as in the run); the M886 premechanism sha is recorded and the M886 result's master MD5 must equal the current one"""
    import recon_engine as RE
    import project_paths as PP
    m886 = json.load(open("analyses/M886_fuel_warmup_bracket.json", encoding="utf-8"))
    cur = hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest()
    if m886["masterMd5"] != cur:
        raise SystemExit("STOP: the M886 result master MD5 differs from the current master")
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    cr = pd.read_csv("cadence_regime.csv", keep_default_na=False)
    reg = {r["file"]: (r["regime"] or None) for r in cr.to_dict("records")}
    rawlook = PP.assert_raw_lookup(dm["file"])   # M918: stop on any unresolved / ambiguous / non-canonical key (resolve_raw missed 367 of 878)
    acc = {}; n_skip_ch = 0
    for fn in dm["file"]:
        pth = PP.resolve_raw_any(fn)
        s = reg.get(fn) if reg.get(fn) in ("fast", "slow") else "unknown"
        hd = pd.read_csv(pth, nrows=0, encoding="utf-8").columns
        fc = RE.CH["flow"] if RE.CH["flow"] in hd else RE.FLOW_ALIAS
        sc = "[VCM] Vehicle Speed (km/h)" if "[VCM] Vehicle Speed (km/h)" in hd else RE.CH["speed"]
        if fc not in hd or sc not in hd:
            n_skip_ch += 1
            continue
        df = pd.read_csv(pth, usecols=lambda c, a=fc, b=sc: c in ("time", a, b), low_memory=False)
        t_ = RE._parse_time(df["time"]); tf = t_.to_numpy().astype("datetime64[ns]").astype("int64") / 1e9
        for f in (1, 2, 3):
            for ph in range(f):
                th = PDD.thin_frame(df, f, ph)
                fl = pd.to_numeric(th[fc], errors="coerce").notna().to_numpy(); sp = pd.to_numeric(th[sc], errors="coerce").notna().to_numpy()
                tfk, tsk = tf[fl], np.sort(tf[sp])
                if len(tfk) == 0 or len(tsk) == 0:
                    continue
                i = np.searchsorted(tsk, tfk); lo = np.clip(i - 1, 0, len(tsk) - 1); hi = np.clip(i, 0, len(tsk) - 1)
                d = np.minimum(np.abs(tsk[lo] - tfk), np.abs(tsk[hi] - tfk))
                a_ = acc.setdefault((s, f), [0, 0]); a_[0] += int((d <= 1.5).sum()); a_[1] += int(len(tfk))
    out = {}
    for (s, f), (ok, n) in acc.items():
        out.setdefault(s, {})["f%d" % f] = {"nFlowSamples": n, "shareSpeedAttachedWithin1p5s": round(ok / n, 5)}
    json.dump({"note": "per stratum: share of kept flow samples with a kept speed sample within 1.5 s (thin_frame per column, all phases pooled), measured before the thinned run; the flow-gap premechanism is analyses/M886_premechanism.json",
               "m886PremechanismSha256": hashlib.sha256(open("analyses/M886_premechanism.json", "rb").read()).hexdigest(), "m886ResultMasterMd5": m886["masterMd5"], "rawLookup": dict(rawlook, nSkippedMissingChannel=n_skip_ch, nExaminedWithChannels=int(len(dm) - n_skip_ch)), "strata": out}, open(out_path, "w", encoding="utf-8", newline="\n"), indent=1)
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
    fp_before = W6._fingerprints()
    jobs = [([], 1, 0, "native", False), (list(dm["file"]), 1, 0, "wrapped_1", True)] + [(st[s], f, p, "%s_%d_%d" % (s, f, p), False) for s in ("fast", "slow") for f, p in VARIANTS[s]]
    res = []
    with cf.ProcessPoolExecutor(max_workers=workers, max_tasks_per_child=1) as ex:
        for k, r in enumerate(ex.map(_variant, jobs, chunksize=1), 1):
            res.append(r); print(k, "of", len(jobs), round(time.time() - t0), "s", r["tag"], r["seconds"], flush=True)
    fp_after = W6._fingerprints()
    get = lambda tag: next(r for r in res if r["tag"] == tag)
    nat, w1 = get("native"), get("wrapped_1")
    stored = {k: v for k, v in A[KEY].items() if k != LEAF}
    g2a = json.dumps(nat["b"], sort_keys=True) == json.dumps(stored, sort_keys=True)
    g1 = [k for k in nat["nums"] if nat["nums"][k] != w1["nums"].get(k)] + [k for k in nat["strs"] if nat["strs"][k] != w1["strs"].get(k)]
    hitchecks = {r["tag"]: r["hitcheck"] for r in res if r["hitcheck"] is not None}
    gates = {"G2a": {"passed": bool(g2a)}, "G1": {"passed": not g1, "misses": g1[:6]}, "controls": {"passed": fp_before == fp_after, "before": fp_before, "after": fp_after},
             "restoreInWorkers": {r["tag"]: r["restoreOk"] for r in res}, "hitAccounting": {"passed": all(h["ok"] for h in hitchecks.values()), "perVariant": hitchecks},
             "sourceSha256": nat["srcSha"], "sourceSha256AllWorkersEqual": len({r["srcSha"] for r in res}) == 1}
    out = {"milestone": "M888", "block": "fuelStates", "specSha256": hashlib.sha256(open(SPEC, "rb").read()).hexdigest(), "masterMd5": fp_after["masterMd5"],
           "premechanismSha256": hashlib.sha256(open(PREMECH, "rb").read()).hexdigest(), "nativeLeafSha256": hashlib.sha256(json.dumps(nat["nums"], sort_keys=True).encode("utf-8")).hexdigest(),
           "scriptSha256": {fn: hashlib.sha256(open(os.path.join(ROOT, "tools", fn), "rb").read()).hexdigest()[:16] for fn in ("fuel_states_decimation.py", "fuel_warmup_decimation.py", "powerduration_decimation.py")},
           "population": {k: len(v) for k, v in st.items()}, "strata": {}}
    escalate, stops = [], []
    for s in ("fast", "slow"):
        vs = {(f, p): get("%s_%d_%d" % (s, f, p)) for f, p in VARIANTS[s]}
        att = set(W6._attempted(st[s]))
        for fp, r in vs.items():
            b5, b6 = W6.check_merge(nat, r, att)
            if b5 or b6:
                stops.append({"stratum": s, "variant": "%d,%d" % fp, "sumCapGreaterThanNative": b5[:5], "nanToValue": b6[:5]})
        leaves = {}
        for k, v in nat["nums"].items():
            per = {fp: vs[fp]["nums"].get(k) for fp in vs}
            kd = kind_of(k)
            c = {"native": v, "kind": kd, "perVariant": {"%d,%d" % fp: per[fp] for fp in vs}, "b": W6._bracket(per, v)}
            if c["b"] is None:
                c["flag"] = None
            elif kd == "share":
                c["flag"] = bool(c["b"] >= FLAG_SHARE)
            elif kd == "litres":
                c["flag"] = bool(c["b"] >= FLAG_L)
            elif kd == "resolution":
                c["flag"] = bool(c["b"] > 0)
            elif kd == "partition":
                c["flag"] = None
                if any(isinstance(x, (int, float)) and x > 1e-9 for x in list(per.values()) + [v]):
                    stops.append({"stratum": s, "leaf": k, "reason": "partition identity violated (> 1e-9 L)"})
            else:
                c["flag"] = None
            leaves[k] = c
            if kd == "share" and (".stationary" in k or "|stationary" in k or "unknownShare" in k or "|unknown" in k) and c["b"] is not None and c["b"] >= ESC_SHARE:
                escalate.append({"stratum": s, "leaf": k, "reason": "share b >= 0.02", "b": round(c["b"], 5)})
        absent = {k: [("%d,%d" % fp) for fp in vs if k not in vs[fp]["nums"]] for k in nat["nums"] if any(k not in vs[fp]["nums"] for fp in vs)}
        gained = {k: {"%d,%d" % fp: vs[fp]["nums"][k] for fp in vs if k in vs[fp]["nums"]} for fp in vs for k in vs[fp]["nums"] if k not in nat["nums"]}
        sflip = {k: {"%d,%d" % fp: vs[fp]["strs"].get(k) for fp in vs} for k, v in nat["strs"].items() if any(vs[fp]["strs"].get(k) != v for fp in vs)}
        for k, vv in sflip.items():
            escalate.append({"stratum": s, "leaf": k, "reason": "status flip", "native": nat["strs"][k], "variants": vv})
        for k in absent:
            escalate.append({"stratum": s, "leaf": k, "reason": "leaf lost (presence flip)", "variants": absent[k]})
        for k in gained:
            escalate.append({"stratum": s, "leaf": k, "reason": "leaf gained (presence flip)"})
        for k in vs[next(iter(vs))]["strs"]:
            pass
        for fp in vs:
            for k, v in vs[fp]["strs"].items():
                if k not in nat["strs"]:
                    escalate.append({"stratum": s, "leaf": k, "variant": "%d,%d" % fp, "reason": "status gained (presence flip; a strata note-form replaces an estimate)"})
            if json.dumps(vs[fp]["b"].get("f03SpeedHvCheck"), sort_keys=True) != json.dumps(nat["b"].get("f03SpeedHvCheck"), sort_keys=True):
                stops.append({"stratum": s, "variant": "%d,%d" % fp, "reason": "f03SpeedHvCheck differs (it reads a stored check file and must be identical)"})
        for k, c in leaves.items():
            if k.startswith("g|") and k.endswith("|nTrips"):
                for fp in vs:
                    pv = c["perVariant"]["%d,%d" % fp]
                    if isinstance(pv, (int, float)) and abs(pv - c["native"]) > 5:
                        escalate.append({"stratum": s, "leaf": k, "variant": "%d,%d" % fp, "reason": "group nTrips changes by more than 5"})
        diag = {}
        for fp, r in vs.items():
            spdsw = sum(1 for tid, v in nat["spd"].items() if tid in r["spd"] and r["spd"][tid] != v)
            if spdsw > 5:
                escalate.append({"stratum": s, "variant": "%d,%d" % fp, "leaf": "speed source", "reason": "speed source changes for more than 5 trips", "n": spdsw})
            diag["%d,%d" % fp] = {"speedSourceSwitches": spdsw, "droppedFlowLt10": len([x for x in r["ldNone"] if x in att]), "droppedAfterLoad": len([x for x in r["ltNone"] if x in att]),
                                  "nativeDroppedFlowLt10": len([x for x in nat["ldNone"] if x in att]), "nativeDroppedAfterLoad": len([x for x in nat["ltNone"] if x in att]), "nAnalysis": r["b"]["nAnalysis"],
                                  "hitcheck": r["hitcheck"], "restoreOk": r["restoreOk"]}
        out["strata"][s] = {"nDrives": len(st[s]), "leaves": leaves, "statusFlips": sflip, "presenceLost": absent, "presenceGained": gained, "diagnostics": diag, "flagged": [k for k, c in leaves.items() if c.get("flag")]}
    out["gates"] = gates; out["escalate"] = escalate; out["stops"] = stops; out["timing"] = {"seconds": round(time.time() - t0)}
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, separators=(",", ":"), default=float)
    ok = gates["G1"]["passed"] and gates["G2a"]["passed"] and gates["controls"]["passed"] and all(gates["restoreInWorkers"].values()) and gates["sourceSha256AllWorkersEqual"] and gates["hitAccounting"]["passed"] and not stops
    print("wrote", out_path, json.dumps({"G1": gates["G1"]["passed"], "G2a": gates["G2a"]["passed"], "controls": gates["controls"]["passed"], "restore": all(gates["restoreInWorkers"].values()), "hits": gates["hitAccounting"]["passed"], "nStops": len(stops), "nEscalate": len(escalate)}))
    return 0 if ok else 3


def summarize(v):
    tiers = {}
    for k, c in v["leaves"].items():
        if c["kind"] in ("share", "litres", "resolution"):
            tr = tiers.setdefault(c["kind"], {"nLeaves": 0, "nFlagged": 0, "maxB": 0.0, "nBZero": 0})
            tr["nLeaves"] += 1; tr["nFlagged"] += 1 if c["flag"] else 0; tr["maxB"] = max(tr["maxB"], c["b"] or 0.0); tr["nBZero"] += 1 if c["b"] == 0 else 0
    for d in tiers.values():
        d["maxB"] = round(d["maxB"], 6)
    key = {k: {kk: c[kk] for kk in ("native", "perVariant", "b", "flag")} for k, c in v["leaves"].items() if k.startswith(("top|", "cov|", "spdres|", "km|", "var|thr1|", "strata|", "g|all|", "chg|nTrips"))}
    flagged = {k: {"native": v["leaves"][k]["native"], "b": round(v["leaves"][k]["b"], 6), "kind": v["leaves"][k]["kind"]} for k in v["flagged"]}
    return {"nDrives": v["nDrives"], "keyLeaves": key, "flaggedLeaves": flagged, "estLeavesByKind": tiers, "nStatusFlips": len(v["statusFlips"]), "statusFlips": v["statusFlips"], "nPresenceLost": len(v["presenceLost"]), "nPresenceGained": len(v["presenceGained"]),
            "diagnostics": v["diagnostics"], "nFlagged": len(v["flagged"])}


def leaf_from(res, result_path):
    sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
    reasons = {}
    for e in res["escalate"]:
        reasons[e["reason"]] = reasons.get(e["reason"], 0) + 1
    return {"_provenance": "GENERATED by tools/fuel_states_decimation.py (M888, spec analyses/M888_spec.md). Do not hand-edit. A decimation resolution bracket on data already seen: the released fuel_analytics2 main() run on raw reads thinned for one cadence stratum; never applied to a displayed value, never a correction, never a cadence effect.",
            "covers": ["fuelStates"],
            "wording": "decimation resolution bracket (thinned), partial bracket on the logged (app-calculated) fuel rate and speed, descriptive: litres are estimated; states are temporal states of the logged rate, not fuel-source allocations; the drive class, km bands, cohorts and hash status are fixed; the 5 s cap and the 1.5 s speed attachment act on the sparser thinned series (not an error); intervals (ci95) are not bracketed; a status flip is reported, never averaged",
            "definition": "b = max over f of the mean over phases of |S(native) - S(f, phase)|; fast f = 2, 3 (all phases), slow f = 2; the raw channel reads of one stratum are thinned (every column), all others stay native",
            "gates": res["gates"], "population": res["population"], "strata": {s: summarize(v) for s, v in res["strata"].items()},
            "escalate": {"status": "escalated; ruled by the Director, record analyses/M888_decision.json: payload-only, not displayed, no article use", "nItems": len(res["escalate"]), "byReason": reasons, "items": res["escalate"][:40]},
            "stopConditionAttribution": {"FUEL-03 (speed states)": ["capLitres2vs10Over2pct", "kmMismatchOver5pctOnOver10pctTrips", "vcmOnlyShiftOver2pp", "stationaryShiftOver5ppAcrossThresholds", "stationaryShiftOver5ppAcrossCapsDwell", "unknownShareOver10pct", "hashPassVsFailOver5pp", "partitionFailed"], "FUEL-02 (warm-up, bracketed in M886)": ["excludedOver20pct", "constantPopLast<10or<7days"],
                                         "note": "cap2 sits below the thinned fast f=3 median flow gap (2.80 s) and capLitres2vs10 can flip mechanically; the flips are in the full table"},
            "readingNotes": ["cap2 (2 s) is below the thinned fast f=3 median flow gap (2.80 s); thinned cap2 shares are computed on cap-truncated litres and are not comparable with cap-5 shares or with native cap2",
                             "the oil-fallback flip of constantPopLast<10or<7days is support-driven (1-2 trips) and belongs to the FUEL-02 domain (M886)",
                             "partial bracket on the logged (app-calculated) fuel rate and speed, descriptive; litres are estimated; escalations: status flip, payload-only, not displayed, no article use"],
            "stops": res["stops"], "fullTable": {"file": os.path.relpath(result_path, ROOT).replace(os.sep, "/"), "sha256": sha(result_path)},
            "basis": {"masterMd5": res["masterMd5"], "analyzerSha256": sha(SRC), "reconEngineSha256": sha(os.path.join(ROOT, "recon_engine.py")), "specSha256": res["specSha256"],
                      "erratumSha256": sha(ERRATUM) if os.path.exists(ERRATUM) else None, "nativeLeafSha256": res["nativeLeafSha256"], "premechanismSha256": res["premechanismSha256"]},
            "provenance": {"masterMd5": res["masterMd5"], "specSha256": res["specSha256"], "scriptSha256": res["scriptSha256"], "timing": res["timing"]},
            "displayStatus": "not displayed; surfacing is an open owner decision (M882 spec 8.12); needs a second blind audit before any display"}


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
        raise SystemExit("STOP: the parent block fuelStates is not a dict")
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
