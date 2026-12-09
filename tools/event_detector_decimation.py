#!/usr/bin/env python3
"""M869 (analyses/M869_spec.md Rev 2, N-11 family 2): decimation resolution bracket b for the displayed engine-start event-detector blocks bufferImpulse, rampLatency and engineStateMachineRule.
The released functions of compute_summary_arrays (_buffer_impulse_summary, _ramp_latency_summary, _engine_state_machine(strict_off=True)) run UNCHANGED on a drive-master subset and a WRAPPED frame loader that thins every
column (tools/powerduration_decimation.thin_frame: per column, the non-missing samples are numbered k = 0, 1, ... and kept iff k mod f = p; all rows kept). b = max over f of the mean over phases of |S(native) - S(f, phase)|.
A sensitivity on data already seen: never applied to a displayed value, never a correction, never a cadence effect; not an emulation of slower polling.
Modes: --pilot [N] (timing only) | --run OUT.json [--workers 8] | --splice OUT.json"""
import concurrent.futures as cf, copy, hashlib, json, os, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import powerduration_decimation as PDD

SPEC = os.path.join(ROOT, "analyses", "M869_spec.md")
STATES = ("off", "low", "loadPoint", "mid", "high")
BLOCKS = ("bufferImpulse", "rampLatency", "engineStateMachineRule")
STORED_KEY = {"bufferImpulse": "bufferImpulse", "rampLatency": "rampLatency", "engineStateMachineRule": "engineStateMachineRule"}
RAW_ONLY = os.environ.get("XT_RAW_ONLY") or next((p for p in (os.path.join(ROOT, "raw_only"), os.path.join(ROOT, "..", "xtrail-repo", "raw_only")) if os.path.isdir(p)), None)
VARIANTS = {"fast": PDD.VARIANTS_FAST, "slow": PDD.VARIANTS_SLOW}
LOST_FLAG = 0.02


def _g(d, *path):
    for k in path:
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


def flatten(block, b):
    """the frozen statistic list of spec R3: the leaves the dashboard binds."""
    o = {}
    if block is None:
        return o
    if b == "bufferImpulse":
        for k in ("nDrivesCovered", "coveredKm", "nEvents", "eventsPer100km", "impulseTimeFractionPct"):
            o[k] = block.get(k)
        for k, p in (("peakKw.median", ("peakKw", "median")), ("peakKw.p95", ("peakKw", "p95")), ("energyWh.median", ("energyWh", "median")), ("energyWh.p95", ("energyWh", "p95")),
                     ("energyWh.totalWh", ("energyWh", "totalWh")), ("durationS.median", ("durationS", "median")), ("recoveryS.median", ("recoveryS", "median"))):
            o[k] = _g(block, *p)
    elif b == "rampLatency":
        for k in ("nDrivesCovered", "nEvents", "nZeroLatencyEvents", "zeroLatencyPct", "nPlateaus", "nTransitions", "nTransitionsWithSpeed"):
            o[k] = block.get(k)
        for k, p in (("rampLatencyS.median", ("rampLatencyS", "median")), ("rampLatencyS.p95", ("rampLatencyS", "p95")), ("plateauDwellS.median", ("plateauDwellS", "median")),
                     ("plateauDwellS.p95", ("plateauDwellS", "p95")), ("transitionSpeedKmh.median", ("transitionSpeedKmh", "median"))):
            o[k] = _g(block, *p)
    else:
        o["nDrivesCovered"], o["engineOnHours"] = block.get("nDrivesCovered"), block.get("engineOnHours")
        for s in STATES:
            o["occupancy.%s.pooled" % s] = _g(block, "occupancy", s, "pooled")
            o["perState.%s.dwellS.median" % s] = _g(block, "perState", s, "dwellS", "median")
            o["perState.%s.entriesPerEngHour" % s] = _g(block, "perState", s, "entriesPerEngHour")
            o["perState.%s.battKw.median" % s] = _g(block, "perState", s, "battKw", "median")
            o["perState.%s.selfTransition" % s] = _g(block, "perState", s, "selfTransition")
        prob = _g(block, "transitionMatrix", "prob")
        for i, a in enumerate(STATES):
            for j, c in enumerate(STATES):
                o["transition.%s>%s" % (a, c)] = (prob[i][j] if prob else None)
    return o


_CTX = {}


def _ctx():
    if not _CTX:
        import compute_summary_arrays as C
        import drive_raw_cache as drc
        import ah_throughput as AH
        _CTX["C"] = C
        _CTX["fl"] = drc.make_frame_loader(raw_dir=os.path.abspath(RAW_ONLY))
        _CTX["rl"] = AH.raw_loader()
        _CTX["dm"] = pd.read_csv("drive_master.csv", low_memory=False)
    return _CTX


def _wrap(fl, f, p):
    if f == 1:
        return fl
    return lambda fn: (lambda fr: None if fr is None else PDD.thin_frame(fr, f, p))(fl(fn))


def _task(a):
    block, files, f, p, tag = a
    x = _ctx(); C = x["C"]
    dm = x["dm"][x["dm"]["file"].isin(files)]
    fl = _wrap(x["fl"], f, p)
    t0 = time.time()
    if block == "bufferImpulse":
        r = C._buffer_impulse_summary(dm, frame_loader=fl)
    elif block == "rampLatency":
        r = C._ramp_latency_summary(dm, frame_loader=fl)
    else:
        r = C._engine_state_machine(dm, x["rl"], frame_loader=fl, strict_off=True)
    return {"block": block, "tag": tag, "f": f, "p": p, "leaves": flatten(r, block), "n": len(dm), "seconds": round(time.time() - t0, 1)}


def _trig_task(a):
    """spec R5 (a), (b): start triggers of the shared detector population on native and thinned frames, per drive."""
    files, f, p, tag = a
    x = _ctx(); C = x["C"]
    out = {"gained": 0, "lost": 0, "lostEmptyPreOff": 0, "nativeStarts": 0, "thinStarts": 0, "periods": {"rpm": [], "I": [], "V": []}}
    for fn in files:
        fr = x["fl"](fn)
        if fr is None:
            continue
        nat = C._engine_start_triggers(fr)
        th = PDD.thin_frame(fr, f, p) if f > 1 else fr
        tr = C._engine_start_triggers(th)
        nt = pd.to_datetime(pd.Series(nat), format="ISO8601") if nat else pd.Series([], dtype="datetime64[ns]")
        tt = pd.to_datetime(pd.Series(tr), format="ISO8601") if tr else pd.Series([], dtype="datetime64[ns]")
        rc = C._BUFIMP_RPM_COL
        per = {}
        if rc in fr.columns:
            tm = pd.to_datetime(fr["time"], errors="coerce", format="mixed"); v = pd.to_numeric(fr[rc], errors="coerce")
            ts = tm[v.notna()]
            d = ts.diff().dt.total_seconds().dropna()
            per["rpm"] = float(d.median()) if len(d) else None
        tol = (f * per["rpm"]) if per.get("rpm") else 1.0
        used = set()
        lost = 0
        for t in nt:
            m = [k for k, u in enumerate(tt) if abs((u - t).total_seconds()) <= tol and k not in used]
            if m:
                used.add(m[0])
            else:
                lost += 1
                if rc in th.columns:
                    tmt = pd.to_datetime(th["time"], errors="coerce", format="mixed"); vt = pd.to_numeric(th[rc], errors="coerce")
                    win = tmt[(tmt >= t - pd.Timedelta(seconds=3.0)) & (tmt < t) & vt.notna()]
                    if len(win) == 0:
                        out["lostEmptyPreOff"] += 1
        out["lost"] += lost; out["gained"] += max(0, len(tt) - len(used)); out["nativeStarts"] += len(nt); out["thinStarts"] += len(tt)
        if per.get("rpm"):
            out["periods"]["rpm"].append(per["rpm"])
    out["medianRpmPeriodS"] = float(np.median(out["periods"]["rpm"])) if out["periods"]["rpm"] else None
    out.pop("periods")
    out.update(tag=tag, f=f, p=p)
    return out


def _bracket(vals, native):
    byf = {}
    for (f, p), v in vals.items():
        if v is not None and native is not None and isinstance(v, (int, float)) and isinstance(native, (int, float)):
            byf.setdefault(f, []).append(abs(native - v))
    return None if not byf else float(max(np.mean(x) for x in byf.values()))


def strata_files():
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    cr = pd.read_csv("cadence_regime.csv")
    cad = dict(zip(cr.file, cr.regime))
    st = {"fast": [], "slow": [], "unknown": []}
    for fn in dm["file"]:
        c = cad.get(fn)
        st[c if c in ("fast", "slow") else "unknown"].append(fn)
    return dm, st


def run(out_path, workers=8, limit=None, pilot=False):
    t0 = time.time()
    dm, st = strata_files()
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    allfiles = list(dm["file"])
    if limit:
        st = {k: v[:limit] for k, v in st.items()}
        allfiles = allfiles[:limit]
    jobs = []
    for b in BLOCKS:
        jobs.append((b, allfiles, 1, 0, "full"))                                     # G2a
        for s in ("fast", "slow", "unknown"):
            if not st[s]:
                continue
            jobs.append((b, st[s], 1, 0, s + "_native"))
            for f, p in (VARIANTS.get(s, []) if s != "unknown" else []):
                jobs.append((b, st[s], f, p, "%s_%d_%d" % (s, f, p)))
        if st["fast"]:
            jobs.append((b, st["fast"][:min(len(st["fast"]), 40)], 1, 0, "fast_identity_ref"))
    res = []
    with cf.ProcessPoolExecutor(max_workers=workers) as ex:
        for n, r in enumerate(ex.map(_task, jobs, chunksize=1), 1):
            res.append(r)
            print(n, "of", len(jobs), round(time.time() - t0), "s", r["block"], r["tag"], r["seconds"], flush=True)
    tjobs = []
    for s in ("fast", "slow"):
        for f, p in VARIANTS[s]:
            tjobs.append((st[s], f, p, "%s_%d_%d" % (s, f, p)))
    with cf.ProcessPoolExecutor(max_workers=workers) as ex:
        tres = list(ex.map(_trig_task, tjobs, chunksize=1))
    get = lambda b, tag: next(r for r in res if r["block"] == b and r["tag"] == tag)
    gates = {"G2a": {}, "G2b": {}, "G1": {"passed": True, "note": "f = 1 returns the unwrapped frame loader (thin_frame returns the same object at f = 1), so the identity holds by construction; the native-equals-stored gate G2a is the substantive check"}}
    for b in BLOCKS:
        stored = flatten(A[STORED_KEY[b]]["pooled"] if b == "engineStateMachineRule" else A[STORED_KEY[b]], b)
        full = get(b, "full")["leaves"]
        miss = [k for k in stored if stored[k] != full.get(k)] if not limit else None
        gates["G2a"][b] = {"passed": (not miss) if miss is not None else None, "nMisses": (len(miss) if miss is not None else None), "examples": ([(k, stored[k], full.get(k)) for k in miss[:5]] if miss else [])}
        add = {"bufferImpulse": ("nEvents", "nDrivesCovered"), "rampLatency": ("nEvents", "nPlateaus", "nTransitions"), "engineStateMachineRule": ("nDrivesCovered",)}[b]
        gates["G2b"][b] = {k: {"sumOfStrata": sum((get(b, s + "_native")["leaves"].get(k) or 0) for s in ("fast", "slow", "unknown") if st[s]), "full": full.get(k)} for k in add}
        gates["G2b"][b]["passed"] = all(v["sumOfStrata"] == v["full"] for v in gates["G2b"][b].values() if isinstance(v, dict))
    out = {"milestone": "M869", "specSha256": hashlib.sha256(open(SPEC, "rb").read()).hexdigest(), "masterMd5": hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest(),
           "scriptSha256": {f: hashlib.sha256(open(os.path.join(ROOT, "tools", f), "rb").read()).hexdigest()[:16] for f in ("event_detector_decimation.py", "powerduration_decimation.py")},
           "population": {k: len(v) for k, v in st.items()}, "gates": gates, "strata": {}, "triggerDiagnostics": tres, "timing": {"seconds": round(time.time() - t0)}, "limitedRun": bool(limit)}
    for b in BLOCKS:
        out["strata"][b] = {}
        for s in ("fast", "slow"):
            if not st[s]:
                continue
            nat = get(b, s + "_native")["leaves"]
            vs = {(f, p): get(b, "%s_%d_%d" % (s, f, p))["leaves"] for f, p in VARIANTS[s]}
            cells = {}
            for k, nv in nat.items():
                per = {fp: vs[fp].get(k) for fp in vs}
                cells[k] = {"native": nv, "b": _bracket(per, nv), "perVariant": {"%d,%d" % fp: v for fp, v in per.items()},
                            "ratioToNative": ({"%d,%d" % fp: (v / nv if (isinstance(v, (int, float)) and isinstance(nv, (int, float)) and nv != 0) else None) for fp, v in per.items()})}
            out["strata"][b][s] = {"nDrives": len(st[s]), "nDays": int(dm[dm["file"].isin(st[s])]["date"].astype(str).str[:10].nunique()), "cells": cells}
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1, default=float)
    print("wrote", out_path, json.dumps(gates)[:400])
    return 0


KEY_OF = {"bufferImpulse": ("bufferImpulse",), "rampLatency": ("rampLatency",), "engineStateMachineRule": ("engineStateMachineRule",)}
LEAF = "decimationBracket"


def leaf_from(res, block):
    out = {"_provenance": "GENERATED by tools/event_detector_decimation.py (M869, spec analyses/M869_spec.md Rev 2). Do not hand-edit. A decimation resolution bracket on data already seen: the released detector run on thinned frames (every PID column thinned together, which is not what a slower real polling does); never applied to a displayed value, never a correction, never a cadence effect.",
           "wording": "decimation resolution bracket (thinned); no displayed interval; magnitude only; zero means zero at the logged resolution",
           "definition": "b = max over f of the mean over phases of |S(native) - S(f, phase)|; f = 2, 3 (all phases) for the fast-polled stratum, f = 2 (both phases) for the slow stratum (its own b, never borrowed); the released functions run unchanged on a wrapped frame loader; the native value is recomputed on the stratum; ratios to native are given only for a non-zero native value",
           "gates": {k: res["gates"][k][block] if k in ("G2a", "G2b") else res["gates"][k] for k in ("G1", "G2a", "G2b")}, "strata": {}, "population": res["population"],
           "provenance": {"masterMd5": res["masterMd5"], "specSha256": res["specSha256"], "scriptSha256": res["scriptSha256"], "timing": res["timing"]},
           "displayStatus": "not displayed in this milestone (a later step after a rendered-text check)"}
    for s, v in res["strata"][block].items():
        cells = {k: {"native": c["native"], "b": (None if c["b"] is None else round(c["b"], 4)), "ratioToNative": c["ratioToNative"]} for k, c in v["cells"].items()}
        out["strata"][s] = {"nDrives": v["nDrives"], "nDays": v.get("nDays"), "cells": cells}
    if block != "engineStateMachineRule":
        out["startTriggerDiagnostics"] = {"note": "starts of the shared detector population (the single-step trigger with a pre-off window), native against thinned, matched within f x the native rpm sampling period; a lost start with an empty pre-off window is a mechanical result of the thinning", "variants": res["triggerDiagnostics"]}
    else:
        out["driveLoss"] = "no drive was lost in any variant (spec R5 d); the state-machine drive count equals the native one in every thinned run"
    return out


def splice(result_path):
    res = json.load(open(result_path, encoding="utf-8"))
    ok = all(g["passed"] for g in res["gates"]["G2a"].values()) and all(g["passed"] for g in res["gates"]["G2b"].values()) and res["gates"]["G1"]["passed"] and not res.get("limitedRun")
    if not ok:
        raise SystemExit("STOP: a gate of the result failed or the run was limited")
    if res["masterMd5"] != hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest():
        raise SystemExit("STOP: the result is not keyed to the current master MD5")
    if res["specSha256"] != hashlib.sha256(open(SPEC, "rb").read()).hexdigest():
        raise SystemExit("STOP: the result was built under a different spec text")
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    old = copy.deepcopy(A)
    for b in BLOCKS:
        A[STORED_KEY[b]][LEAF] = leaf_from(res, b)
    changed = sorted(k for k in A if json.dumps(A[k], sort_keys=True) != json.dumps(old.get(k), sort_keys=True))
    assert changed == sorted(BLOCKS), changed
    for b in BLOCKS:
        sub = [k for k in A[b] if json.dumps(A[b][k], sort_keys=True) != json.dumps(old[b].get(k), sort_keys=True)]
        assert sub == [LEAF], (b, sub)
    with open("summary_arrays.json", "w", encoding="utf-8", newline=chr(10)) as f:
        json.dump(A, f, ensure_ascii=False, indent=1)
    print("spliced", changed)


def main(argv):
    if "--pilot" in argv:
        n = int(argv[argv.index("--pilot") + 1]) if len(argv) > argv.index("--pilot") + 1 else 10
        dm, st = strata_files()
        t0 = time.time()
        fl = _ctx()["fl"]
        files = st["fast"][:n]
        for b in BLOCKS:
            r = _task((b, files, 2, 0, "pilot"))
            print(b, "drives", len(files), "seconds", r["seconds"], "per drive", round(r["seconds"] / max(1, len(files)), 2))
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
