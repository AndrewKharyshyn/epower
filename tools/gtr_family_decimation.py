#!/usr/bin/env python3
"""M900 (analyses/M900_spec.md Rev 2, N-11 family 5): decimation resolution bracket b for the `sensitivity`, `simultaneity` and `speedSplit` blocks of the generator-traction reconstruction.
The published producer functions (sensitivity_gtr.build_cache / run_axis with AXES, simultaneity_gtr.build_cache / classify, speed_split.canonical_targets / validate_against_master / build_speed_split) run UNCHANGED;
only recon_engine.pd is replaced, scoped per process, by a shim whose read_csv thins every non-GPS column of the files of ONE cadence stratum (tools/powerduration_decimation.thin_frame).
Per-drive anchors (master gross energies, offsets, distances, drive types, canonical flags) stay fixed: a PARTIAL bracket.
b = max over f of the mean over phases of |S(native) - S(f, phase)|; fast F={2,3}, slow F={2}. A sensitivity on data already seen: never a correction, never a cadence effect.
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
import powerduration_decimation as PDD

SPEC = os.path.join(ROOT, "analyses", "M900_spec.md")
KEY, LEAF, M879_LEAF, M899_LEAF = "generatorTractionRecon", "decimationBracketFamily", "decimationBracket", "decimationBracketCohorts"
BLOCKS = ("sensitivity", "simultaneity", "speedSplit")
SENS_KEYS = ("gen100", "trac100", "fgen", "etaBus", "nClean")
SIM_KEYS = ("nDrives", "engineOnHours", "genPlusBattDischarge", "chargesAndDrives", "genAloneNeutral", "fullyBanked")
SPLIT_KEYS = ("nDrives", "distKm", "generator", "battery", "fGen")
SHARES = ("genPlusBattDischarge", "chargesAndDrives", "genAloneNeutral", "fullyBanked")
FLAG_PCT, FLAG_RATIO, FLAG_SHARE_PP = 0.01, 0.005, 0.5
ESC_PCT, ESC_RATIO, ESC_SHARE_PP = 0.05, 0.02, 5.0
LOW_DRIVES, LOW_DAYS = 10, 5
G3_MAP = (("gen100", "corpus.generator"), ("trac100", "corpus.tractionGross"), ("fgen", "corpus.fGen"), ("etaBus", "corpus.etaBus"))


def kind_of(leaf):
    blk, _, k = leaf.partition(".")
    k = k.rsplit(".", 1)[-1]
    if blk == "sensitivity":
        return {"gen100": "rate", "trac100": "rate", "fgen": "ratio", "etaBus": "ratio", "nClean": "supportOnly"}[k]
    if blk == "simultaneity":
        return "share" if k in SHARES else "frameSupport"
    return {"generator": "rate", "battery": "rate", "fGen": "ratio", "nDrives": "frameSupport", "distKm": "frameSupport"}[k]


def flag_of(leaf, b, v):
    kind = kind_of(leaf)
    if b is None or v is None or kind == "supportOnly":
        return None
    if kind == "ratio":
        return bool(b > FLAG_RATIO)
    if kind == "share":
        return bool(b > FLAG_SHARE_PP)
    if leaf.endswith(".nDrives"):
        return bool(b > 0)
    return bool(v and b / abs(v) > FLAG_PCT)


def _num(x):
    if x is None:
        return None
    x = float(x)
    return None if x != x else x


def leaves_of(sens, sim, split):
    L = {}
    for i, r in enumerate(sens):
        for k in SENS_KEYS:
            L["sensitivity.%d.%s" % (i, k)] = _num(r.get(k))
    for r in sim:
        for k in SIM_KEYS:
            L["simultaneity.%s.%s" % (r["type"], k)] = _num(r.get(k))
    for r in split:
        for k in SPLIT_KEYS:
            L["speedSplit.%s.%s" % (r["bin"], k)] = _num(r.get(k))
    return L


class _Shim:
    """stands in for `pd` inside recon_engine: read_csv of a file of the tested set is thinned (forced through the conversion path when `force`); every other attribute is pandas'."""
    def __init__(self, files, f, p, force, ctr):
        self.files, self.f, self.p, self.force, self.ctr = set(files), f, p, force, ctr

    def __getattr__(self, name):
        return getattr(pd, name)

    def read_csv(self, path, *a, **k):
        df = pd.read_csv(path, *a, **k)
        if os.path.basename(str(path)) not in self.files:
            return df
        self.ctr["hits"][self.ctr["phase"]] = self.ctr["hits"].get(self.ctr["phase"], 0) + 1
        if self.f > 1:
            th = PDD.thin_frame(df, self.f, self.p)
        elif self.force:                    # f = 1 through the conversion path (thin_frame itself returns the frame untouched at f = 1)
            th = df.copy()
            for c in th.columns:
                if c in PDD.GPS_COLS:
                    continue
                s = pd.to_numeric(th[c], errors="coerce")
                if s.notna().sum() == 0:
                    continue
                th[c] = PDD.thin_series(s.values, 1, 0)
        else:
            return df
        if "time" in df.columns and not th["time"].equals(df["time"]):
            raise SystemExit("STOP: thinning changed the time column of %s" % path)
        if len(th) != len(df):
            raise SystemExit("STOP: row count changed for %s" % path)
        return th


def _variant_f(a):
    """one variant: the three published producers on the (thinned) raw reads; returns payload-rounded blocks plus per-drive diagnostics."""
    files, f, p, tag, force = a
    import recon_engine as RE
    import model_constants as MC
    import fuel_recon as FR
    import sensitivity_gtr as SG
    import simultaneity_gtr as SM
    import speed_split as SS
    t0 = time.time()
    ctr = {"phase": None, "hits": {}, "loads": {}}
    fset = set(files)
    mc0 = {k: getattr(MC, k) for k in dir(MC) if k.isupper()}
    RE.pd = _Shim(files, f, p, force, ctr)
    orig_ld, orig_cp, orig_pd = RE.load_drive, RE.central_estimate_v2_persample, SS.per_drive_persample

    def ld(fn, off):
        if os.path.basename(fn) in fset:
            ctr["loads"][ctr["phase"]] = ctr["loads"].get(ctr["phase"], 0) + 1
        return orig_ld(fn, off)
    kdkc = {}

    def cp(pc, mrow, scen="central"):
        Pb = np.nan_to_num(pc["Pbatt"]); dt_ = pc["dt"]
        ed = float(np.sum(np.maximum(Pb, 0.0) * dt_) / 3600.0); ec = float(np.sum(np.maximum(-Pb, 0.0) * dt_) / 3600.0)
        md, mc_ = mrow["gross_discharge_kwh"], mrow["gross_charge_kwh"]
        kdkc[mrow["file"]] = [(md / ed) if (ed > 1e-6 and md == md and md > 0) else 1.0, (mc_ / ec) if (ec > 1e-6 and mc_ == mc_ and mc_ > 0) else 1.0]
        return orig_cp(pc, mrow, scen)
    out = {"tag": tag, "f": f, "p": p}
    try:
        RE.load_drive = ld
        # ---- simultaneity (the cache also yields the clean-ID list)
        RE.central_estimate_v2_persample = cp
        ctr["phase"] = "sm_cache"
        cache = SM.build_cache()
        RE.central_estimate_v2_persample = orig_cp
        dm = pd.read_csv(RE.BASE + "drive_master.csv")
        mdist = dict(zip(dm["file"], dm["distance_km"]))
        sim = SM.classify(cache)
        clean = [e for e in cache if e["fgen"] == e["fgen"]]
        no_eon = sum(1 for e in clean if str(e["drive_type"]) in SM.CLASS_ORDER and not (e["Pgen_t"] > 0.0).any())
        type_out = sum(1 for e in clean if str(e["drive_type"]) not in SM.CLASS_ORDER)
        acc = {"nClean": len(clean), "sumRowNDrives": int(sum(r["nDrives"] for r in sim)), "droppedNoEngineOn": int(no_eon), "droppedTypeOutside": int(type_out),
               "identityHolds": int(sum(r["nDrives"] for r in sim)) + no_eon + type_out == len(clean),
               "shareSumsMaxDev": float(max([abs(r["genPlusBattDischarge"] + r["chargesAndDrives"] + r["genAloneNeutral"] + r["fullyBanked"] - 100.0) for r in sim] or [0.0])),
               "sharesPartition": all(abs(r["genPlusBattDischarge"] + r["chargesAndDrives"] + r["genAloneNeutral"] + r["fullyBanked"] - 100.0) < 0.2 for r in sim)}
        per_sm = {}
        for e in cache:
            d = mdist.get(e["file"])
            gen = float(np.sum(e["Pgen_t"] * e["dt"]) / 3600.0)
            per_sm[e["file"]] = [(None if e["fgen"] != e["fgen"] else float(e["fgen"])), (gen / d * 100.0 if d and d > 0 else None), str(e["drive_type"])]
        out.update(sim=sim, simAcc=acc, perSm=per_sm, smFiles=[e["file"] for e in cache], kdkc=kdkc)
        del cache
        # ---- sensitivity
        ctr["phase"] = "sg_cache"
        scache = SG.build_cache()
        sens = []
        for label, mutate, scen in SG.AXES:
            rs = mutate()
            try:
                r = SG.run_axis(scache, scen)
            finally:
                for fn in rs:
                    fn()
            sens.append({"axis": label, "gen100": r["gen100"], "trac100": r["trac100"], "fgen": r["fgen"], "etaBus": r["etaBus"], "nClean": r["nClean"]})
        out.update(sens=sens, sgFiles=[e["file"] for e in scache])
        del scache
        # ---- speedSplit
        const = FR.corpus_offset(dm)[0]
        offsets = {x: FR.resolve_offset({"I_offset_A_applied": v}, const)[0] for x, v in zip(dm["file"], dm["I_offset_A_applied"])}
        targets = [x for x in dm["file"] if os.path.exists(RE.BASE + x) and FR._has_fuel(RE.BASE + x)]
        fr_master = pd.read_csv("fuel_recon_master.csv")
        targets = SS.canonical_targets(dm, targets, fr_master)
        out["ssTargets"] = list(targets)
        if tag in ("native", "wrapped_1"):
            ctr["phase"] = "ss_validate"
            nc, nm, mx = SS.validate_against_master(dm, fr_master, targets, offsets)
            out["ssValidation"] = {"nChecked": nc, "nMatched": nm, "maxAbsDiff": float(mx), "passed": nc == nm}
        pdb, included = {}, []

        def cap(fname, mrow, offset):
            res = orig_pd(fname, mrow, offset)
            if res is None:
                return None
            _agg, ps, speed = res
            dt = ps["dt"]
            dist_t = np.nan_to_num(speed) / 3600.0 * dt
            rec = {}
            for lo, hi, lbl in SS.BINS:
                m = np.isfinite(speed) & (speed >= lo) & (speed < hi) & (dt > 0)
                rec[lbl] = [float(np.sum(dist_t[m])) if m.any() else 0.0, bool(m.any())]
            pdb[fname] = rec
            included.append(fname)
            return res
        ctr["phase"] = "ss_build"
        SS.per_drive_persample = cap
        try:
            split = SS.build_speed_split(dm, fr_master, targets, offsets)
        finally:
            SS.per_drive_persample = orig_pd
        out.update(split=split, perBin=pdb, included=included)
    finally:
        RE.load_drive, RE.central_estimate_v2_persample, SS.per_drive_persample = orig_ld, orig_cp, orig_pd
        RE.pd = pd
        ctr["phase"] = None
    mc1 = {k: getattr(MC, k) for k in dir(MC) if k.isupper()}
    out["mcRestored"] = bool(json.dumps({k: repr(v) for k, v in mc0.items()}, sort_keys=True) == json.dumps({k: repr(v) for k, v in mc1.items()}, sort_keys=True))
    out["counters"] = {"hits": ctr["hits"], "loads": ctr["loads"]}
    out["seconds"] = round(time.time() - t0)
    return out


def _bracket(per, native):
    byf = {}
    for (f, p), v in per.items():
        if isinstance(v, (int, float)) and not isinstance(v, bool) and isinstance(native, (int, float)):
            byf.setdefault(f, []).append(abs(native - v))
    return None if not byf else float(max(np.mean(x) for x in byf.values()))


def stored_equal(stored, mine, keys):
    """exact equality of the stored rows with the native rows on the stored keys (JSON round trip), same count and order."""
    miss = []
    if len(stored) != len(mine):
        return [{"rowCount": [len(stored), len(mine)]}]
    for i, (s, m) in enumerate(zip(stored, mine)):
        for k in keys:
            a, b = s.get(k), m.get(k)
            if json.dumps(a, sort_keys=True) != json.dumps(_clean(b), sort_keys=True):
                miss.append({"row": i, "key": k, "stored": a, "native": b})
    return miss


def _clean(x):
    if isinstance(x, (np.floating, float)):
        return None if x != x else float(x)
    if isinstance(x, (np.integer,)):
        return int(x)
    return x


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
    base_dm = os.path.join(G.RAW_ONLY, "drive_master.csv")
    pre = {"masterMd5Root": (hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest(), m879["basis"]["masterMd5"]),
           "masterMd5RawOnlyCopy": (hashlib.md5(open(base_dm, "rb").read()).hexdigest(), m879["basis"]["masterMd5"]),
           "fuelReconMasterSha256": (hashlib.sha256(open("fuel_recon_master.csv", "rb").read()).hexdigest(), m879["basis"]["fuelReconMasterSha256"]),
           "cadenceRegimeSha256": (hashlib.sha256(open("cadence_regime.csv", "rb").read()).hexdigest(), m879["gates"]["cadenceRegimeSha256"])}
    bad = {k: v for k, v in pre.items() if v[0] != v[1]}
    if bad:
        raise SystemExit("STOP: the basis differs from the stored M879 leaf: %s" % bad)
    allf = list(st_all["file"])
    jobs = [([], 1, 0, "native", False), (allf, 1, 0, "wrapped_1", True)] + [(st[s], f, p, "%s_%d_%d" % (s, f, p), False) for s in ("fast", "slow") for f, p in G.VARIANTS[s]]
    res = []
    with cf.ProcessPoolExecutor(max_workers=workers) as ex:
        for k, r in enumerate(ex.map(_variant_f, jobs, chunksize=1), 1):
            res.append(r)
            print(k, "of", len(jobs), round(time.time() - t0), "s", r["tag"], r["seconds"], flush=True)
    get = lambda tag: next(r for r in res if r["tag"] == tag)
    nat, w1 = get("native"), get("wrapped_1")
    dmr = pd.read_csv("drive_master.csv", low_memory=False, usecols=["file", "date", "distance_km", "drive_type"])
    dinfo = dmr.set_index("file")
    # ---- gates
    rb = {b["block"]: b for b in A[KEY]["refreshedBlocks"]}
    natL = leaves_of(nat["sens"], nat["sim"], nat["split"])
    g2 = {"sensitivity": stored_equal(A[KEY]["sensitivity"], nat["sens"], ("axis", "gen100", "trac100", "fgen", "etaBus")),
          "simultaneity": stored_equal(A[KEY]["simultaneity"], nat["sim"], ("type", "nDrives", "engineOnHours") + SHARES),
          "speedSplit": stored_equal(A[KEY]["speedSplit"], nat["split"], ("bin",) + SPLIT_KEYS)}
    import sensitivity_gtr as SG
    import speed_split as SS
    base = nat["sens"][0]
    base_miss = [k for k, v in SG.SHIPPED.items() if not (base[k] == base[k]) or abs(base[k] - v) > 1e-9]
    nclean = {"sensitivityNClean": base["nClean"], "simulationClean": nat["simAcc"]["nClean"], "storedSensitivityNDrives": rb["sensitivity"].get("nDrives"), "storedSimultaneityNDrives": rb["simultaneity"].get("nDrives"),
              "ssTargets": len(nat["ssTargets"]), "storedSpeedSplitNDrives": rb["speedSplit"].get("nDrives"), "daysClean": len({str(dinfo.loc[x, "date"]) for x in nat["smFiles"] if x in dinfo.index})}
    nclean["holds"] = (nclean["sensitivityNClean"] == nclean["simulationClean"] == nclean["storedSensitivityNDrives"] == nclean["storedSimultaneityNDrives"] and nclean["ssTargets"] == nclean["storedSpeedSplitNDrives"]
                       and nclean["daysClean"] == rb["simultaneity"].get("nDays"))
    G2 = {"passed": not any(g2.values()) and not base_miss and nclean["holds"] and nat["ssValidation"]["passed"], "misses": {k: v[:6] for k, v in g2.items() if v}, "baseVsShippedMisses": base_miss, "counts": nclean, "ssValidation": nat["ssValidation"]}
    w1L = leaves_of(w1["sens"], w1["sim"], w1["split"])
    g1m = [k for k in natL if natL[k] != w1L.get(k)] + [k for k in w1L if k not in natL]
    diag_eq = {"perSm": json.dumps(nat["perSm"], sort_keys=True) == json.dumps(w1["perSm"], sort_keys=True), "kdkc": json.dumps(nat["kdkc"], sort_keys=True) == json.dumps(w1["kdkc"], sort_keys=True),
               "smFiles": nat["smFiles"] == w1["smFiles"], "sgFiles": nat["sgFiles"] == w1["sgFiles"], "ssTargets": nat["ssTargets"] == w1["ssTargets"], "included": nat["included"] == w1["included"],
               "perBin": json.dumps(nat["perBin"], sort_keys=True) == json.dumps(w1["perBin"], sort_keys=True)}
    cnt = {r["tag"]: {"hits": r["counters"]["hits"], "loads": r["counters"]["loads"], "equal": r["counters"]["hits"] == r["counters"]["loads"]} for r in res}
    w1_hit_ok = all(w1["counters"]["hits"].get(ph, 0) > 0 for ph in ("sm_cache", "sg_cache", "ss_validate", "ss_build"))
    G1 = {"passed": not g1m and all(diag_eq.values()) and w1["ssValidation"]["passed"] and all(v["equal"] for v in cnt.values()) and w1_hit_ok, "leafMisses": g1m[:8], "diagnosticsEqual": diag_eq,
          "counters": cnt, "wrapped1ConversionHitsAllPhases": w1_hit_ok, "wrapped1Validation": w1["ssValidation"]}
    g3 = []
    for s in ("fast", "slow"):
        for f, p in G.VARIANTS[s]:
            r = get("%s_%d_%d" % (s, f, p))
            b0 = r["sens"][0]
            for k, ml in G3_MAP:
                sv = m879["strata"][s]["leaves"][ml]["perVariant"]["%d,%d" % (f, p)]
                if sv != b0[k]:
                    g3.append({"variant": r["tag"], "leaf": k, "m879": sv, "thisRun": b0[k]})
    G3 = {"reportedNotStop": True, "nDifferences": len(g3), "differences": g3[:20]}
    part = {r["tag"]: {"identityHolds": r["simAcc"]["identityHolds"], "sharesPartition": r["simAcc"]["sharesPartition"], "nCleanEqualsSens": r["simAcc"]["nClean"] == r["sens"][0]["nClean"], "droppedNoEngineOn": r["simAcc"]["droppedNoEngineOn"],
                       "droppedTypeOutside": r["simAcc"]["droppedTypeOutside"], "mcRestored": r["mcRestored"]} for r in res}
    partition_ok = all(v["identityHolds"] and v["sharesPartition"] and v["nCleanEqualsSens"] and v["mcRestored"] for v in part.values())
    gates = {"G1": G1, "G2": G2, "G3": G3, "partition": part, "partitionHolds": partition_ok, "cadenceRegimeSha256": hashlib.sha256(open("cadence_regime.csv", "rb").read()).hexdigest()}
    # ---- bracket
    out = {"milestone": "M900", "block": "generatorTractionRecon sensitivity / simultaneity / speedSplit", "specSha256": hashlib.sha256(open(SPEC, "rb").read()).hexdigest(), "masterMd5": hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest(),
           "basis": {"nFuelRows": int(len(st_all)), "nDrives": int(A[KEY]["nDrives"]), "fuelReconMasterSha256": hashlib.sha256(open("fuel_recon_master.csv", "rb").read()).hexdigest(), "masterMd5": hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest(),
                     "m879SpecSha256": m879["provenance"]["specSha256"], "storedBlocksSha256": {b: hashlib.sha256(json.dumps(A[KEY][b], sort_keys=True).encode("utf-8")).hexdigest() for b in BLOCKS}},
           "population": {k: len(v) for k, v in st.items()}, "strata": {}, "gates": gates,
           "preRunBasisRecord": {k: {"current": v[0], "storedM879": v[1], "equal": v[0] == v[1]} for k, v in pre.items()},
           "dilutionNote": "thinnedStratumWholeDriveKm is the whole-drive distance (master distance_km) of the block's drives that sit in the thinned stratum, not the km of a speed bin",
           "scriptSha256": {fn: hashlib.sha256(open(os.path.join(ROOT, fn), "rb").read()).hexdigest()[:16] for fn in ("tools/gtr_family_decimation.py", "tools/gtr_recon_decimation.py", "tools/powerduration_decimation.py", "sensitivity_gtr.py", "simultaneity_gtr.py", "speed_split.py", "recon_engine.py")},
           "axisLabels": [r["axis"] for r in nat["sens"]]}
    escalate = []
    types_native = {}
    for x, v in nat["perSm"].items():
        types_native.setdefault(v[2], []).append(x)
    bin_contrib = {lbl: [x for x in nat["included"] if nat["perBin"][x][lbl][1]] for _, _, lbl in SS.BINS}
    for s in ("fast", "slow"):
        vs = {(f, p): get("%s_%d_%d" % (s, f, p)) for f, p in G.VARIANTS[s]}
        vL = {fp: leaves_of(r["sens"], r["sim"], r["split"]) for fp, r in vs.items()}
        leaves = {}
        for k, v in natL.items():
            per = {fp: vL[fp].get(k) for fp in vs}
            c = {"native": v, "perVariant": {"%d,%d" % fp: per[fp] for fp in vs}, "b": _bracket(per, v), "kind": kind_of(k)}
            chg = [per[fp] - v for fp in vs if isinstance(per[fp], (int, float)) and isinstance(v, (int, float))]
            c["signedMeanChange"] = float(np.mean(chg)) if chg else None
            c["flag"] = flag_of(k, c["b"], v)
            if k.startswith("sensitivity."):
                c["axis"] = out["axisLabels"][int(k.split(".")[1])]
            leaves[k] = c
            if v is not None and kind_of(k) in ("rate", "ratio", "share"):
                ds = [abs(per[fp] - v) for fp in vs if isinstance(per[fp], (int, float))]
                if ds:
                    mx = max(ds)
                    kd = kind_of(k)
                    if (kd == "rate" and v and mx / abs(v) > ESC_PCT) or (kd == "ratio" and mx > ESC_RATIO) or (kd == "share" and mx > ESC_SHARE_PP):
                        escalate.append({"stratum": s, "leaf": k, "maxChange": float(mx), "kind": kd, "native": v, "perVariant": {"%d,%d" % fp: per[fp] for fp in vs},
                                         "wording": "reported as found under the pre-registered 5 % / 0.02 / 5 percentage point rule; consistent with the pre-stated mechanism (nearest-match tolerance and dt cap against the thinned cadence), not tested per leaf; no refit, nothing displayed"})
        diag = {}
        for fp, r in vs.items():
            fg = [abs(r["perSm"][x][0] - v[0]) for x, v in nat["perSm"].items() if x in r["perSm"] and v[0] is not None and r["perSm"][x][0] is not None]
            rel = [abs(r["perSm"][x][1] - v[1]) / abs(v[1]) for x, v in nat["perSm"].items() if x in r["perSm"] and v[1] and r["perSm"][x][1] is not None]
            kr = [(r["kdkc"][x][0] / v[0], r["kdkc"][x][1] / v[1]) for x, v in nat["kdkc"].items() if x in r["kdkc"] and v[0] and v[1]]
            lost_sm = [x for x in nat["smFiles"] if x not in set(r["smFiles"])]
            lost_sg = [x for x in nat["sgFiles"] if x not in set(r["sgFiles"])]
            lost_ss = [x for x in nat["included"] if x not in set(r["included"])]
            binsh = {}
            for _, _, lbl in SS.BINS:
                N = sum(nat["perBin"][x][lbl][0] for x in nat["included"])
                V = sum(r["perBin"][x][lbl][0] for x in r["included"] if x in r["perBin"])
                ab = sum(abs(r["perBin"].get(x, {lbl: [0.0, False]})[lbl][0] - nat["perBin"][x][lbl][0]) for x in nat["included"]) if N else 0.0
                binsh[lbl] = {"netChangeShare": ((V - N) / N) if N else None, "absShiftShare": (ab / N) if N else None, "variantContributors": sum(1 for x in r["included"] if r["perBin"][x][lbl][1])}
            diag["%d,%d" % fp] = {"drivesFgenMovedOver0p01": int(sum(1 for x in fg if x > 0.01)), "generatorRelChangeMedian": float(np.median(rel)) if rel else None, "generatorRelChangeP95": float(np.percentile(rel, 95)) if rel else None,
                                  "anchorKdRelChangeMedian": float(np.median([abs(a - 1.0) for a, _ in kr])) if kr else None, "anchorKcRelChangeMedian": float(np.median([abs(b - 1.0) for _, b in kr])) if kr else None,
                                  "simultaneity": {"nLost": len(lost_sm), "lost": lost_sm[:10], "accounting": {k: r["simAcc"][k] for k in ("nClean", "sumRowNDrives", "droppedNoEngineOn", "droppedTypeOutside")}},
                                  "sensitivity": {"nLost": len(lost_sg), "lost": lost_sg[:10]}, "speedSplit": {"nLost": len(lost_ss), "lost": lost_ss[:10], "bins": binsh}}

        def dil(files):
            sub = [x for x in files if x in set(st[s])]
            days = {str(dinfo.loc[x, "date"]) for x in sub if x in dinfo.index}
            km = float(sum(dinfo.loc[x, "distance_km"] for x in sub if x in dinfo.index))
            return {"blockDrives": len(files), "thinnedStratumDrives": len(sub), "thinnedStratumWholeDriveKm": km, "thinnedStratumDays": len(days), "lowSupport": bool(len(sub) < LOW_DRIVES or len(days) < LOW_DAYS)}
        dilution = {"sensitivity": dil(nat["sgFiles"]), "simultaneity": dil(nat["smFiles"]), "speedSplit": dil(nat["included"]),
                    "simultaneityByType": {t: {**dil(fl), "nativeLowSupport": bool(len(fl) < LOW_DRIVES)} for t, fl in types_native.items()},
                    "speedSplitByBin": {lbl: {**dil(fl), "nativeLowSupport": bool(len(fl) < LOW_DRIVES)} for lbl, fl in bin_contrib.items()}}
        out["strata"][s] = {"dilution": dilution, "nFuelDrives": len(st[s]), "leaves": leaves, "diagnostics": diag, "flagged": [k for k, c in leaves.items() if c.get("flag")]}
    out["escalate"] = escalate
    out["timing"] = {"seconds": round(time.time() - t0)}
    raw_only = G.RAW_ONLY
    man = {r["canonical"]: r["sha256"] for r in json.load(open("raw_manifest.json", encoding="utf-8"))["files"]}
    shas = {fn: hashlib.sha256(open(os.path.join(raw_only, fn), "rb").read()).hexdigest() for fn in allf}
    out["rawSourceCheck"] = {"label": "raw_only basis (the staged copy fuel_recon.py reads); not the sha256-verified originals of raw/", "nFiles": len(allf), "matchesManifest": sum(1 for fn in allf if man.get(fn) == shas[fn])}
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1, default=float)
    # sealed per-drive values (opened only after the blind auditor returns) and the audit inputs, outside the leaf
    os.makedirs(os.path.join(ROOT, "audit", "tmp"), exist_ok=True)
    with open(os.path.join(ROOT, "audit", "tmp", "m900_sealed_bins.json"), "w", encoding="utf-8") as fh:
        json.dump({r["tag"]: {"perBin": r["perBin"], "included": r["included"]} for r in res}, fh)
    with open(os.path.join(ROOT, "audit", "tmp", "m900_raw_sha256.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("file,sha256\n" + "".join("%s,%s\n" % (fn, shas[fn]) for fn in nat["ssTargets"]))
    with open(os.path.join(ROOT, "audit", "tmp", "m900_speedsplit_files.csv"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("file\n" + "".join("%s\n" % fn for fn in nat["ssTargets"]))
    ok = G1["passed"] and G2["passed"] and partition_ok
    print("wrote", out_path, json.dumps({"G1": G1["passed"], "G2": G2["passed"], "G3differences": G3["nDifferences"], "partition": partition_ok, "nEscalate": len(escalate)}))
    return 0 if ok else 3


def leaf_from(res):
    out = {"_provenance": "GENERATED by tools/gtr_family_decimation.py (M900, spec analyses/M900_spec.md). Do not hand-edit. A decimation resolution bracket on data already seen: the published sensitivity_gtr, simultaneity_gtr and speed_split functions run on files thinned for one cadence stratum; never applied to a displayed value, never a correction, never a cadence effect, no contrast between strata, blocks or axes.",
           "wording": "decimation resolution bracket (thinned), partial: battery anchors fixed (per-drive discharge and charge energies are rescaled to the master gross energies); offsets, distances, drive types and canonical flags come from the drive master and are not reached; the speed-bin distances and drive counts and the engine-on hours are frame-derived and do move with the thinned join; the total sensitivity may be larger or smaller; generator and traction quantities remain estimated / model-derived; a b mostly measures fixed carry-forward constants against the thinned cadence, not vehicle behaviour; the sensitivity-axis b values are not independent evidence and are not a robustness statement about an axis",
           "definition": "b = max over f of the mean over phases of |S(native) - S(f, phase)|; fast f = 2, 3 (all phases), slow f = 2; the fuel-instrumented files of one stratum are thinned (every column), all others stay native; S is the payload-rounded value of the published producer function",
           "gates": res["gates"], "population": res["population"], "basis": res["basis"], "preRunBasisRecord": res["preRunBasisRecord"], "dilutionNote": res["dilutionNote"], "rawSourceCheck": res["rawSourceCheck"], "axisLabels": res["axisLabels"], "strata": {}, "escalate": res["escalate"],
           "provenance": {"masterMd5": res["masterMd5"], "specSha256": res["specSha256"], "scriptSha256": res["scriptSha256"], "timing": res["timing"]},
           "displayStatus": "not displayed in this milestone (a later step after a rendered-text check)"}
    for s, v in res["strata"].items():
        L = {}
        for k, c in v["leaves"].items():
            c = dict(c)
            if c.get("b") is not None:
                c["b"] = round(c["b"], 6)
            L[k] = c
        out["strata"][s] = {"dilution": v["dilution"], "nFuelDrives": v["nFuelDrives"], "leaves": L, "diagnostics": v["diagnostics"], "flagged": v["flagged"]}
    return out


def splice(result_path):
    res = json.load(open(result_path, encoding="utf-8"))
    g = res["gates"]
    if not (g["G1"]["passed"] and g["G2"]["passed"] and g["partitionHolds"]):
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
    for k in (M879_LEAF, M899_LEAF) + BLOCKS:
        assert json.dumps(A[KEY][k], sort_keys=True) == json.dumps(old[KEY][k], sort_keys=True), "%s changed" % k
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
