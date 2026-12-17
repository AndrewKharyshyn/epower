#!/usr/bin/env python3
"""M883 (analyses/M883_spec.md, N-11 family 7 part 3): decimation resolution bracket b for the displayed `interDriveCarryover` leaves (coolant / oil decay fits, following-drive time-to-first-start regression; point estimates only).
Two scoped seams per worker process: the released _battery_temp_traj gets a loader returning text-level thinned raw bytes (M881's thin_bytes) for the files of ONE cadence stratum, and the cached-frame loader handed to the released
_linked_adjacent_drive_table is wrapped to thin the frames of the same files (tools/powerduration_decimation.thin_frame); the released decay fits and regression then run UNCHANGED. A PARTIAL bracket (timestamps, ambient field, thresholds fixed).
b = max over f of the mean over phases of |S(native) - S(f, phase)|; fast F={2,3}, slow F={2}. Never a correction, never a cadence effect.
Modes: --cadence OUT.json | --run OUT.json [--workers 4] | --splice OUT.json.  Every open() passes encoding="utf-8"."""
import concurrent.futures as cf, copy, hashlib, json, os, re, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import powerduration_decimation as PDD
import heatsoak_delta_decimation as HDD

SPEC = os.path.join(ROOT, "analyses", "M883_spec.md")
KEY, LEAF = "interDriveCarryover", "decimationBracket"
VARIANTS = {"fast": PDD.VARIANTS_FAST, "slow": PDD.VARIANTS_SLOW}
CHANNELS = ("coolant", "oil")
FIT_SPEC = {"coolant": ("arrivalCoolantC", "prevEndCoolantC"), "oil": ("arrivalOilC", "prevEndOilC")}
COEF_TERMS = ("intercept", "arrivalPmC", "parkingGapH", "arrivalSocPct")
ESC_TAU_REL, ESC_TURNOVER, ESC_START_S, ESC_START_SHARE = 0.10, 0.05, 60.0, 0.05


def flatten(A):
    nums, strs = {}, {}
    nums["nPairs"] = A["nPairs"]; nums["nDays"] = A["nDays"]
    for ch in CHANNELS:
        d = (A.get("thermalDecay") or {}).get(ch)
        if not d:
            continue
        for k in ("tau", "r2", "nfit", "decayRateK", "fitIntercept", "nDays"):
            if isinstance(d.get(k), (int, float)) and not isinstance(d.get(k), bool):
                nums["%s|%s" % (ch, k)] = d[k]
        loo = d.get("leaveOneDay") or {}
        for k in ("nClusters", "nLeaveOutNonDecaying"):
            if isinstance(loo.get(k), (int, float)):
                nums["%s|loo|%s" % (ch, k)] = loo[k]
        for nm in ("tauRange", "decayRateKRange"):
            rg = loo.get(nm)
            if isinstance(rg, list) and len(rg) == 2 and all(isinstance(x, (int, float)) for x in rg):
                nums["%s|loo|%s|lo" % (ch, nm)], nums["%s|loo|%s|hi" % (ch, nm)] = rg
            strs["present|%s|loo|%s" % (ch, nm)] = str(rg is not None)
        for st in (d.get("gapSplit") or {}).get("strata") or []:
            lab = st.get("label")
            for k in ("nPairs", "nDays", "decayRateK", "tau"):
                if isinstance(st.get(k), (int, float)):
                    nums["%s|gapSplit|%s|%s" % (ch, lab, k)] = st[k]
            strs["present|%s|gapSplit|%s|tau" % (ch, lab)] = str(st.get("tau") is not None)
            strs["present|%s|gapSplit|%s|decayRateK" % (ch, lab)] = str(st.get("decayRateK") is not None)
        for s_ in d.get("parkingAmbientSensitivity") or []:
            for k in ("tau", "nfit"):
                if isinstance(s_.get(k), (int, float)):
                    nums["%s|ambOffset%+g|%s" % (ch, s_.get("ambientOffsetC"), k)] = s_[k]
        tcm = d.get("tauCiMethod") or {}
        for k in ("nClusters", "essClusters", "nPairs"):
            if isinstance(tcm.get(k), (int, float)):
                nums["%s|tauCiMethod|%s" % (ch, k)] = tcm[k]
        strs["present|%s|tau" % ch] = str(d.get("tau") is not None); strs["present|%s|decayRateK" % ch] = str(d.get("decayRateK") is not None)
        strs["%s|pointTauDefined" % ch] = str(tcm.get("pointTauDefined"))
    r = A.get("regressionModel") or {}
    for k in ("nPairs", "nDays"):
        if isinstance(r.get(k), (int, float)):
            nums["reg|%s" % k] = r[k]
    for term in COEF_TERMS:
        c = ((r.get("dayClusteredBootstrap") or {}).get("coefficients") or {}).get(term) or {}
        if isinstance(c.get("estimate"), (int, float)):
            nums["reg|boot|%s|estimate" % term] = c["estimate"]
        mt = "Intercept" if term == "intercept" else term
        c2 = ((r.get("mixedEffects") or {}).get("coefficients") or {}).get(mt) or {}
        if isinstance(c2.get("estimate"), (int, float)):
            nums["reg|mixed|%s|estimate" % term] = c2["estimate"]
    me = r.get("mixedEffects") or {}
    if isinstance(me.get("reVariance"), (int, float)):
        nums["reg|mixed|reVariance"] = me["reVariance"]
    for k in ("converged", "fallbackUsed", "reVarianceIdentified"):
        strs["reg|mixed|%s" % k] = str(me.get(k))
    strs["reg|mixed|startSensitivity|flag"] = str((me.get("startSensitivity") or {}).get("flag"))
    return nums, strs


def native_scales(A):
    """flag / sign-rule scales written by the script from the stored native block: the mixed-effects standard error and the bootstrap OLS interval width / 3.92 (never IN leaves)."""
    r = A.get("regressionModel") or {}
    out = {"mixedSe": {}, "bootScale": {}, "reVarianceIdentified": bool((r.get("mixedEffects") or {}).get("reVarianceIdentified"))}
    for term in COEF_TERMS:
        c = ((r.get("dayClusteredBootstrap") or {}).get("coefficients") or {}).get(term) or {}
        if c.get("ci95"):
            out["bootScale"][term] = round((c["ci95"][1] - c["ci95"][0]) / 3.92, 6)
        mt = "Intercept" if term == "intercept" else term
        c2 = ((r.get("mixedEffects") or {}).get("coefficients") or {}).get(mt) or {}
        if isinstance(c2.get("se"), (int, float)):
            out["mixedSe"][term] = c2["se"]
    return out


def kind_of(path):
    last = path.split("|")[-1]
    if last in ("nPairs", "nDays", "nfit", "nClusters", "nLeaveOutNonDecaying", "essClusters", "thresholdH"):
        return "supportOnly"
    if path.startswith("reg|boot") or (path.startswith("reg|mixed") and last == "estimate"):
        return "regCoef"
    if last == "reVariance":
        return "reVar"
    if last == "r2":
        return "r2"
    if last == "fitIntercept":
        return "interceptAbs"
    if last == "decayRateK" or "decayRateKRange" in path:
        return "fitTransform"
    if last in ("tau", "lo", "hi") or "tauRange" in path or "ambOffset" in path and last == "tau":
        return "tau"
    return "other"


def _fingerprints():
    import drive_raw_cache as drc
    def fp(d):
        if not d or not os.path.isdir(d):
            return None
        h = hashlib.sha256()
        for n in sorted(os.listdir(d)):
            s = os.stat(os.path.join(d, n)); h.update(("%s|%d|%d\n" % (n, s.st_size, s.st_mtime_ns)).encode("utf-8"))
        return h.hexdigest()
    return {"masterMd5": hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest(), "rawDir": fp(os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw")), "cacheDir": fp(drc.CACHE_DIR),
            "configSha256": hashlib.sha256(open("summary_config.json", "rb").read()).hexdigest()}


def frame_vs_raw_rpm():
    """the cached frame holds the logged samples for EVERY drive: the rpm non-missing count equals the raw file's (M883 R7)."""
    import drive_raw_cache as drc
    import project_paths as PP
    fl = drc.make_frame_loader()
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    rawlook = PP.assert_raw_lookup(dm["file"])   # M918: resolve_raw missed 367 of 878 keys and the gate passed silently on the rest
    col, bad, n, n_noframe = "Оберти двигуна (rpm)", [], 0, 0
    for fn in dm["file"]:
        fr = fl(fn); rp = PP.resolve_raw_any(fn)
        if fr is None:
            n_noframe += 1
            continue
        raw = pd.read_csv(rp, usecols=lambda c: c == col, low_memory=False, encoding="utf-8")
        if col in fr.columns and col in raw.columns:
            n += 1
            if int(pd.to_numeric(fr[col], errors="coerce").notna().sum()) != int(pd.to_numeric(raw[col], errors="coerce").notna().sum()):
                bad.append(fn)
    return {"passed": not bad, "nChecked": n, "bad": bad[:10], "rawLookup": rawlook, "nSkippedNoFrame": n_noframe}


def exempt_first_cell(dm):
    """drives whose FIRST raw non-missing coolant or oil cell is outside the -40..150 gate: the phase-0 'start cannot move' rule does not apply to them (k is counted before the gate)."""
    import compute_summary_arrays as C
    paths = HDD._raw_paths(list(dm["file"])); inv = {v: k for k, v in paths.items()}
    out = {"coolant": [], "oil": []}
    for fn in dm["file"]:
        pth = inv.get(fn)
        if not pth:
            continue
        head = pd.read_csv(pth, nrows=0).columns
        for nm, col in (("coolant", C._ENG_COOLANT_RAW), ("oil", C._OIL_RAW)):
            if col in head:
                v = pd.to_numeric(pd.read_csv(pth, usecols=[col], low_memory=False)[col], errors="coerce").dropna()
                if len(v) and not (-40 <= v.iloc[0] <= 150):
                    out[nm].append(fn)
    out["coolantOrOil"] = sorted(set(out["coolant"]) | set(out["oil"]))
    return out


def _fit_status(pf, ch, min_excess=3.0):
    """diagnostic replica of the fit-set rule of _carryover_thermal_decay (per pair, keyed prev|next): no value, initExcess <= 3, residExcess <= 0.5, in fit."""
    start_col, end_col = FIT_SPEC[ch]
    out = {}
    for r in pf.itertuples():
        key = "%s|%s" % (r.prevFile, r.nextFile)
        s, e, a, dy = getattr(r, start_col), getattr(r, end_col), r.arrivalAmbientC, r.day
        if pd.isna(s) or pd.isna(e) or pd.isna(a) or pd.isna(dy):
            out[key] = "missing"
        else:
            ie, re_ = e - a, s - a
            out[key] = "initExcess<=3" if not ie > min_excess else ("residExcess<=0.5" if not re_ > 0.5 else "inFit")
    return out


def _variant(a):
    files, f, p, tag, force = a[:5]
    seed43 = len(a) > 5 and a[5]
    import compute_summary_arrays as C
    import drive_raw_cache as drc
    if seed43:
        _ob = C._dayboot_ols
        C._dayboot_ols = lambda X, y, days, nb=4000, seed=42: _ob(X, y, days, nb=nb, seed=43)
        _st = C._soak_tau_mod()
        _os_ = _st.soak_block
        _st.soak_block = lambda *aa, **kk: _os_(*aa, **{**kk, "seed": 43})
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    paths = HDD._raw_paths(list(dm["file"])); inv = {v: k for k, v in paths.items()}
    fs = set(files); ff = 1 if force else f
    hits = {"raw": {}, "frame": {}}
    def loader(fn):
        raw = open(inv[fn], "rb").read()
        if force or (ff > 1 and fn in fs):
            raw = HDD.thin_bytes(raw, ff, p)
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
    cool = C._carryover_thermal_decay(pf, "arrivalCoolantC", "prevEndCoolantC", "arrivalAmbientC")
    oil = C._carryover_thermal_decay(pf, "arrivalOilC", "prevEndOilC", "arrivalAmbientC")
    reg = C._carryover_regression(pf)
    blk = {"nPairs": int(len(pf)), "nDays": int(pf["day"].nunique()), "thermalDecay": {"coolant": cool, "oil": oil}, "regressionModel": reg}
    nums, strs = flatten(blk)
    keep = ["prevFile", "nextFile", "parkingGapH", "followingTimeToFirstStartS", "arrivalCoolantC", "prevEndCoolantC", "arrivalOilC", "prevEndOilC", "arrivalAmbientC", "arrivalPmC", "day"]
    return {"tag": tag, "f": f, "p": p, "nums": nums, "strs": strs, "traj": {fn: dict(r) for fn, r in traj.items()},
            "pf": pf[keep].astype(object).where(pf[keep].notna(), None).to_dict("list"), "fit": {ch: _fit_status(pf, ch) for ch in CHANNELS},
            "nfit": {"coolant": (cool or {}).get("nfit"), "oil": (oil or {}).get("nfit")}, "hits": {k: len(v) for k, v in hits.items()}, "calls": {k: int(sum(v.values())) for k, v in hits.items()}, "seconds": round(time.time() - t0)}


def _bracket(per, native):
    byf = {}
    for (f, p), v in per.items():
        if isinstance(v, (int, float)) and isinstance(native, (int, float)):
            byf.setdefault(f, []).append(abs(native - v))
    return None if not byf else float(max(np.mean(x) for x in byf.values()))


def cadence(out_path):
    """pre-registered mechanism check (spec section 5): native inter-sample interval of the coolant, oil and rpm channels per stratum and the share of retained-sample gaps beyond 3 s at f = 1, 2, 3."""
    import compute_summary_arrays as C
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    cr = pd.read_csv("cadence_regime.csv", keep_default_na=False)
    reg = {r["file"]: (r["regime"] or None) for r in cr.to_dict("records")}
    paths = HDD._raw_paths(list(dm["file"])); inv = {v: k for k, v in paths.items()}
    cols = {"coolant": C._ENG_COOLANT_RAW, "oil": C._OIL_RAW, "rpm": "Оберти двигуна (rpm)"}
    acc = {}
    for fn in dm["file"]:
        s = reg.get(fn) if reg.get(fn) in ("fast", "slow") else "unknown"
        pth = inv.get(fn)
        if not pth:
            continue
        head = pd.read_csv(pth, nrows=0).columns
        use = [c for c in cols.values() if c in head]
        if "time" not in head or not use:
            continue
        df = pd.read_csv(pth, usecols=["time"] + use, low_memory=False)
        t = C._ft(df["time"], mixed=True)
        ts_all = t.to_numpy().astype("datetime64[ns]").astype("int64") / 1e9
        for nm, c in cols.items():
            if c not in df.columns:
                continue
            ok = pd.to_numeric(df[c], errors="coerce").notna().to_numpy() & t.notna().to_numpy()
            ts = ts_all[ok]
            a = acc.setdefault((s, nm), {1: [], 2: [], 3: []})
            for f in (1, 2, 3):
                for ph in range(f):
                    kept = ts[ph::f]
                    if len(kept) > 1:
                        a[f].append(np.diff(kept))
    out = {}
    for (s, nm), a in acc.items():
        for f, lst in a.items():
            g = np.concatenate(lst) if lst else np.array([])
            out.setdefault(s, {}).setdefault(nm, {})["f%d" % f] = {"nGaps": int(len(g)), "medianS": float(np.median(g)) if len(g) else None, "p90S": float(np.percentile(g, 90)) if len(g) else None, "shareGapOver3s": float((g > 3.0).mean()) if len(g) else None}
    json.dump({"note": "inter-sample interval of kept samples of each channel (all phases pooled); limit 3 s; phase0ExemptFirstCell: drives whose first raw non-missing coolant / oil cell is outside the -40..150 gate (the phase-0 start-value rule does not apply)", "strata": out, "phase0ExemptFirstCell": exempt_first_cell(dm)}, open(out_path, "w", encoding="utf-8"), indent=1)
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
    fp_before = _fingerprints()
    fvr = frame_vs_raw_rpm()
    if not fvr["passed"]:
        raise SystemExit("STOP: the cached frame rpm count differs from the raw file for %s" % fvr["bad"][:4])
    jobs = [([], 1, 0, "native", False), ([], 1, 0, "wrapped_1", True), ([], 1, 0, "seed43", False, True)] + [(st[s], f, p, "%s_%d_%d" % (s, f, p), False) for s in ("fast", "slow") for f, p in VARIANTS[s]]
    res = []
    with cf.ProcessPoolExecutor(max_workers=workers) as ex:
        for k, r in enumerate(ex.map(_variant, jobs, chunksize=1), 1):
            res.append(r); print(k, "of", len(jobs), round(time.time() - t0), "s", r["tag"], r["seconds"], flush=True)
    fp_after = _fingerprints()
    get = lambda tag: next(r for r in res if r["tag"] == tag)
    nat, w1 = get("native"), get("wrapped_1")
    s43 = get("seed43")
    draw_dep = [k for k in nat["nums"] if nat["nums"][k] != s43["nums"].get(k)] + [k for k in nat["strs"] if nat["strs"][k] != s43["strs"].get(k)]
    if draw_dep:
        raise SystemExit("STOP: IN leaves depend on bootstrap draws (seed 43 differs): %s" % draw_dep[:6])
    sn, ss = flatten(A[KEY])
    miss = [k for k in sn if sn[k] != nat["nums"].get(k)] + [k for k in ss if ss[k] != nat["strs"].get(k)]
    g1 = [k for k in nat["nums"] if nat["nums"][k] != w1["nums"].get(k)] + ([] if json.dumps(nat["traj"], sort_keys=True) == json.dumps(w1["traj"], sort_keys=True) else ["traj"]) + ([] if json.dumps(nat["pf"], sort_keys=True, default=str) == json.dumps(w1["pf"], sort_keys=True, default=str) else ["linkedTable"])
    tv = pd.read_csv("analyses/M881_traj_variants.csv", encoding="utf-8")
    m881 = json.load(open("analyses/M881_heatsoak_delta_bracket.json", encoding="utf-8"))
    cons_meta = {"csvSha256MatchesM881Result": hashlib.sha256(open("analyses/M881_traj_variants.csv", "rb").read()).hexdigest() == m881["trajVariants"]["sha256"], "sameMasterMd5": m881["masterMd5"] == fp_after["masterMd5"],
                 "everyDriveCovered": all((fn in set(tv[tv["variant"] == "native"]["file"])) == (fn in nat["traj"]) for fn in dm["file"])}
    cons = {}
    for r in res:
        sub = tv[tv["variant"] == ("native" if r["tag"] == "seed43" else r["tag"])].set_index("file"); bad = []         # seed43 is a native-thinning run with other bootstrap seeds: its trajectory is the native one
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
    npairs = {(a_, b_) for a_, b_ in zip(nat["pf"]["prevFile"], nat["pf"]["nextFile"])}
    shrink_ok = all(not ({(a_, b_) for a_, b_ in zip(r["pf"]["prevFile"], r["pf"]["nextFile"])} - npairs) for r in res)
    replica = {r["tag"]: all(sum(1 for v in r["fit"][ch].values() if v == "inFit") == r["nfit"][ch] for ch in CHANNELS) for r in res}
    gates = {"consistencyMeta": cons_meta, "G2a": {"passed": not miss, "leafMisses": miss[:8]}, "G1": {"passed": not g1, "misses": g1[:6]},
             "consistencyWithM881Csv": {"passed": all(v["passed"] for v in cons.values()) and all(cons_meta.values()), "perVariant": cons}, "controls": {"passed": fp_before == fp_after, "before": fp_before, "after": fp_after},
             "pairsOnlyShrink": {"passed": shrink_ok}, "fitSetReplica": {"passed": all(replica.values()), "perVariant": replica}, "hitAccounting": {r["tag"]: {"hits": r["hits"], "calls": r["calls"]} for r in res},
             "additive": {r["tag"]: len(r["pf"]["prevFile"]) == r["nums"]["nPairs"] for r in res}, "drawFree": {"passed": not draw_dep, "note": "native run with seed 43 in _dayboot_ols and soak_block: every IN leaf and status identical"}, "frameVsRawRpm": fvr}
    out = {"milestone": "M883", "block": "interDriveCarryover", "specSha256": hashlib.sha256(open(SPEC, "rb").read()).hexdigest(), "masterMd5": fp_after["masterMd5"], "m881TrajCsvSha256": hashlib.sha256(open("analyses/M881_traj_variants.csv", "rb").read()).hexdigest(),
           "nativeLeafSha256": hashlib.sha256(json.dumps(nat["nums"], sort_keys=True).encode("utf-8")).hexdigest(),
           "scriptSha256": {fn: hashlib.sha256(open(os.path.join(ROOT, "tools", fn), "rb").read()).hexdigest()[:16] for fn in ("interdrive_carryover_decimation.py", "heatsoak_delta_decimation.py", "powerduration_decimation.py")},
           "population": {k: len(v) for k, v in st.items()}, "strata": {}}
    escalate = []
    scl = native_scales(A[KEY])
    exempt = exempt_first_cell(dm)
    for r in res:
        if r["p"] == 0 and r["f"] > 1:
            nr = dict(zip(zip(nat["pf"]["prevFile"], nat["pf"]["nextFile"]), zip(nat["pf"]["arrivalPmC"], nat["pf"]["arrivalCoolantC"], nat["pf"]["arrivalOilC"])))
            for kk, vals in zip(zip(r["pf"]["prevFile"], r["pf"]["nextFile"]), zip(r["pf"]["arrivalPmC"], r["pf"]["arrivalCoolantC"], r["pf"]["arrivalOilC"])):
                if kk in nr and kk[1] in set(st["fast"] + st["slow"]) and kk[1] not in exempt["coolantOrOil"] and nr[kk][1:] != vals[1:]:
                    raise SystemExit("STOP: coolant / oil arrival value moved at phase 0 for a non-exempt drive %s" % (kk,))
                if kk in nr and nr[kk][0] != vals[0] and kk[1] in set(st["fast"] + st["slow"]):
                    raise SystemExit("STOP: pm_start moved at phase 0 for %s" % (kk,))
    nat_se, nat_hw = scl["mixedSe"], scl["bootScale"]
    for s in ("fast", "slow"):
        vs = {(f, p): get("%s_%d_%d" % (s, f, p)) for f, p in VARIANTS[s]}
        sset = set(st[s]); leaves = {}
        for k, v in nat["nums"].items():
            per = {fp: vs[fp]["nums"].get(k) for fp in vs}
            kd = kind_of(k)
            c = {"native": v, "kind": kd, "perVariant": {"%d,%d" % fp: per[fp] for fp in vs}, "b": _bracket(per, v)}
            chg = [per[fp] - v for fp in vs if isinstance(per[fp], (int, float))]
            c["signedMeanChange"] = float(np.mean(chg)) if chg else None
            if c["b"] is None or kd in ("supportOnly", "other", "fitTransform"):
                c["flag"] = None
            elif kd == "tau":
                c["flag"] = bool(c["b"] / abs(v) > 0.05) if abs(v) >= 1.0 else bool(c["b"] > 0.01)
            elif kd in ("r2", "interceptAbs"):
                c["flag"] = bool(c["b"] > 0.05)
            elif kd == "reVar":
                c["flag"] = bool(v and scl["reVarianceIdentified"] and c["b"] / abs(v) > 0.10)
            elif kd == "regCoef":
                term = next(t for t in COEF_TERMS if "|%s|" % t in k)
                ref = nat_se.get(term) if "mixed" in k else nat_hw.get(term)
                c["flag"] = bool(ref and c["b"] > 0.25 * ref)
                c["nativeScale"] = ref
            leaves[k] = c
            last = k.split("|")[-1]
            for fp in vs:
                x = per[fp]
                if kd == "tau" and last == "tau" and isinstance(x, (int, float)) and v and abs(x - v) / abs(v) > ESC_TAU_REL:
                    escalate.append({"stratum": s, "leaf": k, "variant": "%d,%d" % fp, "reason": "tau relative change > 10 %"})
                if kd == "regCoef" and isinstance(x, (int, float)) and v is not None and "estimate" in k:
                    term_ = next(t for t in COEF_TERMS if "|%s|" % t in k)
                    se = nat_se.get(term_) if "mixed" in k else nat_hw.get(term_)
                    if se and abs(v) > 2 * se and v * x < 0:
                        escalate.append({"stratum": s, "leaf": k, "variant": "%d,%d" % fp, "reason": "regression coefficient sign change with |native| > 2 se"})
        flips = {k: {"%d,%d" % fp: vs[fp]["strs"].get(k) for fp in vs} for k, v in nat["strs"].items() if any(vs[fp]["strs"].get(k) != v for fp in vs)}
        for k, v in flips.items():
            escalate.append({"stratum": s, "leaf": k, "reason": "status change (presence / convergence)", "variants": v})
        diag = {}
        for fp, r in vs.items():
            ns = dict(zip(zip(nat["pf"]["prevFile"], nat["pf"]["nextFile"]), nat["pf"]["followingTimeToFirstStartS"]))
            vv = dict(zip(zip(r["pf"]["prevFile"], r["pf"]["nextFile"]), r["pf"]["followingTimeToFirstStartS"]))
            sh = [vv[k] - ns[k] for k in vv if k in ns and ns[k] is not None and vv[k] is not None]
            undef_new = sum(1 for k in vv if k in ns and ns[k] is not None and vv[k] is None); def_new = sum(1 for k in vv if k in ns and ns[k] is None and vv[k] is not None)
            earlier = sum(1 for x in sh if x < 0); later = sum(1 for x in sh if x > 0)
            big = sum(1 for x in sh if abs(x) > ESC_START_S)
            if len(ns) and (undef_new + def_new) / len(ns) > ESC_START_SHARE:
                escalate.append({"stratum": s, "leaf": "followingTimeToFirstStartS", "variant": "%d,%d" % fp, "reason": "newly defined or undefined first-start pairs > 5 %"})
            if len(ns) and big / len(ns) > ESC_START_SHARE:
                escalate.append({"stratum": s, "leaf": "followingTimeToFirstStartS", "variant": "%d,%d" % fp, "reason": "first-start shift > 60 s for more than 5 % of pairs"})
            vpairs = set(vv)
            comp = {"bothInStratum": sum(1 for a_, b_ in vpairs if a_ in sset and b_ in sset), "mixed": sum(1 for a_, b_ in vpairs if (a_ in sset) != (b_ in sset)), "neither": sum(1 for a_, b_ in vpairs if a_ not in sset and b_ not in sset), "pairsLost": len(npairs - vpairs)}
            cross, turn = {}, {}
            for ch in CHANNELS:
                for kk, sn_ in nat["fit"][ch].items():
                    sv_ = r["fit"][ch].get(kk, "lost")
                    if sn_ != sv_:
                        cross["%s: %s -> %s" % (ch, sn_, sv_)] = cross.get("%s: %s -> %s" % (ch, sn_, sv_), 0) + 1
                nf = {k_ for k_, v_ in nat["fit"][ch].items() if v_ == "inFit"}; vf = {k_ for k_, v_ in r["fit"][ch].items() if v_ == "inFit"}
                turn[ch] = {"native": len(nf), "variant": len(vf), "entered": len(vf - nf), "left": len(nf - vf)}
                if nf and (len(vf - nf) + len(nf - vf)) / len(nf) > ESC_TURNOVER:
                    escalate.append({"stratum": s, "leaf": "fitSet|%s" % ch, "variant": "%d,%d" % fp, "reason": "fit-set gross turnover > 5 %"})
            diag["%d,%d" % fp] = {"pairComposition": comp, "firstStartShiftS": {"nPairsCompared": len(sh), "median": float(np.median(sh)) if sh else None, "p95": float(np.percentile(np.abs(sh), 95)) if sh else None, "max": float(np.max(np.abs(sh))) if sh else None, "earlier": earlier, "later": later, "over60s": big, "newlyUndefined": undef_new, "newlyDefined": def_new},
                                  "fitSet": turn, "thresholdCrossings": cross, "calls": r["calls"]}
        out["strata"][s] = {"nDrives": len(st[s]), "leaves": leaves, "statusFlips": flips, "diagnostics": diag, "flagged": [k for k, c in leaves.items() if c.get("flag")]}
    out["gates"] = gates; out["escalate"] = escalate; out["timing"] = {"seconds": round(time.time() - t0)}
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1, default=float)
    ok = gates["G1"]["passed"] and gates["G2a"]["passed"] and gates["consistencyWithM881Csv"]["passed"] and gates["controls"]["passed"] and gates["pairsOnlyShrink"]["passed"] and gates["fitSetReplica"]["passed"] and all(gates["additive"].values())
    print("wrote", out_path, json.dumps({"G1": gates["G1"]["passed"], "G2a": gates["G2a"]["passed"], "consistency": gates["consistencyWithM881Csv"]["passed"], "controls": gates["controls"]["passed"], "shrink": shrink_ok, "replica": gates["fitSetReplica"]["passed"], "nEscalate": len(escalate)}))
    return 0 if ok else 3


def leaf_from(res):
    out = {"_provenance": "GENERATED by tools/interdrive_carryover_decimation.py (M883, spec analyses/M883_spec.md). Do not hand-edit. A decimation resolution bracket on data already seen: the released trajectory, linked-table, decay and regression functions run on raw files and cached frames thinned for one cadence stratum; never applied to a displayed value, never a correction, never a cadence effect.",
           "wording": "decimation resolution bracket (thinned), partial bracket on logged coolant, oil and pack temperature and logged first-engine-start timing, descriptive: pair timestamps, the ambient field, the minimum excess and the thresholds are fixed; coolant and oil are logged at 1 C resolution, so a zero bracket is zero at the logged 1 C resolution, not invariance; tau and the regression coefficients are fitted, model-derived, single vehicle; intervals are not bracketed; the coolant single-exponential fit has a negative held-out R2: weakly determined",
           "definition": "b = max over f of the mean over phases of |S(native) - S(f, phase)|; fast f = 2, 3 (all phases), slow f = 2; the raw files and cached frames of one stratum are thinned (every column), all others stay native",
           "gates": res["gates"], "population": res["population"], "strata": {}, "escalate": res["escalate"],
           "basis": {"masterMd5": res["masterMd5"], "specSha256": res["specSha256"], "nativeLeafSha256": res["nativeLeafSha256"], "m881TrajCsvSha256": res["m881TrajCsvSha256"]},
           "provenance": {"masterMd5": res["masterMd5"], "specSha256": res["specSha256"], "scriptSha256": res["scriptSha256"], "timing": res["timing"]},
           "displayStatus": "not displayed in this milestone (a later step after a rendered-text check and a second blind audit)"}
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
