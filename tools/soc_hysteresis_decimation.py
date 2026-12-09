#!/usr/bin/env python3
"""M875 (analyses/M875_spec.md Rev 2, N-11 family 4, block A only): decimation resolution bracket b for the displayed `socHysteresis` leaves.
The released `compute_summary_arrays._soc_hysteresis_summary(dm, frame_loader)` runs UNCHANGED on a drive-master subset and a WRAPPED frame loader that thins every column
(tools/powerduration_decimation.thin_frame: per column, the non-missing samples are numbered k = 0, 1, ... and kept iff k mod f = p; all rows kept).
b = max over f of the mean over phases of |S(native) - S(f, phase)|, computed only over cells supported (n >= 30) natively and in every variant of the stratum.
A sensitivity on data already seen: never applied to a displayed value, never a correction, never a cadence effect; probabilities move mechanically with the grid density.
The block uses the stored rpm > 500 gate of the legacy block (not changed here). Modes: --pilot [N] | --run OUT.json [--workers 8] [--limit N] | --splice OUT.json"""
import concurrent.futures as cf, copy, hashlib, json, os, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import powerduration_decimation as PDD

SPEC = os.path.join(ROOT, "analyses", "M875_spec.md")
KEY, LEAF = "socHysteresis", "decimationBracket"
VARIANTS = {"fast": PDD.VARIANTS_FAST, "slow": PDD.VARIANTS_SLOW}
RAW_ONLY = os.environ.get("XT_RAW_ONLY") or next((p for p in (os.path.join(ROOT, "raw_only"), os.path.join(ROOT, "..", "xtrail-repo", "raw_only")) if os.path.isdir(p)), None)
FLAG_PCT = 0.01
COUNTS = ("nDrivesCovered", "nAtRiskStart", "nStarts", "nAtRiskStop", "nStops")
_CTX = {}
BASIS_RPM = None                    # None = the one rule (default of the released function); 500 only for the explicit former-gate record


def _ctx():
    if not _CTX:
        import compute_summary_arrays as C
        import drive_raw_cache as drc
        _CTX["C"] = C
        _CTX["fl"] = drc.make_frame_loader(raw_dir=os.path.abspath(RAW_ONLY))
        _CTX["dm"] = pd.read_csv("drive_master.csv", low_memory=False)
    return _CTX


def _wrap(fl, f, p):
    if f == 1:
        return fl
    return lambda fn: (lambda fr: None if fr is None else PDD.thin_frame(fr, f, p))(fl(fn))


def flatten(b):
    """the displayed leaves of the block (spec section 3): counts, every probability cell, the marginals, the contrast."""
    o = {}
    if not b:
        return o
    for k in COUNTS:
        o[k] = b.get(k)
    for tab, pre in (("startProbBySocSpeed", "start"), ("stopProbBySocSpeed", "stop")):
        for r in b.get(tab) or []:
            o["%s|%g|%s|prob" % (pre, r["socBin"], r["speedBand"])] = r["prob"]
            o["%s|%g|%s|n" % (pre, r["socBin"], r["speedBand"])] = r["n"]
    for tab, pre in (("startProbBySoc", "startM"), ("stopProbBySoc", "stopM")):
        for r in b.get(tab) or []:
            o["%s|%g|prob" % (pre, r["socBin"])] = r["prob"]
            o["%s|%g|n" % (pre, r["socBin"])] = r["n"]
    for i, c in enumerate(b.get("stationaryVsHighwayContrast") or []):
        o["contrast|%g|ratio" % c["socBin"]] = c["ratio"]
    o["contrastTop5|bins"] = tuple(sorted(c["socBin"] for c in (b.get("stationaryVsHighwayContrast") or [])))
    return o


def _transitions_diag(C, fr):
    """tool-side diagnostics of one frame (not used for any statistic): valid grid seconds, transition times, bridged transitions (> 1 s between consecutive retained seconds)."""
    g = C._soc_hysteresis_grid(fr)
    if g is None:
        return None
    g = g.dropna(subset=["rpm", "soc"])
    if len(g) < 5:
        return {"valid": int(len(g)), "trans": [], "bridged": 0}
    on = C._ER.engine_on(g["rpm"].to_numpy())                                          # M876: the one engine On/Off rule, the same state the released function uses by default
    idx = g.index.to_numpy().astype("datetime64[ns]").astype("int64") / 1e9
    tr = np.flatnonzero(on[1:] != on[:-1]) + 1
    gaps = np.diff(idx)
    return {"valid": int(len(g)), "trans": [float(idx[i]) for i in tr], "bridged": int(sum(1 for i in tr if gaps[i - 1] > 1.0 + 1e-9))}


def _task(a):
    files, f, p, tag = a
    x = _ctx(); C = x["C"]
    dm = x["dm"][x["dm"]["file"].isin(files)]
    fl = _wrap(x["fl"], f, p)
    t0 = time.time()
    leaves = flatten(C._soc_hysteresis_summary(dm, frame_loader=fl))
    return {"tag": tag, "f": f, "p": p, "leaves": leaves, "n": len(dm), "seconds": round(time.time() - t0, 1)}


def _diag_task(a):
    files, f, p, tag = a
    x = _ctx(); C = x["C"]
    out = {"tag": tag, "validNative": 0, "validThin": 0, "transNative": 0, "transThin": 0, "bridgedThin": 0, "bridgedNative": 0, "lost": 0, "gained": 0, "drivesLost": 0}
    rpm_periods = []
    for fn in files:
        fr = x["fl"](fn)
        if fr is None:
            continue
        dn = _transitions_diag(C, fr)
        dt = _transitions_diag(C, PDD.thin_frame(fr, f, p) if f > 1 else fr)
        if dn is None:
            continue
        out["validNative"] += dn["valid"]; out["transNative"] += len(dn["trans"]); out["bridgedNative"] += dn["bridged"]
        if dt is None or dt["valid"] < 5:
            out["drivesLost"] += 1
            out["lost"] += len(dn["trans"])
            continue
        out["validThin"] += dt["valid"]; out["transThin"] += len(dt["trans"]); out["bridgedThin"] += dt["bridged"]
        tol = float(f)                                                                   # matching window: f seconds (a deviation from the spec R5 text, f x the native rpm period; diagnostic only; greedy, type-agnostic)
        a_, b_ = np.array(dn["trans"]), np.array(dt["trans"])
        used = np.zeros(len(b_), bool)
        for t in a_:
            if len(b_):
                j = np.argmin(np.where(used, np.inf, np.abs(b_ - t)))
                if (not used[j]) and abs(b_[j] - t) <= tol:
                    used[j] = True
                    continue
            out["lost"] += 1
        out["gained"] += int((~used).sum())
    return out


def _bracket(per, native):
    byf = {}
    for (f, p), v in per.items():
        if isinstance(v, (int, float)) and isinstance(native, (int, float)):
            byf.setdefault(f, []).append(abs(native - v))
    return None if not byf else float(max(np.mean(x) for x in byf.values()))


def run(out_path, workers=8, limit=None):
    import compute_summary_arrays as C
    t0 = time.time()
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    cr = pd.read_csv("cadence_regime.csv", keep_default_na=False)
    reg = {r["file"]: (r["regime"] or None) for r in cr.to_dict("records")}
    st = {"fast": [], "slow": [], "unknown": []}
    for fn in dm["file"]:
        st[reg.get(fn) if reg.get(fn) in ("fast", "slow") else "unknown"].append(fn)
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    allfiles = list(dm["file"])
    if limit:
        st = {k: v[:limit] for k, v in st.items()}
        allfiles = allfiles[:limit]
    jobs = [(allfiles, 1, 0, "full")]
    for s in ("fast", "slow", "unknown"):
        if st[s]:
            jobs.append((st[s], 1, 0, s + "_native"))
    for s in ("fast", "slow"):
        for f, p in VARIANTS[s]:
            jobs.append((st[s], f, p, "%s_%d_%d" % (s, f, p)))
    res = []
    with cf.ProcessPoolExecutor(max_workers=workers) as ex:
        for n, r in enumerate(ex.map(_task, jobs, chunksize=1), 1):
            res.append(r)
            print(n, "of", len(jobs), round(time.time() - t0), "s", r["tag"], r["seconds"], flush=True)
    djobs = [(st[s], f, p, "%s_%d_%d" % (s, f, p)) for s in ("fast", "slow") for f, p in VARIANTS[s]]
    with cf.ProcessPoolExecutor(max_workers=workers) as ex:
        diags = list(ex.map(_diag_task, djobs, chunksize=1))
    get = lambda tag: next(r for r in res if r["tag"] == tag)["leaves"]
    stored = flatten(A[KEY])
    full = get("full")
    miss = [k for k in stored if stored[k] != full.get(k)] if not limit else None
    gates = {"G2a": {"passed": (not miss) if miss is not None else None, "nMisses": (len(miss) if miss is not None else None), "examples": ([(k, stored[k], full.get(k)) for k in miss[:5]] if miss else [])},
             "G2b": {k: {"sumOfStrata": sum((get(s + "_native").get(k) or 0) for s in ("fast", "slow", "unknown") if st[s]), "full": full.get(k)} for k in COUNTS if k != "nDrivesCovered"},
             "G1": {"passed": True, "note": "f = 1 returns the unwrapped frame loader (executed as the equality of the full-corpus native call with the stored block, G2a)"},
             "cadenceRegimeSha256": hashlib.sha256(open("cadence_regime.csv", "rb").read()).hexdigest()}
    gates["G2b"]["passed"] = all(v["sumOfStrata"] == v["full"] for v in gates["G2b"].values() if isinstance(v, dict))
    out = {"milestone": "M875", "block": "A (socHysteresis)", "specSha256": hashlib.sha256(open(SPEC, "rb").read()).hexdigest(), "masterMd5": hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest(),
           "scriptSha256": {fn: hashlib.sha256(open(os.path.join(ROOT, "tools", fn), "rb").read()).hexdigest()[:16] for fn in ("soc_hysteresis_decimation.py", "powerduration_decimation.py")},
           "population": {k: len(v) for k, v in st.items()}, "gates": gates, "strata": {}, "diagnostics": diags, "limitedRun": bool(limit), "basisRpmGate": int(C._ER.THRESHOLD_RPM) if BASIS_RPM is None else int(BASIS_RPM), "basisStatus": "pre-unification" if BASIS_RPM == 500 else "unified (M876): the one engine On/Off rule",
           "note": ("at the rpm > 500 gate stored in the legacy block (pre-unification record)" if BASIS_RPM == 500 else "at the one engine On/Off rule, rpm > %d" % int(C._ER.THRESHOLD_RPM)) + "; probabilities move mechanically with the grid density"}
    for s in ("fast", "slow"):
        nat = get(s + "_native")
        vs = {(f, p): get("%s_%d_%d" % (s, f, p)) for f, p in VARIANTS[s]}
        prob_keys = [k for k in nat if k.endswith("|prob")]
        tables = {}
        for k in prob_keys:
            nkey = k[:-5] + "|n"
            nat_n = nat.get(nkey, 0)
            sup_all = nat_n >= 30 and all((vs[fp].get(nkey) or 0) >= 30 for fp in vs)
            tab = k.split("|")[0]
            c = {"native": nat[k], "nNative": nat_n, "supportedInEveryVariant": bool(sup_all), "perVariant": {"%d,%d" % fp: vs[fp].get(k) for fp in vs}}
            if sup_all:
                c["b"] = _bracket({fp: vs[fp].get(k) for fp in vs}, nat[k])
                vals = [vs[fp].get(k) for fp in vs if vs[fp].get(k) is not None]
                c["signedMeanChange"] = float(np.mean([v - nat[k] for v in vals])) if vals else None
            elif nat_n >= 30:
                c["b"] = None
                c["supportLostIn"] = ["%d,%d" % fp for fp in vs if (vs[fp].get(nkey) or 0) < 30]
            tables.setdefault(tab, {})[k] = c
        summ = {}
        for tab, cells in tables.items():
            bs = [(k, c["b"]) for k, c in cells.items() if c.get("b") is not None]
            sg = [c["signedMeanChange"] for c in cells.values() if c.get("signedMeanChange") is not None]
            summ[tab] = {"nCellsDisplayedNative": sum(1 for c in cells.values() if c["nNative"] >= 30), "nCellsWithB": len(bs), "nSupportLost": sum(1 for c in cells.values() if c.get("supportLostIn")),
                         "medianB": (float(np.median([b for _, b in bs])) if bs else None), "maxB": (max(bs, key=lambda x: x[1])[1] if bs else None), "maxBCell": (max(bs, key=lambda x: x[1])[0] if bs else None),
                         "meanSignedChange": (float(np.mean(sg)) if sg else None)}
        counts = {k: {"native": nat.get(k), "b": _bracket({fp: vs[fp].get(k) for fp in vs}, nat.get(k)), "perVariant": {"%d,%d" % fp: vs[fp].get(k) for fp in vs}} for k in COUNTS}
        contrast = {k: {"native": v, "perVariant": {"%d,%d" % fp: vs[fp].get(k) for fp in vs}} for k, v in nat.items() if k.startswith("contrast")}
        top5 = {"native": nat.get("contrastTop5|bins"), "perVariant": {"%d,%d" % fp: vs[fp].get("contrastTop5|bins") for fp in vs}}
        top5["membershipChanged"] = {k: (v != top5["native"]) for k, v in top5["perVariant"].items()}
        dg = {d["tag"]: d for d in diags if d["tag"].startswith(s + "_")}
        flags = {}
        for tag, d in dg.items():
            dropped = 1 - d["validThin"] / d["validNative"] if d["validNative"] else None
            bridged_share = d["bridgedThin"] / d["transThin"] if d["transThin"] else None
            flags[tag] = {"droppedValidGridSecondsShare": dropped, "bridgedTransitionShare": bridged_share, "gridDensityLimited": bool((dropped or 0) > FLAG_PCT or (bridged_share or 0) > FLAG_PCT),
                          "transitionsNative": d["transNative"], "transitionsThinned": d["transThin"], "transitionsLost": d["lost"], "transitionsGained": d["gained"], "drivesLost": d["drivesLost"]}
        floor_cells = [{"cell": k, "nNative": c["nNative"], "supportLostIn": c["supportLostIn"]} for tab in tables.values() for k, c in tab.items() if c.get("supportLostIn") and c["nNative"] < 40]
        out["strata"][s] = {"floorCells": floor_cells, "nDrives": len(st[s]), "nDays": int(dm[dm["file"].isin(st[s])]["date"].astype(str).str[:10].nunique()), "tables": tables, "tableSummary": summ, "counts": counts, "contrast": contrast, "contrastTop5": top5, "diagnostics": flags}
    out["timing"] = {"seconds": round(time.time() - t0)}
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1, default=float)
    print("wrote", out_path, json.dumps({k: v for k, v in gates.items() if k != "cadenceRegimeSha256"})[:500])
    return 0 if (limit or (gates["G2a"]["passed"] and gates["G2b"]["passed"])) else 3


def leaf_from(res):
    out = {"_provenance": "GENERATED by tools/soc_hysteresis_decimation.py (M875, spec analyses/M875_spec.md Rev 2). Do not hand-edit. A decimation resolution bracket on data already seen: the released _soc_hysteresis_summary run on thinned frames (every column thinned together); never applied to a displayed value, never a correction, never a cadence effect.",
           "basisRpmGate": res["basisRpmGate"], "basisStatus": res["basisStatus"],
           "wording": "decimation resolution bracket (thinned); " + ("at the rpm > 500 gate stored in the legacy block (spec R4); the block is to be recomputed at the one rule rpm > 400 (owner 2026-12-09)" if res["basisRpmGate"] == 500 else "at the one engine On/Off rule, rpm > %d (owner 2026-12-09; M876 re-run of the frozen M875 spec and script)" % res["basisRpmGate"]) + "; probabilities move mechanically with the grid density (the per-second denominator is the number of grid seconds); no displayed interval; magnitude only; 'support lost', never zero",
           "definition": "b = max over f of the mean over phases of |S(native) - S(f, phase)| over cells supported (n >= 30) natively and in every variant of the stratum; f = 2, 3 (all phases) fast, f = 2 slow (its own b, never borrowed); cells lost in any variant are named with no b; per table the median and the maximum of b with the cell named, no headline; signed mean change beside b",
           "gates": res["gates"], "population": res["population"], "strata": res["strata"], "note": res["note"], "reportableLimit": "a cell at the n >= 30 display floor (listed per stratum in floorCells) loses support in some thinned variants and can leave the top-5 contrast; its rank is not robust to thinning; the floor is not raised after the result (M876 Director decision, spec Rev 2.1 D3)", "blockB": "socEpisodes is NOT bracketed here (its own later milestone); socHysteresisV2, startRatioClustered and rf_efc are out of scope (named)",
           "provenance": {"masterMd5": res["masterMd5"], "specSha256": res["specSha256"], "scriptSha256": res["scriptSha256"], "timing": res["timing"]},
           "displayStatus": "not displayed in this milestone (a later step after a rendered-text check)"}
    for s in out["strata"].values():
        for tab in s["tables"].values():
            for c in tab.values():
                if c.get("b") is not None:
                    c["b"] = round(c["b"], 6)
        for c in s["counts"].values():
            c["b"] = None if c["b"] is None else round(c["b"], 4)
    return out


def splice(result_path):
    res = json.load(open(result_path, encoding="utf-8"))
    if not (res["gates"]["G2a"]["passed"] and res["gates"]["G2b"]["passed"]) or res.get("limitedRun"):
        raise SystemExit("STOP: a gate of the result failed or the run was limited")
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
    if "--pilot" in argv:
        n = int(argv[argv.index("--pilot") + 1]) if len(argv) > argv.index("--pilot") + 1 else 10
        dm = pd.read_csv("drive_master.csv", low_memory=False)
        t0 = time.time()
        r = _task((list(dm["file"])[:n], 2, 0, "pilot"))
        print("pilot drives", n, "seconds", round(time.time() - t0, 1), "per drive", round((time.time() - t0) / n, 2))
        return 0
    if "--splice" in argv:
        splice(argv[argv.index("--splice") + 1])
        return 0
    if "--run" in argv:
        lim = int(argv[argv.index("--limit") + 1]) if "--limit" in argv else None
        wk = int(argv[argv.index("--workers") + 1]) if "--workers" in argv else 8
        return run(argv[argv.index("--run") + 1], workers=wk, limit=lim)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
