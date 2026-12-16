#!/usr/bin/env python3
"""M887 (analyses/M887_spec.md, N-11 family 7 part 4d): decimation resolution bracket b for the carried block `heatSoakGapSensitivity` (registered result analyses/M837_rerun/M751_heatsoak_gap_sensitivity.json).
The released tools/heatsoak_gap_sensitivity.py main() runs with --out-dir set to a temporary directory; compute_summary_arrays._battery_temp_traj is wrapped so that main's loader returns, for the files of ONE cadence stratum, bytes thinned at TEXT level
(heatsoak_delta_decimation.thin_bytes); in thinned / wrapped jobs the control V0 (compares the UNTHINNED pairing with the published heatSoakCarryover) is bypassed by design (the native job runs UNPATCHED and must equal the registered result).
A PARTIAL bracket. b = max over f of the mean over phases of |S(native) - S(f, phase)|; fast F={2,3}, slow F={2}. Intervals are not bracketed. Never a correction, never a cadence effect.
Modes: --run OUT.json [--workers 5] | --splice OUT.json.  Every open() passes encoding="utf-8"."""
import concurrent.futures as cf, copy, hashlib, json, os, subprocess, sys, tempfile, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
os.environ.setdefault("XT_RAW_DIR", os.path.join(ROOT, "raw"))
import numpy as np, pandas as pd
import powerduration_decimation as PDD
import heatsoak_delta_decimation as HDD
import heatsoak_gap_payload as HP

SPEC = os.path.join(ROOT, "analyses", "M887_spec.md")
ERRATUM = os.path.join(ROOT, "analyses", "M887_erratum.md")
REGISTERED = os.path.join(ROOT, "analyses", "M909_rerun", "M751_heatsoak_gap_sensitivity.json")   # M911: the 878-drive result (M909); the M837 796-drive result stays on disk
GAPS = os.path.join(ROOT, "analyses", "M909_cloud_gaps_878.csv")   # M911: the 878-drive gap table (M909)
TRAJ_CSV = os.path.join(ROOT, "analyses", "M881_traj_variants.csv")
KEY, LEAF = "heatSoakGapSensitivity", "decimationBracket"
VARIANTS = {"fast": PDD.VARIANTS_FAST, "slow": PDD.VARIANTS_SLOW}
FLAG = {"fraction": 0.01, "pp": 1.0, "kAbs": 0.001}          # fraction: medians are ratios of integer excesses, so 0.01 means any change; kRel / hours: relative 5 percent (one finding: k and tau)
FLAG_REL = 0.05
N_MIN, DAYS_MIN, SHIFT_PP, K_BAND = 20, 10, 5.0, (0.80, 1.25)
SHOWN_SETS = ("B", "C")


def flatten(R):
    """IN leaves of the registered-result layout (spec section 1): numeric leaves and status strings"""
    nums, strs = {}, {}
    for k, v in R["unlogged_shares"].items():
        nums["u|%s" % k] = v
    for k in ("pairs", "matched"):
        nums["rec|%s" % k] = R["reconciliation"][k]
    for b, d in R["E1_composition_by_gap_bin"].items():
        for k in ("n", "S", "D", "U", "X"):
            nums["e1|%s|%s" % (b, k)] = d[k]
    for row in R["E2_retained_fraction_shift"]["primaryArrivalDay"]:
        b = "%g" % row["gapLoH"]
        for k in ("nAmbA", "medA"):
            if row.get(k) is not None:
                nums["e2|%s|%s" % (b, k)] = row[k]
        for s in SHOWN_SETS:
            c = row.get(s)
            if not c:
                continue
            for k in ("nAmb", "days", "med", "shiftPp", "relativeShift"):
                if c.get(k) is not None:
                    nums["e2|%s|%s|%s" % (b, s, k)] = c[k]
            strs["e2|%s|%s|supported" % (b, s)] = str(c.get("supported"))
            strs["e2|%s|%s|verdict" % (b, s)] = str(c.get("verdict"))
            strs["e2|%s|%s|word" % (b, s)] = str(HP.verdict_word(c))             # the word the dashboard block shows (boundary qualifiers use mdePp and ci95Pp[0])
    for s in ("A",) + SHOWN_SETS:
        t = R["E3_tau"][s]
        for k in ("nAmbBeforeFilter", "nFit", "slope", "decayRateK", "tauH", "kShiftVsA", "kRatioAOverSet"):
            if t.get(k) is not None:
                nums["e3|%s|%s" % (s, k)] = t[k]
        for k in ("status", "verdictK"):
            if t.get(k) is not None:
                strs["e3|%s|%s" % (s, k)] = str(t[k])
    strs["overall"] = str(R["overall"])
    return nums, strs


def cells(R):
    """per displayed cell: point, interval and status (diagnostic only; intervals are never leaves)"""
    out = {}
    for row in R["E2_retained_fraction_shift"]["primaryArrivalDay"]:
        for s in SHOWN_SETS:
            c = row.get(s)
            if c:
                out["e2|%g|%s" % (row["gapLoH"], s)] = {"supported": bool(c.get("supported")), "shiftPp": c.get("shiftPp"), "ci95Pp": c.get("ci95Pp"), "mdePp": c.get("mdePp"), "verdict": c.get("verdict"), "word": HP.verdict_word(c)}
    for s in SHOWN_SETS:
        t = R["E3_tau"][s]
        out["e3|%s" % s] = {"kShiftVsA": t.get("kShiftVsA"), "kShiftCI95": t.get("kShiftCI95"), "kRatioAOverSet": t.get("kRatioAOverSet"), "verdictK": t.get("verdictK")}
    return out


def flip_type(a, b):
    """label of a cell flip: supported / interval-exclusion / point-threshold (|shift| vs 5 pp; K_BAND) / both / other"""
    if "supported" in a:
        if a["supported"] != b["supported"]:
            return "supported"
        if a["shiftPp"] is None or b["shiftPp"] is None:
            return "other"
        ex = lambda c: (c["ci95Pp"][0] > 0 or c["ci95Pp"][1] < 0)
        big = lambda c: abs(c["shiftPp"]) >= SHIFT_PP
        d_ex, d_big = ex(a) != ex(b), big(a) != big(b)
    else:
        if a["kShiftCI95"] is None or b["kShiftCI95"] is None or a["kRatioAOverSet"] is None or b["kRatioAOverSet"] is None:
            return "other"
        ex = lambda c: (c["kShiftCI95"][0] > 0 or c["kShiftCI95"][1] < 0)
        big = lambda c: (c["kRatioAOverSet"] < K_BAND[0] or c["kRatioAOverSet"] > K_BAND[1])
        d_ex, d_big = ex(a) != ex(b), big(a) != big(b)
    return "both" if (d_ex and d_big) else ("interval-exclusion" if d_ex else ("point-threshold" if d_big else "other"))


def kind_of(path):
    last = path.split("|")[-1]
    if last in ("med", "medA"):
        return "fraction"
    if last == "shiftPp":
        return "pp"
    if last in ("decayRateK", "slope", "tauH"):
        return "kRel"
    if last == "kShiftVsA":
        return "kAbs"
    if last in ("relativeShift", "kRatioAOverSet"):
        return "ratio"
    return "supportOnly"


def _variant(a):
    files, f, p, tag, force = a
    import compute_summary_arrays as C
    import heatsoak_gap_sensitivity as HGS
    t0 = time.time()
    fs = set(files); ff = 1 if force else f
    tmp = tempfile.mkdtemp(prefix="m887_")
    calls, thin_calls, cap, bypass = {}, {}, {}, {"hsc": 0, "v0": 0}
    patched = tag != "native"
    orig_traj, orig_hsc, orig_v0 = C._battery_temp_traj, C._heat_soak_carryover, HGS.v0_compare
    published = json.load(open("summary_arrays.json", encoding="utf-8"))["heatSoakCarryover"]
    if patched:
        def traj_wrap(dm, loader, *a_, **k_):
            def tl(fn):
                raw = loader(fn)
                calls[fn] = calls.get(fn, 0) + 1
                if force or (ff > 1 and fn in fs):
                    th = HDD.thin_bytes(raw, ff, p)
                    thin_calls[fn] = thin_calls.get(fn, 0) + 1
                    return th
                return raw
            tr = orig_traj(dm, tl, *a_, **k_)
            cap["traj"] = {fn: dict(r) for fn, r in tr.items()}
            lost = [fn for fn in fs if fn not in tr and HDD.grid_edges(tl(fn)) is not None]
            if ff > 1 and lost:
                raise SystemExit("STOP: trajectory missing for files with valid thinned edges: %s" % lost[:4])
            return tr
        bypass = {"hsc": 0, "v0": 0}
        def hsc_stub(dm, traj, amb):
            bypass["hsc"] += 1
            return {"gapBins": published["gapBins"]}
        def v0_stub(*a_, **k_):
            bypass["v0"] += 1
            return []
        C._battery_temp_traj = traj_wrap
        C._heat_soak_carryover = hsc_stub          # V0 comparison bypassed by design (spec section 1(b)); patched attributes: C._battery_temp_traj, C._heat_soak_carryover, HGS.v0_compare
        HGS.v0_compare = v0_stub
    try:
        import io, contextlib
        with contextlib.redirect_stdout(io.StringIO()):
            rc = HGS.main(["--out-dir", tmp])
    finally:
        C._battery_temp_traj, C._heat_soak_carryover, HGS.v0_compare = orig_traj, orig_hsc, orig_v0
    restored = (C._battery_temp_traj is orig_traj and C._heat_soak_carryover is orig_hsc and HGS.v0_compare is orig_v0)
    out = os.path.join(tmp, "M751_heatsoak_gap_sensitivity.json")
    if rc != 0 or not os.path.exists(out):
        raise SystemExit("STOP: main() did not write a result in job %s (return code %s)" % (tag, rc))
    R = json.load(open(out, encoding="utf-8"))
    if patched:
        R["control_V0"] = {"status": "bypassed (M887; equivalent: G2a on the unpatched native job)", "differences": []}
    nums, strs = flatten(R)
    return {"tag": tag, "f": f, "p": p, "nums": nums, "strs": strs, "R": R, "traj": cap.get("traj", {}), "nCalls": int(sum(calls.values())), "nFiles": len(calls), "nThinFiles": len(thin_calls),
            "nThinCalls": int(sum(thin_calls.values())), "restoreOk": bool(restored), "bypass": dict(bypass), "cells": cells(R), "seconds": round(time.time() - t0)}


def _bracket(per, native):
    byf = {}
    for (f, p), v in per.items():
        if isinstance(v, (int, float)) and isinstance(native, (int, float)):
            byf.setdefault(f, []).append(abs(native - v))
    return None if not byf else float(max(np.mean(x) for x in byf.values()))


def _fingerprints():
    h = hashlib.sha256()
    raw_dir = os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw")
    for n in sorted(os.listdir(raw_dir)):
        s = os.stat(os.path.join(raw_dir, n)); h.update(("%s|%d|%d\n" % (n, s.st_size, s.st_mtime_ns)).encode("utf-8"))
    sha = lambda x: hashlib.sha256(open(x, "rb").read()).hexdigest()
    return {"masterMd5": hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest(), "rawDir": h.hexdigest(), "configSha256": sha("summary_config.json"), "gapsSha256": sha(GAPS),
            "arraysSha256": sha("summary_arrays.json"), "registeredSha256": sha(REGISTERED)}


def run(out_path, workers=5):
    t0 = time.time()
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    cr = pd.read_csv("cadence_regime.csv", keep_default_na=False)
    reg = {r["file"]: (r["regime"] or None) for r in cr.to_dict("records")}
    st = {"fast": [], "slow": [], "unknown": []}
    for fn in dm["file"]:
        st[reg.get(fn) if reg.get(fn) in ("fast", "slow") else "unknown"].append(fn)
    fp_before = _fingerprints()
    jobs = [([], 1, 0, "native", False), ([], 1, 0, "wrapped_1", True)] + [(st[s], f, p, "%s_%d_%d" % (s, f, p), False) for s in ("fast", "slow") for f, p in VARIANTS[s]]
    res = []
    with cf.ProcessPoolExecutor(max_workers=workers, max_tasks_per_child=1) as ex:          # a fresh process per job: the native job never shares a process with a patched one
        for k, r in enumerate(ex.map(_variant, jobs, chunksize=1), 1):
            res.append(r); print(k, "of", len(jobs), round(time.time() - t0), "s", r["tag"], r["seconds"], flush=True)
    fp_after = _fingerprints()
    get = lambda tag: next(r for r in res if r["tag"] == tag)
    nat, w1 = get("native"), get("wrapped_1")
    reg_res = json.load(open(REGISTERED, encoding="utf-8"))
    a_ = dict(nat["R"]); b_ = dict(reg_res)
    a_.pop("seconds", None); b_.pop("seconds", None)
    g2a_miss = [k for k in set(a_) | set(b_) if a_.get(k) != b_.get(k)]
    g1 = [k for k in nat["nums"] if nat["nums"][k] != w1["nums"].get(k)] + [k for k in nat["strs"] if nat["strs"][k] != w1["strs"].get(k)]
    # consistency gate: the thinned trajectories equal the M881 CSV rows (same thinning, different seam); the CSV is never an input
    tv = pd.read_csv(TRAJ_CSV, encoding="utf-8")
    cons = {}
    for r in res:
        if r["tag"] == "native":
            continue
        sub = tv[tv["variant"] == r["tag"]].set_index("file")
        bad = []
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
        cons[r["tag"]] = {"passed": not bad, "examples": bad[:4]}
    m881 = json.load(open("analyses/M881_heatsoak_delta_bracket.json", encoding="utf-8"))
    cons_meta = {"csvSha256MatchesM881Result": hashlib.sha256(open(TRAJ_CSV, "rb").read()).hexdigest() == m881["trajVariants"]["sha256"], "sameMasterMd5": m881["masterMd5"] == fp_after["masterMd5"]}
    hit = {}
    for r in res:
        if r["tag"] == "native":
            continue
        exp_thin = len(dm) if r["tag"] == "wrapped_1" else len(st["fast" if r["tag"].startswith("fast") else "slow"])
        hit[r["tag"]] = {"nFiles": r["nFiles"], "nCalls": r["nCalls"], "nThinFiles": r["nThinFiles"], "expectedThinFiles": exp_thin, "bypassHits": r["bypass"], "ok": bool(r["nCalls"] == r["nFiles"] and r["nThinFiles"] == exp_thin and r["nThinCalls"] == exp_thin and r["bypass"] == {"hsc": 1, "v0": 1})}
    nat_bypass = nat["bypass"] == {"hsc": 0, "v0": 0}
    for r in res:
        if r["R"]["reconciliation"]["pairs"] > nat["R"]["reconciliation"]["pairs"]:
            raise SystemExit("STOP: a pair appeared that native does not have (no bridging pair): %s" % r["tag"])
    gates = {"G2a": {"passed": not g2a_miss, "differingKeys": g2a_miss[:6]}, "G1": {"passed": not g1, "misses": g1[:6]}, "consistencyMeta": cons_meta,
             "consistencyWithM881Csv": {"passed": all(v["passed"] for v in cons.values()), "perVariant": cons}, "controls": {"passed": fp_before == fp_after, "before": fp_before, "after": fp_after},
             "restoreIdentity": {r["tag"]: r["restoreOk"] for r in res}, "hitAccounting": {"passed": all(v["ok"] for v in hit.values()) and nat_bypass, "nativeBypassHits": nat["bypass"], "perVariant": hit}}
    out = {"milestone": "M887", "block": "heatSoakGapSensitivity", "specSha256": hashlib.sha256(open(SPEC, "rb").read()).hexdigest(), "masterMd5": fp_after["masterMd5"],
           "nativeLeafSha256": hashlib.sha256(json.dumps(nat["nums"], sort_keys=True).encode("utf-8")).hexdigest(), "registeredSha256": fp_after["registeredSha256"], "gapsSha256": fp_after["gapsSha256"],
           "m881TrajCsvSha256": hashlib.sha256(open(TRAJ_CSV, "rb").read()).hexdigest(),
           "scriptSha256": {fn: hashlib.sha256(open(os.path.join(ROOT, "tools", fn), "rb").read()).hexdigest()[:16] for fn in ("heatsoak_gap_decimation.py", "heatsoak_gap_sensitivity.py", "heatsoak_delta_decimation.py", "powerduration_decimation.py")},
           "population": {k: len(v) for k, v in st.items()}, "strata": {}}
    escalate = []
    for s in ("fast", "slow"):
        vs = {(f, p): get("%s_%d_%d" % (s, f, p)) for f, p in VARIANTS[s]}
        sset = set(st[s])
        leaves = {}
        for k, v in nat["nums"].items():
            per = {fp: vs[fp]["nums"].get(k) for fp in vs}
            kd = kind_of(k)
            c = {"native": v, "kind": kd, "perVariant": {"%d,%d" % fp: per[fp] for fp in vs}, "b": _bracket(per, v)}
            chg = [per[fp] - v for fp in vs if isinstance(per[fp], (int, float))]
            c["signedMeanChange"] = float(np.mean(chg)) if chg else None
            if c["b"] is None:
                c["flag"] = None
            elif kd in ("kRel", "hours"):
                c["flag"] = bool(v != 0 and c["b"] / abs(v) >= FLAG_REL)
            elif kd in FLAG:
                c["flag"] = bool(c["b"] >= FLAG[kd])
            else:
                c["flag"] = None
            leaves[k] = c
        absent = {k: [("%d,%d" % fp) for fp in vs if k not in vs[fp]["nums"]] for k in nat["nums"] if any(k not in vs[fp]["nums"] for fp in vs)}
        gained = {k: {"%d,%d" % fp: vs[fp]["nums"][k] for fp in vs if k in vs[fp]["nums"]} for fp in vs for k in vs[fp]["nums"] if k not in nat["nums"]}
        sflip = {k: {"%d,%d" % fp: vs[fp]["strs"].get(k) for fp in vs} for k, v in nat["strs"].items() if any(vs[fp]["strs"].get(k) != v for fp in vs)}
        flipcells = {}
        for k, vv in sflip.items():
            esc = {"stratum": s, "leaf": k, "reason": "status flip", "native": nat["strs"][k], "variants": vv}
            ck = k.rsplit("|", 1)[0] if k.startswith("e2|") else ("|".join(k.split("|")[:2]) if k.startswith("e3|") else None)
            if ck and ck in nat["cells"]:
                esc["flipType"] = {"%d,%d" % fp: flip_type(nat["cells"][ck], vs[fp]["cells"][ck]) for fp in vs if ck in vs[fp]["cells"] and vs[fp]["strs"].get(k) != nat["strs"][k]}
                flipcells[ck] = {"native": nat["cells"][ck], "variants": {"%d,%d" % fp: vs[fp]["cells"].get(ck) for fp in vs}}
            escalate.append(esc)
        for k in absent:
            escalate.append({"stratum": s, "leaf": k, "reason": "leaf lost (presence flip)", "variants": absent[k]})
        for k in gained:
            escalate.append({"stratum": s, "leaf": k, "reason": "leaf gained (presence flip)"})
        for k, c in leaves.items():
            if k.startswith("e1|") and k.endswith("|n") and c["b"] is not None:
                for fp in vs:
                    pv = c["perVariant"]["%d,%d" % fp]
                    if isinstance(pv, (int, float)) and abs(pv - c["native"]) > 5:
                        escalate.append({"stratum": s, "leaf": k, "variant": "%d,%d" % fp, "reason": "pair count in a bin changes by more than 5"})
            if k.startswith("e3|") and k.endswith("|nFit"):
                for fp in vs:
                    pv = c["perVariant"]["%d,%d" % fp]
                    if isinstance(pv, (int, float)) and c["native"] and abs(pv - c["native"]) / c["native"] > FLAG_REL:
                        escalate.append({"stratum": s, "leaf": k, "variant": "%d,%d" % fp, "reason": "tau fit n changes by more than 5 percent (net)"})
        diag = {}
        for fp, r in vs.items():
            enter = [fn for fn in r["traj"] if fn not in nat["traj"]] if nat["traj"] else []
            diag["%d,%d" % fp] = {"trajectoryCoverage": len(r["traj"]), "nativeTrajectoryCoverage": len(nat["traj"]) if nat["traj"] else None, "pairs": r["R"]["reconciliation"]["pairs"],
                                  "nativePairs": nat["R"]["reconciliation"]["pairs"], "overall": r["R"]["overall"], "nativeOverall": nat["R"]["overall"], "restoreIdentity": r["restoreOk"]}
        out["strata"][s] = {"nDrives": len(sset), "leaves": leaves, "flipCells": flipcells, "cellDiagnostics": {ck: {"native": nat["cells"][ck], "variants": {"%d,%d" % fp: vs[fp]["cells"].get(ck) for fp in vs}} for ck in nat["cells"]}, "statusFlips": sflip, "presenceLost": absent, "presenceGained": gained, "diagnostics": diag, "flagged": [k for k, c in leaves.items() if c.get("flag")]}
    out["gates"] = gates; out["escalate"] = escalate; out["timing"] = {"seconds": round(time.time() - t0)}
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, separators=(",", ":"), default=float)
    ok = gates["G1"]["passed"] and gates["G2a"]["passed"] and gates["controls"]["passed"] and gates["consistencyWithM881Csv"]["passed"] and all(cons_meta.values()) and gates["hitAccounting"]["passed"] and all(gates["restoreIdentity"].values())
    print("wrote", out_path, json.dumps({"G1": gates["G1"]["passed"], "G2a": gates["G2a"]["passed"], "controls": gates["controls"]["passed"], "consistency": gates["consistencyWithM881Csv"]["passed"], "hits": gates["hitAccounting"]["passed"], "nEscalate": len(escalate)}))
    return 0 if ok else 3


PRIOR_COMMIT = "3788679f38ee0e5d62a581bac1b1129a236aabd0"      # M911: the merge of M909, whose analyses/M887_heatsoak_gap_bracket.json is the 796-drive bracket (read with git show, never typed)
RULE_PP = 5.0
FLAG_WORD = "verdict word resolution-sensitive"


def _crosses(cell, rule=RULE_PP):
    """cell = {'native': x, 'perVariant': {...}} of a shiftPp leaf: (crosses the rule, crosses 0) across the thinned variants relative to the native point"""
    nat = cell["native"]
    vs = [v for v in cell["perVariant"].values() if v is not None]
    return any((v >= rule) != (nat >= rule) for v in vs), any((v > 0) != (nat > 0) for v in vs)


def resolution_sensitive_words(res, prior, key="e2|6|C|shiftPp"):
    """M911 (Director ruling analyses/M911_director_ruling.json): per stratum, does the 6-12 h set C point shift cross the 5 pp rule or 0 under a thinned variant, and did it cross at the prior (796-drive) bracket; the flag is set only where it crosses now and did not before. Set C1 is not a leaf of this bracket."""
    out = {}
    for s in res["strata"]:
        x5, x0 = _crosses(res["strata"][s]["leaves"][key])
        w5, w0 = _crosses(prior["strata"][s]["leaves"][key])
        out[s] = {"crosses5pp": x5, "crosses0": x0, "crossed5ppAtPriorBasis": w5, "crossed0AtPriorBasis": w0,
                  "flag": FLAG_WORD if ((x5 and not w5) or (x0 and not w0)) else None}
    return out


def _prior_result():
    r = subprocess.run(["git", "show", PRIOR_COMMIT + ":analyses/M887_heatsoak_gap_bracket.json"], capture_output=True, cwd=ROOT)
    if r.returncode != 0:
        raise SystemExit("STOP: the prior (796-drive) bracket result cannot be read with git show " + PRIOR_COMMIT[:8])
    return json.loads(r.stdout.decode("utf-8"))


def leaf_from(res, result_path):
    sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
    reasons = {}
    items = []
    for e in res["escalate"]:
        reasons[e["reason"]] = reasons.get(e["reason"], 0) + 1
        e = dict(e)
        if "flipType" in e:
            e["flipType"] = {k: ("interval-boundary qualifier (word only; verdict unchanged)" if v == "other" else v) for k, v in e["flipType"].items()}     # Director M887 R-b
        items.append(e)
    # trajectory coverage per variant from the native / variant rows of the M881 trajectory CSV (identical to the thinned trajectories by the consistency gate); gross enter / leave, never netted
    tv = pd.read_csv(TRAJ_CSV, encoding="utf-8")
    has = lambda tag: set(tv[(tv["variant"] == tag) & tv["pm_start"].notna() & tv["pm_end"].notna()]["file"])
    nat_cov = has("native")
    coverage = {"nativeTrajectoryCoverage": len(nat_cov), "source": "analyses/M881_traj_variants.csv (equal to the thinned trajectories by the consistency gate)",
                "perVariant": {tag: {"coverage": len(has(tag)), "entered": len(has(tag) - nat_cov), "left": len(nat_cov - has(tag))} for tag in sorted(set(tv["variant"])) if tag != "native"}}
    strata = {}
    for s, v in res["strata"].items():
        L = {k: {"native": c["native"], "kind": c["kind"], "b": (round(c["b"], 6) if c["b"] is not None else None), "flag": c["flag"]} for k, c in v["leaves"].items()}
        strata[s] = {"nDrives": v["nDrives"], "leaves": L, "cellDiagnostics": v["cellDiagnostics"], "statusFlips": v["statusFlips"], "presenceLost": v["presenceLost"], "presenceGained": v["presenceGained"], "diagnostics": v["diagnostics"], "flagged": v["flagged"]}
    return {"_provenance": "GENERATED by tools/heatsoak_gap_decimation.py (M887, spec analyses/M887_spec.md). Do not hand-edit. A decimation resolution bracket on data already seen: the released heatsoak_gap_sensitivity main() run on pack trajectories from thinned raw bytes for one cadence stratum; never applied to a displayed value, never a correction, never a cadence effect.",
            "covers": ["heatSoakGapSensitivity"],
            "wording": "decimation resolution bracket (thinned), partial bracket on logged pack temperature, descriptive: the set membership (cloud classes, estimated), the pairing, the gap hours, the ambient readings, the minimum excess and the bins are fixed; the bootstrap is re-drawn on the thinned inputs with the fixed seed and no interval is a leaf; a status flip is reported, never averaged; lower-bound sensitivity as released, not a bound of the thinning effect",
            "definition": "b = max over f of the mean over phases of |S(native) - S(f, phase)|; fast f = 2, 3 (all phases), slow f = 2; the raw bytes of one stratum are thinned at text level (every column), all others stay native",
            "gates": res["gates"], "population": res["population"], "strata": strata,
            "escalate": {"status": "escalated; ruled by the Director (796 basis 2026-12-11, record analyses/M887_decision.json; 878 basis M911, record analyses/M911_director_ruling.json and analyses/M911_director_ruling_2.json): payload-only, not displayed, no article use", "nItems": len(res["escalate"]), "byReason": reasons, "items": items[:40]},
            "trajectoryCoverage": coverage,
            "readingNotes": ["The overall reading rests on the 6-12 h set B cell, a boundary result (the point shift is below the smallest shift this support resolves); the per-variant point shifts and words are in the full table and in strata.*.leaves (script-written).",
                             "Interval-exclusion changes under thinning come from a re-drawn bootstrap on a changed fit set; the point shift of the cell is in the leaves.",
                             "Verdicts, displayed words and the overall reading are bootstrap-derived and NOT audited (the blind audit reproduced the point values only); tau is fitted, model-derived."],
            "resolutionSensitiveWords": {"cell": "e2|6|C (6-12 h, set C, point shift against the 5 pp rule and against 0)", "priorBasisSource": "git show " + PRIOR_COMMIT[:8] + ":analyses/M887_heatsoak_gap_bracket.json", "setC1": "not a leaf of this bracket", "strata": resolution_sensitive_words(res, _prior_result())},
            "fullTable": {"file": os.path.relpath(result_path, ROOT).replace(os.sep, "/"), "sha256": sha(result_path)},
            "basis": {"masterMd5": res["masterMd5"], "registeredSha256": res["registeredSha256"], "gapsSha256": res["gapsSha256"], "m881TrajCsvSha256": res["m881TrajCsvSha256"], "specSha256": res["specSha256"],
                      "erratumSha256": sha(ERRATUM) if os.path.exists(ERRATUM) else None, "nativeLeafSha256": res["nativeLeafSha256"]},
            "provenance": {"masterMd5": res["masterMd5"], "specSha256": res["specSha256"], "scriptSha256": res["scriptSha256"], "timing": res["timing"]},
            "displayStatus": "not displayed; surfacing is an open owner decision (M882 spec 8.12); needs a second blind audit before any display"}


def splice(result_path):
    res = json.load(open(result_path, encoding="utf-8"))
    g = res["gates"]
    if not (g["G1"]["passed"] and g["G2a"]["passed"] and g["controls"]["passed"] and g["consistencyWithM881Csv"]["passed"] and all(g["consistencyMeta"].values()) and g["hitAccounting"]["passed"] and all(g["restoreIdentity"].values())):
        raise SystemExit("STOP: a gate of the result failed")
    if res["masterMd5"] != hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest():
        raise SystemExit("STOP: the result is not keyed to the current master MD5")
    if res["specSha256"] != hashlib.sha256(open(SPEC, "rb").read()).hexdigest():
        raise SystemExit("STOP: the result was built under a different spec text")
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    if not isinstance(A.get(KEY), dict):
        raise SystemExit("STOP: the parent block heatSoakGapSensitivity is not a dict")
    old = copy.deepcopy(A)
    A[KEY][LEAF] = leaf_from(res, result_path)
    changed = [k for k in A if json.dumps(A[k], sort_keys=True) != json.dumps(old.get(k), sort_keys=True)]
    assert changed == [KEY], changed
    sub = [k for k in A[KEY] if json.dumps(A[KEY][k], sort_keys=True) != json.dumps(old[KEY].get(k), sort_keys=True)]
    assert sub == [LEAF], sub
    with open("summary_arrays.json", "w", encoding="utf-8", newline=chr(10)) as f:
        json.dump(A, f, ensure_ascii=False, indent=1)
    print("spliced", changed, sub)


def premech(out_path):
    """pre-registered margins of the displayed cells from the registered result (script-written, before the thinned run); the cadence constants are the M881 premechanism (reused, not re-measured)"""
    R = json.load(open(REGISTERED, encoding="utf-8"))
    rows = []
    for row in R["E2_retained_fraction_shift"]["primaryArrivalDay"]:
        for s in SHOWN_SETS:
            c = row.get(s)
            if not c or c.get("shiftPp") is None:
                continue
            lo, hi = c["ci95Pp"]
            rows.append({"cell": "e2|%g|%s" % (row["gapLoH"], s), "shiftPp": c["shiftPp"], "marginTo5pp": round(abs(abs(c["shiftPp"]) - SHIFT_PP), 3), "ciEndNearestZeroPp": round(min(abs(lo), abs(hi)), 3), "ciExcludesZero": bool(lo > 0 or hi < 0),
                         "shiftMinusMdePp": round(c["shiftPp"] - c["mdePp"], 3), "nAmb": c["nAmb"], "nMargin": c["nAmb"] - N_MIN, "days": c["days"], "daysMargin": c["days"] - DAYS_MIN, "verdict": c["verdict"], "word": HP.verdict_word(c)})
    for s in SHOWN_SETS:
        t = R["E3_tau"][s]
        if t.get("kShiftCI95"):
            lo, hi = t["kShiftCI95"]
            rows.append({"cell": "e3|%s" % s, "kShiftVsA": t["kShiftVsA"], "ciEndNearestZero": round(min(abs(lo), abs(hi)), 6), "ciExcludesZero": bool(lo > 0 or hi < 0), "kRatioAOverSet": t["kRatioAOverSet"],
                         "marginToKBand": round(min(abs(t["kRatioAOverSet"] - K_BAND[0]), abs(t["kRatioAOverSet"] - K_BAND[1])), 4), "verdictK": t["verdictK"]})
    json.dump({"note": "script-written margins of the displayed cells (sets B and C) from the registered result before the thinned run; the pivotal cell named by the Director review (M887 R5) is set B at 6-12 h (overall rests on it); the pack-sensor cadence constants are analyses/M881_cadence_premechanism.json (reused)",
               "registeredSha256": hashlib.sha256(open(REGISTERED, "rb").read()).hexdigest(), "overall": R["overall"], "pivotalCell": "e2|6|B", "cells": rows,
               "m881CadencePremechanismSha256": hashlib.sha256(open("analyses/M881_cadence_premechanism.json", "rb").read()).hexdigest()}, open(out_path, "w", encoding="utf-8", newline="\n"), indent=1)
    print("wrote", out_path, len(rows), "cells"); return 0


def main(argv):
    if "--premech" in argv:
        return premech(argv[argv.index("--premech") + 1])
    if "--splice" in argv:
        splice(argv[argv.index("--splice") + 1]); return 0
    if "--run" in argv:
        wk = int(argv[argv.index("--workers") + 1]) if "--workers" in argv else 5
        return run(argv[argv.index("--run") + 1], workers=wk)
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
