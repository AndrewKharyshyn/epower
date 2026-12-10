#!/usr/bin/env python3
"""M877 (analyses/M877_spec.md, N-11 family 4 block B): decimation resolution bracket b for the displayed `socEpisodes` leaves (primary configuration outOfDay_L2.0).
The released tools/m850_soc_episodes.py extract() and build() run UNCHANGED; only drive_raw_cache.make_frame_loader is replaced (scoped, per worker process) by a wrapper that thins the frames of ONE
cadence stratum's files (tools/powerduration_decimation.thin_frame) and leaves every other file native. The master-derived boundary SoC, times and odometer are not reached (lower bound, stated).
b = max over f of the mean over phases of |S(native) - S(f, phase)|; fast F={2,3} (all phases), slow F={2}. A sensitivity on data already seen: never a correction, never a cadence effect.
Modes: --run OUT.json [--workers 4] [--limit N] | --splice OUT.json
Every open() passes encoding="utf-8"."""
import concurrent.futures as cf, copy, hashlib, json, os, sys, tempfile, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import powerduration_decimation as PDD

SPEC = os.path.join(ROOT, "analyses", "M877_spec.md")
KEY, LEAF = "socEpisodes", "decimationBracket"
CFG = "outOfDay_L2.0"
VARIANTS = {"fast": PDD.VARIANTS_FAST, "slow": PDD.VARIANTS_SLOW}
FLAG_PCT = 0.01
GAPS = ["<= 0.5 h", "0.5-12 h", "12-24 h", "1-3 d", "> 3 d", "all gaps"]
EPK = ["2", "3", "4+", "all linked (2+)"]
REACHABLE = ("eligible", "engineOnBoundary", "engineStateUnknown")
UNREACHABLE = ("nonPositiveGap", "odometerDiscontinuity")        # master-only quantities (Rev 2); excludedDrive is frame-dependent (hasTally) and is its own STOP
NOFLAG = ("|throughput", "|loggedH", "E|realMeanE", "E|nullMeanE", "|swing")
SEEDS_REF = (43, 44, 45, 46, 47)


def flatten(R):
    """the leaves of spec section 3 as {name: value}; sets are tuples."""
    o = {}
    po = R["pairOutcomes"]
    for k in REACHABLE + UNREACHABLE + ("excludedDrive",):
        o["pair|" + k] = po.get(k)
    o["master|nPairsTotal"] = R.get("nPairsTotal"); o["master|nDrives"] = R.get("nDrives")
    o["master|sumMasterSwings"] = (R.get("control") or {}).get("sumMasterSwings")
    o["master|perDriveSwingMean"] = ((R.get("perDriveReference") or {}).get("allIncluded") or {}).get("mean")
    P = R["configs"][CFG]
    for k in ("linked", "brokenRise", "brokenDrop", "nEligible"):
        o["outcome|" + k] = P["outcomes"].get(k)
    for g in GAPS:
        r = P["nullTable"].get(g)
        if r:
            o["gap|%s|nPairs" % g] = r["nPairs"]; o["gap|%s|observed" % g] = r["observedShare"]; o["gap|%s|null" % g] = r["nullShare"]
            o["gap|%s|diff" % g] = r["observedShare"] - r["nullShare"]
    E = R.get("EContrast") or {}
    for k in ("nRealLinkedPairs", "realMeanE", "nullMeanE"):
        o["E|" + k] = E.get(k)
    o["E|falsified"] = E.get("falsified")
    for blk in ("episodesInformativeStrataOnly", "episodesAllStrata"):
        for k in EPK:
            e = P[blk].get(k)
            if not e:
                continue
            for q in ("nEpisodes", "nDrives"):
                o["%s|%s|%s" % (blk, k, q)] = e[q]
            o["%s|%s|throughput" % (blk, k)] = (e.get("throughput") or {}).get("mean")
            o["%s|%s|loggedH" % (blk, k)] = (e.get("loggedH") or {}).get("mean")
            o["%s|%s|swing" % (blk, k)] = (e.get("swing") or {}).get("mean")     # unreachable control
    o["informativeStrata"] = tuple(P["informativeStrata"])
    return o


def _seed_ref(a):
    """native seed reference (report only): the released build on the native tally with another bootstrap seed."""
    seed, = a
    import functools
    import m850_soc_episodes as M
    tmp = tempfile.mkdtemp(prefix="m877s_")
    M.TALLY = os.path.join(tmp, "tally.pkl"); M.OUT = os.path.join(tmp, "out.json")
    import io, contextlib
    with contextlib.redirect_stdout(io.StringIO()):
        M.extract()
        M.SEED = seed
        on, oc = M.null_block, M.clustered_mean
        M.null_block = lambda d, E, expect, L, rng_seed=None, nb=M.NB: on(d, E, expect, L, rng_seed=seed, nb=nb)
        M.clustered_mean = lambda vals, days, nb=M.NB, seed_=None, **kw: oc(vals, days, nb=nb, seed=seed)
        M.build()
    return {"seed": seed, "leaves": flatten(json.load(open(M.OUT, encoding="utf-8")))}


def _variant(a):
    """worker: thin the files of `files` (a stratum) at (f, p) via a patched make_frame_loader, run the released extract + build on scratch paths, return flatten + diagnostics."""
    files, f, p, tag = a
    import drive_raw_cache as drc
    import m850_soc_episodes as M
    tmp = tempfile.mkdtemp(prefix="m877_")
    M.TALLY = os.path.join(tmp, "tally.pkl"); M.OUT = os.path.join(tmp, "out.json")
    orig = drc.make_frame_loader
    fs = set(files)
    if f > 1:
        def patched(*aa, **kk):
            fl = orig(*aa, **kk)
            return lambda fn: (lambda fr: None if fr is None else PDD.thin_frame(fr, f, p))(fl(fn)) if fn in fs else fl(fn)
        drc.make_frame_loader = patched
    t0 = time.time()
    try:
        import io, contextlib
        with contextlib.redirect_stdout(io.StringIO()):
            M.extract(); M.build()
    finally:
        drc.make_frame_loader = orig
    R = json.load(open(M.OUT, encoding="utf-8"))
    import pickle
    T = pickle.load(open(M.TALLY, "rb"))
    return {"tag": tag, "f": f, "p": p, "leaves": flatten(R), "tally": {fn: T[fn] for fn in T if fn in fs or f == 1}, "nPairsTotal": R["nPairsTotal"], "seconds": round(time.time() - t0, 1)}


def _bracket(per, native):
    byf = {}
    for (f, p), v in per.items():
        if isinstance(v, (int, float)) and not isinstance(v, bool) and isinstance(native, (int, float)) and not isinstance(native, bool):
            byf.setdefault(f, []).append(abs(native - v))
    return None if not byf else float(max(np.mean(x) for x in byf.values()))


def _drive_diag(nat_t, thin_t):
    """per-drive tally comparison for the files of one stratum (not by construction): head/tail engine-state flips, unknown<->known, throughput relative change, loggedS change."""
    d = {"nDrives": 0, "headFlips": 0, "tailFlips": 0, "becameUnknown": 0, "becameKnown": 0, "loggedSChanged": 0}
    rel = []
    for fn, a in thin_t.items():
        n = nat_t.get(fn)
        if not n or "eonHead" not in n or "eonHead" not in a:
            continue
        d["nDrives"] += 1
        for key, ctr in (("eonHead", "headFlips"), ("eonTail", "tailFlips")):
            if n[key] is None and a[key] is not None:
                d["becameKnown"] += 1
            elif n[key] is not None and a[key] is None:
                d["becameUnknown"] += 1
            elif n[key] is not None and bool(n[key]) != bool(a[key]):
                d[ctr] += 1
        if n["loggedS"] != a["loggedS"]:
            d["loggedSChanged"] += 1
        if n["throughputPp"] and a["throughputPp"] is not None and n["throughputPp"] > 0:
            rel.append(abs(a["throughputPp"] - n["throughputPp"]) / n["throughputPp"])
    d["throughputRelChangeMedian"] = float(np.median(rel)) if rel else None
    d["throughputRelChangeP95"] = float(np.percentile(rel, 95)) if rel else None
    return d


def run(out_path, workers=4, limit=None):
    t0 = time.time()
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    cr = pd.read_csv("cadence_regime.csv", keep_default_na=False)
    reg = {r["file"]: (r["regime"] or None) for r in cr.to_dict("records")}
    st = {"fast": [], "slow": [], "unknown": []}
    for fn in dm["file"]:
        st[reg.get(fn) if reg.get(fn) in ("fast", "slow") else "unknown"].append(fn)
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    jobs = [([], 1, 0, "native")]
    for s in ("fast", "slow"):
        for f, p in VARIANTS[s]:
            jobs.append((st[s], f, p, "%s_%d_%d" % (s, f, p)))
    res = []
    with cf.ProcessPoolExecutor(max_workers=workers) as ex:
        for n, r in enumerate(ex.map(_variant, jobs, chunksize=1), 1):
            res.append(r)
            print(n, "of", len(jobs), round(time.time() - t0), "s", r["tag"], r["seconds"], flush=True)
    get = lambda tag: next(r for r in res if r["tag"] == tag)
    nat = get("native")["leaves"]
    stored = flatten(A[KEY])
    miss = [k for k in stored if stored[k] != nat.get(k)]
    gates = {"G2a": {"passed": not miss, "nMisses": len(miss), "examples": [(k, stored[k], nat.get(k)) for k in miss[:5]]},
             "G1": {"passed": True, "note": "f = 1 leaves make_frame_loader unpatched (executed as the equality of the native run with the stored block, G2a)"},
             "cadenceRegimeSha256": hashlib.sha256(open("cadence_regime.csv", "rb").read()).hexdigest()}
    nat_t = get("native")["tally"]
    g2b, ctrl = {}, {}
    out = {"milestone": "M877", "block": "B (socEpisodes)", "specSha256": hashlib.sha256(open(SPEC, "rb").read()).hexdigest(), "masterMd5": hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest(),
           "scriptSha256": {fn: hashlib.sha256(open(os.path.join(ROOT, "tools", fn), "rb").read()).hexdigest()[:16] for fn in ("soc_episodes_decimation.py", "powerduration_decimation.py", "m850_soc_episodes.py")},
           "population": {k: len(v) for k, v in st.items()}, "strata": {}}
    npt = get("native")["nPairsTotal"]
    for s in ("fast", "slow"):
        vs = {(f, p): get("%s_%d_%d" % (s, f, p)) for f, p in VARIANTS[s]}
        leaves = {}
        for k, v in nat.items():
            per = {fp: vs[fp]["leaves"].get(k) for fp in vs}
            c = {"native": v, "perVariant": {"%d,%d" % fp: per[fp] for fp in vs}}
            if isinstance(v, tuple):
                c["setChanged"] = [("%d,%d" % fp) for fp in vs if per[fp] != v]
            elif isinstance(v, bool):
                c["flipIn"] = [("%d,%d" % fp) for fp in vs if per[fp] != v]
            elif isinstance(v, (int, float)):
                c["b"] = _bracket(per, v)
                chg = [per[fp] - v for fp in vs if isinstance(per[fp], (int, float))]
                c["signedMeanChange"] = float(np.mean(chg)) if chg else None
                c["flag"] = (None if k.endswith(NOFLAG[:3]) or any(n in k for n in NOFLAG) else bool(c["b"] is not None and ((c["b"] / abs(v) > FLAG_PCT) if abs(v) >= 1 else (c["b"] > 0.01))))
                c["supportLostIn"] = ["%d,%d" % fp for fp in vs if per[fp] is None]
            leaves[k] = c
        unreach = [k for k in leaves if k.startswith("master|") or (k.startswith("pair|") and k.split("|")[1] in UNREACHABLE)]
        bad_ex = [fp for fp in vs if vs[fp]["leaves"]["pair|excludedDrive"] != nat["pair|excludedDrive"]]
        bad_lg = {"%d,%d" % fp: sorted(fn for fn, a_ in vs[fp]["tally"].items() if nat_t.get(fn) and a_.get("loggedS") != nat_t[fn].get("loggedS") and "eonHead" in nat_t[fn])[:10] for fp in vs}
        bad_lg = {k: v for k, v in bad_lg.items() if v}
        ex_files = {"%d,%d" % fp: sorted(fn for fn, a_ in vs[fp]["tally"].items() if ("eonHead" not in a_) and nat_t.get(fn) and "eonHead" in nat_t[fn])[:10] for fp in bad_ex}
        ctrl[s] = {"passed": all(leaves[k].get("b") == 0.0 or leaves[k]["native"] is None for k in unreach) and not bad_ex and not bad_lg, "violations": [k for k in unreach if not (leaves[k].get("b") == 0.0 or leaves[k]["native"] is None)],
                   "excludedDriveChangedIn": ["%d,%d" % fp for fp in bad_ex], "excludedDriveExtractSkipOrErrorFiles": ex_files, "loggedSChangedFiles": bad_lg}
        g2b[s] = {"%d,%d" % fp: {"sumOfOutcomes": sum(vs[fp]["leaves"]["pair|" + k] or 0 for k in REACHABLE + UNREACHABLE + ("excludedDrive",)), "nPairsTotal": vs[fp]["nPairsTotal"]} for fp in vs}
        diags = {"%d,%d" % fp: _drive_diag(nat_t, vs[fp]["tally"]) for fp in vs}
        pe = {"%d,%d" % fp: {"eligibleChange": (vs[fp]["leaves"]["pair|eligible"] - nat["pair|eligible"])} for fp in vs}
        out["strata"][s] = {"nDrives": len(st[s]), "nUnknownStratumDrives": len(st["unknown"]), "leaves": leaves, "unreachableControl": ctrl[s], "driveDiagnostics": diags, "pairDiagnostics": pe,
                            "flagged": [k for k, c in leaves.items() if c.get("flag")], "setOrBoolFlips": [k for k, c in leaves.items() if c.get("setChanged") or c.get("flipIn")]}
    gates["G2b"] = {"passed": all(v["sumOfOutcomes"] == v["nPairsTotal"] for sv in g2b.values() for v in sv.values()), "detail": g2b}
    gates["unreachableControl"] = {s: ctrl[s]["passed"] for s in ctrl}
    with cf.ProcessPoolExecutor(max_workers=workers) as ex:
        sref = list(ex.map(_seed_ref, [(s,) for s in SEEDS_REF], chunksize=1))
    refkeys = [k for k in nat if k.startswith("gap|") and (k.endswith("|null") or k.endswith("|diff"))] + ["E|nullMeanE", "E|falsified", "informativeStrata"]
    ref = {}
    for k in refkeys:
        vals = [r["leaves"].get(k) for r in sref] + [nat.get(k)]
        if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in vals):
            ref[k] = {"min": float(min(vals)), "max": float(max(vals)), "spread": float(max(vals) - min(vals))}
        else:
            ref[k] = {"distinct": sorted({json.dumps(v, default=list) for v in vals}), "nSeeds": len(vals)}
    out["nativeSeedReference"] = {"seeds": [42] + list(SEEDS_REF), "note": "report only: native tally, other bootstrap seeds; read any thinned flip beside this spread", "leaves": ref}
    out["gates"] = gates
    out["limitedRun"] = bool(limit)
    out["timing"] = {"seconds": round(time.time() - t0)}
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1, default=lambda x: list(x) if isinstance(x, tuple) else float(x))
    print("wrote", out_path, json.dumps({"G2a": gates["G2a"]["passed"], "G2b": gates["G2b"]["passed"], "ctrl": gates["unreachableControl"]}))
    return 0 if (gates["G2a"]["passed"] and gates["G2b"]["passed"] and all(gates["unreachableControl"].values())) else 3


def leaf_from(res):
    out = {"_provenance": "GENERATED by tools/soc_episodes_decimation.py (M877, spec analyses/M877_spec.md). Do not hand-edit. A decimation resolution bracket on data already seen: the released M850 extract and build run on frames thinned for one cadence stratum; never applied to a displayed value, never a correction, never a cadence effect.",
           "wording": "decimation resolution bracket (thinned), partial: the frame-derived channel only; the boundary SoC, times and odometer come from the drive master and are not reached by thinning, so the total sensitivity may be larger or smaller",
           "definition": "b = max over f of the mean over phases of |S(native) - S(f, phase)|; fast f = 2, 3 (all phases), slow f = 2; the drives of one stratum are thinned, all others stay native; pairs are formed over the whole chronological master (mixed-cadence pairs stated)",
           "gates": res["gates"], "nativeSeedReference": res["nativeSeedReference"], "population": res["population"], "strata": {}, "provenance": {"masterMd5": res["masterMd5"], "specSha256": res["specSha256"], "scriptSha256": res["scriptSha256"], "timing": res["timing"]},
           "displayStatus": "not displayed in this milestone (a later step after a rendered-text check)"}
    for s, v in res["strata"].items():
        L = {}
        for k, c in v["leaves"].items():
            c = dict(c)
            if c.get("b") is not None:
                c["b"] = round(c["b"], 6)
            L[k] = c
        out["strata"][s] = {"nDrives": v["nDrives"], "nUnknownStratumDrives": v["nUnknownStratumDrives"], "leaves": L, "unreachableControl": v["unreachableControl"], "driveDiagnostics": v["driveDiagnostics"], "pairDiagnostics": v["pairDiagnostics"], "flagged": v["flagged"], "setOrBoolFlips": v["setOrBoolFlips"]}
    return out


def splice(result_path):
    res = json.load(open(result_path, encoding="utf-8"))
    g = res["gates"]
    if not (g["G2a"]["passed"] and g["G2b"]["passed"] and all(g["unreachableControl"].values())) or res.get("limitedRun"):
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
    if "--splice" in argv:
        splice(argv[argv.index("--splice") + 1]); return 0
    if "--run" in argv:
        wk = int(argv[argv.index("--workers") + 1]) if "--workers" in argv else 4
        return run(argv[argv.index("--run") + 1], workers=wk)
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
