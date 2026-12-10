#!/usr/bin/env python3
"""M882 (analyses/M882_spec.md, N-11 family 7 part 2): decimation resolution bracket b for the displayed `heatSoakCarryover` leaves (point estimates; intervals not bracketed).
The released compute_summary_arrays._battery_temp_traj(dm, loader) is called with a loader that returns, for the files of ONE cadence stratum, bytes thinned at TEXT level (M881's thin_bytes), and the thinned trajectory
goes to the released _heat_soak_carryover(dm, traj, ambient_by_drive) UNCHANGED. A PARTIAL bracket (timestamps, ambient field, minimum excess, gap bins fixed).
b = max over f of the mean over phases of |S(native) - S(f, phase)|; fast F={2,3}, slow F={2}. Never a correction, never a cadence effect.
Modes: --run OUT.json [--workers 4] | --splice OUT.json.  Every open() passes encoding="utf-8"."""
import concurrent.futures as cf, copy, hashlib, json, os, re, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import powerduration_decimation as PDD
import heatsoak_delta_decimation as HDD

SPEC = os.path.join(ROOT, "analyses", "M882_spec.md")
KEY, LEAF = "heatSoakCarryover", "decimationBracket"
VARIANTS = {"fast": PDD.VARIANTS_FAST, "slow": PDD.VARIANTS_SLOW}
BINS = ((0, 1), (1, 3), (3, 6), (6, 12), (12, 24), (24, 1e9))
SKIPKEYS = ("decimationBracket", "nUndefinedDraws", "upperUnbounded", "soakFitQuality", "soakTauCI", "soakDecayRateKCI", "soakHalfLifeCI", "soakTauMethodTable", "startConventionSensitivity", "nonDecayingDrawShare", "nZeroDenominatorDraws", "blockBootstrap", "bootstrap", "method", "label", "note", "notes", "reading", "interval")
SUPPORT = ("nPairs", "nPairsAmbient", "n", "nAmb", "tauFitN", "nClusters", "nDays", "nLeftOut", "nLeaveOutNonDecaying", "nFit", "nBlocks", "k", "B", "seed", "minExcessC")
FLAG_TEMP_C, FLAG_FRAC, FLAG_FIT_REL, FLAG_R2 = 0.5, 0.01, 0.05, 0.05
ESC_TAU_REL, ESC_FITN_REL, ESC_SHED_C = 0.10, 0.05, 1.0


def _isci(k):
    kl = str(k).lower()
    return kl.endswith("ci") or kl.endswith("ci95") or kl in ("ci", "tauci", "decayratekci") or "ci95" in kl


def flatten(blk):
    nums, strs = {}, {}
    def walk(o, p):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in SKIPKEYS or _isci(k):
                    continue
                walk(v, p + [str(k)])
        elif isinstance(o, list):
            if o and all(isinstance(x, dict) for x in o):
                for i, x in enumerate(o):
                    tag = x.get("gapLoH") if "gapLoH" in x else (x.get("label") if "label" in x else i)
                    walk({k: v for k, v in x.items() if k != "label"}, p + ["i%s" % tag])
            return
        elif isinstance(o, bool):
            strs["|".join(p)] = str(o)
        elif isinstance(o, (int, float)):
            nums["|".join(p)] = o
        elif isinstance(o, str) and p and p[-1] in ("fitMethod", "status", "verdict"):
            strs["|".join(p)] = o
    walk(blk, [])
    loo0 = blk.get("soakTauLeaveOneDay") or {}
    for nm_ in ("tauRange", "decayRateKRange"):
        rg = loo0.get(nm_)
        if isinstance(rg, list) and len(rg) == 2 and all(isinstance(x, (int, float)) for x in rg):
            nums["soakTauLeaveOneDay|%s|lo" % nm_], nums["soakTauLeaveOneDay|%s|hi" % nm_] = rg[0], rg[1]
    # presence statuses (R3): a fitted quantity that is present natively and absent thinned (or the reverse) is a status flip, never averaged
    for pth in ("soakTauH", "soakHalfLifeH", "soakDecayRateK", "tauFitIntercept", "tauFitR2"):
        strs["present|" + pth] = str(blk.get(pth) is not None)
    strs["present|soakKeys(nfit>=8)"] = str("soakTauCI" in blk or blk.get("soakTauH") is not None)
    loo = blk.get("soakTauLeaveOneDay") or {}
    strs["present|soakTauLeaveOneDay|tauRange"] = str(loo.get("tauRange") is not None)
    strs["present|soakTauLeaveOneDay|decayRateKRange"] = str(loo.get("decayRateKRange") is not None)
    for st_ in (blk.get("soakTauGapSplit") or {}).get("strata") or []:
        strs["present|gapSplit|%s|tau" % st_.get("label")] = str(st_.get("tau") is not None)
        strs["present|gapSplit|%s|decayRateK" % st_.get("label")] = str(st_.get("decayRateK") is not None)
    return nums, strs


def kind_of(path):
    last = path.split("|")[-1]
    if last in ("gapLoH", "gapHiH", "thresholdH", "blockDays", "ess", "n", "nClusters", "cluster", "B", "seed", "percentile") or last.startswith("ess"):
        return "supportOnly"
    if last in SUPPORT or last.startswith("n") and last[1:2].isupper():
        return "supportOnly"
    if last == "tauFitIntercept":
        return "interceptAbs"
    if last in ("soakHalfLifeH", "soakDecayRateK"):
        return "fitTransform"                      # transforms of tau (one finding, not three): reported, unflagged
    if last in ("medShedC", "medTEnd", "medTStart"):
        return "temperature"
    if last == "medRetainedFrac":
        return "fraction"
    if last == "tauFitR2" or last.lower().endswith("r2"):
        return "r2"
    if last.startswith("soak") or last.startswith("tau") or last in ("decayRateK", "tau", "k", "tauH", "halfLifeH", "intercept", "tauFitIntercept") or "Range" in last or "tau" in last.lower() or "decay" in last.lower():
        return "fit"
    return "other"


def _amb_cfg():
    cfg = json.load(open("summary_config.json", encoding="utf-8"))
    return cfg.get("ambientByDrive") or {}


def edge_sensor_values(raw):
    """per-sensor values at the first and last valid second of the pack grid (gate -40..80, resample, ffill 3 s): (first, last) arrays over the sensors present; NaN where a sensor has no value there."""
    import io, compute_summary_arrays as C
    cols = pd.read_csv(io.BytesIO(raw), nrows=0).columns
    use = [c for c in C._T_SENS_RAW if c in cols]
    if not use or "time" not in cols:
        return None
    df = pd.read_csv(io.BytesIO(raw), usecols=["time"] + use, low_memory=False)
    g = pd.DataFrame({"t": C._ft(df["time"], mixed=True)})
    for c in use:
        v = pd.to_numeric(df[c], errors="coerce"); v[(v < -40) | (v > 80)] = np.nan; g[c] = v
    g = g.dropna(subset=["t"]).set_index("t")
    al = g[use].resample("1s").mean().ffill(limit=3)
    al = al[al.notna().any(axis=1)]
    if not len(al):
        return None
    return al.iloc[0].to_numpy(float), al.iloc[-1].to_numpy(float)


def _fit_set(dm, traj, amb_by_drive, min_excess=3.0):
    """diagnostic replica of the fit-set rule of _heat_soak_carryover: ambient present, initial excess > 3 C, residual excess > 0.5 C; keyed by (previous file, next file)."""
    import compute_summary_arrays as C
    d = C._full_datetimes(dm).dropna(subset=["ts_full"]).sort_values("ts_full").reset_index(drop=True)
    amb = {}
    for fn, pair in (amb_by_drive or {}).items():
        m = C._ambient_reader().mean_reading(pair)
        if m is not None:
            amb[fn] = m
    pairs, fit, status = [], set(), {}
    for k in range(len(d) - 1):
        a, b = d.iloc[k], d.iloc[k + 1]
        ta, tb = traj.get(a["file"], {}), traj.get(b["file"], {})
        if "pm_end" not in ta or "pm_start" not in tb or pd.isna(a["te_full"]) or pd.isna(b["ts_full"]):
            continue
        gap = (b["ts_full"] - a["te_full"]).total_seconds() / 3600.0
        if gap < 0:
            continue
        pairs.append((a["file"], b["file"], float(gap)))
        ab = amb.get(b["file"])
        key = (a["file"], b["file"])
        if ab is None:
            status[key] = "noAmbient"
        else:
            ie, re_ = ta["pm_end"] - ab, tb["pm_start"] - ab
            if ie <= 0:
                status[key] = "initExcess<=0"
            elif ie <= min_excess:
                status[key] = "initExcess<=3"
            elif re_ <= 0.5:
                status[key] = "residExcess<=0.5"
            else:
                status[key] = "inFit"; fit.add(key)
    return pairs, fit, status


def _variant(a):
    files, f, p, tag, force = a
    import compute_summary_arrays as C
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    paths = HDD._raw_paths(list(dm["file"])); inv = {v: k for k, v in paths.items()}
    fs = set(files); ff = 1 if force else f
    seen = {}
    def loader(fn):
        raw = open(inv[fn], "rb").read()
        if force or (ff > 1 and fn in fs):
            raw = HDD.thin_bytes(raw, ff, p)
        seen[fn] = seen.get(fn, 0) + 1
        return raw
    amb_cfg = _amb_cfg()
    t0 = time.time()
    traj = C._battery_temp_traj(dm, loader)                      # frame_loader=None (the release passes the slim-cache frame_loader; G2a equality with the stored block is the basis)
    blk = C._heat_soak_carryover(dm, traj, amb_cfg)
    matched = None
    if not force and ff > 1:
        lost_bad = []
        for fn in files:
            if fn not in traj:
                tb_ = loader(fn)
                if HDD.grid_edges(tb_) is not None:
                    lost_bad.append(fn)                          # _battery_temp_traj swallows exceptions: a drive with valid edges but no trajectory is a failure, not a lost drive
        if lost_bad:
            raise SystemExit("STOP: trajectory missing for files with valid thinned edges: %s" % lost_bad[:4])
        # matched-sensor endpoint sensitivity (pre-registered in M881): endpoints from the sensors reporting at the edge second in BOTH the native and the thinned grid
        tn, tt = copy.deepcopy(traj), copy.deepcopy(traj)
        for fn in files:
            if fn not in traj or fn not in inv:
                continue
            raw = open(inv[fn], "rb").read()
            en = edge_sensor_values(raw); et = edge_sensor_values(HDD.thin_bytes(raw, ff, p))
            if en is None or et is None:
                continue
            for edge, key in ((0, "pm_start"), (1, "pm_end")):
                common = ~np.isnan(en[edge]) & ~np.isnan(et[edge])
                if common.any():
                    tn[fn][key] = int(round(float(np.mean(en[edge][common])))); tt[fn][key] = int(round(float(np.mean(et[edge][common]))))
        bn, bt = C._heat_soak_carryover(dm, tn, amb_cfg), C._heat_soak_carryover(dm, tt, amb_cfg)
        matched = {"native": flatten(bn)[0], "thinned": flatten(bt)[0]}
    nums, strs = flatten(blk)
    pairs, fit, fstatus = _fit_set(dm, traj, amb_cfg)
    return {"tag": tag, "f": f, "p": p, "nums": nums, "strs": strs, "traj": {fn: dict(r) for fn, r in traj.items()}, "pairs": pairs, "fit": sorted(fit),
            "fitStatus": {"%s|%s" % k: v for k, v in fstatus.items()}, "tauCI": blk.get("soakTauCI"), "kCI": blk.get("soakDecayRateKCI"), "hlCI": blk.get("soakHalfLifeCI"), "matched": matched,
            "nCalls": int(sum(seen.values())), "nFiles": len(seen), "tauFitN": blk.get("tauFitN"), "seconds": round(time.time() - t0)}


def _bracket(per, native):
    byf = {}
    for (f, p), v in per.items():
        if isinstance(v, (int, float)) and isinstance(native, (int, float)):
            byf.setdefault(f, []).append(abs(native - v))
    return None if not byf else float(max(np.mean(x) for x in byf.values()))


def _matched_b(mper, mnat):
    """matched-sensor bracket: max over f of the mean over phases of |matched thinned - matched native| (each against its own matched-native baseline of that variant)."""
    byf = {}
    for fp, x in mper.items():
        y = mnat.get(fp)
        if isinstance(x, (int, float)) and isinstance(y, (int, float)):
            byf.setdefault(fp[0], []).append(abs(x - y))
    return None if not byf else float(max(np.mean(v) for v in byf.values()))


def _fingerprints():
    h = hashlib.sha256()
    raw_dir = os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw")
    for n in sorted(os.listdir(raw_dir)):
        s = os.stat(os.path.join(raw_dir, n)); h.update(("%s|%d|%d\n" % (n, s.st_size, s.st_mtime_ns)).encode("utf-8"))
    return {"masterMd5": hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest(), "rawDir": h.hexdigest(), "configSha256": hashlib.sha256(open("summary_config.json", "rb").read()).hexdigest()}


def run(out_path, workers=4):
    t0 = time.time()
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    cr = pd.read_csv("cadence_regime.csv", keep_default_na=False)
    reg = {r["file"]: (r["regime"] or None) for r in cr.to_dict("records")}
    st = {"fast": [], "slow": [], "unknown": []}
    for fn in dm["file"]:
        st[reg.get(fn) if reg.get(fn) in ("fast", "slow") else "unknown"].append(fn)
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    fp_before = _fingerprints()
    jobs = [([], 1, 0, "native", False), ([], 1, 0, "wrapped_1", True)] + [(st[s], f, p, "%s_%d_%d" % (s, f, p), False) for s in ("fast", "slow") for f, p in VARIANTS[s]]
    res = []
    with cf.ProcessPoolExecutor(max_workers=workers) as ex:
        for k, r in enumerate(ex.map(_variant, jobs, chunksize=1), 1):
            res.append(r); print(k, "of", len(jobs), round(time.time() - t0), "s", r["tag"], r["seconds"], flush=True)
    fp_after = _fingerprints()
    get = lambda tag: next(r for r in res if r["tag"] == tag)
    nat, w1 = get("native"), get("wrapped_1")
    nat["ci"] = {"tau": nat["tauCI"], "k": nat["kCI"]}
    sn, ss = flatten(A[KEY])
    miss = [k for k in sn if sn[k] != nat["nums"].get(k)] + [k for k in ss if ss[k] != nat["strs"].get(k)]
    g1 = [k for k in nat["nums"] if nat["nums"][k] != w1["nums"].get(k)] + ([] if json.dumps(nat["traj"], sort_keys=True) == json.dumps(w1["traj"], sort_keys=True) else ["traj"])
    # consistency gate: the trajectories equal the M881 CSV rows (same thinning through a different seam); the CSV is never an input
    tv = pd.read_csv("analyses/M881_traj_variants.csv", encoding="utf-8")
    cons = {}
    for r in res:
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
        n_csv = int(len(sub))
        if n_csv != len(r["traj"]):
            bad.append("rows %d vs %d" % (n_csv, len(r["traj"])))
        cons[r["tag"]] = {"passed": not bad, "examples": bad[:4]}
    ctrl = {"passed": fp_before == fp_after, "before": fp_before, "after": fp_after}
    p0_bad = [(r["tag"], fn) for r in res if r["p"] == 0 and r["f"] > 1 for fn, rec in r["traj"].items() if fn in nat["traj"] and rec.get("pm_start") != nat["traj"][fn].get("pm_start")]
    if p0_bad:
        raise SystemExit("STOP: pm_start changed at phase 0 (k = 0 is always kept): %s" % p0_bad[:3])
    m881 = json.load(open("analyses/M881_heatsoak_delta_bracket.json", encoding="utf-8"))
    csv_sha = hashlib.sha256(open("analyses/M881_traj_variants.csv", "rb").read()).hexdigest()
    cons_meta = {"csvSha256MatchesM881Result": csv_sha == m881["trajVariants"]["sha256"], "sameMasterMd5": m881["masterMd5"] == fp_after["masterMd5"],
                 "everyDriveCovered": all((fn in set(tv[tv["variant"] == "native"]["file"])) == (fn in nat["traj"]) for fn in dm["file"])}
    if not all(cons_meta.values()):
        raise SystemExit("STOP: the M881 trajectory CSV is not the one of the current master / result: %s" % cons_meta)
    pairs_ok = all(not (set((a, b) for a, b, _ in r["pairs"]) - set((a, b) for a, b, _ in nat["pairs"])) for r in res)
    replica = {r["tag"]: (len(r["fit"]) == r["tauFitN"]) for r in res}
    gates = {"consistencyMeta": cons_meta, "G2a": {"passed": not miss, "leafMisses": miss[:8], "storedOnlyKeys": [k for k in A[KEY] if k not in ("decimationBracket",) and k in SKIPKEYS]},
             "G1": {"passed": not g1, "misses": g1[:6]}, "consistencyWithM881Csv": {"passed": all(v["passed"] for v in cons.values()), "perVariant": cons},
             "controls": ctrl, "pairsOnlyShrink": {"passed": pairs_ok}, "fitSetReplica": {"passed": all(replica.values()), "perVariant": replica},
             "hitAccounting": {r["tag"]: {"nCalls": r["nCalls"], "nFiles": r["nFiles"]} for r in res}}
    out = {"milestone": "M882", "block": "heatSoakCarryover", "specSha256": hashlib.sha256(open(SPEC, "rb").read()).hexdigest(), "masterMd5": fp_after["masterMd5"], "m881TrajCsvSha256": hashlib.sha256(open("analyses/M881_traj_variants.csv", "rb").read()).hexdigest(),
           "nativeLeafSha256": hashlib.sha256(json.dumps(nat["nums"], sort_keys=True).encode("utf-8")).hexdigest(),
           "scriptSha256": {fn: hashlib.sha256(open(os.path.join(ROOT, "tools", fn), "rb").read()).hexdigest()[:16] for fn in ("heatsoak_carryover_decimation.py", "heatsoak_delta_decimation.py", "powerduration_decimation.py")},
           "population": {k: len(v) for k, v in st.items()}, "strata": {}}
    escalate = []
    for s in ("fast", "slow"):
        vs = {(f, p): get("%s_%d_%d" % (s, f, p)) for f, p in VARIANTS[s]}
        sset = set(st[s])
        reach = {}
        gs_reach = {"gap < 1 h": 0, "gap >= 1 h": 0}
        for a_, b_, g_ in nat["pairs"]:
            if (a_ in sset or b_ in sset) and (a_, b_) in set(map(tuple, nat["fit"])):
                gs_reach["gap < 1 h" if g_ < 1.0 else "gap >= 1 h"] += 1
            if a_ in sset or b_ in sset:
                bi = next((i for i, (lo, hi) in enumerate(BINS) if lo <= g_ < hi), None)
                reach[bi] = reach.get(bi, 0) + 1
        leaves = {}
        for k, v in nat["nums"].items():
            per = {fp: vs[fp]["nums"].get(k) for fp in vs}
            kd = kind_of(k)
            c = {"native": v, "kind": kd, "perVariant": {"%d,%d" % fp: per[fp] for fp in vs}, "b": _bracket(per, v)}
            chg = [per[fp] - v for fp in vs if isinstance(per[fp], (int, float))]
            c["signedMeanChange"] = float(np.mean(chg)) if chg else None
            if c["b"] is None or kd in ("supportOnly", "other"):
                c["flag"] = None
            elif kd == "temperature":
                c["flag"] = bool(c["b"] >= FLAG_TEMP_C)
            elif kd == "fraction":
                c["flag"] = bool(c["b"] > FLAG_FRAC)
            elif kd == "r2":
                c["flag"] = bool(c["b"] > FLAG_R2)
            elif kd == "interceptAbs":
                c["flag"] = bool(c["b"] > 0.05)                               # absolute, log units
            elif kd == "fitTransform":
                c["flag"] = None
            else:                                                             # fit leaves: relative flag only above a stated floor (|native| >= 1 for tau-like, 0.05 for rates), else absolute 0.01
                floor = 1.0 if "tau" in k.lower() else 0.05
                c["flag"] = bool(c["b"] / abs(v) > FLAG_FIT_REL) if (v is not None and abs(v) >= floor) else bool(c["b"] > 0.01)
            mm = re.search(r"gapBins\|i([0-9.e+]+)\|", k)
            if mm:
                lo_ = float(mm.group(1)); bi = next((i for i, (lo, hi) in enumerate(BINS) if lo == lo_), None)
                c["pairsReached"] = reach.get(bi, 0)
                if not c["pairsReached"]:
                    c["notReached"] = True; c["b"] = None; c["flag"] = None
            if k == "soakTauH" and nat["ci"]["tau"]:
                lo, hi = nat["ci"]["tau"]
                c["nativeCiHalfWidths"] = [round(v - lo, 3), round(hi - v, 3)]
                c["thinnedOutsideNativeCi95"] = ["%d,%d" % fp for fp in vs if isinstance(per[fp], (int, float)) and not (lo <= per[fp] <= hi)]
            if k == "soakDecayRateK" and nat["ci"]["k"]:
                lo, hi = nat["ci"]["k"]
                c["thinnedOutsideNativeCi95"] = ["%d,%d" % fp for fp in vs if isinstance(per[fp], (int, float)) and not (lo <= per[fp] <= hi)]
            mper = {fp: (vs[fp]["matched"] or {}).get("thinned", {}).get(k) for fp in vs}
            mnat = {fp: (vs[fp]["matched"] or {}).get("native", {}).get(k) for fp in vs}
            if any(isinstance(x, (int, float)) for x in mper.values()):
                c["matchedSensor"] = {"perVariantThinned": {"%d,%d" % fp: mper[fp] for fp in vs}, "perVariantNativeMatched": {"%d,%d" % fp: mnat[fp] for fp in vs},
                                      "b": _matched_b(mper, mnat)}
            leaves[k] = c
            last = k.split("|")[-1]
            for fp in vs:
                x = per[fp]
                if last == "soakTauH" and isinstance(x, (int, float)) and v and abs(x - v) / abs(v) > ESC_TAU_REL:
                    escalate.append({"stratum": s, "leaf": k, "variant": "%d,%d" % fp, "reason": "soakTauH relative change > 10 %"})
                if last == "tauFitN" and isinstance(x, (int, float)) and v and abs(x - v) / abs(v) > ESC_FITN_REL:
                    escalate.append({"stratum": s, "leaf": k, "variant": "%d,%d" % fp, "reason": "tauFitN change > 5 %"})
                if last == "medShedC" and isinstance(x, (int, float)) and v is not None and abs(x - v) >= ESC_SHED_C and nat["nums"].get(k.rsplit("|", 1)[0] + "|n", 0) >= 20:
                    escalate.append({"stratum": s, "leaf": k, "variant": "%d,%d" % fp, "reason": "gap-bin median shed moves >= 1 C (n >= 20)"})
                if (x is None) != (v is None) and last.startswith(("soak", "tau", "decay")):
                    escalate.append({"stratum": s, "leaf": k, "variant": "%d,%d" % fp, "reason": "fit status flip (value present vs absent)"})
        flips = {k: {"%d,%d" % fp: vs[fp]["strs"].get(k) for fp in vs} for k, v in nat["strs"].items() if any(vs[fp]["strs"].get(k) != v for fp in vs)}
        for k, v in flips.items():
            if k.startswith("present|"):
                escalate.append({"stratum": s, "leaf": k, "reason": "fit presence status change", "variants": v})
        diag = {}
        npairs = {(a_, b_) for a_, b_, _ in nat["pairs"]}
        nfit = set(map(tuple, nat["fit"]))
        for fp, r in vs.items():
            vpairs = {(a_, b_) for a_, b_, _ in r["pairs"]}; vfit = set(map(tuple, r["fit"]))
            cross = {}
            for kk, st_n in nat["fitStatus"].items():
                st_v = r["fitStatus"].get(kk, "lost")
                if st_n != st_v:
                    cross["%s -> %s" % (st_n, st_v)] = cross.get("%s -> %s" % (st_n, st_v), 0) + 1
            turn = len(vfit - nfit) + len(nfit - vfit)
            if nfit and turn / len(nfit) > ESC_FITN_REL:
                escalate.append({"stratum": s, "leaf": "fitSet", "variant": "%d,%d" % fp, "reason": "fit-set gross turnover > 5 %% of the native fit set (%d pairs)" % turn})
            fcomp = {"bothInStratum": sum(1 for a_, b_ in vfit if a_ in sset and b_ in sset), "mixed": sum(1 for a_, b_ in vfit if (a_ in sset) != (b_ in sset)), "neither": sum(1 for a_, b_ in vfit if a_ not in sset and b_ not in sset)}
            diag["%d,%d" % fp] = {"fitSetComposition": fcomp, "thresholdCrossings": cross, "gapSplitFitPairsReached": gs_reach, "pairComposition": {"bothInStratum": sum(1 for a_, b_ in vpairs if a_ in sset and b_ in sset), "mixed": sum(1 for a_, b_ in vpairs if (a_ in sset) != (b_ in sset)), "neither": sum(1 for a_, b_ in vpairs if a_ not in sset and b_ not in sset), "pairsLost": len(npairs - vpairs)},
                                  "fitSet": {"native": len(nfit), "variant": len(vfit), "entered": len(vfit - nfit), "left": len(nfit - vfit)}, "nCalls": r["nCalls"]}
        out["strata"][s] = {"nDrives": len(st[s]), "leaves": leaves, "statusFlips": flips, "diagnostics": diag, "flagged": [k for k, c in leaves.items() if c.get("flag")]}
    out["gates"] = gates; out["escalate"] = escalate; out["timing"] = {"seconds": round(time.time() - t0)}
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1, default=float)
    ok = gates["G1"]["passed"] and gates["G2a"]["passed"] and gates["consistencyWithM881Csv"]["passed"] and ctrl["passed"] and gates["pairsOnlyShrink"]["passed"] and gates["fitSetReplica"]["passed"]
    print("wrote", out_path, json.dumps({"G1": gates["G1"]["passed"], "G2a": gates["G2a"]["passed"], "consistency": gates["consistencyWithM881Csv"]["passed"], "controls": ctrl["passed"], "pairsOnlyShrink": pairs_ok, "fitSetReplica": gates["fitSetReplica"]["passed"], "nEscalate": len(escalate)}))
    return 0 if ok else 3


def leaf_from(res):
    out = {"_provenance": "GENERATED by tools/heatsoak_carryover_decimation.py (M882, spec analyses/M882_spec.md). Do not hand-edit. A decimation resolution bracket on data already seen: the released _battery_temp_traj and _heat_soak_carryover run on raw files thinned for one cadence stratum; never applied to a displayed value, never a correction, never a cadence effect.",
           "wording": "decimation resolution bracket (thinned), partial bracket on logged pack temperature, descriptive: pair timestamps, the ambient field, the minimum excess and the gap bins are fixed; pack temperature is logged at 1 C resolution, so a zero bracket is zero at the logged 1 C resolution, not invariance; tau and the half-life are fitted, model-derived values; intervals are not bracketed",
           "definition": "b = max over f of the mean over phases of |S(native) - S(f, phase)|; fast f = 2, 3 (all phases), slow f = 2; the raw files of one stratum are thinned (every column), all others stay native",
           "gates": res["gates"], "population": res["population"], "strata": {}, "escalate": res["escalate"],
           "basis": {"masterMd5": res["masterMd5"], "specSha256": res["specSha256"], "nativeLeafSha256": res["nativeLeafSha256"], "m881TrajCsvSha256": res["m881TrajCsvSha256"]},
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
    if not (g["G1"]["passed"] and g["G2a"]["passed"] and g["consistencyWithM881Csv"]["passed"] and g["controls"]["passed"] and g["pairsOnlyShrink"]["passed"] and g["fitSetReplica"]["passed"]):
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
    if "--splice" in argv:
        splice(argv[argv.index("--splice") + 1]); return 0
    if "--run" in argv:
        wk = int(argv[argv.index("--workers") + 1]) if "--workers" in argv else 4
        return run(argv[argv.index("--run") + 1], workers=wk)
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
