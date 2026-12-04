#!/usr/bin/env python3
"""M831 (analyses/M831_spec.md): report-only support counts of the winter v2 fit set. Counts only, no prediction metric, no fit.
Same frame and definitions as tools/winter_exposure_monitor.py (Tlo_min = pack-probe minimum, window [-5, 3] C, ambient below 20 C, floor 10 drives on 5 days).
Usage: python tools/winter_v2_support.py [--dry-run]"""
import json, os, sys
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import winter_exposure_monitor as wem  # noqa: E402

OUT = os.path.join(ROOT, "analyses", "M831_v2_support.json")


def cell(df):
    n, d = int(len(df)), int(df["day"].nunique())
    return {"nDrives": n, "nDays": d, "meetsFloor": bool(n >= wem.SUPPORT_DRIVES and d >= wem.SUPPORT_DAYS)}


def counts(frame, ambient):
    fr = frame.copy()
    fr["day"] = pd.to_datetime(fr["day"]).dt.strftime("%Y-%m-%d")
    fr["amb"] = fr["key"].astype(str).map(ambient) if ambient is not None else float("nan")
    t = fr["Tlo_min"]
    sub0 = cell(fr[(t < 0.0) & (fr["h_lt0"].astype(float) * 3600.0 >= wem.E1_MIN_SECONDS)])   # Rev 2 A4: >= 20 s below 0 C
    single = cell(fr[(t < 0.0) & (fr["h_lt0"].astype(float) * 3600.0 < wem.E1_MIN_SECONDS)])
    win = cell(fr[(t >= wem.WINDOW_LO) & (t <= wem.WINDOW_HI)])
    amb = cell(fr[fr["amb"].notna() & (fr["amb"] < wem.AMBIENT_MAX)])
    armed = bool(sub0["meetsFloor"] and win["meetsFloor"])
    return {"subZeroCell": sub0, "singleSampleSubZero": single, "probeWindowCell": win, "ambientBelow20Cell": amb, "curvatureArmed": armed,
            "status": "armed: curvature fit may run" if armed else "not estimable: below the pre-registered floor, no curvature parameter, no v2 prediction"}


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    frame, ambient, md5, n, _ = wem.load_inputs()
    rec = {"milestone": "M831", "spec": "analyses/M831_spec.md", "basisMasterMd5": md5, "nDrivesMaster": n, "nDrivesFrame": int(len(frame)),
           "floor": {"drives": wem.SUPPORT_DRIVES, "days": wem.SUPPORT_DAYS}, "fitSetCounts": counts(frame, ambient),
           "reading": "support counts only; not estimable is not no effect"}
    print(json.dumps(rec, indent=1))
    if "--dry-run" not in argv:
        with open(OUT, "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(rec, ensure_ascii=False, indent=1) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
