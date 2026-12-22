#!/usr/bin/env python3
"""M939 step 1 (read-only inventory; spec analyses/M939_spec.md section 3): for every PID channel, how many raw samples fall outside the
PROPOSED plausible bound, in how many drives, whether the builder already drops them today (hard-coded lo/hi in compute_drive_summary_v6),
and for the channels with no sample bound today how the per-drive columns would move. Nothing is written to the corpus.
Writes analyses/M939_inventory.json. Usage: XT_RAW_DIR=$PWD/raw python tools/m939_inventory.py"""
import json, os, re, sys, hashlib
import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT)
sys.path.insert(0, ROOT)
import compute_drive_summary_v6 as C          # COL_MAP only

RAW = os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw")

# channel -> (lower, upper, kind, today's builder bound or None, note). Bounds inclusive. kind: physical | policy | existing (kept as the builder has it).
# `today` is read from compute_drive_summary_v6 (_series lo/hi, |I| < 900), restated here for the comparison and checked by the spec's falsifier 3.
PROPOSED = {
    "soc":          (0.0, 100.0, "physical", "range+spike rule (M919)", "approved class A"),
    "I":            (-500.0, 500.0, "policy", "|I| < 900", "pack current; no OEM figure; observed legitimate range about -205 to +213 A"),
    "V":            (200.0, 450.0, "existing", "200..450", "pack voltage"),
    "T1":           (-40.0, 90.0, "existing", "-40..90", "BMS temperature sensor"),
    "T2":           (-40.0, 90.0, "existing", "-40..90", "BMS temperature sensor"),
    "T3":           (-40.0, 90.0, "existing", "-40..90", "BMS temperature sensor"),
    "T4":           (-40.0, 90.0, "existing", "-40..90", "BMS temperature sensor"),
    "T_intake":     (-40.0, 90.0, "existing", "-40..90", "intake air; the -100 value is a not-available code"),
    "T_coolant":    (-40.0, 200.0, "existing", "-40..200", "HV coolant loop"),
    "T_motor":      (-40.0, 200.0, "existing", "-40..200", "traction motor"),
    "T_eng_coolant": (-40.0, 200.0, "existing", "-40..200", "engine coolant"),
    "T_oil":        (-40.0, 200.0, "existing", "-40..200", "engine oil"),
    "Vcell_max":    (2.0, 5.0, "existing", "2..5", "cell voltage"),
    "Vcell_min":    (2.0, 5.0, "existing", "2..5", "cell voltage"),
    "speed":        (0.0, 180.0, "policy", "0..260", "VCM vehicle speed; owner 2026-12-21: 180 km/h (official limit 170 km/h for the FWD vehicle)"),
    "speed_obd":    (0.0, 180.0, "policy", None, "OBD vehicle speed; owner 2026-12-21: 180 km/h"),
    "eng_rpm":      (0.0, 7000.0, "policy", ">= 0", "engine speed"),
    "boost":        (-1.0, 3.0, "policy", None, "boost, bar gauge; -1 is absolute vacuum"),
    "eng_load_abs": (0.0, 300.0, "policy", None, "OBD absolute engine load, percent; the PID itself allows far larger values"),
    "eng_load_calc": (0.0, 100.0, "physical", None, "calculated engine load, percent"),
    "map_kpa":      (0.0, 255.0, "policy", None, "intake manifold absolute pressure; 255 is the one-byte PID ceiling: kept and flagged at the ceiling, not quarantined"),
    "target_torque": (-400.0, 400.0, "policy", None, "target motor torque"),
    "soc_vcm":      (0.0, 100.0, "physical", None, "available charge display, percent"),
}
TODAY_FN = {
    "I": lambda v: v.abs() < 900,
}


def norm(s):
    return re.sub(r"\D", "", s)[:14]


def main():
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    master_md5 = hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest()
    canon = {norm(f): f for f in dm.file}
    files = [f for f in sorted(os.listdir(RAW)) if f.endswith(".csv") and not f.startswith("e4") and norm(f) in canon]
    res = {c: {"lo": b[0], "hi": b[1], "kind": b[2], "builderToday": b[3], "note": b[4], "nSamples": 0, "nDrives": 0,
               "nOutside": 0, "nOutsideDrives": 0, "outsideMin": None, "outsideMax": None, "outsideNotDroppedToday": 0, "outsideDrivesNotDroppedToday": 0,
               "worst": []} for c, b in PROPOSED.items()}
    load_effect = []
    for fn in files:
        df = pd.read_csv(os.path.join(RAW, fn), low_memory=False)
        df = df.rename(columns={k: v for k, v in C.COL_MAP.items() if k in df.columns})
        for c, (lo, hi, kind, today, note) in PROPOSED.items():
            if c not in df.columns:
                continue
            v = pd.to_numeric(df[c], errors="coerce").dropna()
            if not len(v):
                continue
            r = res[c]
            r["nSamples"] += int(len(v)); r["nDrives"] += 1
            out = (v < lo) | (v > hi)
            n = int(out.sum())
            if n:
                r["nOutside"] += n; r["nOutsideDrives"] += 1
                ov = v[out]
                r["outsideMin"] = float(ov.min()) if r["outsideMin"] is None else min(r["outsideMin"], float(ov.min()))
                r["outsideMax"] = float(ov.max()) if r["outsideMax"] is None else max(r["outsideMax"], float(ov.max()))
                r["worst"].append([canon[norm(fn)], n, float(ov.abs().max())])
                if today is None:
                    r["outsideNotDroppedToday"] += n; r["outsideDrivesNotDroppedToday"] += 1
                elif c in TODAY_FN:
                    k = int((~TODAY_FN[c](v[out])).sum())       # outside the proposed bound but kept by today's |I| < 900 rule
                    k = n - k
                    r["outsideNotDroppedToday"] += k
                    r["outsideDrivesNotDroppedToday"] += int(k > 0)
            if c == "eng_load_abs" and n:
                kept = v[~out]
                row = dm[dm.file == canon[norm(fn)]].iloc[0]
                load_effect.append({"file": canon[norm(fn)], "nOutside": n,
                                    "max_old": float(v.max()), "max_new": float(kept.max()) if len(kept) else None,
                                    "mean_old": float(v.mean()), "mean_new": float(kept.mean()) if len(kept) else None,
                                    "p95_old": float(v.quantile(0.95)), "p95_new": float(kept.quantile(0.95)) if len(kept) else None,
                                    "master_eng_load_abs_max": float(row.eng_load_abs_max)})
    for c, r in res.items():
        r["worst"] = sorted(r["worst"], key=lambda x: -x[2])[:5]
    out = {"milestone": "M939", "step": "inventory (read-only)", "masterMd5": master_md5, "nDrives": len(files), "channels": res,
           "engineLoadDrives": load_effect,
           "note": "Bounds are PROPOSED (analyses/M939_spec.md section 2) and need the owner's approval; this file counts samples outside them."}
    with open("analyses/M939_inventory.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    print("channels with samples outside the proposed bound:")
    for c, r in res.items():
        if r["nOutside"]:
            print(f"  {c:14s} [{r['lo']}, {r['hi']}] {r['kind']:9s} outside={r['nOutside']:6d} in {r['nOutsideDrives']:3d} drives; "
                  f"not dropped today: {r['outsideNotDroppedToday']} samples in {r['outsideDrivesNotDroppedToday']} drives")
    print("eng_load_abs drives:", len(load_effect))


if __name__ == "__main__":
    main()
