#!/usr/bin/env python3
"""M898 (spec analyses/M898_spec.md): main-session reference chain for the blind audit of the held-out fit-quality blocks and the parking-ambient sensitivity (NOT auditor code).

The released compute_summary_arrays._heat_soak_carryover, _linked_adjacent_drive_table and _carryover_thermal_decay run UNCHANGED on the native trajectory of analyses/M881_traj_variants.csv with the REAL
held-out fit-quality call (tools/soak_fitq.py); soak_fitq.CAPTURE exports the pre-filter pair table of each fit. The pinned pair tables of the audit (spec 4a) are written from the linked table and from
a replay of the released pack pair loop (asserted exactly equal to the capture). The stage-1 reference tables use the released fold_of_days and cv_predictions.

  python tools/m898_reference.py --run          writes audit/tmp/m898_ref_native.json, analyses/M898_pinned/pairs_<fit>.csv
  python tools/m898_reference.py --control      R0 (reference == stored blocks) and R0b (released fit_quality on arrays rebuilt from the pinned CSV == stored); writes analyses/M898_control.json
"""
import hashlib
import json
import os
import sys
import time

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)

CSV = "analyses/M881_traj_variants.csv"
PIN_DIR = os.path.join("analyses", "M898_pinned")
OUT_DIR = os.path.join("audit", "tmp")
FITS = ("pack", "coolant", "oil")
COLS = ("row", "gap_h", "end_value", "start_value", "ambient", "arrival_day")


def _sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def _md5(path):
    return _sha_md5(path)


def _sha_md5(path):
    with open(path, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def _clean(o):
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, float) and not np.isfinite(o):
        return None
    if isinstance(o, np.bool_):
        return bool(o)
    if isinstance(o, np.ndarray):
        return _clean(o.tolist())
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


def traj_from_csv(variant):
    tv = pd.read_csv(CSV, encoding="utf-8")
    tv = tv[tv["variant"] == variant]
    out = {}
    for r in tv.to_dict("records"):
        rec = {k: int(v) for k, v in r.items() if k not in ("file", "variant") and v == v}
        if rec:
            out[r["file"]] = rec
    return out


def _pack_replay(C, dm, traj, amb_cfg):
    """tool-side replay of the released pack pair loop (compute_summary_arrays._heat_soak_carryover, lines of the pairs loop); rows with an ambient only."""
    d = (C._full_datetimes(dm).dropna(subset=["ts_full"]).sort_values("ts_full").reset_index(drop=True))
    amb = {}
    for fn, pair in (amb_cfg or {}).items():
        m = C._ambient_reader().mean_reading(pair)
        if m is not None:
            amb[fn] = m
    rows = []
    for k in range(len(d) - 1):
        a, b = d.iloc[k], d.iloc[k + 1]
        ta, tb = traj.get(a["file"], {}), traj.get(b["file"], {})
        if "pm_end" not in ta or "pm_start" not in tb:
            continue
        if pd.isna(a["te_full"]) or pd.isna(b["ts_full"]):
            continue
        gap_h = (b["ts_full"] - a["te_full"]).total_seconds() / 3600.0
        if gap_h < 0:
            continue
        amb_b = amb.get(b["file"])
        if amb_b is None:
            continue
        rows.append({"gap_h": gap_h, "end_value": ta["pm_end"], "start_value": tb["pm_start"], "ambient": amb_b, "arrival_day": str(b["ts_full"])[:10]})
    return pd.DataFrame(rows)


def _write_pinned(fit, df):
    os.makedirs(PIN_DIR, exist_ok=True)
    if not np.isfinite(df[["gap_h", "end_value", "start_value", "ambient"]].astype(float).values).all():
        raise SystemExit("STOP: a non-finite field in the pinned table of %s (spec 4a)" % fit)
    path = os.path.join(PIN_DIR, "pairs_%s.csv" % fit)
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.write(",".join(COLS) + "\n")
        for i, r in enumerate(df.itertuples(index=False)):
            f.write("%d,%.17g,%.17g,%.17g,%.17g,%s\n" % (i, float(r.gap_h), float(r.end_value), float(r.start_value), float(r.ambient), r.arrival_day))
    return path


def read_pinned(fit):
    return pd.read_csv(os.path.join(PIN_DIR, "pairs_%s.csv" % fit), encoding="utf-8", dtype={"arrival_day": str})


def fit_arrays(df, min_excess=3.0):
    """spec P1 on a pinned table: returns (x, y, days, n_pre, n_removed)"""
    ie = df["end_value"].values - df["ambient"].values
    re = df["start_value"].values - df["ambient"].values
    keep = (ie > min_excess) & (re > 0.5)
    x = df["gap_h"].values[keep]
    y = np.log(re[keep] / ie[keep])
    days = df["arrival_day"].values[keep]
    return x, y, days, int(len(df)), int(len(df) - keep.sum())


def run_native():
    import compute_summary_arrays as C
    fq = C._soak_fitq_mod()
    cap = []
    fq.CAPTURE = cap
    t0 = time.time()
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    amb_cfg = json.load(open("summary_config.json", encoding="utf-8")).get("ambientByDrive") or {}
    traj = traj_from_csv("native")
    res = {"run": "native", "fits": {}}
    pack = C._heat_soak_carryover(dm, traj, amb_cfg)
    res["fits"]["pack"] = {"block": _clean(pack.get("soakFitQuality")), "capture": _clean(cap[-1])}
    pf = C._linked_adjacent_drive_table(dm, traj, amb_cfg, frame_loader=None)
    for fit, sc in (("coolant", "arrivalCoolantC"), ("oil", "arrivalOilC")):
        ec = "prevEndCoolantC" if fit == "coolant" else "prevEndOilC"
        n0 = len(cap)
        blk = C._carryover_thermal_decay(pf, sc, ec, "arrivalAmbientC")
        res["fits"][fit] = {"block": _clean({k: blk.get(k) for k in ("fitQuality", "parkingAmbientSensitivity", "parkingAmbientNote", "nfit")}), "capture": _clean(cap[n0])}
        sub = pf.dropna(subset=[sc, ec, "arrivalAmbientC", "day"])
        sub = sub[sub["arrivalAmbientC"].notna()]
        if len(sub) != len(cap[n0]["gapH"]):
            raise SystemExit("STOP: pinned row count %d differs from the released pre-filter count %d (%s)" % (len(sub), len(cap[n0]["gapH"]), fit))
        _write_pinned(fit, pd.DataFrame({"gap_h": sub["parkingGapH"].values, "end_value": sub[ec].values, "start_value": sub[sc].values, "ambient": sub["arrivalAmbientC"].values,
                                         "arrival_day": sub["day"].values}))
    rp = _pack_replay(C, dm, traj, amb_cfg)
    c0 = cap_pack = res["fits"]["pack"]["capture"]
    ie = (rp["end_value"] - rp["ambient"]).values
    re = (rp["start_value"] - rp["ambient"]).values
    ok = ~np.isnan(ie)
    if not (len(rp) == len(c0["gapH"]) and np.array_equal(rp["gap_h"].values, np.array(c0["gapH"])) and np.array_equal(ie, np.array(c0["initExcessC"]))
            and np.array_equal(re, np.array(c0["residExcessC"])) and list(rp["arrival_day"]) == list(c0["arrivalDay"])):
        raise SystemExit("STOP: the pack replay differs from the released capture")
    _write_pinned("pack", rp)
    # stage-1 reference tables (released fold_of_days / cv_predictions on arrays rebuilt from the pinned CSV)
    st1 = {}
    for fit in FITS:
        df = read_pinned(fit)
        x, y, days, n_pre, n_rem = fit_arrays(df)
        days = np.asarray([str(d) for d in days])
        out = {"nPre": n_pre, "n": int(len(x)), "nRemoved": n_rem, "nDays": len(set(days.tolist())), "senSlope": float(C._sen_slope(x, y))}
        for tag, k in (("k10", 10), ("lodo", None)):
            fm = fq.fold_of_days(days.tolist(), k)
            P, skipped = fq.cv_predictions(x, y, days, C._sen_slope, fm)
            out[tag] = {"foldOfDay": {d: int(f) for d, f in sorted(fm.items())}, "nSkippedFolds": int(skipped),
                        "pred": {m: _clean(v) for m, v in P.items()}, "fold": [int(fm[d]) for d in days]}
        st1[fit] = out
    res["stage1"] = st1
    # reference UNROUNDED values (spec section 3): the released fit_quality with the module-level name `round` shadowed by an identity (tool-side only; the released file is untouched)
    unr = {}
    fq.round = lambda v, n=None: v
    try:
        for fit in FITS:
            x, y, days, n_pre, n_rem = fit_arrays(read_pinned(fit))
            s = C._sen_slope(x, y)
            ss = np.sum((y - y.mean()) ** 2)
            r2 = float(1 - np.sum((y - s * x) ** 2) / ss) if ss > 0 else None
            unr[fit] = {"block": _clean(fq.fit_quality(x, y, days, C._sen_slope, r2_insample=r2, n_removed=n_rem, n_before_filter=n_pre)), "senSlope": float(s)}
            if fit != "pack":
                sens = []
                df = read_pinned(fit)
                for off in (-3.0, 3.0):
                    a2 = df["ambient"].values + off
                    ie2, re2 = df["end_value"].values - a2, df["start_value"].values - a2
                    k2 = (ie2 > 3.0) & (re2 > 0.5)
                    tau = None
                    if k2.sum() >= 8:
                        s2 = C._sen_slope(df["gap_h"].values[k2], np.log(re2[k2] / ie2[k2]))
                        tau = (-1.0 / s2) if s2 < 0 else None
                    sens.append({"ambientOffsetC": off, "tau": tau, "nfit": int(k2.sum())})
                unr[fit]["parkingAmbientSensitivity"] = sens
    finally:
        del fq.round
    res["unrounded"] = unr
    res["seconds"] = round(time.time() - t0)
    os.makedirs(OUT_DIR, exist_ok=True)
    with open(os.path.join(OUT_DIR, "m898_ref_native.json"), "w", encoding="utf-8") as f:
        json.dump(res, f)
    print("reference done in", res["seconds"], "s; pinned", {fit: _sha(os.path.join(PIN_DIR, "pairs_%s.csv" % fit))[:12] for fit in FITS})
    return 0


def control():
    import compute_summary_arrays as C
    fq = C._soak_fitq_mod()
    ref = json.load(open(os.path.join(OUT_DIR, "m898_ref_native.json"), encoding="utf-8"))
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    stored = {"pack": {"fitQuality": A["heatSoakCarryover"]["soakFitQuality"]},
              "coolant": A["interDriveCarryover"]["thermalDecay"]["coolant"], "oil": A["interDriveCarryover"]["thermalDecay"]["oil"]}
    r0, r0b = {}, {}
    for fit in FITS:
        blk = ref["fits"][fit]["block"]
        st = stored[fit]
        if fit == "pack":
            d = diff({"fitQuality": blk}, {"fitQuality": st["fitQuality"]})
        else:
            d = diff({k: blk[k] for k in ("fitQuality", "parkingAmbientSensitivity", "parkingAmbientNote")}, {k: st[k] for k in ("fitQuality", "parkingAmbientSensitivity", "parkingAmbientNote")})
        r0[fit] = {"nDifferences": len(d), "differences": d[:20]}
        df = read_pinned(fit)
        x, y, days, n_pre, n_rem = fit_arrays(df)
        s = C._sen_slope(x, y)
        yhat = s * x
        ss = np.sum((y - y.mean()) ** 2)
        r2 = (1 - np.sum((y - yhat) ** 2) / ss) if ss > 0 else None
        blk2 = fq.fit_quality(x, y, days, C._sen_slope, r2_insample=(round(float(r2), 3) if r2 is not None else None), n_removed=n_rem, n_before_filter=n_pre)
        d2 = diff(_clean(blk2), st["fitQuality"])
        r0b[fit] = {"nDifferences": len(d2), "differences": d2[:20]}
    out = {"milestone": "M898", "controls": {"R0": r0, "R0b": r0b}, "equal": all(v["nDifferences"] == 0 for v in list(r0.values()) + list(r0b.values())),
           "pinnedSha256": {fit: _sha(os.path.join(PIN_DIR, "pairs_%s.csv" % fit)) for fit in FITS},
           "pinnedRows": {fit: int(len(read_pinned(fit))) for fit in FITS},
           "masterMd5": _sha_md5("drive_master.csv"), "summaryConfigSha256": _sha("summary_config.json"), "trajCsvSha256": _sha(CSV),
           "specSha256": _sha("analyses/M898_spec.md"), "numpy": np.__version__, "pandas": pd.__version__, "python": sys.version.split()[0]}
    with open("analyses/M898_control.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({"equal": out["equal"], "R0": {k: v["nDifferences"] for k, v in r0.items()}, "R0b": {k: v["nDifferences"] for k, v in r0b.items()}, "rows": out["pinnedRows"]}))
    return 0 if out["equal"] else 1


def main(argv):
    if "--run" in argv:
        before = (_sha_md5("drive_master.csv"), _sha("summary_config.json"), _sha(CSV))
        rc = run_native()
        if before != (_sha_md5("drive_master.csv"), _sha("summary_config.json"), _sha(CSV)):
            raise SystemExit("STOP: an input changed during the run")
        return rc
    if "--control" in argv:
        return control()
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
