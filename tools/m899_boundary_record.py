#!/usr/bin/env python3
"""M899 (Director condition C1): script-generated record of the one per-drive rounding-midpoint case of the blind audit (drive 2026-09-25_14-30-29.csv, run slow_2_1, spec analyses/M899_spec.md A1).
Run AFTER the auditor has returned (the sealed rates are open): the unrounded fuel volume V and the rate from the tool path (released recon_engine through the M879 shim) and from the auditor's code (its own source text
with only the final return changed to give V; the audit sandbox is read, never written), |dV| / V, and the side of the rounding midpoint each value falls on.
Usage: python tools/m899_boundary_record.py   -> analyses/M899_boundary_record.json   (needs audit/tmp/m899_sandbox with work/audit_run.py)"""
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import pandas as pd
import gtr_recon_decimation as G
import recon_engine as RE

FILE, RUN, MID = "2026-09-25_14-30-29.csv", "slow_2_1", 5.4755
SB = os.path.join(ROOT, "audit", "tmp", "m899_sandbox")


def tool_side():
    dm = pd.read_csv("drive_master.csv", low_memory=False).set_index("file")
    dist = float(dm.loc[FILE, "distance_km"])
    RE.pd = G._Shim([FILE], 2, 1)
    try:
        g = RE.load_drive(FILE, 0.0)
        pc = RE.precompute(g)
    finally:
        RE.pd = pd
    V = float(pc["vol_total"])
    return dist, V


def auditor_side(dist):
    src = open(os.path.join(SB, "work", "audit_run.py"), encoding="utf-8").read().split("rows = []")[0]
    assert "return round(V/dist*100, 3), None" in src
    src = src.replace("return round(V/dist*100, 3), None", "return V, None")
    cwd = os.getcwd()
    os.chdir(SB)
    old_argv = sys.argv
    sys.argv = ["audit_run.py", RUN]
    try:
        ns = {}
        exec(compile(src, "audit_run_V", "exec"), ns)
        V, why = ns["drive"](FILE, dist)
    finally:
        os.chdir(cwd)
        sys.argv = old_argv
    return float(V)


def auditor_side_exact_dt(dist):
    """diagnostic (main session, not the auditor's claim): the auditor's source with ONE change, the time step taken from exact integer-nanosecond differences instead of differences of float seconds since the epoch
    (float64 seconds at about 1.8e9 carry a spacing of about 2.4e-7 s, so a float-second difference has an error of that order per step)."""
    src = open(os.path.join(SB, "work", "audit_run.py"), encoding="utf-8").read().split("rows = []")[0]
    old = "dt = np.zeros(len(ft)); dt[1:] = np.minimum(np.diff(ts), 5.0)"
    assert old in src
    src = src.replace(old, "dt = np.zeros(len(ft)); dt[1:] = np.minimum(np.diff(ft.astype('int64')) / 1e9, 5.0)").replace("return round(V/dist*100, 3), None", "return V, None")
    cwd = os.getcwd()
    os.chdir(SB)
    old_argv = sys.argv
    sys.argv = ["audit_run.py", RUN]
    try:
        ns = {}
        exec(compile(src, "audit_run_V_exactdt", "exec"), ns)
        V, why = ns["drive"](FILE, dist)
    finally:
        os.chdir(cwd)
        sys.argv = old_argv
    return float(V)


def main():
    dist, Vt = tool_side()
    Va = auditor_side(dist)
    Vx = auditor_side_exact_dt(dist)
    rt, ra = Vt / dist * 100, Va / dist * 100
    side = lambda x: "below" if x < MID else ("above" if x > MID else "on")
    out = {"milestone": "M899", "file": FILE, "run": RUN, "distanceKm": dist, "midpoint": MID,
           "tool": {"V": repr(Vt), "rateUnrounded": repr(rt), "round3": round(rt, 3), "sideOfMidpoint": side(rt), "rateMinusMidpoint": rt - MID},
           "auditor": {"V": repr(Va), "rateUnrounded": repr(ra), "round3": round(ra, 3), "sideOfMidpoint": side(ra), "rateMinusMidpoint": ra - MID},
           "relDiffV": abs(Vt - Va) / Vt, "absDiffRate": abs(rt - ra), "straddlesMidpoint": side(rt) != side(ra),
           "diagnosticExactIntegerNsDt": {"V": repr(Vx), "relDiffToTool": abs(Vx - Vt) / Vt, "rateUnrounded": repr(Vx / dist * 100), "round3": round(Vx / dist * 100, 3), "sideOfMidpoint": side(Vx / dist * 100),
                                          "reading": "the auditor's own source with the time step taken from exact integer nanoseconds: the fuel volume then equals the tool's to float precision; the rate is the decimal midpoint 5.4755 to float precision, so the 3-decimal rounding is decided by the last float digit of V"},
           "sameOperationOrder": "both codes compute round(V / dist * 100, 3); the difference is in how V accumulates (the sum of flow / 3600 x dt)",
           "ruleHolds": bool(abs(rt - ra) <= 1e-9 and side(rt) != side(ra))}
    with open("analyses/M899_boundary_record.json", "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({k: out[k] for k in ("relDiffV", "absDiffRate", "straddlesMidpoint", "ruleHolds")}), out["tool"]["sideOfMidpoint"], out["auditor"]["sideOfMidpoint"])
    return 0 if out["ruleHolds"] else 1


if __name__ == "__main__":
    sys.exit(main())
