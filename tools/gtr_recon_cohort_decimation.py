#!/usr/bin/env python3
"""M899 (analyses/M899_spec.md, N-11 family 5): decimation resolution bracket b for the warm / shoulder / cold COHORT SPLITS of the generator-traction reconstruction.
The M879 machinery (tools/gtr_recon_decimation.py, UNCHANGED) runs every variant; inside each worker a scoped wrapper of wire_gtr_seasonal.aggregate captures the merged frame that the M879 variant function passes to the
released aggregate, and the SAME released aggregate then runs per cohort on that frame (exactly as wire_gtr_seasonal.main / refresh_gtr_headline.refresh build the stored cohort entries).
b = max over f of the mean over phases of |S(native, cohort) - S(f, phase, cohort)|; fast F={2,3}, slow F={2}. A sensitivity on data already seen: never a correction, never a cadence effect, no contrast between cohorts or strata.
Modes: --run OUT.json [--workers 4] | --splice OUT.json.  Every open() passes encoding="utf-8"."""
import concurrent.futures as cf
import copy
import hashlib
import json
import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np
import pandas as pd
import gtr_recon_decimation as G          # M879 tool, not edited (importing it stages XT_RAW_DIR and chdir)

SPEC = os.path.join(ROOT, "analyses", "M899_spec.md")
KEY, LEAF, M879_LEAF = "generatorTractionRecon", "decimationBracketCohorts", "decimationBracket"
COHORTS = (("warm", "Warm"), ("shoulder", "Shoulder"), ("cold", "Cold"))
LOW_DRIVES, LOW_DAYS = 10, 5
ESC_RATE_KEYS = ("corpus.generator", "corpus.tractionGross", "corpus.fuelL", "flows.battToTraction", "flows.genToBatt")


def _variant_c(a):
    """one M879 variant (unchanged) plus the per-cohort aggregation of the same per-drive rows."""
    import wire_gtr_seasonal as W
    orig = W.aggregate
    cap = {}

    def agg(subset, cohort_label, corpus_total_n, canonical=True):
        if cohort_label == "All" and "frame" not in cap:
            cap["frame"] = subset.copy()
        return orig(subset, cohort_label, corpus_total_n, canonical)
    W.aggregate = agg
    try:
        r = G._variant(a)
    finally:
        W.aggregate = orig
    merged = cap["frame"]
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    cc = A["seasonalCharts"]["_meta"]["cohortCounts"]
    sdm = pd.read_csv("seasonal_drive_master.csv")[["file", "thermal_regime"]].set_index("file")["thermal_regime"].to_dict()
    pd_ = r["perDrive"]
    co = {}
    for c, label in COHORTS:
        sub = merged[merged["thermal_regime"] == c]
        files = [f for f in pd_ if sdm.get(f) == c]
        rows = pd.DataFrame({"f_gen": [pd_[f][1] for f in files]})
        d = orig(sub, label, cc[c]) if (cc.get(c, 0) > 0 and len(sub)) else None
        ent = {"nFuelRows": len(files), "nLost": sum(1 for f in r["lost"] if sdm.get(f) == c), "lost": [f for f in r["lost"] if sdm.get(f) == c][:10],
               "aggDict": (json.loads(json.dumps(d, default=float)) if d is not None else None)}
        if d is None:
            ent["leaves"] = None
        else:
            lv = G.flatten(d, rows)
            lv["nLost"] = ent["nLost"]
            ent["leaves"] = lv
        # unrounded cohort fuel L / 100 km (audit reference): with and without the f_gen condition of the released aggregate
        s2 = sub[~sub["ens_excluded"]]
        s3 = s2[s2["f_gen"].notna()]
        ent["fuelLUnrounded"] = {"excludedOnly": (float(W.wavg(s2, "fuel_L_per_100km")) if len(s2) else None), "releasedRule": (float(W.wavg(s3, "fuel_L_per_100km")) if len(s3) else None),
                                 "nExcludedOnly": int(len(s2)), "nReleasedRule": int(len(s3)), "kmExcludedOnly": float(s2["distance_km"].sum()), "kmReleasedRule": float(s3["distance_km"].sum())}
        ent["perDrive"] = {f: pd_[f] for f in files}
        ent["kdkc"] = {f: r["kdkc"][f] for f in files if f in r["kdkc"]}
        co[c] = ent
    rates = {f: (None if v != v else float(v)) for f, v in zip(merged["file"], merged["fuel_L_per_100km"])}
    fgen_nan = [f for f, v in zip(merged["file"], merged["f_gen"]) if v != v]
    return {"tag": r["tag"], "f": r["f"], "p": r["p"], "allLeaves": r["leaves"], "cohorts": co, "seconds": r["seconds"], "lost": r["lost"], "rates": rates, "fgenNaN": fgen_nan}


def stored_cohort_leaves(entry):
    """flatten of a STORED cohort entry (G.flatten without the two per-drive counts the entry does not carry)."""
    dummy = pd.DataFrame({"f_gen": [0.0]})
    lv = G.flatten(entry, dummy)
    lv.pop("nFuelRows", None)
    lv.pop("nFgenNaN", None)
    return lv


def _flag(k, b, v):
    kind = G.kind_of(k)
    if b is None or v is None or kind not in ("rate", "ratio"):
        return None
    if k in G.RATIOS or k.endswith(".fGen"):
        return bool(b > G.FLAG_RATIO)
    return bool(v and b / abs(v) > G.FLAG_PCT)


def run(out_path, workers=4):
    t0 = time.time()
    st_all = pd.read_csv("fuel_recon_master.csv")
    cr = pd.read_csv("cadence_regime.csv", keep_default_na=False)
    reg = {r["file"]: (r["regime"] or None) for r in cr.to_dict("records")}
    st = {"fast": [], "slow": [], "unknown": []}
    for fn in st_all["file"]:
        st[reg.get(fn) if reg.get(fn) in ("fast", "slow") else "unknown"].append(fn)
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    m879 = A[KEY][M879_LEAF]
    pre = {"masterMd5": (hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest(), m879["basis"]["masterMd5"]),
           "fuelReconMasterSha256": (hashlib.sha256(open("fuel_recon_master.csv", "rb").read()).hexdigest(), m879["basis"]["fuelReconMasterSha256"]),
           "cadenceRegimeSha256": (hashlib.sha256(open("cadence_regime.csv", "rb").read()).hexdigest(), m879["gates"]["cadenceRegimeSha256"])}
    bad = {k: v for k, v in pre.items() if v[0] != v[1]}
    if bad:
        raise SystemExit("STOP: the basis differs from the stored M879 leaf: %s" % bad)
    jobs = [([], 1, 0, "native", False), ([], 1, 0, "wrapped_1", True)] + [(st[s], f, p, "%s_%d_%d" % (s, f, p), False) for s in ("fast", "slow") for f, p in G.VARIANTS[s]]
    res = []
    with cf.ProcessPoolExecutor(max_workers=workers) as ex:
        for k, r in enumerate(ex.map(_variant_c, jobs, chunksize=1), 1):
            res.append(r)
            print(k, "of", len(jobs), round(time.time() - t0), "s", r["tag"], r["seconds"], flush=True)
    get = lambda tag: next(r for r in res if r["tag"] == tag)
    nat, w1 = get("native"), get("wrapped_1")
    sc = A["seasonalCharts"]["charts"]["GeneratorTractionRecon"]["data"]
    stored_m879 = A[KEY][M879_LEAF]
    # ---- gates
    g2a = {}
    for c, _ in COHORTS:
        ent = sc.get(c)
        mine = nat["cohorts"][c]["aggDict"]
        if ent is None or mine is None:
            g2a[c] = {"passed": ent is None and mine is None, "note": "no stored entry" if ent is None else "no native aggregate", "misses": []}
            continue
        miss = [k for k in sorted(set(ent) | set(mine)) if json.dumps(ent.get(k), sort_keys=True) != json.dumps(mine.get(k), sort_keys=True)]
        g2a[c] = {"passed": not miss, "nStoredKeys": len(ent), "misses": [{"key": k, "stored": str(ent.get(k))[:200], "native": str(mine.get(k))[:200]} for k in miss[:12]], "wholeDictEqual": not miss}
    g1 = {}
    for c, _ in COHORTS:
        a_, b_ = nat["cohorts"][c], w1["cohorts"][c]
        miss = [k for k in (a_["leaves"] or {}) if (a_["leaves"] or {})[k] != (b_["leaves"] or {}).get(k)]
        pdm = json.dumps(a_["perDrive"], sort_keys=True) != json.dumps(b_["perDrive"], sort_keys=True)
        g1[c] = {"passed": not miss and not pdm, "misses": miss[:8], "perDriveDiffers": pdm}
    g3, g3miss = {}, []
    for s in ("fast", "slow"):
        for f, p in G.VARIANTS[s]:
            tag = "%s_%d_%d" % (s, f, p)
            r = get(tag)
            for k, v in r["allLeaves"].items():
                sv = stored_m879["strata"][s]["leaves"].get(k, {}).get("perVariant", {}).get("%d,%d" % (f, p))
                if k in stored_m879["strata"][s]["leaves"] and sv != v:
                    g3miss.append({"variant": tag, "leaf": k, "stored": sv, "now": v})
    for k, v in nat["allLeaves"].items():
        sn = stored_m879["strata"]["fast"]["leaves"].get(k, {}).get("native")
        if k in stored_m879["strata"]["fast"]["leaves"] and sn != v:
            g3miss.append({"variant": "native", "leaf": k, "stored": sn, "now": v})
    g3 = {"passed": not g3miss, "misses": g3miss[:12], "nMisses": len(g3miss)}
    part = {}
    for r in res:
        ok = True
        detail = {}
        for k in ("nProduction", "nDrives", "nFgenNaN", "nFuelRows", "nLost"):
            tot = sum(((r["cohorts"][c]["leaves"] or {}).get(k, 0) or 0) for c, _ in COHORTS)
            allv = r["allLeaves"].get(k)
            detail[k] = [tot, allv]
            ok = ok and tot == allv
        part[r["tag"]] = {"holds": ok, "sumVsAll": detail}
    sdm_all = pd.read_csv("seasonal_drive_master.csv")[["file", "thermal_regime"]]
    fuel_files = list(st_all["file"])
    regimes = sorted(set(sdm_all[sdm_all["file"].isin(fuel_files)]["thermal_regime"]))
    labels_ok = set(regimes) <= {"warm", "shoulder", "cold"}
    for v in part.values():
        v["holds"] = bool(v["holds"] and labels_ok)
    cleanNan = {r["tag"]: {c: ((r["cohorts"][c]["leaves"] or {}).get("nProduction", 0) - (r["cohorts"][c]["leaves"] or {}).get("nDrives", 0)) for c, _ in COHORTS} for r in res}
    gates = {"G2aCohort": g2a, "G1": g1, "G3": g3, "partition": part, "thermalRegimeValuesOfFuelRows": regimes, "cleanSubsetFgenNaN": cleanNan, "cadenceRegimeSha256": hashlib.sha256(open("cadence_regime.csv", "rb").read()).hexdigest()}
    # ---- bracket
    sdm = pd.read_csv("seasonal_drive_master.csv")[["file", "thermal_regime"]]
    fm = st_all.merge(sdm, on="file", how="left")
    out = {"milestone": "M899", "block": "generatorTractionRecon cohort splits (warm / shoulder / cold)", "specSha256": hashlib.sha256(open(SPEC, "rb").read()).hexdigest(), "masterMd5": hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest(),
           "basis": {"nFuelRows": int(len(st_all)), "nDrives": int(A[KEY]["nDrives"]), "fuelReconMasterSha256": hashlib.sha256(open("fuel_recon_master.csv", "rb").read()).hexdigest(),
                     "seasonalDriveMasterSha256": hashlib.sha256(open("seasonal_drive_master.csv", "rb").read()).hexdigest(), "masterMd5": hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest(),
                     "m879SpecSha256": stored_m879["provenance"]["specSha256"]},
           "population": {k: len(v) for k, v in st.items()}, "cohortCounts": A["seasonalCharts"]["_meta"]["cohortCounts"], "strata": {}, "gates": gates,
           "scriptSha256": {fn: hashlib.sha256(open(os.path.join(ROOT, "tools", fn), "rb").read()).hexdigest()[:16] for fn in ("gtr_recon_cohort_decimation.py", "gtr_recon_decimation.py", "powerduration_decimation.py")},
           "fuelLUnrounded": {r["tag"]: {c: r["cohorts"][c]["fuelLUnrounded"] for c, _ in COHORTS} for r in res}}
    escalate = []
    for s in ("fast", "slow"):
        vs = {(f, p): get("%s_%d_%d" % (s, f, p)) for f, p in G.VARIANTS[s]}
        out["strata"][s] = {"cohorts": {}}
        for c, _ in COHORTS:
            nl = nat["cohorts"][c]["leaves"]
            if nl is None:
                out["strata"][s]["cohorts"][c] = {"status": "no data (native aggregate is None)"}
                continue
            leaves = {}
            for k, v in nl.items():
                per = {fp: (vs[fp]["cohorts"][c]["leaves"] or {}).get(k) for fp in vs}
                cell = {"native": v, "perVariant": {"%d,%d" % fp: per[fp] for fp in vs}, "b": G._bracket(per, v)}
                chg = [per[fp] - v for fp in vs if isinstance(per[fp], (int, float)) and isinstance(v, (int, float))]
                cell["signedMeanChange"] = float(np.mean(chg)) if chg else None
                cell["kind"] = G.kind_of(k)
                cell["flag"] = _flag(k, cell["b"], v)
                leaves[k] = cell
            for k in ESC_RATE_KEYS:
                if k in nl and nl[k]:
                    mx = max(abs((vs[fp]["cohorts"][c]["leaves"] or {}).get(k, np.nan) - nl[k]) / abs(nl[k]) for fp in vs)
                    if mx > G.ESCALATE_PCT:
                        escalate.append({"stratum": s, "cohort": c, "leaf": k, "maxRelChange": float(mx)})
            mxg = max(abs((vs[fp]["cohorts"][c]["leaves"] or {}).get("corpus.fGen", np.nan) - nl["corpus.fGen"]) for fp in vs)
            if mxg > G.ESC_FGEN_ABS:
                escalate.append({"stratum": s, "cohort": c, "leaf": "corpus.fGen", "maxAbsChange": float(mxg), "rule": "|dfGen| > 0.02 (buffer share = 1 - fGen)"})
            diag = {}
            for fp, r in vs.items():
                pdv, nat_pd = r["cohorts"][c]["perDrive"], nat["cohorts"][c]["perDrive"]
                fg = [abs(pdv[f][1] - v[1]) for f, v in nat_pd.items() if f in pdv and v[1] == v[1] and pdv[f][1] == pdv[f][1]]
                rel = [abs(pdv[f][0] - v[0]) / abs(v[0]) for f, v in nat_pd.items() if f in pdv and v[0]]
                kr = [(r["cohorts"][c]["kdkc"][f][0] / v[0], r["cohorts"][c]["kdkc"][f][1] / v[1]) for f, v in nat["cohorts"][c]["kdkc"].items() if f in r["cohorts"][c]["kdkc"] and v[0] and v[1]]
                diag["%d,%d" % fp] = {"drivesFgenMovedOver0p01": int(sum(1 for x in fg if x > 0.01)), "generatorRelChangeMedian": float(np.median(rel)) if rel else None,
                                      "generatorRelChangeP95": float(np.percentile(rel, 95)) if rel else None, "anchorKdRelChangeMedian": float(np.median([abs(a - 1.0) for a, _ in kr])) if kr else None,
                                      "anchorKcRelChangeMedian": float(np.median([abs(b - 1.0) for _, b in kr])) if kr else None, "nLost": r["cohorts"][c]["nLost"], "lost": r["cohorts"][c]["lost"]}
            sub = fm[(fm["thermal_regime"] == c) & fm["file"].isin(st[s])]
            coh = fm[fm["thermal_regime"] == c]
            dil = {"cohortFuelDrives": int(len(coh)), "thinnedStratumDrives": int(len(sub)), "driveShare": (len(sub) / len(coh)) if len(coh) else None,
                   "kmShare": float(sub["distance_km"].sum() / coh["distance_km"].sum()) if len(coh) and coh["distance_km"].sum() else None,
                   "thinnedStratumDays": int(sub["date"].nunique()), "cohortDays": int(coh["date"].nunique()), "lowSupport": bool(len(sub) < LOW_DRIVES or sub["date"].nunique() < LOW_DAYS)}
            out["strata"][s]["cohorts"][c] = {"dilution": dil, "leaves": leaves, "diagnostics": diag, "flagged": [k for k, v in leaves.items() if v.get("flag")]}
    out["escalate"] = escalate
    out["timing"] = {"seconds": round(time.time() - t0)}
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1, default=float)
    # sealed per-drive rates (opened only after the blind auditor returns) and the per-run f_gen-NaN lists (an audit input), both outside the leaf
    raw_only = G.RAW_ONLY
    man = {r["canonical"]: r["sha256"] for r in json.load(open("raw_manifest.json", encoding="utf-8"))["files"]}
    shas = {fn: hashlib.sha256(open(os.path.join(raw_only, fn), "rb").read()).hexdigest() for fn in fuel_files}
    out["rawSourceCheck"] = {"label": "raw_only basis (the staged copy fuel_recon.py reads); not the sha256-verified originals of raw/", "nFiles": len(fuel_files), "matchesManifest": sum(1 for fn in fuel_files if man.get(fn) == shas[fn])}
    os.makedirs(os.path.join(ROOT, "audit", "tmp"), exist_ok=True)
    with open(os.path.join(ROOT, "audit", "tmp", "m899_sealed_rates.json"), "w", encoding="utf-8") as fh:
        json.dump({r["tag"]: r["rates"] for r in res}, fh)
    with open(os.path.join(ROOT, "audit", "tmp", "m899_fgen_nan.json"), "w", encoding="utf-8") as fh:
        json.dump({r["tag"]: r["fgenNaN"] for r in res}, fh)
    with open(os.path.join(ROOT, "audit", "tmp", "m899_raw_sha256.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("file,sha256\n" + "".join("%s,%s\n" % (fn, shas[fn]) for fn in fuel_files))
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1, default=float)
    ok = (all(v["passed"] for v in g2a.values()) and all(v["passed"] for v in g1.values()) and g3["passed"] and all(v["holds"] for v in part.values()))
    print("wrote", out_path, json.dumps({"G2aCohort": {c: v["passed"] for c, v in g2a.items()}, "G1": {c: v["passed"] for c, v in g1.items()}, "G3": g3["passed"], "partition": all(v["holds"] for v in part.values()), "nEscalate": len(escalate)}))
    return 0 if ok else 3


def leaf_from(res):
    out = {"_provenance": "GENERATED by tools/gtr_recon_cohort_decimation.py (M899, spec analyses/M899_spec.md). Do not hand-edit. A decimation resolution bracket on data already seen: the released fuel_recon.reconstruct and wire_gtr_seasonal.aggregate (per cohort) run on files thinned for one cadence stratum; never applied to a displayed value, never a correction, never a cadence effect, no contrast between cohorts or strata.",
           "wording": "decimation resolution bracket (thinned), partial: battery anchors fixed (per-drive discharge and charge energies are rescaled to the master gross energies and regen / gen-to-battery come from master columns); the cohort assignment, offsets, distances and canonical flags come from the masters and are not reached; the total sensitivity may be larger or smaller; generator and traction quantities remain estimated / model-derived; a b mostly measures fixed carry-forward constants against the thinned cadence, not vehicle behaviour, and is not a thermal or seasonal effect",
           "definition": "b = max over f of the mean over phases of |S(native, cohort) - S(f, phase, cohort)|; fast f = 2, 3 (all phases), slow f = 2; the fuel-instrumented files of one stratum are thinned (every column), all others stay native; each cohort is re-aggregated by the released aggregate()",
           "gates": res["gates"], "population": res["population"], "cohortCounts": res["cohortCounts"], "basis": res["basis"], "rawSourceCheck": res["rawSourceCheck"], "strata": {}, "escalate": res["escalate"],
           "provenance": {"masterMd5": res["masterMd5"], "specSha256": res["specSha256"], "scriptSha256": res["scriptSha256"], "timing": res["timing"]},
           "displayStatus": "not displayed in this milestone (a later step after a rendered-text check)"}
    for s, v in res["strata"].items():
        out["strata"][s] = {"cohorts": {}}
        for c, cv in v["cohorts"].items():
            if "leaves" not in cv:
                out["strata"][s]["cohorts"][c] = cv
                continue
            L = {}
            for k, cell in cv["leaves"].items():
                cell = dict(cell)
                if cell.get("b") is not None:
                    cell["b"] = round(cell["b"], 6)
                L[k] = cell
            out["strata"][s]["cohorts"][c] = {"dilution": cv["dilution"], "leaves": L, "diagnostics": cv["diagnostics"], "flagged": cv["flagged"]}
    return out


def splice(result_path):
    res = json.load(open(result_path, encoding="utf-8"))
    g = res["gates"]
    ok = all(v["passed"] for v in g["G2aCohort"].values()) and all(v["passed"] for v in g["G1"].values()) and g["G3"]["passed"] and all(v["holds"] for v in g["partition"].values())
    if not ok:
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
    assert json.dumps(A[KEY][M879_LEAF], sort_keys=True) == json.dumps(old[KEY][M879_LEAF], sort_keys=True), "the M879 leaf changed"
    with open("summary_arrays.json", "w", encoding="utf-8", newline=chr(10)) as f:
        json.dump(A, f, ensure_ascii=False, indent=1)
    print("spliced", changed, sub)


def main(argv):
    if "--splice" in argv:
        splice(argv[argv.index("--splice") + 1])
        return 0
    if "--run" in argv:
        wk = int(argv[argv.index("--workers") + 1]) if "--workers" in argv else 4
        return run(argv[argv.index("--run") + 1], workers=wk)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
