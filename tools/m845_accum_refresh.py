#!/usr/bin/env python3
"""M845 (analyses/M845_spec.md Rev 2): arrays-only refresh of every _RawAccum / high-SoC-regen key whose definition contains the engine On/Off test, after the unification on rpm > 400.

Pattern (CLAUDE.md "additive splice"): NO run_pipeline(), NO compute_drive_summary_v6 CLI, drive_master.csv untouched (MD5 asserted before and after).
  K (control)   = released builders at the FORMER thresholds (stored engine-on gate 300, onset 300, engine-off proxy 300), same frames, same code;
  T (treatment) = the same builders at the unified threshold (defaults, tools/engine_on_rule.THRESHOLD_RPM = 400).
  S (stored)    = summary_arrays.json.
Known answer (control): for every key the control reproduces S, or the key is reported as provenance-drifted (then only the T-minus-K leaf deltas are spliced onto S, never the raw T value).
The M845 effect on a key = leaves where T differs from K. Only those leaves are spliced into S (leaf-level, structure-preserving); a leaf where S differs from K is a conflict and is reported, never overwritten.
Modes: --check (writes analyses/M845_accum_check.json, no payload write) | --splice (check + splice + the additive block `engineRpmUnification`).
Usage: PYTHONUTF8=1 XT_RAW_DIR=$PWD/raw python tools/m845_accum_refresh.py --check|--splice [--keys a,b]"""
import hashlib, json, os, sys, time, copy, datetime
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import pandas as pd
import compute_summary_arrays as C
import drive_raw_cache as drc

ARR = os.path.join(ROOT, "summary_arrays.json")
OUT = os.path.join(ROOT, "analyses", "M845_accum_check.json")
FORMER = 300.0


def md5(p):
    return hashlib.md5(open(p, "rb").read()).hexdigest()


def canon(o):
    return json.dumps(json.loads(json.dumps(o, default=float)), sort_keys=True, ensure_ascii=False)


def run_builders(dm, fl, thr):
    """thr = None: released defaults (unified rule); thr = 300: the former thresholds on the SAME code."""
    saved = (C.ENGINE_ONSET_RPM, C.ENGINE_OFF_PROXY_RPM, C._RawAccum.__init__.__defaults__)
    try:
        if thr is not None:
            C.ENGINE_ONSET_RPM = thr; C.ENGINE_OFF_PROXY_RPM = thr
            C._RawAccum.__init__.__defaults__ = (thr, None, None)
        out = dict(C.category_B(dm, None, frame_loader=fl))
        hsr = C._high_soc_regen(dm, frame_loader=fl)
        out["highSocRegen"] = hsr
        if hsr:
            hrc = C._high_soc_regen_covariates(dm, frame_loader=fl)
            if hrc is not None:
                hsr.update(hrc)
        return json.loads(json.dumps(out, default=float))
    finally:
        C.ENGINE_ONSET_RPM, C.ENGINE_OFF_PROXY_RPM, C._RawAccum.__init__.__defaults__ = saved


def leaf_delta(S, K, T, path, conflicts, changes):
    """Apply onto S the leaves where T differs from K. Returns the new S node."""
    if canon(T) == canon(K):
        return S
    if isinstance(T, dict) and isinstance(K, dict) and isinstance(S, dict) and set(T) == set(K) and set(S) >= set(K):
        out = dict(S)
        for k in T:
            out[k] = leaf_delta(S[k], K[k], T[k], f"{path}/{k}", conflicts, changes)
        return out
    if isinstance(T, list) and isinstance(K, list) and isinstance(S, list) and len(T) == len(K) == len(S):
        return [leaf_delta(s, k, t, f"{path}[{i}]", conflicts, changes) for i, (s, k, t) in enumerate(zip(S, K, T))]
    if canon(S) == canon(K):
        changes.append(path)
        return T
    conflicts.append(path)
    return S


FORMER_KEYS = ("engineOnDuration", "engineOnBySpeed", "turboByRpm", "turboBySpeedCtx", "hvcTurboActivity")


def former300():
    """After the splice: write engineRpmUnification.former300 = the five stored engine-on blocks at the FORMER gate (rpm > 300), from the control builders, as the labelled legacy values (spec O2: replaced, never mixed)."""
    md5_before = md5("drive_master.csv")
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    saved = (C.ENGINE_ONSET_RPM, C.ENGINE_OFF_PROXY_RPM, C._RawAccum.__init__.__defaults__)
    try:
        C.ENGINE_ONSET_RPM = FORMER; C.ENGINE_OFF_PROXY_RPM = FORMER; C._RawAccum.__init__.__defaults__ = (FORMER, None, None)
        K = json.loads(json.dumps(C.category_B(dm, None, frame_loader=drc.make_frame_loader()), default=float))
    finally:
        C.ENGINE_ONSET_RPM, C.ENGINE_OFF_PROXY_RPM, C._RawAccum.__init__.__defaults__ = saved
    S = json.load(open(ARR, encoding="utf-8"))
    S["engineRpmUnification"]["former300"] = {"label": "FORMER stored engine-on gate (rpm > 300), labelled legacy values, never mixed with the unified blocks; from the control builders of tools/m845_accum_refresh.py", **{k: K[k] for k in FORMER_KEYS}}
    S["engineRpmUnification"]["rpmDistributionNote"] = "the stored occupancy histogram keeps its bin edges (bin 0 = below 300 rpm); only the engine-on blocks moved to rpm > 400"
    assert md5("drive_master.csv") == md5_before
    with open(ARR, "w", encoding="utf-8", newline="\n") as f:
        json.dump(S, f, ensure_ascii=False, indent=1)
    print("former300 written for", FORMER_KEYS)


def main():
    if "--former300" in sys.argv:
        return former300()
    mode = "--splice" if "--splice" in sys.argv else "--check"
    only = None
    if "--keys" in sys.argv:
        only = set(sys.argv[sys.argv.index("--keys") + 1].split(","))
    md5_before = md5("drive_master.csv")
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    fl = drc.make_frame_loader()
    t0 = time.time()
    K = run_builders(dm, fl, FORMER)
    t1 = time.time()
    T = run_builders(dm, fl, None)
    t2 = time.time()
    S = json.load(open(ARR, encoding="utf-8"))
    rep = {"milestone": "M845", "mode": mode, "masterMd5": md5_before, "nDrives": int(len(dm)), "seconds": {"control": round(t1 - t0, 1), "treatment": round(t2 - t1, 1)},
           "controlVsStored": {}, "effect": {}, "conflicts": [], "changedLeaves": 0}
    keys = sorted(set(K) | set(T))
    for k in keys:
        if only and k not in only:
            continue
        rep["controlVsStored"][k] = "identical" if (k in S and canon(S[k]) == canon(K.get(k))) else ("missing in stored" if k not in S else "provenance-drift")
        rep["effect"][k] = "changed" if canon(K.get(k)) != canon(T.get(k)) else "unchanged"
    changed = [k for k, v in rep["effect"].items() if v == "changed"]
    new = copy.deepcopy(S)
    leaves, conflicts = {}, []
    for k in changed:
        ch = []
        new[k] = leaf_delta(S[k], K[k], T[k], "/" + k, conflicts, ch)
        leaves[k] = ch
    rep["changedKeys"] = changed
    rep["changedLeavesByKey"] = {k: len(v) for k, v in leaves.items()}
    rep["changedLeaves"] = int(sum(len(v) for v in leaves.values()))
    rep["conflicts"] = conflicts
    rep["sampleLeaves"] = {k: v[:12] for k, v in leaves.items()}
    # isolation: every key other than the changed ones is byte-identical in the spliced tree
    rep["isolation"] = {"otherKeysIdentical": all(canon(new[k]) == canon(S[k]) for k in S if k not in changed)}
    assert md5("drive_master.csv") == md5_before, "drive_master.csv changed"
    json.dump(rep, open(OUT, "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False, default=float)
    print(json.dumps({k: rep[k] for k in ("masterMd5", "nDrives", "seconds", "changedKeys", "changedLeavesByKey", "conflicts", "isolation")}, indent=1, default=float))
    print("controlVsStored:", {k: v for k, v in rep["controlVsStored"].items() if v != "identical"})
    if mode == "--check":
        return
    if conflicts:
        print("STOP: conflicts (a leaf where the stored value differs from the control)"); sys.exit(2)
    new["engineRpmUnification"] = {"_provenance": "GENERATED by tools/m845_accum_refresh.py (M845). Do not hand-edit.", "thresholdRpm": 400, "formerThresholdRpm": 300,
                                    "method": "control (former thresholds) and treatment (unified rule) built with the same released builders on the same frames; only the leaves where the treatment differs from the control were spliced",
                                    "masterMd5": md5_before, "nDrives": int(len(dm)), "changedKeys": changed, "changedLeavesByKey": rep["changedLeavesByKey"],
                                    "controlVsStored": {k: v for k, v in rep["controlVsStored"].items()}, "generatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat()}
    with open(ARR, "w", encoding="utf-8", newline="\n") as f:
        json.dump(new, f, ensure_ascii=False, indent=1)
    print("spliced", len(changed), "keys,", rep["changedLeaves"], "leaves")


if __name__ == "__main__":
    main()
