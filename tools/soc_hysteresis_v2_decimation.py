#!/usr/bin/env python3
"""M878 (analyses/M878_spec.md, N-11 family 4 block C): decimation resolution bracket b for the corpus tables of the FROZEN `socHysteresisV2` block (counts and rates only; no refit).
The released m119v2_model._corpus_tables(dm, raw_loader) runs UNCHANGED over dm.head(nDrivesCovered) with a raw-bytes loader that, for the files of one cadence stratum, parses the CSV, thins every non-GPS column
(tools/powerduration_decimation.thin_frame) and re-serialises it. b = max over f of the mean over phases of |S(native) - S(f, phase)|; fast F={2,3}, slow F={2}. A sensitivity on data already seen: never a correction.
Modes: --roundtrip | --run OUT.json [--workers 4] | --splice OUT.json.  Every open() passes encoding="utf-8"."""
import concurrent.futures as cf, copy, hashlib, io, json, os, re, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import powerduration_decimation as PDD

SPEC = os.path.join(ROOT, "analyses", "M878_spec.md")
KEY, LEAF = "socHysteresisV2", "decimationBracket"
VARIANTS = {"fast": PDD.VARIANTS_FAST, "slow": PDD.VARIANTS_SLOW}
RAW = os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw")
FLAG_PCT, FLAG_RATE_PP, ESCALATE_PCT = 0.01, 0.01, 0.05
PRED = ("soc", "speed", "tpack", "demand", "durationS")
AUDIT = ("nStartsRaw", "nAtGridOrigin", "nNoPriorConfirmedOff", "nAfterUnknownGap")


def _path(f):
    for x in (f, re.sub(r"^(\d{8}|\d{4}-\d{2}-\d{2})_", r"\1 ", f)):
        p = os.path.join(RAW, x)
        if os.path.exists(p):
            return p
    x = f[:4] + "-" + f[4:6] + "-" + f[6:8] + " " + f[9:11] + "-" + f[11:13] + "-" + f[13:15] + ".csv"
    return os.path.join(RAW, x)


def thin_bytes(raw, f, p):
    """thin at the TEXT level: the selection is thin_frame's (numeric parse), but kept cells keep their original text and dropped cells are blanked, so every kept value parses bit-for-bit as in the original file."""
    import m119v2_model as M
    head = pd.read_csv(io.BytesIO(raw), nrows=0)
    use = ["time"] + [c for c in M._NEEDED if c and c in set(head.columns)]
    txt = pd.read_csv(io.BytesIO(raw), usecols=use, dtype=str, keep_default_na=False, low_memory=False)
    num = pd.read_csv(io.BytesIO(raw), usecols=use, low_memory=False)
    th = PDD.thin_frame(num, f, p)
    for c in txt.columns:
        if c in PDD.GPS_COLS or c not in th.columns:
            continue
        if c == "time":
            if not th["time"].astype(str).equals(num["time"].astype(str)) and not th["time"].equals(num["time"]):
                raise SystemExit("STOP: thin_frame changed the time column")
            continue
        drop = (pd.to_numeric(num[c], errors="coerce").notna() & pd.to_numeric(th[c], errors="coerce").isna()).to_numpy()
        if drop.any():
            txt.loc[drop, c] = ""
    return txt.to_csv(index=False).encode("utf-8")


def make_loader(files, f, p, force=False):
    fs = set(files)
    def loader(fn):
        raw = open(_path(fn), "rb").read()
        if force:
            return thin_bytes(raw, 1, 0)                      # G1: the wrapper path itself, f = 1
        return thin_bytes(raw, f, p) if (f > 1 and fn in fs) else raw
    return loader


def leaves_of(S, T, cov, srcs, dg):
    o = {"nDrivesCovered": cov, "nStartAtRisk": int(len(S)), "nStartEvents": int(S["y"].sum()), "nStopAtRisk": int(len(T)), "nStopEvents": int(T["y"].sum())}
    o["startRatePct"] = round(100.0 * o["nStartEvents"] / o["nStartAtRisk"], 3) if o["nStartAtRisk"] else None
    o["stopRatePct"] = round(100.0 * o["nStopEvents"] / o["nStopAtRisk"], 3) if o["nStopAtRisk"] else None
    for k in AUDIT:
        o["audit|" + k] = int(dg[k])
    o["nExcludedFromTraining"] = int(dg["nNoPriorConfirmedOff"])
    for k, v in srcs.items():
        o["src|" + k] = int(v)
    o["nDays"] = int(S["day"].nunique())
    o["completeCase|start"] = int(S[[c for c in PRED if c in S.columns]].notna().all(axis=1).sum()); o["completeCase|stop"] = int(T[[c for c in PRED if c in T.columns]].notna().all(axis=1).sum())
    o["support|startDrivesWithEvent"] = int(S.loc[S["y"] == 1, "file"].nunique()); o["support|stopDrivesWithEvent"] = int(T.loc[T["y"] == 1, "file"].nunique())
    o["support|startDaysWithEvent"] = int(S.loc[S["y"] == 1, "day"].nunique()); o["support|stopDaysWithEvent"] = int(T.loc[T["y"] == 1, "day"].nunique())
    for nm, tb in (("start", S), ("stop", T)):
        for c in PRED:
            if c in tb.columns:
                o["median|%s|%s" % (nm, c)] = float(np.nanmedian(tb[c].to_numpy(float)))
    return o


def _variant(a):
    files, f, p, tag, n = a[:5]
    force = len(a) > 5 and a[5]
    import m119v2_model as M
    dm = pd.read_csv("drive_master.csv", low_memory=False).head(n)
    t0 = time.time()
    S, T, cov, srcs, dg = M._corpus_tables(dm, raw_loader=make_loader(files, f, p, force))
    pdr = {}
    for nm, tb in (("start", S), ("stop", T)):
        g = tb.groupby("file")["y"].sum()
        pdr[nm] = {k: int(v) for k, v in g.items()}
    return {"tag": tag, "f": f, "p": p, "leaves": leaves_of(S, T, cov, srcs, dg), "perDrive": pdr, "emptyDrives": int(n - cov), "seconds": round(time.time() - t0)}


def _bracket(per, native):
    byf = {}
    for (f, p), v in per.items():
        if isinstance(v, (int, float)) and isinstance(native, (int, float)):
            byf.setdefault(f, []).append(abs(native - v))
    return None if not byf else float(max(np.mean(x) for x in byf.values()))


def roundtrip(n_sample=20):
    """f = 1 bytes round trip (read_csv -> to_csv -> read_csv) of the needed columns, bit-for-bit, on a stratified sample of files."""
    import m119v2_model as M
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    rng = np.random.default_rng(42)
    idx = sorted(rng.choice(len(dm.head(606)), n_sample, replace=False))
    bad = []
    for i in idx:
        fn = dm["file"].iloc[i]
        raw = open(_path(fn), "rb").read()
        rt = thin_bytes(raw, 1, 0)
        head = pd.read_csv(io.BytesIO(raw), nrows=0)
        use = ["time"] + [c for c in M._NEEDED if c and c in set(head.columns)]
        a = pd.read_csv(io.BytesIO(raw), usecols=use, low_memory=False)
        b = pd.read_csv(io.BytesIO(rt), usecols=use, low_memory=False)
        try:
            pd.testing.assert_frame_equal(a, b, check_exact=True)
            # thinned (f = 2, p = 1): the parsed thinned bytes equal thin_frame of the parsed original, bit-for-bit, on the needed columns
            th = PDD.thin_frame(pd.read_csv(io.BytesIO(raw), low_memory=False), 2, 1)[use]
            tb = pd.read_csv(io.BytesIO(thin_bytes(raw, 2, 1)), usecols=use, low_memory=False)
            cols = sorted(th.columns); pd.testing.assert_frame_equal(th[cols].reset_index(drop=True), tb[cols], check_exact=True, check_dtype=False)
        except AssertionError as e:
            bad.append((fn, str(e)[:120]))
    return {"nChecked": len(idx), "bad": bad, "passed": not bad}


def run(out_path, workers=4):
    t0 = time.time()
    A = json.load(open("summary_arrays.json", encoding="utf-8"))[KEY]
    n = int(A["nDrivesCovered"])
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    cr = pd.read_csv("cadence_regime.csv", keep_default_na=False)
    reg = {r["file"]: (r["regime"] or None) for r in cr.to_dict("records")}
    sub = list(dm["file"].head(n))
    st = {"fast": [], "slow": [], "unknown": []}
    for fn in sub:
        st[reg.get(fn) if reg.get(fn) in ("fast", "slow") else "unknown"].append(fn)
    rt = roundtrip()
    if not rt["passed"]:
        raise SystemExit("STOP: bytes round trip not bit-exact: %s" % rt["bad"][:3])
    jobs = [([], 1, 0, "native", n), ([], 1, 0, "wrapped_1", n, True)] + [(st[s], f, p, "%s_%d_%d" % (s, f, p), n) for s in ("fast", "slow") for f, p in VARIANTS[s]]
    res = []
    with cf.ProcessPoolExecutor(max_workers=workers) as ex:
        for k, r in enumerate(ex.map(_variant, jobs, chunksize=1), 1):
            res.append(r); print(k, "of", len(jobs), round(time.time() - t0), "s", r["tag"], r["seconds"], flush=True)
    get = lambda tag: next(r for r in res if r["tag"] == tag)
    nat = get("native")["leaves"]
    stored = {"nDrivesCovered": A["nDrivesCovered"], "nStartAtRisk": A["nStartAtRisk"], "nStartEvents": A["nStartEvents"], "nStopAtRisk": A["nStopAtRisk"], "nStopEvents": A["nStopEvents"],
              "startRatePct": A["startRatePct"], "stopRatePct": A["stopRatePct"], "nExcludedFromTraining": A["startDetectorBoundaryAudit"]["nExcludedFromTraining"]}
    for k in AUDIT:
        stored["audit|" + k] = A["startDetectorBoundaryAudit"][k]
    for k, v in A["speedSources"].items():
        stored["src|" + k] = v
    stored["nDays"] = A["nDays"]
    miss = [k for k in stored if stored[k] != nat.get(k)]
    w1 = get("wrapped_1")
    g1_miss = [k for k in nat if nat[k] != w1["leaves"].get(k)] + (["perDrive"] if w1["perDrive"] != get("native")["perDrive"] else [])
    gates = {"G2a": {"passed": not miss, "nMisses": len(miss), "examples": [(k, stored[k], nat.get(k)) for k in miss[:5]]}, "roundTrip": rt,
             "G1": {"passed": not g1_miss, "misses": g1_miss[:8], "note": "a full f = 1 run through the WRAPPED loader (every file via thin_bytes) equals native on every leaf and on the per-drive start/stop event counts"},
             "cadenceRegimeSha256": hashlib.sha256(open("cadence_regime.csv", "rb").read()).hexdigest()}
    out = {"milestone": "M878", "block": "C (socHysteresisV2 corpus tables)", "specSha256": hashlib.sha256(open(SPEC, "rb").read()).hexdigest(), "masterMd5": hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest(),
           "scriptSha256": {fn: hashlib.sha256(open(os.path.join(ROOT, "tools", fn), "rb").read()).hexdigest()[:16] for fn in ("soc_hysteresis_v2_decimation.py", "powerduration_decimation.py")},
           "basisFiles": n, "population": {k: len(v) for k, v in st.items()}, "strata": {}}
    escalate = []
    for s in ("fast", "slow"):
        vs = {(f, p): get("%s_%d_%d" % (s, f, p)) for f, p in VARIANTS[s]}
        leaves = {}
        for k, v in nat.items():
            per = {fp: vs[fp]["leaves"].get(k) for fp in vs}
            c = {"native": v, "perVariant": {"%d,%d" % fp: per[fp] for fp in vs}, "b": _bracket(per, v)}
            chg = [per[fp] - v for fp in vs if isinstance(per[fp], (int, float))]
            c["signedMeanChange"] = float(np.mean(chg)) if chg else None
            if k.startswith("median|"):
                c["flag"] = None
            elif k.endswith("RatePct"):
                c["flag"] = bool(c["b"] is not None and c["b"] > FLAG_RATE_PP)
            else:
                c["flag"] = bool(c["b"] is not None and v and c["b"] / abs(v) > FLAG_PCT)
            leaves[k] = c
        for k in ("nStartEvents", "nStopEvents"):
            mx = max(abs(vs[fp]["leaves"][k] - nat[k]) / nat[k] for fp in vs)
            if mx > ESCALATE_PCT:
                escalate.append({"stratum": s, "leaf": k, "maxRelChange": mx})
        diag = {}
        for fp, r in vs.items():
            lost = gained = 0
            for nm in ("start", "stop"):
                a_, b_ = get("native")["perDrive"][nm], r["perDrive"][nm]
                for fn in set(a_) | set(b_):
                    d = b_.get(fn, 0) - a_.get(fn, 0)
                    lost += max(-d, 0); gained += max(d, 0)
            diag["%d,%d" % fp] = {"eventsLostNetPerDrive": lost, "eventsGainedNetPerDrive": gained, "drivesNotCovered": r["emptyDrives"],
                                  "residualRawStarts": r["leaves"]["audit|nStartsRaw"] - r["leaves"]["nStartEvents"] - r["leaves"]["nExcludedFromTraining"]}
        out["strata"][s] = {"nDrives": len(st[s]), "leaves": leaves, "diagnostics": diag, "flagged": [k for k, c in leaves.items() if c.get("flag")]}
    gates["coveredUnchanged"] = {s: all(vs_["emptyDrives"] == get("native")["emptyDrives"] for vs_ in res) for s in ("fast", "slow")}
    out["gates"] = gates; out["escalate"] = escalate; out["timing"] = {"seconds": round(time.time() - t0)}
    with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1, default=float)
    ok = gates["G1"]["passed"] and gates["G2a"]["passed"] and all(gates["coveredUnchanged"].values())
    print("wrote", out_path, json.dumps({"G2a": gates["G2a"]["passed"], "covered": gates["coveredUnchanged"], "escalate": escalate}))
    return 0 if ok else 3


def leaf_from(res):
    out = {"_provenance": "GENERATED by tools/soc_hysteresis_v2_decimation.py (M878, spec analyses/M878_spec.md). Do not hand-edit. A decimation resolution bracket on data already seen: the released corpus-table builder run on raw files thinned for one cadence stratum; never applied to a displayed value, never a correction, never a cadence effect.",
           "wording": "decimation resolution bracket (thinned), partial: the at-risk tables (counts and rates) only; the fitted model, ladder, cross-validation, partial dependence and surfaces are NOT bracketed (they need a refit, deferred by the owner); the size of a refit's change is not known",
           "definition": "b = max over f of the mean over phases of |S(native) - S(f, phase)|; fast f = 2, 3 (all phases), slow f = 2; the files of one stratum are thinned, all others stay native; basis: the first %d files of the master (the frozen block's corpus)" % res["basisFiles"],
           "gates": res["gates"], "population": res["population"], "strata": {}, "escalate": res["escalate"], "provenance": {"masterMd5": res["masterMd5"], "specSha256": res["specSha256"], "scriptSha256": res["scriptSha256"], "timing": res["timing"]},
           "displayStatus": "not displayed in this milestone (a later step after a rendered-text check)"}
    for s, v in res["strata"].items():
        L = {}
        for k, c in v["leaves"].items():
            c = dict(c)
            if c.get("b") is not None:
                c["b"] = round(c["b"], 6)
            L[k] = c
        out["strata"][s] = {"nDrives": v["nDrives"], "leaves": L, "diagnostics": v["diagnostics"], "flagged": v["flagged"]}
    return out


def splice(result_path):
    res = json.load(open(result_path, encoding="utf-8"))
    g = res["gates"]
    if not (g["G1"]["passed"] and g["G2a"]["passed"] and all(g["coveredUnchanged"].values()) and g["roundTrip"]["passed"]):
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


def cadence(out_path):
    """pre-registered mechanism check (spec section 8.5): native rpm inter-sample interval per stratum and the share of gaps > 3 s (the rpm carry-forward limit) at f = 1, 2, 3 (all phases)."""
    import m119v2_model as M
    A = json.load(open("summary_arrays.json", encoding="utf-8"))[KEY]
    dm = pd.read_csv("drive_master.csv", low_memory=False).head(int(A["nDrivesCovered"]))
    cr = pd.read_csv("cadence_regime.csv", keep_default_na=False)
    reg = {r["file"]: (r["regime"] or None) for r in cr.to_dict("records")}
    acc = {}
    for fn in dm["file"]:
        s = reg.get(fn) if reg.get(fn) in ("fast", "slow") else "unknown"
        raw = open(_path(fn), "rb").read()
        d = pd.read_csv(io.BytesIO(raw), usecols=["time", M.RPM_COL], low_memory=False)
        t = pd.to_timedelta(d["time"], errors="coerce"); t = t + pd.to_timedelta((t.diff().dt.total_seconds() < -43200).cumsum(), unit="D")
        ok = d[M.RPM_COL].notna().to_numpy() & t.notna().to_numpy()
        ts = t[ok].dt.total_seconds().to_numpy()
        a = acc.setdefault(s, {1: [], 2: [], 3: []})
        for f in (1, 2, 3):
            for ph in range(f):
                kept = ts[ph::f] if f > 1 else ts
                if len(kept) > 1:
                    a[f].append(np.diff(kept))
    out = {}
    for s, a in acc.items():
        out[s] = {}
        for f, lst in a.items():
            g = np.concatenate(lst) if lst else np.array([])
            out[s]["f%d" % f] = {"nGaps": int(len(g)), "medianS": float(np.median(g)) if len(g) else None, "p90S": float(np.percentile(g, 90)) if len(g) else None, "shareGapOver3s": float((g > 3.0).mean()) if len(g) else None}
    json.dump({"note": "rpm inter-sample interval of kept samples (all phases pooled); carry-forward limit rpm 3 s", "strata": out}, open(out_path, "w", encoding="utf-8"), indent=1)
    print(json.dumps(out))
    return 0


def main(argv):
    if "--cadence" in argv:
        return cadence(argv[argv.index("--cadence") + 1])
    if "--roundtrip" in argv:
        print(json.dumps(roundtrip())); return 0
    if "--splice" in argv:
        splice(argv[argv.index("--splice") + 1]); return 0
    if "--run" in argv:
        wk = int(argv[argv.index("--workers") + 1]) if "--workers" in argv else 4
        return run(argv[argv.index("--run") + 1], workers=wk)
    print(__doc__); return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
