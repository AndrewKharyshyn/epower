#!/usr/bin/env python3
"""sample_quarantine_scan.py (M939, spec analyses/M939_spec.md): the data_health `sample_quarantine` block. Counts, from the raw files and with the SAME table the builder uses
(sample_bounds.py), every sample that the builder sets to missing as out of range, per channel, reason code and file; plus a flag-only list of engine-coolant and oil readings that
are inside the range but disagree with the drive ambient and with the adjacent valid samples of the same sensor (owner 2026-12-21: left in range, compared, never quarantined).
Nothing is written to the corpus; raw files are read only. The SoC channel is reported by the existing `soc_spike` block (soc_spike.py owns that rule)."""
import glob
import json
import os
import re
import sys
import numpy as np
import pandas as pd
from fast_parse import mixed_time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
import sample_bounds as SB
import drive_cache as DC

CONTEXT_CHANNELS = ("T_eng_coolant", "T_oil")
CONTEXT_BELOW_AMBIENT_C = 8.0      # flag: reading more than this below the drive's mean driver-recorded ambient
CONTEXT_NEIGHBOUR_JUMP_C = 20.0    # flag: reading more than this away from the adjacent valid samples of the same sensor
RAW_PER_EVENT_CAP = 200            # individual samples listed per channel (the not-available code is counted per drive, not listed)


def _digits(n):
    return re.sub(r"\D", "", os.path.basename(n))[:14]


def _scan_drive(path, f, chans, amb_mean, col_map):
    """One drive: the per-channel partial counts, the event record and the context flags."""
    per = {}
    ev = None
    flags = []
    df = pd.read_csv(path, low_memory=False)          # a read error stops the run
    df = df.rename(columns={k: v for k, v in col_map.items() if k in df.columns})
    t = mixed_time(df["time"]) if "time" in df.columns else None
    ts = ((t - pd.Timestamp("1900-01-01")).dt.total_seconds()).to_numpy() if t is not None else None
    for c in chans:
        if c not in df.columns:
            continue
        v = pd.to_numeric(df[c], errors="coerce")
        ok = v.notna().to_numpy()
        if not ok.any():
            continue
        vals = v.to_numpy(float)
        rs = SB.reasons(c, vals)
        bad = np.where(rs != "")[0]
        p = per.setdefault(c, {"nSamples": 0, "nDrives": 0, "reasons": {}, "maxValue": None, "minValue": None, "samples": [], "notAvailableByDrive": {}})
        if len(bad):
            p["nSamples"] += int(len(bad)); p["nDrives"] += 1
            for r in set(rs[bad]):
                p["reasons"][r] = p["reasons"].get(r, 0) + int((rs[bad] == r).sum())
            mx, mn = round(float(np.nanmax(vals[bad])), 3), round(float(np.nanmin(vals[bad])), 3)
            p["maxValue"] = mx if p["maxValue"] is None else max(p["maxValue"], mx)
            p["minValue"] = mn if p["minValue"] is None else min(p["minValue"], mn)
            ev = ev or {"file": f, "nSamples": 0, "channels": {}, "firstS": None, "lastS": None}
            ev["nSamples"] += int(len(bad)); ev["channels"][c] = ev["channels"].get(c, 0) + int(len(bad))
            if ts is not None and np.isfinite(ts[bad]).any():
                lo_s, hi_s = float(np.nanmin(ts[bad])), float(np.nanmax(ts[bad]))
                ev["firstS"] = lo_s if ev["firstS"] is None else min(ev["firstS"], lo_s)
                ev["lastS"] = hi_s if ev["lastS"] is None else max(ev["lastS"], hi_s)
            na = rs[bad] == SB.REASON_NA
            if na.any():
                p["notAvailableByDrive"][f] = int(na.sum())
            for i in bad[~na]:
                if len(p["samples"]) < RAW_PER_EVENT_CAP:
                    p["samples"].append({"file": f, "value": float(vals[i]), "reason": str(rs[i]),
                                         "t_s_from_first_sample": round(float(ts[i] - np.nanmin(ts)), 3) if ts is not None and np.isfinite(ts[i]) else None})
        if c in CONTEXT_CHANNELS:
            keep = np.where(ok & (rs == ""))[0]
            for k, i in enumerate(keep):
                x = vals[i]
                prev = vals[keep[k - 1]] if k > 0 else None
                nxt = vals[keep[k + 1]] if k + 1 < len(keep) else None
                jump = max([abs(x - y) for y in (prev, nxt) if y is not None] or [0.0])
                below = (amb_mean - x) if amb_mean is not None else None
                if below is not None and below > CONTEXT_BELOW_AMBIENT_C and jump > CONTEXT_NEIGHBOUR_JUMP_C:
                    flags.append({"file": f, "channel": c, "value": float(x), "driveAmbientMeanC": round(amb_mean, 1),
                                  "belowAmbientC": round(float(below), 1), "adjacentValues": [None if prev is None else float(prev), None if nxt is None else float(nxt)],
                                  "maxJumpC": round(float(jump), 1), "month": str(f)[:7] if "-" in str(f)[:5] else str(f)[:4] + "-" + str(f)[4:6]})
    return {"per": per, "event": ev, "flags": flags}


def scan(dm):
    import compute_drive_summary_v6 as v6          # COL_MAP only
    raw_dir = os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw")
    if not os.path.isdir(raw_dir):
        return {"status": "not computed: raw directory not available"}
    idx = {_digits(f): f for f in glob.glob(os.path.join(raw_dir, "*.csv"))}
    try:
        with open(os.path.join(ROOT, "ambient_samples.json"), encoding="utf-8") as fh:
            amb = {_digits(k): v for k, v in json.load(fh).items()}
    except (OSError, ValueError):
        amb = {}
    chans = [c for c in SB.BOUNDS if c != "soc"]
    per = {c: {"nSamples": 0, "nDrives": 0, "reasons": {}, "maxValue": None, "minValue": None, "samples": [], "notAvailableByDrive": {}} for c in chans}
    events = {}
    flags = []
    n_files = 0
    for f in dm["file"].astype(str):
        path = idx.get(_digits(f))
        if not path:
            continue
        amb_vals = [s["temperatureC"] for s in amb.get(_digits(f), {}).get("samples", []) if s.get("temperatureC") is not None]
        amb_mean = float(np.mean(amb_vals)) if amb_vals else None
        r = DC.cached("sample_scan", path, ["tools/sample_quarantine_scan.py", "sample_bounds.py", "tools/fast_parse.py", "compute_drive_summary_v6.py"],
                      lambda: _scan_drive(path, f, chans, amb_mean, v6.COL_MAP), params=[f, amb_mean])
        n_files += 1
        flags += r["flags"]
        if r["event"]:
            events[f] = r["event"]
        for c, q in r["per"].items():
            p = per[c]
            p["nSamples"] += q["nSamples"]; p["nDrives"] += q["nDrives"]
            for k, n in q["reasons"].items():
                p["reasons"][k] = p["reasons"].get(k, 0) + n
            for k, pick in (("maxValue", max), ("minValue", min)):
                if q[k] is not None:
                    p[k] = q[k] if p[k] is None else pick(p[k], q[k])
            p["notAvailableByDrive"].update(q["notAvailableByDrive"])
            p["samples"] += q["samples"][:RAW_PER_EVENT_CAP - len(p["samples"])]
    for c in chans:
        p = per[c]
        p["kind"] = SB.BOUNDS[c]["kind"]; p["bound"] = [SB.BOUNDS[c]["lo"], SB.BOUNDS[c]["hi"]]; p["unit"] = SB.BOUNDS[c]["unit"]
        p["samplesListed"] = len(p["samples"]); p["samplesListedCap"] = RAW_PER_EVENT_CAP
    ev_list = sorted(events.values(), key=lambda e: -e["nSamples"])
    for e in ev_list:
        e["spanS"] = round(e["lastS"] - e["firstS"], 1) if e["firstS"] is not None else None
        e.pop("firstS"); e.pop("lastS")
    return {"boundsTableSha256": SB.table_sha256(), "nFilesScanned": n_files,
            "rule": "per-sample, inclusive bounds, one shared table (sample_bounds.py); the drive stays in the corpus; raw files untouched; SoC is reported by the soc_spike block",
            "channels": {c: per[c] for c in chans if per[c]["nSamples"] or SB.BOUNDS[c]["codes"]},
            "eventWindowsByFile": ev_list[:40], "nFilesWithQuarantinedSamples": len(ev_list),
            "implausibleContextFlags": {"rule": f"flag only, never quarantined (owner 2026-12-21): engine-coolant or oil reading inside the range, more than {CONTEXT_BELOW_AMBIENT_C:g} C below the mean driver-recorded ambient of the drive and more than {CONTEXT_NEIGHBOUR_JUMP_C:g} C from an adjacent valid sample of the same sensor",
                                        "n": len(flags), "nDrives": len({x['file'] for x in flags}), "flags": flags},
            "ref": "analyses/M939_spec.md"}


if __name__ == "__main__":
    dm = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), low_memory=False)
    out = scan(dm)
    print(json.dumps({k: (v if k in ("boundsTableSha256", "nFilesScanned", "nFilesWithQuarantinedSamples") else None) for k, v in out.items() if k != "channels"}, default=str))
    for c, p in out["channels"].items():
        print(c, p["nSamples"], p["nDrives"], p["reasons"])
    print("flags", out["implausibleContextFlags"]["n"], out["implausibleContextFlags"]["nDrives"])
