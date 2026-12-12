#!/usr/bin/env python3
"""M897 (spec analyses/M897_spec.md Rev 2): main-session reference chain for the soak-decay interval audit (NOT auditor code).

The trajectories come from analyses/M881_traj_variants.csv (rows native and the four audited variants; the M882 / M883 gates proved them equal to the released thinned seam). The released
compute_summary_arrays._heat_soak_carryover, _linked_adjacent_drive_table and _carryover_thermal_decay run UNCHANGED on them (the held-out fit-quality call is replaced by a stub: fitQuality is OUT).
A tool-side wrapper around soak_tau.interval_from_slopes exports the unrounded slope percentiles (lo, hi) per method and gap-split stratum; soak_tau.CAPTURE exports the fit-set pair tables.

  python tools/m897_reference.py --run all [--workers 5]      writes audit/tmp/m897_ref_<run>.json and analyses/M897_reference.json
  python tools/m897_reference.py --control                    R0: the native reference equals the stored blocks (writes analyses/M897_control.json)
"""
import hashlib
import json
import multiprocessing as mp
import os
import sys
import time
import types

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

RUNS = {"native": "native", "A_fast_3_2": "fast_3_2", "B_fast_2_1": "fast_2_1", "C_slow_2_1": "slow_2_1", "D_fast_2_0": "fast_2_0"}
CSV = "analyses/M881_traj_variants.csv"
EXCLUDE = {"fitQuality", "soakFitQuality", "parkingAmbientSensitivity", "publishedRule"}   # OUT by name (spec section 1 / 6)
OUT_DIR = os.path.join("audit", "tmp")


def _sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _md5(path):
    with open(path, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def _clean(o):
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, float) and not np.isfinite(o):
        return None
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, np.ndarray):
        return _clean(o.tolist())
    return o


def traj_from_csv(variant):
    """trajectory dict of one CSV variant; every NaN field omitted (the released code tests key presence), values as ints."""
    tv = pd.read_csv(CSV, encoding="utf-8")
    tv = tv[tv["variant"] == variant]
    out = {}
    for r in tv.to_dict("records"):
        rec = {k: int(v) for k, v in r.items() if k not in ("file", "variant") and v == v}
        if rec:
            out[r["file"]] = rec
    return out


def run_one(name):
    import compute_summary_arrays as C
    st = C._soak_tau_mod()
    C._soak_fitq_mod = lambda: types.SimpleNamespace(fit_quality=lambda *a, **k: None)
    pct_log, cap_log = [], []
    _orig_iv = st.interval_from_slopes

    def _iv(slopes):
        s = np.asarray(slopes, float)
        s = s[np.isfinite(s)]
        lo, hi = np.percentile(s, [2.5, 97.5], method="linear")
        pct_log.append([float(lo), float(hi)])
        return _orig_iv(slopes)

    st.interval_from_slopes = _iv
    st.CAPTURE = cap_log
    t0 = time.time()
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    amb = json.load(open("summary_config.json", encoding="utf-8")).get("ambientByDrive") or {}
    ts = pd.to_datetime(dm["date"], errors="coerce") + pd.to_timedelta(dm["time_start"].astype(str), errors="coerce")
    ties = int(ts.dropna().duplicated().sum())
    if ties:
        raise SystemExit("STOP: %d ties in ts_full (spec D6)" % ties)
    traj = traj_from_csv(RUNS[name])
    res = {"run": name, "csvVariant": RUNS[name], "ties": ties, "fits": {}}

    def _grab(fit, blk_call):
        pct_log.clear()
        cap_log.clear()
        blk = blk_call()
        res["fits"][fit] = {"block": _clean(blk), "pct": [list(p) for p in pct_log], "pairs": _clean(list(cap_log))}
        return blk

    pack = _grab("pack", lambda: C._heat_soak_carryover(dm, traj, amb))
    pf = C._linked_adjacent_drive_table(dm, traj, amb, frame_loader=None)
    res["linkedRows"] = int(len(pf))
    _grab("coolant", lambda: C._carryover_thermal_decay(pf, "arrivalCoolantC", "prevEndCoolantC", "arrivalAmbientC"))
    _grab("oil", lambda: C._carryover_thermal_decay(pf, "arrivalOilC", "prevEndOilC", "arrivalAmbientC"))
    res["nPairs"] = (pack or {}).get("nPairs")
    res["nPairsAmbient"] = (pack or {}).get("nPairsAmbient")
    res["seconds"] = round(time.time() - t0)
    return res


def _worker(name):
    r = run_one(name)
    with open(os.path.join(OUT_DIR, "m897_ref_%s.json" % name), "w", encoding="utf-8") as f:
        json.dump(r, f)
    return name, r["seconds"]


def strip(o):
    if isinstance(o, dict):
        return {k: strip(v) for k, v in o.items() if k not in EXCLUDE}
    if isinstance(o, list):
        return [strip(v) for v in o]
    return o


def diff(a, b, path="", out=None):
    out = [] if out is None else out
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append("%s/%s: present on one side only" % (path, k))
            else:
                diff(a[k], b[k], path + "/" + k, out)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append("%s: length %d vs %d" % (path, len(a), len(b)))
        else:
            for i, (x, y) in enumerate(zip(a, b)):
                diff(x, y, "%s[%d]" % (path, i), out)
    elif a != b:
        out.append("%s: %r vs %r" % (path, a, b))
    return out


def control():
    ref = json.load(open(os.path.join(OUT_DIR, "m897_ref_native.json"), encoding="utf-8"))
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    st = {"pack": A["heatSoakCarryover"], "coolant": A["interDriveCarryover"]["thermalDecay"]["coolant"], "oil": A["interDriveCarryover"]["thermalDecay"]["oil"]}
    res = {}
    for fit, stored in st.items():
        blk = ref["fits"][fit]["block"]
        keys = set(blk)
        a, b = strip({k: blk[k] for k in keys}), strip({k: stored[k] for k in keys if k in stored})
        d = diff(a, b)
        res[fit] = {"keysCompared": sorted(k for k in keys if k not in EXCLUDE and k in stored), "keysNotInStored": sorted(k for k in keys if k not in stored), "nDifferences": len(d), "differences": d[:20]}
    out = {"milestone": "M897", "control": "R0 native reference vs stored blocks", "excluded": sorted(EXCLUDE), "fits": res,
           "equal": all(v["nDifferences"] == 0 for v in res.values()), "masterMd5": _md5("drive_master.csv"), "summaryConfigSha256": _sha("summary_config.json"),
           "trajCsvSha256": _sha(CSV), "specSha256": _sha("analyses/M897_spec.md"), "numpy": np.__version__, "pandas": pd.__version__, "python": sys.version.split()[0]}
    with open("analyses/M897_control.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({k: (v if k != "fits" else {f: x["nDifferences"] for f, x in v.items()}) for k, v in out.items()}, indent=1))
    return 0 if out["equal"] else 1


def main(argv):
    os.makedirs(OUT_DIR, exist_ok=True)
    if "--control" in argv:
        return control()
    if "--run" in argv:
        which = argv[argv.index("--run") + 1]
        names = list(RUNS) if which == "all" else [which]
        workers = int(argv[argv.index("--workers") + 1]) if "--workers" in argv else 1
        before = {"masterMd5": _md5("drive_master.csv"), "summaryConfigSha256": _sha("summary_config.json"), "trajCsvSha256": _sha(CSV)}
        if workers > 1:
            with mp.get_context("spawn").Pool(workers) as pool:
                print(pool.map(_worker, names))
        else:
            print([_worker(n) for n in names])
        after = {"masterMd5": _md5("drive_master.csv"), "summaryConfigSha256": _sha("summary_config.json"), "trajCsvSha256": _sha(CSV)}
        if before != after:
            raise SystemExit("STOP: an input changed during the run")
        print("inputs unchanged", after)
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
