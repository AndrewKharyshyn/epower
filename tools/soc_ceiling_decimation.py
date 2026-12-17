#!/usr/bin/env python3
"""M880 (analyses/M880_spec.md, N-11 family 6): decimation resolution bracket b for the displayed `socCeilingView` leaves (point estimates; intervals not bracketed).
The released tools/m847_soc_ceiling.py extract() and build() run UNCHANGED; two scoped substitutions per worker process thin the files of ONE cadence stratum: drive_raw_cache.make_frame_loader (cached frame) and the
`pd` name of the m847 module (raw power-channel read_csv). Thinning = tools/powerduration_decimation.thin_frame (every non-GPS column, non-missing samples numbered k kept iff k mod f = p, all rows kept).
A PARTIAL bracket: thermal class, canonical flags, era, drive set come from the master and stay fixed. b = max over f of the mean over phases of |S(native) - S(f, phase)|; fast F={2,3}, slow F={2}.
Modes: --cadence OUT.json | --run OUT.json [--workers 4] | --splice OUT.json.  Every open() passes encoding="utf-8"."""
import concurrent.futures as cf, copy, hashlib, json, os, pickle, sys, tempfile, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import powerduration_decimation as PDD

SPEC = os.path.join(ROOT, "analyses", "M880_spec.md")
KEY, LEAF = "socCeilingView", "decimationBracket"
VARIANTS = {"fast": PDD.VARIANTS_FAST, "slow": PDD.VARIANTS_SLOW}
TOP = ("cells", "cellsByEra", "contrast", "contrastByEra", "rawContrast", "bandContribution", "support", "coverage")
SKIPKEYS = ("ci95", "ci", "label", "note", "method")
FLAG_RATIO, FLAG_RATE_PCT, FLAG_CONTRAST = 0.01, 0.01, 0.005
ESC_PP_MAX = 0.05


def kind_of(path):
    last = path.split("|")[-1]
    if last in ("referenceMassCovered",):
        return "supportOnly"
    if path.split("|")[0] in ("contrast", "contrastByEra", "rawContrast") and last in ("diff", "est", "value", "ppAtMaxShare") and "|est|" not in path:
        return "contrast"
    if "ppAtMaxShare" in path or "PerEngineS" in path:
        return "ratio"
    if "Per100km" in path:
        return "rate100"
    if path.split("|")[0] in ("contrast", "contrastByEra", "rawContrast") and path.split("|")[-1] in ("diff", "ppAtMaxShare", "est", "value"):
        return "contrast"
    return "supportOnly"


def flatten(A):
    nums, strs = {}, {}
    def walk(o, p):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in SKIPKEYS:
                    continue
                walk(v, p + [str(k)])
        elif isinstance(o, list):
            return                                            # arrays (intervals, band lists) are not leaves
        elif isinstance(o, bool):
            return
        elif isinstance(o, (int, float)):
            nums["|".join(p)] = o
        elif isinstance(o, str) and p and p[-1] == "status":
            strs["|".join(p)] = o
    for t in TOP:
        if t in A:
            walk(A[t], [t])
    return nums, strs


class _Shim:
    """stands in for `pd` inside the m847 module: a raw power-channel read (usecols given) of a file of the tested stratum is thinned; every other attribute is pandas'."""
    def __init__(self, paths, f, p):
        self.paths, self.f, self.p = set(os.path.normcase(os.path.abspath(x)) for x in paths), f, p
    def __getattr__(self, name):
        return getattr(pd, name)
    def read_csv(self, path, *a, **k):
        df = pd.read_csv(path, *a, **k)
        if self.f > 1 and "usecols" in k and os.path.normcase(os.path.abspath(str(path))) in self.paths:
            th = PDD.thin_frame(df, self.f, self.p)
            if "time" in df.columns and not th["time"].equals(df["time"]):
                raise SystemExit("STOP: thin_frame changed the time column of %s" % path)
            if len(th) != len(df):
                raise SystemExit("STOP: row count changed for %s" % path)
            return th
        return df


def _variant(a):
    files, f, p, tag, force = a
    import drive_raw_cache as drc
    import m847_soc_ceiling as M
    import project_paths as PP
    tmp = tempfile.mkdtemp(prefix="m880_")
    M.TALLY = os.path.join(tmp, "tally.pkl"); M.OUT = os.path.join(tmp, "out.json")
    fs = set(files)
    assert M.SHIFT == 0, "XT_M847_EDGE_SHIFT must be 0 in every worker"
    paths = [PP.resolve_raw_any(fn) for fn in files if PP.resolve_raw_any(fn)]
    ff, pp_ = (1 if force else f), p
    orig = drc.make_frame_loader
    def patched(*aa, **kk):
        fl = orig(*aa, **kk)
        def g(fn):
            fr = fl(fn)
            if fr is None or ff == 1 or fn not in fs:
                return fr
            th = PDD.thin_frame(fr, ff, pp_)
            if "time" in fr.columns and not th["time"].equals(fr["time"]):
                raise SystemExit("STOP: thin_frame changed the time column of %s" % fn)
            return th
        return g
    drc.make_frame_loader = patched
    M.pd = _Shim(paths, ff, pp_)
    t0 = time.time()
    try:
        import io, contextlib
        with contextlib.redirect_stdout(io.StringIO()):
            M.extract(); M.build()
    finally:
        drc.make_frame_loader = orig; M.pd = pd
    R = json.load(open(M.OUT, encoding="utf-8"))
    T = pickle.load(open(M.TALLY, "rb"))
    nums, strs = flatten(R)
    tally = {fn: ({"rec": v["rec"], "era": v.get("era")} if "rec" in v else {"skip": v.get("skipped") or v.get("error")}) for fn, v in T.items()}
    return {"tag": tag, "f": f, "p": p, "nums": nums, "strs": strs, "tally": tally, "nCovered": sum(1 for v in T.values() if "rec" in v), "seconds": round(time.time() - t0)}


def _bracket(per, native):
    byf = {}
    for (f, p), v in per.items():
        if isinstance(v, (int, float)) and isinstance(native, (int, float)):
            byf.setdefault(f, []).append(abs(native - v))
    return None if not byf else float(max(np.mean(x) for x in byf.values()))


def _same_tally(a, b):
    if a.keys() != b.keys():
        return False
    for k in a:
        x, y = a[k], b[k]
        if ("rec" in x) != ("rec" in y):
            return False
        if "rec" in x and (not np.array_equal(x["rec"], y["rec"]) or x["era"] != y["era"]):
            return False
        if "skip" in x and x["skip"] != y["skip"]:
            return False
    return True


def _fingerprints():
    import drive_raw_cache as drc
    def fp(d):
        if not d or not os.path.isdir(d):
            return None
        h = hashlib.sha256()
        for n in sorted(os.listdir(d)):
            s = os.stat(os.path.join(d, n))
            h.update(("%s|%d|%d\n" % (n, s.st_size, s.st_mtime_ns)).encode("utf-8"))
        return h.hexdigest()
    return {"masterMd5": hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest(), "cacheDir": fp(drc.CACHE_DIR), "rawDir": fp(os.environ.get("XT_RAW_DIR"))}


def frame_check(n=20):
    """the cached frame holds the logged samples: per-column non-missing counts of rpm equal the raw file's (f = 1), on a sample of drives."""
    import drive_raw_cache as drc
    import project_paths as PP
    fl = drc.make_frame_loader()
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    idx = sorted(np.random.default_rng(42).choice(len(dm), n, replace=False))
    col, bad = "РћР±РµСЂС‚Рё РґРІРёРіСѓРЅР° (rpm)", []
    for i in idx:
        fn = dm["file"].iloc[i]
        fr = fl(fn); rp = PP.resolve_raw_any(fn)
        if fr is None or not rp or not os.path.exists(rp):
            continue
        raw = pd.read_csv(rp, usecols=lambda c: c == col, low_memory=False, encoding="utf-8")
        if col in fr.columns and col in raw.columns and int(pd.to_numeric(fr[col], errors="coerce").notna().sum()) != int(pd.to_numeric(raw[col], errors="coerce").notna().sum()):
            bad.append(fn)
    return {"passed": not bad, "nChecked": len(idx), "bad": bad}


def cadence(out_path):
    """pre-registered mechanism check (spec section 5): native inter-sample interval of the rpm and power channels per stratum and the share of retained-sample gaps beyond the carry-forward limits (3 s frame channels, 15 s power channel) at f = 1, 2, 3."""
    import compute_summary_arrays as C
    import drive_raw_cache as drc
    import project_paths as PP
    fl = drc.make_frame_loader()
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    cr = pd.read_csv("cadence_regime.csv", keep_default_na=False)
    reg = {r["file"]: (r["regime"] or None) for r in cr.to_dict("records")}
    acc = {}
    for fn in dm["file"]:
        s = reg.get(fn) if reg.get(fn) in ("fast", "slow") else "unknown"
        fr = fl(fn)
        if fr is not None and "time" in fr.columns and "РћР±РµСЂС‚Рё РґРІРёРіСѓРЅР° (rpm)" in fr.columns:
            t = C._ft(fr["time"]); r = fr["РћР±РµСЂС‚Рё РґРІРёРіСѓРЅР° (rpm)"]
            ok = r.notna().to_numpy()
            ts = t.to_numpy()[ok].astype("datetime64[ns]").astype("int64") / 1e9
            a = acc.setdefault((s, "rpm"), {1: [], 2: [], 3: []})
            for f in (1, 2, 3):
                for ph in range(f):
                    kept = ts[ph::f]
                    if len(kept) > 1:
                        a[f].append(np.diff(kept))
        rawp = PP.resolve_raw_any(fn)
        if rawp and os.path.exists(rawp):
            hd = pd.read_csv(rawp, nrows=0, encoding="utf-8").columns
            pc = [c for pair in C._HDRM_PP_COLS.values() for c in pair[:1] if c in hd]
            if pc:
                rw = pd.read_csv(rawp, usecols=lambda c: c in pc or c == "time", low_memory=False, encoding="utf-8")
                ppi, _ = C._hdrm_pp_series(rw, 0)
                t = C._ft(rw["time"])
                ok = pd.Series(ppi.values).notna().to_numpy()
                ts = t.to_numpy()[ok].astype("datetime64[ns]").astype("int64") / 1e9
                a = acc.setdefault((s, "power"), {1: [], 2: [], 3: []})
                for f in (1, 2, 3):
                    for ph in range(f):
                        kept = ts[ph::f]
                        if len(kept) > 1:
                            a[f].append(np.diff(kept))
    out = {}
    for (s, name), a in acc.items():
        lim = 3.0 if name == "rpm" else 15.0
        for f, lst in a.items():
            g = np.concatenate(lst) if lst else np.array([])
            out.setdefault(s, {}).setdefault(name, {})["f%d" % f] = {"nGaps": int(len(g)), "medianS": float(np.median(g)) if len(g) else None, "p90S": float(np.percentile(g, 90)) if len(g) else None, "shareGapOverLimit": float((g > lim).mean()) if len(g) else None, "limitS": lim}
    json.dump({"note": "inter-sample interval of kept samples (all phases pooled); limits: frame channels 3 s, power channel 15 s", "strata": out}, open(out_path, "w", encoding="utf-8"), indent=1)
    print(json.dumps(out)); return 0


def run(out_path, workers=4):
    t0 = time.time()
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    cr = pd.read_csv("cadence_regime.csv", keep_default_na=False)
    reg = {r["file"]: (r["regime"] or None) for r in cr.to_dict("records")}
    st = {"fast": [], "slow": [], "unknown": []}
    for fn in dm["file"]:
        st[reg.get(fn) if reg.get(fn) in ("fast", "slow") else "unknown"].append(fn)
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    jobs = [([], 1, 0, "native", False), (list(dm["file"]), 1, 0, "wrapped_1", True)] + [(st[s], f, p, "%s_%d_%d" % (s, f, p), False) for s in ("fast", "slow") for f, p in VARIANTS[s]]
    fp_before = _fingerprints()
    fc = frame_check()
    if not fc["passed"]:
        raise SystemExit("STOP: the cached frame does not hold the logged samples: %s" % fc["bad"][:3])
    res = []
    with cf.ProcessPoolExecutor(max_workers=workers) as ex:
        for k, r in enumerate(ex.map(_variant, jobs, chunksize=1), 1):
            res.append(r); print(k, "of", len(jobs), round(time.time() - t0), "s", r["tag"], r["seconds"], flush=True)
    get = lambda tag: next(r for r in res if r["tag"] == tag)
    nat, w1 = get("native"), get("wrapped_1")
    sn, ss = flatten(A[KEY])
    miss = [k for k in sn if sn[k] != nat["nums"].get(k)] + [k for k in ss if ss[k] != nat["strs"].get(k)]
    g1 = [k for k in nat["nums"] if nat["nums"][k] != w1["nums"].get(k)] + ([] if _same_tally(nat["tally"], w1["tally"]) else ["tally"])
    HARD = ("no frame", "no time column", "no SoC channel")
    def _hard(v):
        sk = v.get("skip") if "skip" in v else None
        return sk if (sk and (sk in HARD or str(sk).startswith("("))) or (sk and "Error" in str(sk)) or (sk and "error" in str(sk).lower()) else None
    cov_bad = {r["tag"]: sorted(k for k in set(r["tally"]) if _hard(r["tally"][k]) != _hard(nat["tally"][k]))[:10] for r in res if r["tag"] not in ("native",)}
    lost120 = {r["tag"]: sorted(k for k in set(r["tally"]) if ("skip" in r["tally"][k]) and ("skip" not in nat["tally"][k]))[:10] for r in res if r["tag"] not in ("native",)}
    cov_bad = {k: v for k, v in cov_bad.items() if v}
    tot = lambda r: sum(v for k, v in r["nums"].items() if k.startswith("cells|") and k.endswith("|seconds"))
    additive = {r["tag"]: {"cellSeconds": tot(r), "nativeCellSeconds": tot(nat)} for r in res}
    gates = {"G2a": {"passed": not miss, "nMisses": len(miss), "examples": miss[:6]}, "G1": {"passed": not g1, "misses": g1[:6]},
             "coverage": {"passed": not cov_bad, "changedHardSkipFiles": cov_bad, "driveLostUnder120sRule": lost120, "nCoveredNative": nat["nCovered"], "nCovered": {r["tag"]: r["nCovered"] for r in res}}, "additive": additive,
             "cadenceRegimeSha256": hashlib.sha256(open("cadence_regime.csv", "rb").read()).hexdigest()}
    out = {"m847SpecSha256": A[KEY].get("specSha256"), "nativeLeafSha256": hashlib.sha256(json.dumps(nat["nums"], sort_keys=True).encode("utf-8")).hexdigest(),
           "controls": {"fingerprints": fp_before, "unchangedAfter": None}, "milestone": "M880", "block": "socCeilingView", "specSha256": hashlib.sha256(open(SPEC, "rb").read()).hexdigest(), "masterMd5": hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest(),
           "scriptSha256": {fn: hashlib.sha256(open(os.path.join(ROOT, "tools", fn), "rb").read()).hexdigest()[:16] for fn in ("soc_ceiling_decimation.py", "powerduration_decimation.py", "m847_soc_ceiling.py")},
           "population": {k: len(v) for k, v in st.items()}, "strata": {}}
    escalate = []
    import m646_cohort_contrast as M646
    cls_of = dict(zip(*[M646.load()[c] for c in ("file", "thermal_regime_raw")]))
    LAB = ["<40", "40-50", "50-55", "55-60", "60-63", "63-66", "66-69", "69-72", "72-100"]
    ci_of = {}
    def _ci(o, pth):
        if isinstance(o, dict):
            if "ci95" in o and "est" in o and isinstance(o["ci95"], list):
                ci_of["|".join(pth + ["est"])] = o["ci95"]
            for kk, vv in o.items():
                _ci(vv, pth + [str(kk)])
    for tt in TOP:
        if tt in A[KEY]:
            _ci(A[KEY][tt], [tt])
    for s in ("fast", "slow"):
        vs = {(f, p): get("%s_%d_%d" % (s, f, p)) for f, p in VARIANTS[s]}
        sfiles = set(st[s])
        reached = set()                                              # (class, band label) cells that at least one file of the tested stratum contributes seconds to (native)
        for fn in sfiles:
            v = nat["tally"].get(fn)
            if v and "rec" in v:
                for bi in range(len(LAB)):
                    if v["rec"][bi, 0] > 0:
                        reached.add((cls_of.get(fn), LAB[bi]))
        leaves = {}
        for k, v in nat["nums"].items():
            per = {fp: vs[fp]["nums"].get(k) for fp in vs}
            kd = kind_of(k)
            c = {"native": v, "kind": kd, "perVariant": {"%d,%d" % fp: per[fp] for fp in vs}, "b": _bracket(per, v)}
            chg = [per[fp] - v for fp in vs if isinstance(per[fp], (int, float))]
            c["signedMeanChange"] = float(np.mean(chg)) if chg else None
            c["supportLostIn"] = ["%d,%d" % fp for fp in vs if per[fp] is None]
            parts = k.split("|")
            if parts[0] == "cells" and len(parts) >= 3 and (parts[1], parts[2]) not in reached:
                c["notReached"] = True; c["b"] = None; kd = "supportOnly"; c["kind"] = kd
            elif parts[0] == "cellsByEra" and len(parts) >= 4 and (parts[2], parts[3]) not in reached:
                c["notReached"] = True; c["b"] = None; kd = "supportOnly"; c["kind"] = kd
            if k in ci_of and v is not None:
                lo, hi = ci_of[k]
                c["thinnedOutsideNativeCi95"] = ["%d,%d" % fp for fp in vs if isinstance(per[fp], (int, float)) and lo is not None and hi is not None and not (lo <= per[fp] <= hi)]
            if c["b"] is None or kd == "supportOnly":
                c["flag"] = None
            elif kd == "ratio":
                c["flag"] = bool(c["b"] > FLAG_RATIO)
            elif kd == "rate100":
                c["flag"] = bool(v and c["b"] / abs(v) > FLAG_RATE_PCT)
            else:
                if "Per100km" in k:                                   # units s per 100 km: 1 % of the native warm estimate (absolute 0.005 when that is 0)
                    ref = nat["nums"].get(k.rsplit("|", 1)[0] + "|est|warm")
                    c["flag"] = bool(c["b"] > FLAG_CONTRAST) if not ref else bool(c["b"] / abs(ref) > FLAG_RATE_PCT)
                else:
                    c["flag"] = bool(c["b"] > FLAG_CONTRAST)
            leaves[k] = c
            if kd == "contrast" and v is not None:
                for fp in vs:
                    x = per[fp]
                    if isinstance(x, (int, float)) and v != 0 and x * v < 0 and abs(v) > FLAG_CONTRAST and abs(x) > FLAG_CONTRAST:
                        escalate.append({"stratum": s, "leaf": k, "variant": "%d,%d" % fp, "reason": "contrast sign change"})
            cell_ok = ((parts[0] == "cells" and len(parts) >= 3 and nat["strs"].get("|".join(parts[:3]) + "|status") == "supported") or (parts[0] == "cellsByEra" and len(parts) >= 4 and nat["strs"].get("|".join(parts[:4]) + "|status") == "supported"))
            if "ppAtMaxShare" in k and kd == "ratio" and c["b"] is not None and cell_ok:
                for fp in vs:
                    x = per[fp]
                    if isinstance(x, (int, float)) and abs(x - v) > ESC_PP_MAX:
                        escalate.append({"stratum": s, "leaf": k, "variant": "%d,%d" % fp, "reason": "ppAtMaxShare change > 0.05"})
        flips = {k: {"%d,%d" % fp: vs[fp]["strs"].get(k) for fp in vs} for k, v in nat["strs"].items() if any(vs[fp]["strs"].get(k) != v for fp in vs)}
        for k, v in flips.items():
            inv = nat["strs"][k] == "supported" or any(x == "supported" for x in v.values())
            (escalate if inv else []).append({"stratum": s, "leaf": k, "reason": "cell status change involving 'supported'", "variants": v})
        diag = {}
        for fp, r in vs.items():
            moved = 0
            for fn, v in nat["tally"].items():
                u = r["tally"].get(fn)
                if "rec" in v and u and "rec" in u:
                    a_, b_ = v["rec"][:, 0].sum(), u["rec"][:, 0].sum()
                    if a_ and abs(b_ - a_) / a_ > 0.02:
                        moved += 1
            lost = gained = 0.0; viol = []
            for fn, v in nat["tally"].items():
                u = r["tally"].get(fn)
                if "rec" in v and u and "rec" in u:
                    d_ = u["rec"][:, 0] - v["rec"][:, 0]
                    lost += float(-d_[d_ < 0].sum()); gained += float(d_[d_ > 0].sum())
                    if u["rec"][:, 0].sum() > v["rec"][:, 0].sum() + 1e-9 or u["rec"][:, 5].sum() > v["rec"][:, 5].sum() + 1e-9:
                        viol.append(fn)
            if viol:
                raise SystemExit("STOP: SoC-bearing or power seconds INCREASED under thinning (monotonicity violated) for %s" % viol[:5])
            diag["%d,%d" % fp] = {"grossBandSecondsLost": lost, "grossBandSecondsGained": gained, "monotonicityViolations": 0, "drivesSecondsChangedOver2pct": moved, "statusFlips": sum(1 for k in flips if flips[k].get("%d,%d" % fp) != nat["strs"][k])}
        out["strata"][s] = {"nDrives": len(st[s]), "leaves": leaves, "statusFlips": flips, "diagnostics": diag, "flagged": [k for k, c in leaves.items() if c.get("flag")]}
    fp_after = _fingerprints()
    out["controls"]["unchangedAfter"] = fp_before == fp_after
    out["controls"]["frameCheck"] = fc
    gates["controlsUnchanged"] = {"passed": fp_before == fp_after}
    out["gates"] = gates; out["escalate"] = escalate; out["timing"] = {"seconds": round(time.time() - t0)}
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1, default=float)
    ok = gates["G1"]["passed"] and gates["G2a"]["passed"] and gates["coverage"]["passed"] and gates["controlsUnchanged"]["passed"]
    print("wrote", out_path, json.dumps({"G1": gates["G1"]["passed"], "G2a": gates["G2a"]["passed"], "coverage": gates["coverage"]["passed"], "nEscalate": len(escalate)}))
    return 0 if ok else 3


def leaf_from(res):
    out = {"_provenance": "GENERATED by tools/soc_ceiling_decimation.py (M880, spec analyses/M880_spec.md). Do not hand-edit. A decimation resolution bracket on data already seen: the released M847 extract and build run on frames and raw power reads thinned for one cadence stratum; never applied to a displayed value, never a correction, never a cadence effect.",
           "wording": "decimation resolution bracket (thinned), partial: the frame and power-channel tallies only; thermal class, canonical flags, logger era and the drive set come from the master and are not reached; point estimates only (intervals not bracketed); the contrast stays a difference between thermal classes (season, route, load, SoC ceiling and period move together), never a temperature effect",
           "definition": "b = max over f of the mean over phases of |S(native) - S(f, phase)|; fast f = 2, 3 (all phases), slow f = 2; the files of one stratum are thinned (every column), all others stay native",
           "gates": res["gates"], "population": res["population"], "strata": {}, "escalate": res["escalate"],
           "basis": {"masterMd5": res["masterMd5"], "specSha256": res["specSha256"], "m847SpecSha256": res.get("m847SpecSha256"), "nativeLeafSha256": res.get("nativeLeafSha256")},
           "provenance": {"masterMd5": res["masterMd5"], "specSha256": res["specSha256"], "scriptSha256": res["scriptSha256"], "timing": res["timing"]},
           "displayStatus": "not displayed in this milestone (a later step after a rendered-text check)"}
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
    if not (g["G1"]["passed"] and g["G2a"]["passed"] and g["coverage"]["passed"] and g["controlsUnchanged"]["passed"]):
        raise SystemExit("STOP: a gate of the result failed")
    if res["masterMd5"] != hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest():
        raise SystemExit("STOP: the result is not keyed to the current master MD5")
    if res["specSha256"] != hashlib.sha256(open(SPEC, "rb").read()).hexdigest():
        raise SystemExit("STOP: the result was built under a different spec text")
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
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
