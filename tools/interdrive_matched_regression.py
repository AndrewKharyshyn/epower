#!/usr/bin/env python3
"""M889 (analyses/M889_spec.md): matched-sensor and crossed refit of the first-start regression of interDriveCarryover under thinning (follow-up of M883).
Phase 1 builds, per variant (native, wrapped f = 1, fast f=2,3, slow f=2; M883 seam: text-level thinned bytes through the loader of _battery_temp_traj and thinned cached frames through frame_loader), the released
_linked_adjacent_drive_table; phase 2 refits the released compute_summary_arrays._carryover_regression UNCHANGED on nine crossed cells of the common complete-case pairs.
Modes: --run OUT.json [--workers 5] | --splice OUT.json.  Every open() passes encoding="utf-8". A sensitivity record: never a correction, never a cadence effect, never causal."""
import concurrent.futures as cf, copy, hashlib, json, os, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
os.environ.setdefault("XT_RAW_DIR", os.path.join(ROOT, "raw"))
import numpy as np, pandas as pd
import powerduration_decimation as PDD
import heatsoak_delta_decimation as HDD
import heatsoak_carryover_decimation as HCD

SPEC = os.path.join(ROOT, "analyses", "M889_spec.md")
ERRATUM = os.path.join(ROOT, "analyses", "M889_erratum.md")
TRAJ_CSV = os.path.join(ROOT, "analyses", "M881_traj_variants.csv")
KEY, LEAF = "interDriveCarryover", "matchedRegression"
VARIANTS = {"fast": PDD.VARIANTS_FAST, "slow": PDD.VARIANTS_SLOW}
CELLS = ("N", "Ppm", "O", "T", "Nm", "Pm", "PmO")           # arrivalSocPct is drive_master soc_start (never thinned): the SoC is the same in every cell (Director R1)
KEEP = ["prevFile", "nextFile", "parkingGapH", "arrivalPmC", "arrivalSocPct", "followingTimeToFirstStartS", "day"]
COEFS = ("intercept", "arrivalPmC", "parkingGapH", "arrivalSocPct")


def cell_columns(cell):
    """(pm source, soc source, outcome source): n native, v thinned, mn matched native, mv matched thinned"""
    return {"N": ("n", "n", "n"), "Ppm": ("v", "n", "n"), "O": ("n", "n", "v"), "T": ("v", "n", "v"),
            "Nm": ("mn", "n", "n"), "Pm": ("mv", "n", "n"), "PmO": ("mv", "n", "v")}[cell]


def build_cross(nat, var, mt):
    """common complete-case table of the pairs present in native and variant; mt: {next file: [matched native pm_start, matched thinned pm_start]}"""
    a = pd.DataFrame(nat)[KEEP].rename(columns={"arrivalPmC": "pm_n", "arrivalSocPct": "soc_n", "followingTimeToFirstStartS": "out_n"})
    b = pd.DataFrame(var)[["prevFile", "nextFile", "arrivalPmC", "followingTimeToFirstStartS"]].rename(columns={"arrivalPmC": "pm_v", "followingTimeToFirstStartS": "out_v"})
    m = a.merge(b, on=["prevFile", "nextFile"], how="inner")
    # matched sensor (spec R4): a stratum file whose native and thinned first valid grid rows share NO non-NaN sensor has mt value None -> its pairs leave the common set (counted)
    m["pm_mn"] = [(mt[nx][0] if nx in mt else p) for nx, p in zip(m["nextFile"], m["pm_n"])]
    m["pm_mv"] = [(mt[nx][1] if nx in mt else p) for nx, p in zip(m["nextFile"], m["pm_n"])]
    n_nomatch = int(sum(1 for nx in m["nextFile"] if nx in mt and (mt[nx][0] is None or mt[nx][1] is None)))
    need = ["pm_n", "pm_v", "soc_n", "out_n", "out_v", "pm_mn", "pm_mv", "parkingGapH", "day"]
    return m.dropna(subset=need).reset_index(drop=True), int(len(a)), int(len(m)), n_nomatch


def cell_table(cross, cell):
    p, s, o = cell_columns(cell)
    t = pd.DataFrame({"followingTimeToFirstStartS": cross["out_" + ("n" if o == "n" else "v")], "arrivalPmC": cross["pm_" + p], "parkingGapH": cross["parkingGapH"],
                      "arrivalSocPct": cross["soc_" + s], "day": cross["day"]})
    return t


def regress(table):
    import compute_summary_arrays as C
    reg = C._carryover_regression(table)
    out = {"nPairs": reg.get("nPairs"), "nDays": reg.get("nDays")}
    ols = (reg.get("dayClusteredBootstrap") or {}).get("coefficients") or {}
    for k in COEFS:
        if k in ols:
            out["ols|%s|est" % k] = ols[k]["estimate"]; out["ols|%s|ci" % k] = ols[k]["ci95"]
    me = reg.get("mixedEffects") or {}
    mc = me.get("coefficients") or {}
    for k, kk in (("intercept", "Intercept"), ("arrivalPmC", "arrivalPmC"), ("parkingGapH", "parkingGapH"), ("arrivalSocPct", "arrivalSocPct")):
        if kk in mc:
            out["mixed|%s|est" % k] = mc[kk]["estimate"]; out["mixed|%s|se" % k] = mc[kk].get("se")
    out["mixed|converged"] = me.get("converged"); out["mixed|fallbackUsed"] = me.get("fallbackUsed")
    return out, reg


def _build(a):
    files, f, p, tag, force = a[:5]
    import compute_summary_arrays as C
    import drive_raw_cache as drc
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    paths = HDD._raw_paths(list(dm["file"])); inv = {v: k for k, v in paths.items()}
    fs = set(files); ff = 1 if force else f
    hits = {"raw": {}, "frame": {}, "thin": {}}
    def loader(fn):
        raw = open(inv[fn], "rb").read()
        if force or (ff > 1 and fn in fs):
            raw = HDD.thin_bytes(raw, ff, p); hits["thin"][fn] = hits["thin"].get(fn, 0) + 1
        hits["raw"][fn] = hits["raw"].get(fn, 0) + 1
        return raw
    fl0 = drc.make_frame_loader()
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
        hits["frame"][fn] = hits["frame"].get(fn, 0) + 1
        return th
    cfg = json.load(open("summary_config.json", encoding="utf-8")).get("ambientByDrive") or {}
    t0 = time.time()
    traj = C._battery_temp_traj(dm, loader)
    if not force and ff > 1:
        bad = [fn for fn in files if fn not in traj and fn in inv and HDD.grid_edges(loader(fn)) is not None]
        if bad:
            raise SystemExit("STOP: trajectory missing for files with valid thinned edges: %s" % bad[:4])
    pf = C._linked_adjacent_drive_table(dm, traj, cfg, frame_loader=fl)
    mt = {}
    if not force and ff > 1:
        for fn in files:
            if fn not in traj or fn not in inv:
                continue
            raw = open(inv[fn], "rb").read()
            en = HCD.edge_sensor_values(raw); et = HCD.edge_sensor_values(HDD.thin_bytes(raw, ff, p))
            if en is None or et is None:
                mt[fn] = [None, None]; continue
            common = ~np.isnan(en[0]) & ~np.isnan(et[0])         # each grid has its OWN first valid row (possibly at different clock seconds); a sensor counts if it is non-NaN in both rows
            mt[fn] = [int(round(float(np.mean(en[0][common])))), int(round(float(np.mean(et[0][common]))))] if common.any() else [None, None]
    return {"tag": tag, "f": f, "p": p, "pf": pf[KEEP].astype(object).where(pf[KEEP].notna(), None).to_dict("list"), "traj": {fn: dict(r) for fn, r in traj.items()}, "mt": mt,
            "nThin": len(hits["thin"]), "nRaw": len(hits["raw"]), "nRawCalls": int(sum(hits["raw"].values())), "nFrame": len(hits["frame"]), "nFrameCalls": int(sum(hits["frame"].values())), "seconds": round(time.time() - t0)}


def _fit(a):
    tag, cell, nat, var, mt = a
    t0 = time.time()
    cross, n_nat, n_common, n_nomatch = build_cross(nat, var, mt)
    if cell == "TM":                                          # the M883 variant regression on the variant's own complete cases (selection term, spec R2)
        out, _ = regress(pd.DataFrame(var))
    else:
        out, _ = regress(cell_table(cross, cell))
    out.update({"tag": tag, "cell": cell, "nCommonCompleteCase": int(len(cross)), "nNativePairs": n_nat, "nPairsInBoth": n_common, "nMatchedSensorExcluded": n_nomatch, "seconds": round(time.time() - t0)})
    return out


def _fingerprints():
    h = hashlib.sha256()
    raw_dir = os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw")
    for n in sorted(os.listdir(raw_dir)):
        s = os.stat(os.path.join(raw_dir, n)); h.update(("%s|%d|%d\n" % (n, s.st_size, s.st_mtime_ns)).encode("utf-8"))
    sha = lambda x: hashlib.sha256(open(x, "rb").read()).hexdigest()
    return {"masterMd5": hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest(), "rawDir": h.hexdigest(), "configSha256": sha("summary_config.json"), "arraysSha256": sha("summary_arrays.json")}


def classify(vals, n725, tm, scale, p):
    """pre-registered reading rule (spec section 1, Rev 2) on the arrivalPmC OLS estimate; vals: cell -> estimate; n725: native full-sample estimate; tm: the M883 variant estimate on its own complete cases; scale = the M883 bootScale (hi - lo) / 3.92 of the native estimate"""
    N, Ppm, O, T = vals["N"], vals["Ppm"], vals["O"], vals["T"]
    dP, dO, dT = Ppm - N, O - N, T - N
    out = {"dP": round(dP, 4), "dO": round(dO, 4), "dT": round(dT, 4), "interaction": round(dT - dP - dO, 4), "oAfterP": round(T - Ppm, 4), "pAfterO": round(T - O, 4),
           "selectionS": round(N - n725, 4), "selectionTM": round(tm - T, 4), "scale": round(scale, 4), "dPZeroByConstruction": bool(p == 0)}
    thr = 0.25 * scale
    out["materialChangeInT"] = bool(abs(dT) >= thr) or bool(abs(N - n725) >= thr)
    S = abs(N - n725)
    if not out["materialChangeInT"]:
        out["reading"] = "no material change (not classified)"
    elif S >= 2 * max(abs(dP), abs(dO)):
        out["reading"] = "selection-led"
    elif abs(dT - dP - dO) >= max(abs(dP), abs(dO)):
        out["reading"] = "interaction-dominated"
    elif abs(dO) >= 2 * abs(dP):
        out["reading"] = "outcome-led"
    elif abs(dP) >= 2 * abs(dO):
        out["reading"] = "predictor-led"
    else:
        out["reading"] = "mixed"
    pm_plain, pm_matched = Ppm - N, vals["Pm"] - vals["Nm"]
    out["plainPredictorEffect"] = round(pm_plain, 4); out["matchedPredictorEffect"] = round(pm_matched, 4)
    out["sensorComposition"] = bool(abs(pm_matched - pm_plain) >= thr)
    return out


def run(out_path, workers=5):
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
    b = {}
    with cf.ProcessPoolExecutor(max_workers=workers, max_tasks_per_child=1) as ex:
        for k, r in enumerate(ex.map(_build, jobs, chunksize=1), 1):
            b[r["tag"]] = r; print("build", k, "of", len(jobs), round(time.time() - t0), "s", r["tag"], r["seconds"], flush=True)
    nat = b["native"]["pf"]
    fit_jobs = [("native", "N", nat, nat, {})]                                             # full-sample native regression (G2a)
    fit_jobs += [("wrapped_1", c, nat, b["wrapped_1"]["pf"], {}) for c in CELLS]
    fit_jobs += [(tag, c, nat, b[tag]["pf"], b[tag]["mt"]) for tag in b if tag not in ("native", "wrapped_1") for c in CELLS + ("TM",)]
    fits = {}
    with cf.ProcessPoolExecutor(max_workers=workers, max_tasks_per_child=1) as ex:
        for k, r in enumerate(ex.map(_fit, fit_jobs, chunksize=1), 1):
            fits[(r["tag"], r["cell"])] = r
            if k % 10 == 0:
                print("fit", k, "of", len(fit_jobs), round(time.time() - t0), "s", flush=True)
    fp_after = _fingerprints()
    stored = A[KEY]["regressionModel"]
    import compute_summary_arrays as C
    _, full = regress(pd.DataFrame(nat))
    g2a = json.dumps(full, sort_keys=True, default=float) == json.dumps(stored, sort_keys=True, default=float)
    ref = fits[("wrapped_1", "N")]
    g1 = [c for c in CELLS if {k: v for k, v in fits[("wrapped_1", c)].items() if k not in ("tag", "cell", "seconds")} != {k: v for k, v in ref.items() if k not in ("tag", "cell", "seconds")}]
    g1_native = {k: v for k, v in ref.items() if k not in ("tag", "cell", "seconds", "nCommonCompleteCase", "nNativePairs", "nPairsInBoth")} == {k: v for k, v in fits[("native", "N")].items() if k not in ("tag", "cell", "seconds", "nCommonCompleteCase", "nNativePairs", "nPairsInBoth")}
    tv = pd.read_csv(TRAJ_CSV, encoding="utf-8")
    cons = {}
    for tag, r in b.items():
        if tag == "native":
            continue
        sub = tv[tv["variant"] == tag].set_index("file"); bad = []
        for fn, rec in r["traj"].items():
            if fn not in sub.index:
                bad.append(fn); continue
            row = sub.loc[fn]
            for k, v in rec.items():
                x = row.get(k)
                if x is None or pd.isna(x) or float(x) != float(v):
                    bad.append("%s:%s" % (fn, k)); break
        if int(len(sub)) != len(r["traj"]):
            bad.append("rows %d vs %d" % (len(sub), len(r["traj"])))
        cons[tag] = {"passed": not bad, "examples": bad[:4]}
    m881 = json.load(open("analyses/M881_heatsoak_delta_bracket.json", encoding="utf-8"))
    cons_meta = {"csvSha256MatchesM881Result": hashlib.sha256(open(TRAJ_CSV, "rb").read()).hexdigest() == m881["trajVariants"]["sha256"], "sameMasterMd5": m881["masterMd5"] == fp_after["masterMd5"]}
    npairs_nat = len(nat["prevFile"])
    shrink = {tag: not (set(zip(r["pf"]["prevFile"], r["pf"]["nextFile"])) - set(zip(nat["prevFile"], nat["nextFile"]))) for tag, r in b.items()}
    hit = {}
    for tag, r in b.items():
        if tag == "native":
            continue
        exp = len(dm) if tag == "wrapped_1" else len(st["fast" if tag.startswith("fast") else "slow"])
        hit[tag] = {"nThin": r["nThin"], "expectedThin": exp, "rawCallsEqualFiles": r["nRawCalls"] == r["nRaw"], "ok": bool(r["nThin"] == exp and r["nRawCalls"] == r["nRaw"])}
    gates = {"G2a": {"passed": bool(g2a)}, "G1": {"passed": not g1 and g1_native, "cellsDifferingFromN": g1, "nativeEqualsWrappedN": g1_native}, "consistencyMeta": cons_meta,
             "consistencyWithM881Csv": {"passed": all(v["passed"] for v in cons.values()), "perVariant": cons}, "controls": {"passed": fp_before == fp_after, "before": fp_before, "after": fp_after},
             "pairsOnlyShrink": {"passed": all(shrink.values()), "perVariant": shrink}, "hitAccounting": {"passed": all(v["ok"] for v in hit.values()), "perVariant": hit}}
    out = {"milestone": "M889", "block": "interDriveCarryover.regressionModel", "specSha256": hashlib.sha256(open(SPEC, "rb").read()).hexdigest(), "masterMd5": fp_after["masterMd5"],
           "scriptSha256": {fn: hashlib.sha256(open(os.path.join(ROOT, "tools", fn), "rb").read()).hexdigest()[:16] for fn in ("interdrive_matched_regression.py", "heatsoak_carryover_decimation.py", "heatsoak_delta_decimation.py", "powerduration_decimation.py")},
           "population": {k: len(v) for k, v in st.items()}, "nativePairs": npairs_nat, "strata": {}}
    escalate = []
    for s in ("fast", "slow"):
        sv = {}
        for f_, p_ in VARIANTS[s]:
            tag = "%s_%d_%d" % (s, f_, p_)
            cells = {c: fits[(tag, c)] for c in CELLS}
            est = {c: cells[c]["ols|arrivalPmC|est"] for c in CELLS}
            ci = {c: cells[c]["ols|arrivalPmC|ci"] for c in CELLS}
            scale = ((stored["dayClusteredBootstrap"]["coefficients"]["arrivalPmC"]["ci95"][1] - stored["dayClusteredBootstrap"]["coefficients"]["arrivalPmC"]["ci95"][0]) / 3.92)
            cls = classify(est, fits[("native", "N")]["ols|arrivalPmC|est"], fits[(tag, "TM")]["ols|arrivalPmC|est"], scale, p_)
            cls["nMatchedSensorExcluded"] = cells["N"]["nMatchedSensorExcluded"]
            excl = lambda c: bool(ci[c][0] > 0 or ci[c][1] < 0)
            signs = {c: (1 if est[c] > 0 else -1) for c in CELLS}
            cls["signChangeCells"] = [c for c in CELLS if signs[c] != signs["N"]]
            cls["intervalExclusionChangeCells"] = [c for c in CELLS if excl(c) != excl("N")]
            cls["nCommonCompleteCase"] = cells["N"]["nCommonCompleteCase"]
            cls["nM883Set"] = fits[(tag, "TM")]["nPairs"]
            sv[tag] = {"cells": cells, "tm": fits[(tag, "TM")], "arrivalPmC": cls}
            if cls["signChangeCells"] or cls["intervalExclusionChangeCells"]:
                escalate.append({"stratum": s, "variant": tag, "reason": "arrivalPmC sign / interval-exclusion change in cells", "signChangeCells": cls["signChangeCells"], "intervalExclusionChangeCells": cls["intervalExclusionChangeCells"]})
        out["strata"][s] = sv
    nat_cc = fits[("native", "N")]["nPairs"]
    out["nativeRegressionNPairs"] = nat_cc           # the common-set exclusion (about 12 percent in the slow stratum) is expected and reported as the selection term, not escalated (Director R2)
    out["gates"] = gates; out["escalate"] = escalate; out["timing"] = {"seconds": round(time.time() - t0)}
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, separators=(",", ":"), default=float)
    ok = gates["G1"]["passed"] and gates["G2a"]["passed"] and gates["controls"]["passed"] and gates["consistencyWithM881Csv"]["passed"] and all(cons_meta.values()) and gates["pairsOnlyShrink"]["passed"] and gates["hitAccounting"]["passed"]
    print("wrote", out_path, json.dumps({"G1": gates["G1"]["passed"], "G2a": gates["G2a"]["passed"], "controls": gates["controls"]["passed"], "consistency": gates["consistencyWithM881Csv"]["passed"], "nEscalate": len(escalate)}))
    return 0 if ok else 3


def leaf_from(res, result_path):
    sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
    strata = {}
    for s, sv in res["strata"].items():
        strata[s] = {tag: {"arrivalPmC": v["arrivalPmC"], "tm": {"est": v["tm"]["ols|arrivalPmC|est"], "ci95": v["tm"]["ols|arrivalPmC|ci"], "nPairs": v["tm"]["nPairs"]}, "cellEstimates": {c: {"est": v["cells"][c]["ols|arrivalPmC|est"], "ci95": v["cells"][c]["ols|arrivalPmC|ci"], "nPairs": v["cells"][c]["nPairs"]} for c in CELLS}} for tag, v in sv.items()}
    return {"_provenance": "GENERATED by tools/interdrive_matched_regression.py (M889, spec analyses/M889_spec.md). Do not hand-edit. A sensitivity record on data already seen: the released regression refit on crossed predictor / outcome tables built from thinned runs; never applied to a displayed value, never a correction, never a cadence effect, never causal.",
            "covers": ["interDriveCarryover.regressionModel"],
            "wording": "sensitivity of the first-start regression to logger polling cadence, descriptive: cells cross the thinned and the native predictor and outcome (and matched-sensor pack-mean endpoints) on the common complete-case pairs; the reading labels (outcome-led, predictor-led, mixed) are pre-registered classifications of a coefficient change, associations on one vehicle, not explanations",
            "readingNotes": ["Under the pre-registered reading rule the change of the arrivalPmC coefficient at slow f=2 is classified outcome-led: it is associated with the outcome change (first start detected from logged rpm). The predictor-only change is 0.0095 s/C at p=1 (zero by construction at p=0), the matched-sensor composition changes it by less than 0.02 s/C, and the selection term is +0.12 / +0.16 s/C.",
                             "Fast f=3: a material outcome-led change of magnitude (about -1.8 to -2.2 s/C) with no sign or interval-exclusion change; the M883 sign / interval escalation rule does not flag magnitude changes.",
                             "Sensitivity on data already seen (cells and rule written after the M883 values were known); differences are descriptive and carry no interval; the audit reproduced OLS point estimates only: the bootstrap intervals behind the interval-exclusion escalations and the mixed-effects fits are NOT audited; the regression conditions on a detected start, so the thinning exclusion (87-93 pairs in the slow stratum) is informative; one vehicle, associations only."],
            "cells": list(CELLS), "gates": res["gates"], "population": res["population"], "strata": strata,
            "escalate": {"status": "escalated items, if any, are ruled by the Director in analyses/M889_decision.json: payload-only, not displayed, no article use", "nItems": len(res["escalate"]), "items": res["escalate"][:40]},
            "fullTable": {"file": os.path.relpath(result_path, ROOT).replace(os.sep, "/"), "sha256": sha(result_path)},
            "basis": {"masterMd5": res["masterMd5"], "analyzerSha256": sha(os.path.join(ROOT, "compute_summary_arrays.py")), "specSha256": res["specSha256"], "erratumSha256": sha(ERRATUM) if os.path.exists(ERRATUM) else None, "m881TrajCsvSha256": sha(TRAJ_CSV),
                      "m883ResultSha256": sha(os.path.join(ROOT, "analyses", "M883_interdrive_carryover_bracket.json")) if os.path.exists(os.path.join(ROOT, "analyses", "M883_interdrive_carryover_bracket.json")) else None},
            "provenance": {"masterMd5": res["masterMd5"], "specSha256": res["specSha256"], "scriptSha256": res["scriptSha256"], "timing": res["timing"]},
            "displayStatus": "not displayed; surfacing is an open owner decision (M882 spec 8.12); needs a second blind audit including the bootstrap before any display"}


def splice(result_path):
    res = json.load(open(result_path, encoding="utf-8"))
    g = res["gates"]
    if not (g["G1"]["passed"] and g["G2a"]["passed"] and g["controls"]["passed"] and g["consistencyWithM881Csv"]["passed"] and all(g["consistencyMeta"].values()) and g["pairsOnlyShrink"]["passed"] and g["hitAccounting"]["passed"]):
        raise SystemExit("STOP: a gate of the result failed")
    if res["masterMd5"] != hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest():
        raise SystemExit("STOP: the result is not keyed to the current master MD5")
    if res["specSha256"] != hashlib.sha256(open(SPEC, "rb").read()).hexdigest():
        raise SystemExit("STOP: the result was built under a different spec text")
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    if not isinstance(A.get(KEY), dict):
        raise SystemExit("STOP: the parent block interDriveCarryover is not a dict")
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
    if "--splice" in argv:
        splice(argv[argv.index("--splice") + 1]); return 0
    if "--run" in argv:
        wk = int(argv[argv.index("--workers") + 1]) if "--workers" in argv else 5
        return run(argv[argv.index("--run") + 1], workers=wk)
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
