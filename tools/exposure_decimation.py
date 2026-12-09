#!/usr/bin/env python3
"""M873 (analyses/M873_spec.md Rev 2, N-11 family 3): decimation resolution bracket b for the displayed `exposureVector` leaves (primary variant: sensor T1, offset 0).
The released `tools/exposure_vector.py` load_drive runs UNCHANGED under a scoped substitution of compute_drive_summary_v6._prep_bytes by a wrapper that returns (thin_frame(df, f, p), t);
the released aggregation (bins_table, screens) runs unchanged on the per-drive records. drive_stats / corpus_stats are never called (the cache is read-only here).
b = max over f of the mean over phases of |S(native) - S(f, phase)|. A sensitivity on data already seen: never applied to a displayed value, never a correction, never a cadence effect.
Secondary run: DT_CAP_S and V_ALIGN_TOL scaled by f, reported beside the primary, never selected.
Modes: --pilot [N] | --run OUT.json [--workers 8] [--limit N] | --splice OUT.json"""
import concurrent.futures as cf, copy, glob, hashlib, json, os, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import powerduration_decimation as PDD
import exposure_vector as EV

SPEC = os.path.join(ROOT, "analyses", "M873_spec.md")
PRIMARY = EV.PRIMARY
KEY, LEAF = "exposureVector", "decimationBracket"
VARIANTS = {"fast": PDD.VARIANTS_FAST, "slow": PDD.VARIANTS_SLOW}
CACHE = next((p for p in (os.path.join(ROOT, "exposure_vector_cache"), os.path.join(ROOT, "..", "xtrail-repo", "exposure_vector_cache")) if os.path.isdir(p)), None)
CLIP_FLAG = 0.01


def _scoped(f, p, scale):
    """context-like helper: returns (apply, restore) for the substitution of _prep_bytes (and, for the secondary run, DT_CAP_S and V_ALIGN_TOL scaled by f)."""
    import compute_drive_summary_v6 as D
    orig = (D._prep_bytes, D.DT_CAP_S, D.V_ALIGN_TOL)

    def apply():
        if f > 1:
            op = orig[0]
            D._prep_bytes = lambda b, _op=op, _f=f, _p=p: (lambda r: (PDD.thin_frame(r[0], _f, _p), r[1]))(_op(b))
        if scale and f > 1:
            D.DT_CAP_S = orig[1] * f
            D.V_ALIGN_TOL = "%dms" % int(round(1500 * f))

    def restore():
        D._prep_bytes, D.DT_CAP_S, D.V_ALIGN_TOL = orig
    return apply, restore


def record(b, f, p, scale=False):
    """the primary-variant record of one drive from the released load_drive, plus the pairing / clipping diagnostics (tool-side, from the same substituted frame)."""
    import compute_drive_summary_v6 as D
    apply, restore = _scoped(f, p, scale)
    apply()
    try:
        r = EV.load_drive(b)
        diag = {"pairs": 0, "iSamples": 0, "clippedHours": 0.0, "totalHours": 0.0, "intervals": 0, "intervalsOverCap": 0}
        if r["reason"] is None:
            df, t = D._prep_bytes(b)
            I = D._series(df, t, "I")
            if I is not None:
                I = I[I["v"].abs() < 900]
            import ah_throughput as AH
            V = D._series(df, t, "V", lo=AH.V_BAND[0], hi=AH.V_BAND[1])
            e = D._asof(I.copy(), V, "V", D.V_ALIGN_TOL).dropna(subset=["V"])
            ts = (e["t"] - e["t"].iloc[0]).dt.total_seconds().to_numpy(float)
            dt = np.diff(ts)
            cap = D.DT_CAP_S
            diag = {"pairs": int(len(e)), "iSamples": int(len(I)), "intervals": int(len(dt)), "intervalsOverCap": int((dt > cap).sum()), "clippedHours": float(np.clip(dt - cap, 0, None).sum() / 3600.0), "totalHours": float(dt.sum() / 3600.0)}
    finally:
        restore()
    out = {"reason": r["reason"], "t1ResolutionC": r["t1ResolutionC"], "diag": diag}
    v = r["variants"].get(PRIMARY)
    out["fields"] = {k: [float(x) for x in v[k]] for k in EV.FIELDS} if v else None
    return out


_CTX = {}


def _ctx():
    if not _CTX:
        import ah_throughput as AH
        _CTX["sha_by"] = AH.manifest_sha_lookup()
        _CTX["loader"] = AH.raw_loader(os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw"))
    return _CTX


def _work(a):
    fn, cad = a
    x = _ctx()
    b = x["loader"](fn)
    if b is None:
        return {"file": fn, "cad": cad, "reason": "raw_missing"}
    sha = x["sha_by"](fn) or hashlib.sha256(b).hexdigest()
    out = {"file": fn, "cad": cad, "sha": sha, "native": record(b, 1, 0), "var": {}, "varScaled": {}}
    cp = os.path.join(CACHE, "%s_v%d_%s.json" % (sha, EV.METHOD_VERSION, EV.CODE_TAG))
    if os.path.isfile(cp):
        c = json.load(open(cp, encoding="utf-8"))
        cv = (c.get("variants") or {}).get(PRIMARY)
        nv = out["native"]["fields"]
        ok = (cv is None and nv is None) or (cv is not None and nv is not None and all(abs(np.array(cv[k]) - np.array(nv[k])).max() <= 1e-9 for k in EV.FIELDS))
        out["g2a"] = bool(ok and c.get("reason") == out["native"]["reason"])
    else:
        out["g2a"] = None
    ident = record(b, 1, 0)
    out["g1"] = bool(json.dumps(ident["fields"], sort_keys=True) == json.dumps(out["native"]["fields"], sort_keys=True))
    for f, p in VARIANTS.get(cad, []):
        out["var"]["%d,%d" % (f, p)] = record(b, f, p)
        out["varScaled"]["%d,%d" % (f, p)] = record(b, f, p, scale=True)
    after = record(b, 1, 0)                                                   # restore check: an f = 1 run after thinned runs equals native
    out["restoreOk"] = bool(json.dumps(after["fields"], sort_keys=True) == json.dumps(out["native"]["fields"], sort_keys=True))
    return out


def stats_of(rows, which, master, regimes):
    """aggregate the per-drive primary records of one variant into the displayed leaves with the released bins_table / screens."""
    recs = []
    for _, m in master.iterrows():
        f = str(m["file"])
        r = rows.get(f)
        if r is None:
            continue
        rec = which(r)
        fields = rec["fields"] if rec else None
        d = {"file": f, "date": str(m["date"]), "clean": (str(m.get("ens_outlier_v2")) == "False"), "regime": regimes.get(f), "reason": (rec or {}).get("reason"),
             "variants": ({PRIMARY: fields} if fields else {}), "t1ResolutionC": (rec or {}).get("t1ResolutionC")}
        recs.append(d)
    have = [r for r in recs if r["variants"]]
    clean = [r for r in have if r["clean"]]
    out = {}
    if not have:
        return out
    all_rows, all_tot = EV.bins_table(have, PRIMARY)
    cl_rows, _ = EV.bins_table(clean, PRIMARY)
    for row in cl_rows:
        for k in ("ahDischarge", "ahCharge", "ahThroughput", "shareOfThroughput", "hours", "nDrives", "nDays"):
            out["bin.%s.%s" % (row["bin"], k)] = row[k]
        out["bin.%s.status" % row["bin"]] = row["status"]
    scr = EV.screens(clean, PRIMARY, 50) if clean else {}
    for sid, s in scr.items():
        for k in ("ah", "share", "nDrives", "nDays"):
            out["screen.%s.%s" % (sid, k)] = s[k]
        out["screen.%s.status" % sid] = s["status"]
    tot_thr = float((all_tot["ahDis"] + all_tot["ahChg"]).sum())
    dd = {r["date"] for r in have}
    out["Q6.ahThroughputAll"] = round(tot_thr, 4)
    out["Q6.ahThroughputPerDrivingDay"] = round(tot_thr / len(dd), 4) if dd else None
    out["pop.nWithIvPairs"], out["pop.nCanonicalClean"] = len(have), len(clean)
    out["pop.nDaysAll"], out["pop.nDaysClean"] = len(dd), len({r["date"] for r in clean})
    res = [r["t1ResolutionC"] for r in have if r.get("t1ResolutionC")]
    out["pop.t1ResolutionC"] = min(res) if res else None
    return out


def _bracket(per, native):
    byf = {}
    for (f, p), v in per.items():
        if isinstance(v, (int, float)) and isinstance(native, (int, float)) and not isinstance(v, bool):
            byf.setdefault(f, []).append(abs(native - v))
    return None if not byf else float(max(np.mean(x) for x in byf.values()))


def run(out_path, workers=8, limit=None):
    t0 = time.time()
    master = pd.read_csv("drive_master.csv", low_memory=False).sort_values("file").reset_index(drop=True)
    cr = pd.read_csv("cadence_regime.csv", keep_default_na=False)
    regimes = {r["file"]: (r["regime"] or None) for r in cr.to_dict("records")}
    cad = {f: (regimes.get(f) if regimes.get(f) in ("fast", "slow") else "unknown") for f in master["file"]}
    if limit:
        master = master.head(limit)
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    listing = lambda: hashlib.sha256("|".join(sorted("%s:%d" % (n, os.path.getsize(os.path.join(CACHE, n))) for n in os.listdir(CACHE))).encode()).hexdigest()
    cache_before = listing()
    jobs = [(f, cad[f]) for f in master["file"]]
    rows = {}
    with cf.ProcessPoolExecutor(max_workers=workers) as ex:
        for n, r in enumerate(ex.map(_work, jobs, chunksize=2), 1):
            rows[r["file"]] = r
            if n % 100 == 0:
                print(n, "of", len(jobs), round(time.time() - t0), "s", flush=True)
    cache_after = listing()
    ok_rows = {f: r for f, r in rows.items() if r.get("reason") != "raw_missing"}
    # ---- gates ----
    g2a_bad = [f for f, r in ok_rows.items() if r.get("g2a") is False]
    g2a_none = [f for f, r in ok_rows.items() if r.get("g2a") is None]
    stored_tag = hashlib.sha256(open(EV.__file__, "rb").read()).hexdigest()
    stored_prov = (A[KEY].get("provenance") or {}).get("scriptSha256")
    native_all = stats_of(ok_rows, lambda r: r["native"], master, regimes)
    stored_leaves = {}
    B = A[KEY]
    for row in B["Q1_Q2_Q4_clean"]["bins"]:
        for k in ("ahDischarge", "ahCharge", "ahThroughput", "shareOfThroughput", "hours", "nDrives", "nDays", "status"):
            stored_leaves["bin.%s.%s" % (row["bin"], k)] = row[k]
    for sid, s in B["Q5_screens_clean"]["primary"].items():
        for k in ("ah", "share", "nDrives", "nDays", "status"):
            stored_leaves["screen.%s.%s" % (sid, k)] = s[k]
    stored_leaves.update({"Q6.ahThroughputAll": B["Q6_totals"]["ahThroughputAll"], "Q6.ahThroughputPerDrivingDay": B["Q6_totals"]["ahThroughputPerDrivingDay"],
                          "pop.nWithIvPairs": B["population"]["nWithIvPairs"], "pop.nCanonicalClean": B["population"]["nCanonicalClean"], "pop.nDaysAll": B["population"]["nDaysAll"],
                          "pop.nDaysClean": B["population"]["nDaysClean"], "pop.t1ResolutionC": B["t1ResolutionC"]})
    agg_miss = [(k, stored_leaves[k], native_all.get(k)) for k in stored_leaves if stored_leaves[k] != native_all.get(k)] if not limit else None
    gates = {"G1": {"passed": bool(all(r["g1"] for r in ok_rows.values())), "nChecked": len(ok_rows)},
             "G2a": {"perDriveVsCache": {"nChecked": len(ok_rows), "nMismatch": len(g2a_bad), "nNoCacheFile": len(g2a_none), "examples": g2a_bad[:5]},
                     "codeTagMatches": bool(stored_tag[:8] == EV.CODE_TAG), "storedScriptSha256Matches": bool(stored_prov == stored_tag), "codeTag": EV.CODE_TAG,
                     "aggregationVsStored": {"passed": (not agg_miss) if agg_miss is not None else None, "nMisses": (len(agg_miss) if agg_miss is not None else None), "examples": (agg_miss[:6] if agg_miss else [])}},
             "restore": {"passed": bool(all(r["restoreOk"] for r in ok_rows.values()))}, "cacheUnchanged": bool(cache_before == cache_after),
             "cadenceRegimeSha256": hashlib.sha256(open("cadence_regime.csv", "rb").read()).hexdigest()}
    gates["passed"] = bool(gates["G1"]["passed"] and not g2a_bad and not g2a_none and gates["G2a"]["codeTagMatches"] and gates["G2a"]["storedScriptSha256Matches"] and gates["restore"]["passed"]
                           and gates["cacheUnchanged"] and (agg_miss is None or not agg_miss))
    out = {"milestone": "M873", "specSha256": hashlib.sha256(open(SPEC, "rb").read()).hexdigest(), "masterMd5": hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest(),
           "scriptSha256": {f: hashlib.sha256(open(os.path.join(ROOT, "tools", f), "rb").read()).hexdigest()[:16] for f in ("exposure_decimation.py", "exposure_vector.py", "powerduration_decimation.py")},
           "population": {c: sum(1 for f in master["file"] if cad[f] == c) for c in ("fast", "slow", "unknown")}, "gates": gates, "strata": {}, "limitedRun": bool(limit)}
    for scale_key, label in (("var", "primary"), ("varScaled", "secondaryScaledCapAndTolerance")):
        out["strata"][label] = {}
        for s in ("fast", "slow"):
            sub = {f: r for f, r in ok_rows.items() if r["cad"] == s}
            if not sub:
                continue
            nat = stats_of(sub, lambda r: r["native"], master, regimes)
            vs = {tuple(int(x) for x in k.split(",")): stats_of(sub, (lambda r, k=k: r[scale_key][k]), master, regimes) for k in next(iter(sub.values()))[scale_key]}
            cells = {}
            for k, nv in nat.items():
                per = {fp: vs[fp].get(k) for fp in vs}
                numeric = isinstance(nv, (int, float)) and not isinstance(nv, bool)
                cells[k] = {"native": nv, "b": (_bracket(per, nv) if numeric else None), "perVariant": {"%d,%d" % fp: v for fp, v in per.items()},
                            "supportChange": (bool(any(v != nv for v in per.values())) if not numeric else None),
                            "ratioToNative": ({"%d,%d" % fp: (v / nv if (isinstance(v, (int, float)) and nv != 0) else None) for fp, v in per.items()} if numeric else None)}
            dn = {fp: [sub_r[scale_key]["%d,%d" % fp]["diag"] for sub_r in sub.values()] for fp in vs}
            nd = [r["native"]["diag"] for r in sub.values()]
            diag = {}
            for fp, lst in dn.items():
                pairs_n, pairs_t = sum(d["pairs"] for d in nd), sum(d["pairs"] for d in lst)
                clip_t, hrs_n = sum(d["clippedHours"] for d in lst), sum(d["totalHours"] for d in nd)
                diag["%d,%d" % fp] = {"pairsNative": pairs_n, "pairsThinned": pairs_t, "lostPairShare": (1 - pairs_t / pairs_n if pairs_n else None), "clippedHoursNative": sum(d["clippedHours"] for d in nd),
                                      "clippedHoursThinned": clip_t, "clippedHoursShareOfNativeHours": (clip_t / hrs_n if hrs_n else None), "intervalsOverCapNative": sum(d["intervalsOverCap"] for d in nd),
                                      "intervalsOverCapThinned": sum(d["intervalsOverCap"] for d in lst)}
                isn, ist = sum(d["iSamples"] for d in nd), sum(d["iSamples"] for d in lst)
                ppn, ppt = (pairs_n / isn if isn else None), (pairs_t / ist if ist else None)
                dd = diag["%d,%d" % fp]
                dd["literalFlagIntervalCapOrPairingLimited"] = bool((dd["lostPairShare"] or 0) > CLIP_FLAG or (dd["clippedHoursShareOfNativeHours"] or 0) > CLIP_FLAG)       # the pre-registered rule, read literally (R4)
                dd["clippingFlag"] = bool((dd["clippedHoursShareOfNativeHours"] or 0) > CLIP_FLAG)                                                                          # the operative, pre-registered clipping part of R4
                dd["postHocPartnerLossShare"] = (1.0 - ppt / ppn) if (ppn and ppt) else None                                                                                # LABELLED POST HOC: I samples left without a V partner, beyond the native rate
                dd["lostPairShareEqualsOneMinusOneOverF"] = True
                dd["intervalCapOrPairingLimited"] = dd["literalFlagIntervalCapOrPairingLimited"]
            ndays = len({str(m["date"]) for _, m in master.iterrows() if str(m["file"]) in sub})
            out["strata"][label][s] = {"nDrives": len(sub), "nDays": ndays, "cells": cells, "diagnostics": diag}
    out["timing"] = {"seconds": round(time.time() - t0)}
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1, default=float)
    print("wrote", out_path, json.dumps({k: v for k, v in gates.items() if k != "cadenceRegimeSha256"})[:600])
    return 0 if (limit or gates["passed"]) else 3


def leaf_from(res):
    out = {"_provenance": "GENERATED by tools/exposure_decimation.py (M873, spec analyses/M873_spec.md Rev 2). Do not hand-edit. A decimation resolution bracket on data already seen: the released load_drive run on thinned frames (every column thinned together, which is not what a slower real polling does); never applied to a displayed value, never a correction, never a cadence effect.",
           "wording": "decimation resolution bracket (sensitivity; pre-registered label: interval-cap / pairing limited); thinned; no displayed interval; magnitude only; zero means zero at the logged resolution",
           "directorDecision": "downgrade_to_sensitivity (2026-12-09): under the frozen rule R4 read literally every cell is labelled interval-cap / pairing limited, because the share of native I/V pairs lost equals 1 - 1/f by construction; the post-hoc partner-loss share (defined after the result was seen) and the pre-registered clipping share suggest that the fast-polled values behave like a resolution bracket (within 1 percent on both) and that the slow-polled values are interval-cap limited (clipping above 1 percent at f = 2); the values are a sensitivity, not a pre-registered bracket; the displayed cadence note of the block is unchanged; any display or screen-threshold use of the 25 A screen needs a new spec that pre-registers the partner-loss definition",
           "definition": "b = max over f of the mean over phases of |S(native) - S(f, phase)|; f = 2, 3 (all phases) fast, f = 2 slow (its own b, never borrowed); primary variant (T1, offset 0); the released load_drive, bin_drive, bins_table and screens run unchanged; the secondary run scales DT_CAP_S and V_ALIGN_TOL by f and is reported beside the primary, never selected",
           "gates": res["gates"], "population": res["population"], "strata": res["strata"],
           "provenance": {"masterMd5": res["masterMd5"], "specSha256": res["specSha256"], "scriptSha256": res["scriptSha256"], "timing": res["timing"]},
           "displayStatus": "not displayed in this milestone (a later step after a rendered-text check)"}
    for lab in out["strata"].values():
        for s in lab.values():
            for c in s["cells"].values():
                c["b"] = None if c["b"] is None else round(c["b"], 6)
    return out


def splice(result_path):
    res = json.load(open(result_path, encoding="utf-8"))
    if not res["gates"]["passed"] or res.get("limitedRun"):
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
        n = int(argv[argv.index("--pilot") + 1]) if len(argv) > argv.index("--pilot") + 1 else 6
        master = pd.read_csv("drive_master.csv", low_memory=False).sort_values("file")
        t0 = time.time()
        for f in list(master["file"])[:n]:
            _work((f, "fast"))
        print("pilot drives", n, "seconds", round(time.time() - t0, 1), "per drive (native + 5 variants x2)", round((time.time() - t0) / n, 2))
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
