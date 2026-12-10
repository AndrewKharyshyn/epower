#!/usr/bin/env python3
"""M881 (analyses/M881_spec.md, N-11 family 7, first sub-milestone): decimation resolution bracket b for the displayed `heatSoakDelta` leaves (point estimates; intervals not bracketed).
The released tools/heatsoak_delta.py build_rows() and make_block() run UNCHANGED; the module name `open` of heatsoak_delta is shadowed (scoped, per worker process) by a function that returns, for the raw files of ONE
cadence stratum opened in "rb" mode, the bytes thinned at TEXT level (kept cells keep their original text; selection = tools/powerduration_decimation.thin_frame; all columns thinned together).
A PARTIAL bracket: pairing timestamps, the M751 classes and the cloud gap table are fixed companions. b = max over f of the mean over phases of |S(native) - S(f, phase)|; fast F={2,3}, slow F={2}.
Modes: --cadence OUT.json | --run OUT.json [--workers 4] | --splice OUT.json.  Every open() passes encoding="utf-8"."""
import builtins, concurrent.futures as cf, copy, hashlib, io, json, os, re, sys, tempfile, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import powerduration_decimation as PDD

SPEC = os.path.join(ROOT, "analyses", "M881_spec.md")
KEY, LEAF = "heatSoakDelta", "decimationBracket"
VARIANTS = {"fast": PDD.VARIANTS_FAST, "slow": PDD.VARIANTS_SLOW}
FLAG_C, ESC_C = 0.5, 1.0
SUPPORT_KEYS = ("n", "days", "pairs", "share", "pairsUsed", "pairsExcluded", "pairsChangedTotal", "pairsChangedVsPrimary", "pairsInBinWithBoth", "pairsExcludedNoAllSensorValue")
STAT_KEYS = ("median", "p25", "p75")
SKIP = ("ci95", "values", "label", "reading", "_provenance", "provenance", "definition", "limits", "interval", "resolution", "basis", "reconciliation", "primaryConvention", "setLabels", "specRev", "decimationBracket")


def flatten(blk):
    nums, strs = {}, {}
    def walk(o, p):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in SKIP:
                    continue
                walk(v, p + [str(k)])
        elif isinstance(o, list):
            if p and p[-1] == "bins":
                for b in o:
                    walk({k: v for k, v in b.items()}, p + ["bin%s" % b.get("gapLoH")])
            return
        elif isinstance(o, bool):
            strs["|".join(p)] = str(o)
        elif isinstance(o, (int, float)):
            nums["|".join(p)] = o
    def walk_bins(o, p):
        for b in o:
            walk({k: v for k, v in b.items() if k not in ("label",)}, p + ["bin%s" % b.get("gapLoH")])
    for k, v in blk.items():
        if k in SKIP:
            continue
        if k == "bins":
            walk_bins(v, ["bins"])
        elif k == "sensitivityAllSensors":
            for kk, vv in v.items():
                if kk == "bins":
                    walk_bins(vv, ["sens", "bins"])
                elif kk not in SKIP:
                    walk(vv, ["sens", kk])
        else:
            walk(v, [k])
    return nums, strs


def kind_of(path):
    last = path.split("|")[-1]
    if last in STAT_KEYS:
        return "temperature"
    return "supportOnly"


def thin_bytes(raw, f, p):
    """thin at the TEXT level: selection is thin_frame's (numeric parse); kept cells keep their original text; dropped cells are blanked; time untouched."""
    txt = pd.read_csv(io.BytesIO(raw), dtype=str, keep_default_na=False, low_memory=False)
    num = pd.read_csv(io.BytesIO(raw), low_memory=False)
    th = PDD.thin_frame(num, f, p)
    if "time" in num.columns and not th["time"].equals(num["time"]):
        raise SystemExit("STOP: thin_frame changed the time column")
    if len(th) != len(num):
        raise SystemExit("STOP: row count changed")
    for c in txt.columns:
        if c in PDD.GPS_COLS or c not in th.columns or c == "time":
            continue
        drop = (pd.to_numeric(num[c], errors="coerce").notna() & pd.to_numeric(th[c], errors="coerce").isna()).to_numpy()
        if drop.any():
            txt.loc[drop, c] = ""
    return txt.to_csv(index=False).encode("utf-8")


def _raw_paths(files):
    raw_dir = os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw")
    idx = {re.sub(r"[^0-9]", "", p): os.path.join(raw_dir, p) for p in os.listdir(raw_dir) if p.lower().endswith(".csv")}
    return {os.path.normcase(os.path.abspath(idx[re.sub(r"[^0-9]", "", fn)])): fn for fn in files if re.sub(r"[^0-9]", "", fn) in idx}


def grid_edges(raw):
    """diagnostic replica of the pack-mean grid of _battery_temp_traj (same gating, resample, ffill limit 3): (first valid second, last valid second, number of valid seconds, pm_start, pm_end)."""
    import compute_summary_arrays as C
    cols = pd.read_csv(io.BytesIO(raw), nrows=0).columns
    use = [c for c in C._T_SENS_RAW if c in cols]
    if not use or "time" not in cols:
        return None
    df = pd.read_csv(io.BytesIO(raw), usecols=["time"] + use, low_memory=False)
    g = pd.DataFrame({"t": C._ft(df["time"], mixed=True)})
    for c in use:
        v = pd.to_numeric(df[c], errors="coerce"); v[(v < -40) | (v > 80)] = np.nan; g[c] = v
    g = g.dropna(subset=["t"]).set_index("t")
    pm = g[use].resample("1s").mean().ffill(limit=3).mean(axis=1).dropna()
    if not len(pm):
        return None
    return (pm.index[0].value / 1e9, pm.index[-1].value / 1e9, int(len(pm)), int(round(pm.iloc[0])), int(round(pm.iloc[-1])), int(round(pm.max())))


def _variant(a):
    files, f, p, tag, force = a
    import heatsoak_delta as HD
    import compute_summary_arrays as C
    pmap = _raw_paths(files)
    ff = 1 if force else f
    real_open = builtins.open
    def fake_open(path, mode="r", *aa, **kk):
        if mode == "rb" and (force or (ff > 1 and os.path.normcase(os.path.abspath(str(path))) in pmap)) and str(path).lower().endswith(".csv") and os.path.normcase(os.path.abspath(str(path))) != os.path.normcase(os.path.abspath("drive_master.csv")):
            if force or os.path.normcase(os.path.abspath(str(path))) in pmap:
                with real_open(path, "rb") as fh:
                    tb = thin_bytes(fh.read(), ff, p)
                cap["hits"].setdefault(os.path.normcase(os.path.abspath(str(path))), set()).add(hashlib.sha256(tb).hexdigest())
                return io.BytesIO(tb)
        return real_open(path, mode, *aa, **kk)
    raw_dir_n = os.path.normcase(os.path.abspath(os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw")))
    def tripwire(path, mode="r", *aa, **kk):                    # any raw-path open from a module other than heatsoak_delta is counted (must be 0)
        try:
            if "b" in str(mode) and os.path.normcase(os.path.abspath(str(path))).startswith(raw_dir_n) and sys._getframe(1).f_globals.get("__name__") != "heatsoak_delta":
                cap["foreign"] += 1
        except Exception:
            pass
        return real_open(path, mode, *aa, **kk)
    import heatsoak_gap_sensitivity as H
    cap = {"hits": {}, "foreign": 0}
    orig_join = H.join_classes
    def join(*aa, **kk):
        r = orig_join(*aa, **kk); cap["pairs"] = r[0][["prev", "next", "gapH", "set"]].copy(); return r
    orig_traj = C._battery_temp_traj
    def traj(*aa, **kk):
        r = orig_traj(*aa, **kk); cap["traj"] = r; return r
    A = json.load(real_open("summary_arrays.json", encoding="utf-8"))
    t0 = time.time()
    HD.open = fake_open; C._battery_temp_traj = traj; H.join_classes = join; builtins.open = tripwire
    try:
        side = HD.build_rows()
    finally:
        del HD.open; C._battery_temp_traj = orig_traj; H.join_classes = orig_join; builtins.open = real_open
    if cap["foreign"]:
        raise SystemExit("STOP: %d raw-path opens bypassed the shadowed open (tripwire)" % cap["foreign"])
    if ff > 1 and not force:
        if any(len(v) != 1 for v in cap["hits"].values()):
            raise SystemExit("STOP: the three loader reads of a file did not hash equal")
        missing = set(pmap) - set(cap["hits"])
        if missing:
            raise SystemExit("STOP: %d stratum files were never read through the shadowed open" % len(missing))
    blk, miss = HD.make_block(side, A, full=False)
    nums, strs = flatten(blk)
    edges = {}
    if not force and f > 1:
        for path, fn in pmap.items():
            with real_open(path, "rb") as fh:
                raw = fh.read()
            edges[fn] = (grid_edges(raw), grid_edges(thin_bytes(raw, f, p)))
    side_cols = side[["gap_h", "t_end", "t_start", "t_end_all", "t_start_all", "cls_set", "day_idx"]].to_dict("list")
    return {"tag": tag, "f": f, "p": p, "nums": nums, "strs": strs, "miss": [list(map(str, m)) for m in miss], "nPairs": int(len(side)), "side": side_cols,
            "traj": {fn: dict(r) for fn, r in cap["traj"].items()}, "pairsList": [[a, b, float(g), s_] for a, b, g, s_ in zip(cap["pairs"]["prev"], cap["pairs"]["next"], cap["pairs"]["gapH"], cap["pairs"]["set"])], "nShadowHits": len(cap["hits"]),
            "edges": edges, "seconds": round(time.time() - t0)}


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
    return {"masterMd5": hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest(), "rawDir": h.hexdigest(), "sidecarSha256": hashlib.sha256(open("heatsoak_pair_delta.csv", "rb").read()).hexdigest()}


def cadence(out_path):
    """pre-registered mechanism check (spec section 5): native inter-sample interval of the four pack sensors per stratum and the share of retained-sample gaps beyond the 3 s carry-forward limit at f = 1, 2, 3."""
    import compute_summary_arrays as C
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    cr = pd.read_csv("cadence_regime.csv", keep_default_na=False)
    reg = {r["file"]: (r["regime"] or None) for r in cr.to_dict("records")}
    paths = _raw_paths(list(dm["file"])); inv = {v: k for k, v in paths.items()}
    acc = {}; spread_acc = {}
    for fn in dm["file"]:
        s = reg.get(fn) if reg.get(fn) in ("fast", "slow") else "unknown"
        pth = inv.get(fn)
        if not pth:
            continue
        cols = pd.read_csv(pth, nrows=0).columns
        use = [c for c in C._T_SENS_RAW if c in cols]
        if not use or "time" not in cols:
            continue
        df = pd.read_csv(pth, usecols=["time"] + use, low_memory=False)
        t = C._ft(df["time"], mixed=True)
        ts_all = t.to_numpy().astype("datetime64[ns]").astype("int64") / 1e9
        gg = pd.DataFrame({"t": t})
        for c in use:
            v_ = pd.to_numeric(df[c], errors="coerce"); v_[(v_ < -40) | (v_ > 80)] = np.nan; gg[c] = v_
        al = gg.dropna(subset=["t"]).set_index("t")[use].resample("1s").mean().ffill(limit=3)
        al = al[al.notna().any(axis=1)]
        if len(al):
            for edge, row in (("first", al.iloc[0]), ("last", al.iloc[-1])):
                vals = row.dropna().to_numpy(float)
                spread_acc.setdefault((s, edge), []).extend(list(np.abs(vals - vals.mean())))
        a = acc.setdefault(s, {1: [], 2: [], 3: []})
        for c in use:
            ok = pd.to_numeric(df[c], errors="coerce").notna().to_numpy() & t.notna().to_numpy()
            ts = ts_all[ok]
            for f in (1, 2, 3):
                for ph in range(f):
                    kept = ts[ph::f]
                    if len(kept) > 1:
                        a[f].append(np.diff(kept))
    spread = {"%s|%s" % k: {"n": len(v), "median": float(np.median(v)), "p95": float(np.percentile(v, 95)), "max": float(np.max(v))} for k, v in spread_acc.items() if v}
    out = {}
    for s, a in acc.items():
        for f, lst in a.items():
            g = np.concatenate(lst) if lst else np.array([])
            out.setdefault(s, {})["f%d" % f] = {"nGaps": int(len(g)), "medianS": float(np.median(g)) if len(g) else None, "p90S": float(np.percentile(g, 90)) if len(g) else None, "shareGapOver3s": float((g > 3.0).mean()) if len(g) else None}
    json.dump({"note": "inter-sample interval of kept samples of each pack sensor (all sensors and phases pooled); carry-forward limit 3 s; edgeSensorSpread = |sensor - row mean| at the native first / last valid grid second (C)", "strata": out, "edgeSensorSpread": spread}, open(out_path, "w", encoding="utf-8"), indent=1)
    print(json.dumps(out)); return 0


def run(out_path, workers=4):
    t0 = time.time()
    import heatsoak_delta as HD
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
    rows_ = []
    for r in res:
        for fn, rec in r["traj"].items():
            rows_.append({"file": fn, "variant": r["tag"], **rec})
    tv = pd.DataFrame(rows_).sort_values(["variant", "file"]).reset_index(drop=True)
    tv_path = os.path.join(ROOT, "analyses", "M881_traj_variants.csv")
    tv.to_csv(tv_path, index=False, lineterminator="\n", encoding="utf-8")
    tv_sha = hashlib.sha256(open(tv_path, "rb").read()).hexdigest()
    nat, w1 = get("native"), get("wrapped_1")
    sn, ss = flatten(A[KEY])
    miss = [k for k in sn if sn[k] != nat["nums"].get(k)] + [k for k in ss if ss[k] != nat["strs"].get(k)]
    stored = HD.load_sidecar()
    side_miss = []
    for c in ("gap_h", "t_end", "t_start", "t_end_all", "t_start_all", "day_idx"):
        if not np.array_equal(np.array(nat["side"][c], float), stored[c].to_numpy(float), equal_nan=True):
            side_miss.append(c)
    if list(nat["side"]["cls_set"]) != list(stored["cls_set"]):
        side_miss.append("cls_set")
    g1 = [k for k in nat["nums"] if nat["nums"][k] != w1["nums"].get(k)] + ([] if json.dumps(nat["traj"], sort_keys=True) == json.dumps(w1["traj"], sort_keys=True) else ["traj"])
    gates = {"G2a": {"passed": not miss and not side_miss, "leafMisses": miss[:8], "sidecarColumnMisses": side_miss, "nPairs": nat["nPairs"]},
             "G1": {"passed": not g1, "misses": g1[:6]}, "controls": {"passed": fp_before == fp_after, "before": fp_before, "after": fp_after},
             "cadenceRegimeSha256": hashlib.sha256(open("cadence_regime.csv", "rb").read()).hexdigest()}
    out = {"milestone": "M881", "block": "heatSoakDelta", "specSha256": hashlib.sha256(open(SPEC, "rb").read()).hexdigest(), "masterMd5": fp_after["masterMd5"], "sidecarSha256": fp_after["sidecarSha256"],
           "nativeLeafSha256": hashlib.sha256(json.dumps(nat["nums"], sort_keys=True).encode("utf-8")).hexdigest(), "trajVariants": {"file": "analyses/M881_traj_variants.csv", "sha256": tv_sha, "rows": int(len(tv))},
           "scriptSha256": {fn: hashlib.sha256(open(os.path.join(ROOT, "tools", fn), "rb").read()).hexdigest()[:16] for fn in ("heatsoak_delta_decimation.py", "powerduration_decimation.py", "heatsoak_delta.py")},
           "population": {k: len(v) for k, v in st.items()}, "strata": {}}
    escalate = []
    for s in ("fast", "slow"):
        vs = {(f, p): get("%s_%d_%d" % (s, f, p)) for f, p in VARIANTS[s]}
        sset = set(st[s])
        reach = {}
        for a, b, g_, s_ in nat["pairsList"]:
            if a in sset or b in sset:
                bi = next((i for i, (lo, hi) in enumerate(HD.BINS) if lo <= g_ < hi), None)
                for setk in HD.SETS:
                    if bool(HD.set_mask([s_], setk)[0]):
                        reach[(bi, setk)] = reach.get((bi, setk), 0) + 1
        ci_of = {}
        for bi_, b_ in enumerate(A[KEY]["bins"]):
            for setk, cell_ in b_["sets"].items():
                if cell_.get("ci95"):
                    ci_of["bins|bin%s|sets|%s|median" % (b_["gapLoH"], setk)] = cell_["ci95"]
        leaves = {}
        for k, v in nat["nums"].items():
            per = {fp: vs[fp]["nums"].get(k) for fp in vs}
            kd = kind_of(k)
            c = {"native": v, "kind": kd, "perVariant": {"%d,%d" % fp: per[fp] for fp in vs}, "b": _bracket(per, v)}
            chg = [per[fp] - v for fp in vs if isinstance(per[fp], (int, float))]
            c["signedMeanChange"] = float(np.mean(chg)) if chg else None
            c["flag"] = None if (c["b"] is None or kd != "temperature") else bool(c["b"] >= FLAG_C)
            mm = re.match(r"(?:sens\|)?bins\|bin([0-9.e+]+)\|sets\|([ABC])\|", k)
            if mm:
                lo_ = float(mm.group(1)); bi = next((i for i, (lo, hi) in enumerate(HD.BINS) if lo == lo_), None)
                c["pairsReached"] = reach.get((bi, mm.group(2)), 0)
                if not c["pairsReached"]:
                    c["notReached"] = True; c["b"] = None; c["flag"] = None
            if k in ci_of and v is not None:
                lo, hi = ci_of[k]
                c["thinnedOutsideNativeCi95"] = ["%d,%d" % fp for fp in vs if isinstance(per[fp], (int, float)) and not (lo <= per[fp] <= hi)]
            leaves[k] = c
            if kd == "temperature" and v is not None:
                cell_sup = nat["strs"].get(k.rsplit("|", 1)[0] + "|supported") == "True"
                for fp in vs:
                    x = per[fp]
                    if cell_sup and isinstance(x, (int, float)):
                        if abs(x - v) >= ESC_C:
                            escalate.append({"stratum": s, "leaf": k, "variant": "%d,%d" % fp, "reason": "supported cell median/quartile moves >= 1 C"})
                        if k.endswith("median") and abs(v) >= 1 and abs(x) >= 1 and x * v < 0:
                            escalate.append({"stratum": s, "leaf": k, "variant": "%d,%d" % fp, "reason": "supported median sign change"})
        flips = {k: {"%d,%d" % fp: vs[fp]["strs"].get(k) for fp in vs} for k, v in nat["strs"].items() if any(vs[fp]["strs"].get(k) != v for fp in vs)}
        for k, v in flips.items():
            if k.endswith("|supported"):
                escalate.append({"stratum": s, "leaf": k, "reason": "supported status change", "variants": v})
        diag = {}
        for fp, r in vs.items():
            hist = {"pm_start": {}, "pm_end": {}}; lost = []; shifts_f, shifts_l = [], []; mono_bad = []
            for fn in st[s]:
                a_, b_ = nat["traj"].get(fn), r["traj"].get(fn)
                if a_ and not b_:
                    lost.append(fn)
                elif a_ and b_:
                    for key in ("pm_start", "pm_end"):
                        if key in a_ and key in b_:
                            d_ = int(b_[key] - a_[key]); hist[key][str(max(-3, min(3, d_)))] = hist[key].get(str(max(-3, min(3, d_))), 0) + 1
            for fn, (en, et) in r["edges"].items():
                if en and et:
                    shifts_f.append(et[0] - en[0]); shifts_l.append(en[1] - et[1])
                    if et[2] > en[2] or et[0] < en[0] - 1e-9 or et[1] > en[1] + 1e-9:
                        mono_bad.append("direction:" + fn)
                    if en[3] != nat["traj"].get(fn, {}).get("pm_start") or en[4] != nat["traj"].get(fn, {}).get("pm_end") or en[5] != nat["traj"].get(fn, {}).get("pm_peak"):
                        mono_bad.append("replica:" + fn)
            if mono_bad:
                raise SystemExit("STOP: valid-second monotonicity or replica mismatch for %s" % mono_bad[:4])
            npairs = {(a, b) for a, b, _, _ in nat["pairsList"]}
            vpairs = {(a, b) for a, b, _, _ in r["pairsList"]}
            if vpairs - npairs:
                raise SystemExit("STOP: a new pair appeared under thinning: %s" % sorted(vpairs - npairs)[:3])
            comp = {"bothInStratum": sum(1 for a, b in vpairs if a in sset and b in sset), "mixed": sum(1 for a, b in vpairs if (a in sset) != (b in sset)), "neither": sum(1 for a, b in vpairs if a not in sset and b not in sset), "pairsLost": len(npairs - vpairs)}
            diag["%d,%d" % fp] = {"pairComposition": comp, "nShadowHits": r["nShadowHits"], "nPairs": r["nPairs"], "nPairsNative": nat["nPairs"], "identityMisses": r["miss"][:6], "lostDrives": lost[:12], "nLostDrives": len(lost),
                                  "endpointChangeHistogram": hist, "firstSecondShiftS": {"median": float(np.median(shifts_f)) if shifts_f else None, "p95": float(np.percentile(shifts_f, 95)) if shifts_f else None, "max": float(max(shifts_f)) if shifts_f else None},
                                  "lastSecondShiftS": {"median": float(np.median(shifts_l)) if shifts_l else None, "p95": float(np.percentile(shifts_l, 95)) if shifts_l else None, "max": float(max(shifts_l)) if shifts_l else None},
                                  "pairsDeltaChanged": int(sum(1 for i in range(min(len(nat["side"]["t_end"]), len(r["side"]["t_end"]))) if (r["side"]["t_start"][i] - r["side"]["t_end"][i]) != (nat["side"]["t_start"][i] - nat["side"]["t_end"][i]))) if r["nPairs"] == nat["nPairs"] else None}
        # pair composition (previous drive end / next drive start strata) from the native pair order
        side_files = None
        out["strata"][s] = {"nDrives": len(st[s]), "leaves": leaves, "statusFlips": flips, "diagnostics": diag, "flagged": [k for k, c in leaves.items() if c.get("flag")]}
    out["gates"] = gates; out["escalate"] = escalate; out["timing"] = {"seconds": round(time.time() - t0)}
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1, default=float)
    ok = gates["G1"]["passed"] and gates["G2a"]["passed"] and gates["controls"]["passed"]
    print("wrote", out_path, json.dumps({"G1": gates["G1"]["passed"], "G2a": gates["G2a"]["passed"], "controls": gates["controls"]["passed"], "nEscalate": len(escalate)}))
    return 0 if ok else 3


def leaf_from(res):
    out = {"_provenance": "GENERATED by tools/heatsoak_delta_decimation.py (M881, spec analyses/M881_spec.md). Do not hand-edit. A decimation resolution bracket on data already seen: the released heatsoak_delta build_rows and make_block run on raw files thinned for one cadence stratum; never applied to a displayed value, never a correction, never a cadence effect.",
           "wording": "decimation resolution bracket (thinned), partial: the pack temperatures at the drive ends only; pair timestamps, the M751 classes and the cloud gap table are fixed; pack temperature is logged at 1 C resolution and the deltas are integer degrees, so a zero bracket is zero at the logged 1 C resolution, not invariance; descriptive, estimated, not a battery-life statement",
           "definition": "b = max over f of the mean over phases of |S(native) - S(f, phase)|; fast f = 2, 3 (all phases), slow f = 2; the raw files of one stratum are thinned (every column), all others stay native; point estimates only (intervals not bracketed)",
           "gates": res["gates"], "population": res["population"], "strata": {}, "escalate": res["escalate"],
           "basis": {"masterMd5": res["masterMd5"], "sidecarSha256": res["sidecarSha256"], "specSha256": res["specSha256"], "nativeLeafSha256": res["nativeLeafSha256"], "registeredPairs": 785, "trajVariantsSha256": res["trajVariants"]["sha256"]},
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
    if not (g["G1"]["passed"] and g["G2a"]["passed"] and g["controls"]["passed"]):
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
