#!/usr/bin/env python3
"""M901 (analyses/M901_spec.md Rev 2, N-11 family 5): decimation resolution bracket b for the `gtrClosure` block of the generator-traction reconstruction.
The published producer functions (gtr_closure_diag.per_drive / derive / ratio, day_bootstrap.ratio_boot_ci, gtr_interval_sens.load / run / pool / stats) run UNCHANGED; the computational lines of the two producers' main() functions
are reassembled here (their main() writes files and runs the ingestion checks), and gate G2 certifies the reassembly. Only recon_engine.pd and gtr_interval_sens.pd are replaced, scoped per process, by a shim whose read_csv thins
every non-GPS column of the files of ONE cadence stratum (tools/powerduration_decimation.thin_frame). Per-drive battery anchors stay fixed: a PARTIAL bracket.
b = max over f of the mean over phases of |S(native) - S(f, phase)|; fast F={2,3}, slow F={2}. A sensitivity on data already seen: never a correction, never a cadence effect.
Modes: --run OUT.json [--workers 4] | --splice OUT.json.  Every open() passes encoding="utf-8"."""
import concurrent.futures as cf
import copy
import datetime
import hashlib
import json
import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
os.environ["XT_RAW_DIR"] = os.path.join(ROOT, "raw")             # BEFORE the imports below (recon_engine.BASE is read at import): the directory both producers read
import numpy as np
import pandas as pd
import powerduration_decimation as PDD
import day_bootstrap as DB
import gtr_closure_diag as GD
import gtr_interval_sens as GIS

SPEC = os.path.join(ROOT, "analyses", "M901_spec.md")
KEY, LEAF = "generatorTractionRecon", "decimationBracketClosure"
OTHER_LEAVES = ("decimationBracket", "decimationBracketCohorts", "decimationBracketFamily", "gtrClosure", "sensitivity", "simultaneity", "speedSplit")
VARIANTS = {"fast": PDD.VARIANTS_FAST, "slow": PDD.VARIANTS_SLOW}
FLAG_PCT, FLAG_FRAC, ESC_PCT, ESC_FRAC = 0.01, 0.005, 0.05, 0.02
LOW_DRIVES, LOW_DAYS = 10, 5
BOOLS = ("nodeExcess.closedUnderRule", "interval.zeroInsideAllVariants", "fGen.ciContains0p5", "fGen.pointBelow0p5AllVariants", "fGen.stopTriggered")
TOT_COLS = ["E_gen", "E_gen_ps", "g2t", "g2b_master", "g2b_model", "eng_only", "dual", "regen", "b2t", "trac", "excess", "excess_engonly", "excess_ps", "gen_def_gap", "batt_resid", "batt_resid_modelg2b"]
RELV = {"excess": ("excess", "E_gen"), "excess_engonly": ("excess_engonly", "E_gen"), "excess_ps": ("excess_ps", "E_gen_ps"), "gen_def_gap": ("gen_def_gap", "E_gen")}
# the 23 pre-registered variants: copied verbatim from tools/gtr_interval_sens.py main() (a test compares the dictionary literal, names, contents and order)
VAR23 = {"baseline": {}, "bsfc_x0.94": {"scen": "optimistic"}, "bsfc_x1.09": {"scen": "conservative"},
         "eta_gen_0.93": {"eta_gen": 0.93}, "eta_gen_0.97": {"eta_gen": 0.97}, "eta_pe_0.96": {"eta_pe": 0.96}, "eta_pe_0.99": {"eta_pe": 0.99},
         "paux_0.2": {"paux": 0.2}, "paux_1.2": {"paux": 1.2}, "paux_0_nonphysical_bound": {"paux": 0.0}, "anchor_off": {"anchor": False},
         "lag_-5s": {"lag": -5.0}, "lag_-2s": {"lag": -2.0}, "lag_+2s": {"lag": 2.0}, "lag_+5s": {"lag": 5.0},
         "offset_-1A": {"off_extra": -1.0}, "offset_+1A": {"off_extra": 1.0},
         "lag_-5s_anchor_off": {"lag": -5.0, "anchor": False}, "lag_+5s_anchor_off": {"lag": 5.0, "anchor": False},
         "offset_-1A_anchor_off": {"off_extra": -1.0, "anchor": False}, "offset_+1A_anchor_off": {"off_extra": 1.0, "anchor": False},
         "corner_high_G": {"scen": "optimistic", "eta_gen": 0.97, "eta_pe": 0.99, "paux": 0.2},
         "corner_low_G": {"scen": "conservative", "eta_gen": 0.93, "eta_pe": 0.96, "paux": 1.2}}


def kind_of(leaf):
    if leaf.startswith("per100km."):
        return "rate"
    if leaf.endswith("nInfeasibleDrivesBaseline"):
        return "count"
    return "fraction"


def flag_of(leaf, b, v):
    kind = kind_of(leaf)
    if b is None or v is None:
        return None
    if kind == "count":
        return bool(b > 0)
    if kind == "fraction":
        return bool(b > FLAG_FRAC)
    return bool(v and b / abs(v) > FLAG_PCT)


def core_from(tot, rel, variants, stop):
    """the numeric leaves and verdict booleans of the stored block, assembled exactly as tools/gtr_closure_block.py build() does from the diag and step-2 records."""
    base = variants["baseline"]
    fg = [v["f_gen"]["est"] for v in variants.values()]
    al = [v["alpha_star"]["est"] for v in variants.values()]
    ne = rel["excess"]["ci95"]
    return {"per100km": {"generator": tot["E_gen"], "genToTraction": tot["g2t"], "genToBattEngineOn": tot["eng_only"], "genToBattDual": tot["dual"], "genToBattUpper": tot["g2b_master"], "regenToBatt": tot["regen"], "battToTractionResidual": tot["b2t"]},
            "nodeExcess": {"relToGenerator": rel["excess"]["est"], "ci95": rel["excess"]["ci95"], "closedUnderRule": bool(ne[0] >= -0.05 and ne[1] <= 0.05)},
            "excessWithoutDual": {"relToGenerator": rel["excess_engonly"]["est"], "ci95": rel["excess_engonly"]["ci95"]},
            "interval": {"lo": base["X_lo_rel"]["est"], "hi": base["X_hi_rel"]["est"], "zeroInsideAllVariants": all(v["zero_in_X_pointwise"] for v in variants.values())},
            "fGen": {"est": base["f_gen"]["est"], "ci95": base["f_gen"]["ci95"], "ciContains0p5": base["f_gen_ci_contains_0p5"], "variantMin": min(fg), "variantMax": max(fg), "pointBelow0p5AllVariants": all(x < 0.5 for x in fg), "stopTriggered": stop},
            "alphaStar": {"est": base["alpha_star"]["est"], "ci95": base["alpha_star"]["ci95"], "variantMin": min(al), "variantMax": max(al), "nInfeasibleDrivesBaseline": base["n_infeasible_alpha_drives"]}}


def flat(core):
    """(numeric leaves, verdict booleans) of a core / stored block."""
    L, B = {}, {}
    for k, v in core["per100km"].items():
        L["per100km." + k] = v
    for blk in ("nodeExcess", "excessWithoutDual"):
        L[blk + ".relToGenerator"] = core[blk]["relToGenerator"]
        L[blk + ".ci95.lo"], L[blk + ".ci95.hi"] = core[blk]["ci95"]
    L["interval.lo"], L["interval.hi"] = core["interval"]["lo"], core["interval"]["hi"]
    for blk in ("fGen", "alphaStar"):
        L[blk + ".est"] = core[blk]["est"]
        L[blk + ".ci95.lo"], L[blk + ".ci95.hi"] = core[blk]["ci95"]
        L[blk + ".variantMin"], L[blk + ".variantMax"] = core[blk]["variantMin"], core[blk]["variantMax"]
    L["alphaStar.nInfeasibleDrivesBaseline"] = core["alphaStar"]["nInfeasibleDrivesBaseline"]
    for k in BOOLS:
        a, b = k.split(".")
        B[k] = bool(core[a][b])
    return L, B


class _Shim:
    """stands in for `pd` inside recon_engine and gtr_interval_sens: read_csv of a file of the tested set is thinned (forced through the conversion path when `force`); every other attribute is pandas'."""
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


def eligibility():
    """the eligibility phases of the two producers' main() functions, line for line (no estimate is computed here)."""
    dm = pd.read_csv(os.path.join(ROOT, "drive_master.csv"))
    names = GD._raw_names()
    elig_d, elig_s, excluded = [], [], []
    for _, m in dm.iterrows():                                   # tools/gtr_closure_diag.py main()
        f = m["file"]
        raw = names.get(GD._norm(f))
        if raw is None or not os.path.exists(GD.RE.BASE + raw):
            continue
        if m.get("ens_outlier_v2") is True or str(m.get("ens_outlier_v2")) == "True" or not (float(m["distance_km"]) > 0):
            continue
        if not GD.FR._has_fuel(GD.RE.BASE + raw):
            continue
        if pd.isna(m.get("I_offset_A_applied")) or pd.isna(m.get("charge_eng_only_kwh")) or pd.isna(m.get("charge_dual_kwh")):
            continue
        elig_d.append((f, m, raw))
    for _, m in dm.iterrows():                                   # tools/gtr_interval_sens.py main()
        raw = names.get(GD._norm(m["file"]))
        if raw is None or str(m.get("ens_outlier_v2")) == "True" or not (float(m["distance_km"]) > 0):
            continue
        if not GD.FR._has_fuel(GD.RE.BASE + raw):
            continue
        if pd.isna(m.get("I_offset_A_applied")) or pd.isna(m.get("charge_eng_only_kwh")) or pd.isna(m.get("charge_dual_kwh")):
            excluded.append(m["file"])
            continue
        elig_s.append((m, raw))
    return dm, names, elig_d, elig_s, excluded


def _variant_k(a):
    """one run: the diag pass and the 23-variant pass of the two producers on the (thinned) raw reads; returns payload-rounded records plus per-drive tables."""
    files, f, p, tag, force = a
    import model_constants as MC
    RE = GD.RE
    d0 = datetime.date.today()
    t0 = time.time()
    ctr = {"phase": None, "hits": {}, "loads": {}}
    fset = set(files)
    mc0 = {k: repr(getattr(MC, k)) for k in dir(MC) if k.isupper()}
    shim = _Shim(files, f, p, force, ctr)
    orig_ld, orig_cp, orig_gpd = RE.load_drive, RE.central_estimate_v2_persample, GIS.pd
    dm, names, elig_d, elig_s, excluded = eligibility()
    out = {"tag": tag, "f": f, "p": p, "eligD": [x[0] for x in elig_d], "eligS": [str(m["file"]) for m, _ in elig_s], "excludedNoBattery": list(excluded)}

    def ld(fn, off):
        if os.path.basename(fn) in fset:
            ctr["loads"][ctr["phase"]] = ctr["loads"].get(ctr["phase"], 0) + 1
        return orig_ld(fn, off)
    kdkc = {}

    def cp(pc, mrow, scen="central"):
        Pb = np.nan_to_num(pc["Pbatt"]); dt_ = pc["dt"]
        ed = float(np.sum(np.maximum(Pb, 0.0) * dt_) / 3600.0); ec = float(np.sum(np.maximum(-Pb, 0.0) * dt_) / 3600.0)
        md, mc_ = mrow["gross_discharge_kwh"], mrow["gross_charge_kwh"]
        kdkc[str(mrow["file"])] = [(md / ed) if (ed > 1e-6 and md == md and md > 0) else 1.0, (mc_ / ec) if (ec > 1e-6 and mc_ == mc_ and mc_ > 0) else 1.0]
        return orig_cp(pc, mrow, scen)
    try:
        RE.pd = shim
        GIS.pd = shim
        RE.load_drive = ld
        # ---- diag pass (tools/gtr_closure_diag.py main())
        ctr["phase"] = "diag"
        RE.central_estimate_v2_persample = cp
        rows, lost = [], []
        for fn, m, raw in elig_d:
            r = GD.per_drive(fn, m, raw)
            if r is None:
                lost.append(fn)
                continue
            rows.append(r)
        RE.central_estimate_v2_persample = orig_cp
        d = GD.derive(pd.DataFrame(rows))
        tot = {c: GD.ratio(d, c) for c in TOT_COLS}
        rel = {}
        for k, (num, den) in RELV.items():
            ci = DB.ratio_boot_ci(d, num, den)
            est = float(d[num].sum() / d[den].sum())
            rel[k] = {"est": round(est, 4), "ci95": [round(ci[0], 4), round(ci[1], 4)], "closed": bool(ci[0] >= -0.05 and ci[1] <= 0.05)}
        tot_r = {k: round(v, 3) for k, v in tot.items()}
        out["diagTotals"], out["diagRel"] = tot_r, rel
        out["diagCsvBytesRound5"] = d.round(5).to_csv(index=False, lineterminator="\n")
        out["diagTable"] = d[["file", "date", "km", "E_gen", "g2t", "eng_only", "dual", "regen", "b2t", "trac"]].to_dict("list")
        out["lostDiag"], out["kdkc"] = lost, kdkc
        out["nDays"], out["km"] = int(d.date.nunique()), float(d.km.sum())
        # ---- step-2 pass (tools/gtr_interval_sens.py main())
        ctr["phase"] = "step2"
        drives = []
        lost_s = []
        for m, raw in elig_s:
            off = float(m.get("I_offset_A_applied", 0.0) or 0.0)
            g = GIS.load(raw, off)
            if g is None:
                lost_s.append(str(m["file"]))
                continue
            g.attrs["off"] = off
            g["on_raw"] = (g["rpm"].fillna(0) > 400).values
            drives.append((g, m))
        variants, base_rows = {}, None
        for name, kw in VAR23.items():
            dd = GIS.pool([GIS.run(g, m, **kw) for g, m in drives])
            variants[name] = GIS.stats(dd)
            if name == "baseline":
                base_rows = dd
        b = variants["baseline"]
        flags = {k: {"point_crosses_0.5": v["f_gen_point_vs_0p5"] != b["f_gen_point_vs_0p5"], "ci_newly_contains_0.5": bool(v["f_gen_ci_contains_0p5"] and not b["f_gen_ci_contains_0p5"])} for k, v in variants.items()}
        stop = any(x["point_crosses_0.5"] or x["ci_newly_contains_0.5"] for x in flags.values())
        out["variants"] = variants
        out["stop"] = stop
        out["lostStep2"] = lost_s
        out["baseTable"] = base_rows[["file", "date", "km", "E_gen", "G", "trac", "L", "dual", "regen"]].to_dict("list")
        out["nStep2Drives"] = int(len(drives))
        core = core_from(tot_r, rel, variants, stop)
        out["core"] = json.loads(json.dumps(core, default=float))
        out["tracSumG3"] = [float(base_rows.G.sum()), float(base_rows.trac.sum()), float(d.g2t.sum()), float(d.trac.sum())]
    finally:
        RE.load_drive, RE.central_estimate_v2_persample, RE.pd, GIS.pd = orig_ld, orig_cp, pd, orig_gpd
        ctr["phase"] = None
    mc1 = {k: repr(getattr(MC, k)) for k in dir(MC) if k.isupper()}
    out["mcRestored"] = bool(mc0 == mc1)
    out["counters"] = {"hits": ctr["hits"], "loads": ctr["loads"]}
    if datetime.date.today() != d0:
        raise SystemExit("STOP: the local calendar date changed during the job %s" % tag)
    out["seconds"] = round(time.time() - t0)
    return out


def _bracket(per, native):
    byf = {}
    for (f, p), v in per.items():
        if isinstance(v, (int, float)) and not isinstance(v, bool) and isinstance(native, (int, float)):
            byf.setdefault(f, []).append(abs(native - v))
    return None if not byf else float(max(np.mean(x) for x in byf.values()))


def _sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def run(out_path, workers=4):
    import m372_closure_common as CM
    t0 = time.time()
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    blk = A[KEY]["gtrClosure"]
    m879 = A[KEY]["decimationBracket"]
    # ---- pre-run basis (spec section 4)
    master_md5 = hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest()
    pre = {"masterMd5": (master_md5, m879["basis"]["masterMd5"]), "cadenceRegimeSha256": (_sha("cadence_regime.csv"), m879["gates"]["cadenceRegimeSha256"]),
           "closureDiagSha256": (_sha("analyses/M377c_closure_diag.json"), blk["sources"]["closureDiag"]["sha256"]), "step2Sha256": (_sha("analyses/M377c_step2_result.json"), blk["sources"]["step2"]["sha256"])}
    bad = {k: v for k, v in pre.items() if v[0] != v[1]}
    if bad:
        raise SystemExit("STOP: the basis differs from the stored records: %s" % bad)
    if os.path.realpath(GD.RE.BASE) != os.path.realpath(os.path.join(ROOT, "raw")):
        raise SystemExit("STOP: recon_engine.BASE is not ROOT/raw: %s" % GD.RE.BASE)
    dm, names, elig_d, elig_s, excluded = eligibility()
    raw_check = CM.check_raw_originals({GD._norm(f): raw for f, _, raw in elig_d})
    pin = json.load(open("analyses/gtr_closure_record.json", encoding="utf-8"))["previousPerDrive"]
    prod_prefix = {fn: _sha(os.path.join("tools", fn))[:12] for fn in ("gtr_closure_diag.py", "gtr_interval_sens.py")}
    reported = {"closureRecordMaster": pin.get("master"), "closureRecordMasterEqualsLive": pin.get("master") == master_md5, "closureRecordPath": pin.get("path"), "closureRecordSha256Matches": (_sha(pin["path"]) == pin.get("sha256")) if os.path.exists(pin["path"]) else None,
                "stalenessProducerPrefixes": {fn: (v in blk["_staleness"]) for fn, v in prod_prefix.items()}}
    preRun = {"checks": {k: {"current": v[0], "stored": v[1], "equal": v[0] == v[1]} for k, v in pre.items()}, "perdriveCsvSha256": _sha("analyses/M377c_closure_perdrive.csv"), "rawOriginals": raw_check, "reported": reported}
    cr = pd.read_csv("cadence_regime.csv", keep_default_na=False)
    reg = {GD._norm(r["file"]): (r["regime"] or None) for r in cr.to_dict("records")}
    closure_raw = {f: raw for f, _, raw in elig_d}
    st = {"fast": [], "slow": [], "unknown": []}
    for f, raw in closure_raw.items():
        st[reg.get(GD._norm(f)) if reg.get(GD._norm(f)) in ("fast", "slow") else "unknown"].append(f)
    thin = {s: [closure_raw[f] for f in fl] for s, fl in st.items()}
    allraw = [closure_raw[f] for f in closure_raw]
    jobs = [([], 1, 0, "native", False), (allraw, 1, 0, "wrapped_1", True)] + [(thin[s], f, p, "%s_%d_%d" % (s, f, p), False) for s in ("fast", "slow") for f, p in VARIANTS[s]]
    res = []
    with cf.ProcessPoolExecutor(max_workers=workers) as ex:
        for k, r in enumerate(ex.map(_variant_k, jobs, chunksize=1), 1):
            res.append(r)
            print(k, "of", len(jobs), round(time.time() - t0), "s", r["tag"], r["seconds"], flush=True)
    get = lambda tag: next(r for r in res if r["tag"] == tag)
    nat, w1 = get("native"), get("wrapped_1")
    natL, natB = flat(nat["core"])
    # ---- G2
    stL, stB = flat(blk)
    g2_leaf = [k for k in stL if stL[k] != natL.get(k)] + [k for k in stB if stB[k] != natB.get(k)]
    st2 = json.load(open("analyses/M377c_step2_result.json", encoding="utf-8"))
    g2_var = [k for k in st2["variants"] if json.dumps(st2["variants"][k], sort_keys=True) != json.dumps(nat["variants"].get(k), sort_keys=True)] + [k for k in nat["variants"] if k not in st2["variants"]]
    stdiag = json.load(open("analyses/M377c_closure_diag.json", encoding="utf-8"))
    g2_diag = [k for k in ("per100km_totals", "relative_to_generator") if json.dumps(stdiag[k], sort_keys=True) != json.dumps(nat["diagTotals"] if k == "per100km_totals" else nat["diagRel"], sort_keys=True)]
    g2_bytes = open("analyses/M377c_closure_perdrive.csv", "rb").read() == nat["diagCsvBytesRound5"].encode("utf-8")
    g2_stop = (st2["stop_triggered"] == nat["stop"])
    n_rows = len(nat["diagTable"]["file"])
    G2 = {"blockLeafMisses": g2_leaf[:8], "step2VariantMisses": g2_var[:8], "diagMisses": g2_diag, "perDriveCsvByteIdentical": g2_bytes, "stopTriggeredEqual": g2_stop, "nEligibleDiag": len(nat["eligD"]), "nLostDiag": len(nat["lostDiag"]), "nDrivesDiag": n_rows,
          "nDrivesStep2": nat["nStep2Drives"], "storedNDrives": blk["scope"]["nDrives"], "nDays": nat["nDays"], "storedNDays": blk["scope"]["nDays"]}
    G2["passed"] = bool(not g2_leaf and not g2_var and not g2_diag and g2_bytes and g2_stop and n_rows == blk["scope"]["nDrives"] and nat["nStep2Drives"] == blk["scope"]["nDrives"] and nat["nDays"] == blk["scope"]["nDays"])
    # ---- G1
    w1L, w1B = flat(w1["core"])
    g1m = [k for k in natL if natL[k] != w1L.get(k)] + [k for k in natB if natB[k] != w1B.get(k)]
    diag_eq = {"variants": json.dumps(nat["variants"], sort_keys=True) == json.dumps(w1["variants"], sort_keys=True), "diagTable": json.dumps(nat["diagTable"], sort_keys=True) == json.dumps(w1["diagTable"], sort_keys=True),
               "baseTable": json.dumps(nat["baseTable"], sort_keys=True) == json.dumps(w1["baseTable"], sort_keys=True), "kdkc": json.dumps(nat["kdkc"], sort_keys=True) == json.dumps(w1["kdkc"], sort_keys=True),
               "eligible": nat["eligD"] == w1["eligD"] and nat["eligS"] == w1["eligS"], "diagRel": nat["diagRel"] == w1["diagRel"], "diagTotals": nat["diagTotals"] == w1["diagTotals"]}
    cnt = {}
    jobfiles = {j[3]: set(j[0]) for j in jobs}
    for r in res:
        h, l = r["counters"]["hits"], r["counters"]["loads"]
        none_in_set = sum(1 for x in r["lostStep2"] if names.get(GD._norm(x)) in jobfiles[r["tag"]])       # a drive whose load_drive returns None has no torque read: one read, not two
        cnt[r["tag"]] = {"hits": h, "loads": l, "step2LoadReturnedNoneInSet": none_in_set, "expectedStep2Hits": 2 * l.get("step2", 0) - none_in_set, "equal": h.get("diag", 0) == l.get("diag", 0) and h.get("step2", 0) == 2 * l.get("step2", 0) - none_in_set}
    w1_hit = w1["counters"]["hits"].get("diag", 0) > 0 and w1["counters"]["hits"].get("step2", 0) > 0
    G1 = {"passed": not g1m and all(diag_eq.values()) and all(v["equal"] for v in cnt.values()) and w1_hit, "leafMisses": g1m[:8], "equal": diag_eq, "counters": cnt, "wrapped1ConversionHits": w1_hit}
    G3 = {"reportedNotStop": True, "perRun": {r["tag"]: {"step2BaselineFGenEst": r["core"]["fGen"]["est"], "diagG2tOverTrac": round(r["tracSumG3"][2] / r["tracSumG3"][3], 4), "equal": r["core"]["fGen"]["est"] == round(r["tracSumG3"][2] / r["tracSumG3"][3], 4)} for r in res}}
    part = {r["tag"]: {"mcRestored": r["mcRestored"], "eligibleEqualsNative": r["eligD"] == nat["eligD"] and r["eligS"] == nat["eligS"], "nLostDiag": len(r["lostDiag"]), "nLostStep2": len(r["lostStep2"])} for r in res}
    gates = {"G1": G1, "G2": G2, "G3": G3, "runChecks": part, "runChecksHold": all(v["mcRestored"] and v["eligibleEqualsNative"] for v in part.values()), "cadenceRegimeSha256": _sha("cadence_regime.csv")}
    # ---- bracket
    out = {"milestone": "M901", "block": "generatorTractionRecon.gtrClosure", "specSha256": _sha(SPEC), "masterMd5": master_md5, "preRunBasisRecord": preRun,
           "basis": {"nDrives": n_rows, "nEligibleDrives": len(nat["eligD"]), "nDays": nat["nDays"], "masterMd5": master_md5, "m879SpecSha256": m879["provenance"]["specSha256"], "gtrClosureBlockSha256": hashlib.sha256(json.dumps(blk, sort_keys=True).encode("utf-8")).hexdigest(),
                     "m377cSha256": {"perdrive": preRun["perdriveCsvSha256"], "diag": pre["closureDiagSha256"][0], "step2": pre["step2Sha256"][0]}},
           "rawSource": "raw/ = sha256-verified originals (M366): verified against raw_manifest.json for every closure drive before the runs", "population": {k: len(v) for k, v in st.items()},
           "strata": {}, "gates": gates, "populationNote": "population counts the eligible closure drives by cadence stratum (565, incl. one drive that returns no reconstruction in either producer); the closure itself has 564 drives", "scriptSha256": {fn: _sha(os.path.join(ROOT, fn))[:16] for fn in ("tools/gtr_closure_decimation.py", "tools/gtr_closure_diag.py", "tools/gtr_interval_sens.py", "tools/day_bootstrap.py", "tools/powerduration_decimation.py", "recon_engine.py")}}
    dinfo = dm.set_index("file")
    escalate = []
    for s in ("fast", "slow"):
        vs = {(f, p): get("%s_%d_%d" % (s, f, p)) for f, p in VARIANTS[s]}
        fl = {fp: flat(r["core"]) for fp, r in vs.items()}
        leaves = {}
        for k, v in natL.items():
            per = {fp: fl[fp][0].get(k) for fp in vs}
            c = {"native": v, "perVariant": {"%d,%d" % fp: per[fp] for fp in vs}, "b": _bracket(per, v), "kind": kind_of(k)}
            chg = [per[fp] - v for fp in vs if isinstance(per[fp], (int, float)) and isinstance(v, (int, float))]
            c["signedMeanChange"] = float(np.mean(chg)) if chg else None
            c["flag"] = flag_of(k, c["b"], v)
            leaves[k] = c
            ds = [abs(per[fp] - v) for fp in vs if isinstance(per[fp], (int, float)) and isinstance(v, (int, float))]
            if ds and ((kind_of(k) == "rate" and v and max(ds) / abs(v) > ESC_PCT) or (kind_of(k) == "fraction" and max(ds) > ESC_FRAC)):
                escalate.append({"stratum": s, "rule": "change beyond the pre-registered band", "leaf": k, "kind": kind_of(k), "maxChange": float(max(ds)), "native": v, "perVariant": {"%d,%d" % fp: per[fp] for fp in vs}})
        flips = {k: {"native": natB[k], "perVariant": {"%d,%d" % fp: fl[fp][1][k] for fp in vs}, "flippedIn": ["%d,%d" % fp for fp in vs if fl[fp][1][k] != natB[k]]} for k in BOOLS}
        for k, v in flips.items():
            if v["flippedIn"]:
                escalate.append({"stratum": s, "rule": "verdict flip", "leaf": k, "native": v["native"], "perVariant": v["perVariant"]})
        outside = {}
        for nm, path in (("nodeExcess", "nodeExcess"), ("excessWithoutDual", "excessWithoutDual"), ("fGen", "fGen"), ("alphaStar", "alphaStar")):
            lo, hi = nat["core"][path]["ci95"]
            e = {}
            for fp, r in vs.items():
                est = r["core"][path]["relToGenerator" if "relToGenerator" in nat["core"][path] else "est"]
                e["%d,%d" % fp] = bool(not (lo <= est <= hi))
            outside[nm] = e
            if any(e.values()):
                escalate.append({"stratum": s, "rule": "thinned estimate outside the native 95 % interval", "leaf": nm, "variants": [k for k, x in e.items() if x]})
        margins = {"native": {"fGenMinus0p5": nat["core"]["fGen"]["est"] - 0.5, "nodeExcessLoMinusLimit": nat["core"]["nodeExcess"]["ci95"][0] + 0.05, "nodeExcessHiMinusLimit": nat["core"]["nodeExcess"]["ci95"][1] - 0.05,
                              "withoutDualLoMinusLimit": nat["core"]["excessWithoutDual"]["ci95"][0] + 0.05, "withoutDualHiMinusLimit": nat["core"]["excessWithoutDual"]["ci95"][1] - 0.05}}
        for fp, r in vs.items():
            c_ = r["core"]
            margins["%d,%d" % fp] = {"fGenMinus0p5": c_["fGen"]["est"] - 0.5, "nodeExcessLoMinusLimit": c_["nodeExcess"]["ci95"][0] + 0.05, "nodeExcessHiMinusLimit": c_["nodeExcess"]["ci95"][1] - 0.05,
                                     "withoutDualLoMinusLimit": c_["excessWithoutDual"]["ci95"][0] + 0.05, "withoutDualHiMinusLimit": c_["excessWithoutDual"]["ci95"][1] - 0.05}
        diag = {}
        nd = {x: i for i, x in enumerate(nat["diagTable"]["file"])}
        for fp, r in vs.items():
            idx = {x: i for i, x in enumerate(r["diagTable"]["file"])}
            rel_ = lambda col: [abs(r["diagTable"][col][idx[x]] - nat["diagTable"][col][nd[x]]) / abs(nat["diagTable"][col][nd[x]]) for x in nd if x in idx and nat["diagTable"][col][nd[x]]]
            sign = sum(1 for x in nd if x in idx and ((nat["diagTable"]["g2t"][nd[x]] + nat["diagTable"]["eng_only"][nd[x]] + nat["diagTable"]["dual"][nd[x]] - nat["diagTable"]["E_gen"][nd[x]] > 0) != (r["diagTable"]["g2t"][idx[x]] + r["diagTable"]["eng_only"][idx[x]] + r["diagTable"]["dual"][idx[x]] - r["diagTable"]["E_gen"][idx[x]] > 0)))
            kr = [(r["kdkc"][x][0] / v[0], r["kdkc"][x][1] / v[1]) for x, v in nat["kdkc"].items() if x in r["kdkc"] and v[0] and v[1]]
            ina = set(nat["variants"]["baseline"].get("infeasible_alpha_files", [])); inb = set(r["variants"]["baseline"].get("infeasible_alpha_files", []))
            diag["%d,%d" % fp] = {"relChange": {c: {"median": float(np.median(rel_(c))), "p95": float(np.percentile(rel_(c), 95))} for c in ("E_gen", "g2t", "trac")}, "nDrivesExcessSignChanged": int(sign),
                                  "infeasibleAlphaStatusChanged": {"n": len(ina ^ inb), "names": sorted(ina ^ inb)[:10]}, "anchorKdRelChangeMedian": float(np.median([abs(a - 1.0) for a, _ in kr])) if kr else None,
                                  "anchorKcRelChangeMedian": float(np.median([abs(b_ - 1.0) for _, b_ in kr])) if kr else None, "nLostDiag": len(r["lostDiag"]), "lostDiag": r["lostDiag"][:10], "nLostStep2": len(r["lostStep2"]), "lostStep2": r["lostStep2"][:10]}
        sub = [x for x in nat["diagTable"]["file"] if x in set(st[s])]            # the closure drives (rows of the per-drive table), not the eligible list (one eligible drive returns no reconstruction in both producers)
        days = {str(dinfo.loc[x, "date"]) for x in sub if x in dinfo.index}
        dil = {"closureDrives": n_rows, "eligibleDrivesInStratum": len([x for x in nat["eligD"] if x in set(st[s])]), "thinnedStratumDrives": len(sub), "thinnedStratumWholeDriveKm": float(sum(dinfo.loc[x, "distance_km"] for x in sub if x in dinfo.index)), "thinnedStratumDays": len(days), "lowSupport": bool(len(sub) < LOW_DRIVES or len(days) < LOW_DAYS)}
        out["strata"][s] = {"dilution": dil, "nEligibleDrivesInStratum": len(st[s]), "nClosureDrivesInStratum": len(sub), "leaves": leaves, "verdictFlips": flips, "estimateOutsideNativeInterval": outside, "margins": margins, "diagnostics": diag, "flagged": [k for k, c in leaves.items() if c.get("flag")]}
    out["escalate"] = escalate
    out["dilutionNote"] = "thinnedStratumWholeDriveKm is the whole-drive distance (master distance_km) of the closure drives that sit in the thinned stratum"
    out["timing"] = {"seconds": round(time.time() - t0)}
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1, default=float)
    # pinned tables of the blind audit (tool-derived inputs, full float64 precision) and the sealed unrounded-value inputs, outside the leaf
    tdir = os.path.join(ROOT, "audit", "tmp", "m901_tables")
    os.makedirs(tdir, exist_ok=True)
    for r in res:
        pd.DataFrame(r["diagTable"]).to_csv(os.path.join(tdir, "diag_%s.csv" % r["tag"]), index=False, lineterminator="\n")
        pd.DataFrame(r["baseTable"]).to_csv(os.path.join(tdir, "base_%s.csv" % r["tag"]), index=False, lineterminator="\n")
    with open(os.path.join(ROOT, "audit", "tmp", "m901_tool_values.json"), "w", encoding="utf-8") as fh:
        json.dump({r["tag"]: {"core": r["core"], "diagTotals": r["diagTotals"], "diagRel": r["diagRel"], "variantBase": r["variants"]["baseline"]} for r in res}, fh, default=float)
    ok = G1["passed"] and G2["passed"] and gates["runChecksHold"]
    print("wrote", out_path, json.dumps({"G1": G1["passed"], "G2": G2["passed"], "runChecks": gates["runChecksHold"], "nEscalate": len(escalate)}))
    return 0 if ok else 3


def leaf_from(res):
    out = {"_provenance": "GENERATED by tools/gtr_closure_decimation.py (M901, spec analyses/M901_spec.md). Do not hand-edit. A decimation resolution bracket on data already seen: the published gtrClosure producer functions run on files thinned for one cadence stratum; never applied to a displayed value, never a correction, never a cadence effect, no contrast between strata or variants; the stored closure verdicts are neither confirmed nor revised.",
           "wording": "decimation resolution bracket (thinned), partial: the per-drive battery anchors, charge-class columns, offsets, distances, drive types and canonical flags come from the drive master and are not reached (the offset variants rescale master columns with frame-derived ratios); the total sensitivity may be larger or smaller; generator and traction quantities remain estimated / model-derived; a b may largely reflect fixed carry-forward constants (nearest-match tolerance and time-step cap) against the thinned cadence, not vehicle behaviour; the 23 variants are not independent evidence; an interval endpoint re-run uses the same seed and the same resampled days",
           "definition": "b = max over f of the mean over phases of |S(native) - S(f, phase)|; fast f = 2, 3 (all phases), slow f = 2; the closure files of one stratum are thinned (every column), all others stay native; S is the payload-rounded value of the stored block",
           "gates": res["gates"], "population": res["population"], "populationNote": res["populationNote"], "basis": res["basis"], "preRunBasisRecord": res["preRunBasisRecord"], "rawSource": res["rawSource"], "dilutionNote": res["dilutionNote"], "strata": {}, "escalate": res["escalate"],
           "provenance": {"masterMd5": res["masterMd5"], "specSha256": res["specSha256"], "scriptSha256": res["scriptSha256"], "timing": res["timing"]},
           "terminology": "perVariant holds the THINNED RUNS (f, phase), the key name follows the M879 leaves; the producer's 23 sensitivity variants are computed inside every run and enter the variantMin / variantMax leaves; alpha* is an implied closure parameter solved from the same data, not an estimate of a generator share; the stored block and its verdicts are neither confirmed nor revised",
           "displayStatus": "not displayed in this milestone (a later step after a rendered-text check)"}
    for s, v in res["strata"].items():
        L = {}
        for k, c in v["leaves"].items():
            c = dict(c)
            if c.get("b") is not None:
                c["b"] = round(c["b"], 6)
            L[k] = c
        out["strata"][s] = {k: (L if k == "leaves" else val) for k, val in v.items()}
    return out


def splice(result_path):
    res = json.load(open(result_path, encoding="utf-8"))
    g = res["gates"]
    if not (g["G1"]["passed"] and g["G2"]["passed"] and g["runChecksHold"]):
        raise SystemExit("STOP: a gate of the result failed")
    if res["masterMd5"] != hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest():
        raise SystemExit("STOP: the result is not keyed to the current master MD5")
    if res["specSha256"] != _sha(SPEC):
        raise SystemExit("STOP: the result was built under a different spec text")
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    old = copy.deepcopy(A)
    A[KEY][LEAF] = leaf_from(res)
    changed = [k for k in A if json.dumps(A[k], sort_keys=True) != json.dumps(old.get(k), sort_keys=True)]
    assert changed == [KEY], changed
    sub = [k for k in A[KEY] if json.dumps(A[KEY][k], sort_keys=True) != json.dumps(old[KEY].get(k), sort_keys=True)]
    assert sub == [LEAF], sub
    for k in OTHER_LEAVES:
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
