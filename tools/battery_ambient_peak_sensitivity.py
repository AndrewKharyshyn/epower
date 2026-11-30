"""M817 (analyses/M817_spec.md Rev 2): sensitivity of the payload list batteryVsAmbient to the peak convention; writes the carried top-level block batteryVsAmbientPeakConvention.

The registered peak (compute_summary_arrays._battery_temp_traj) is the maximum of the 1 s pack-mean series that includes seconds with fewer than four sensors. Variant A takes the peak on all-four-sensor seconds only
(tools/pm_peakmin_diagnostic.py). This script runs compute_summary_arrays._battery_vs_ambient twice (registered trajectories; trajectories with only pm_peak replaced by the variant-A value), checks that the registered
run equals the published list (V0) and that the number of drives with a changed peak equals the M815 count (V1), and records the differences. Neither convention is called corrected or in error; nothing is redefined.
Usage: XT_RAW_DIR=$PWD/raw python tools/battery_ambient_peak_sensitivity.py [--splice]   (default: dry run, writes analyses/M817_battery_ambient_peak.json only)
The block is additive: --splice adds the top-level key and its _artifactStamps entry; every other leaf stays byte-identical (checked)."""
import copy, datetime, hashlib, json, os, sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
REGISTERED_MASTER = "d514d6009d6d9a0a168ad4fb09b9bb98"
KEY = "batteryVsAmbientPeakConvention"
REC = os.path.join("analyses", "M817_battery_ambient_peak.json")
ARR = "summary_arrays.json"


class Stop(Exception):
    pass


def row_stats(reg, alt):
    """Compare the two row lists (same order). Returns the descriptive census; no test, no interval."""
    if len(reg) != len(alt):
        raise Stop("row lists differ in length")
    bp = [(a["batPeak"], b["batPeak"]) for a, b in zip(reg, alt)]
    dp = [(a["deltaPeak"], b["deltaPeak"]) for a, b in zip(reg, alt)]
    db = [b - a for a, b in bp if a is not None and b is not None]
    dd = [b - a for a, b in dp if a is not None and b is not None]
    ch_b = [x for x in db if x != 0]; ch_d = [x for x in dd if x != 0]
    def census(rows, key):
        vals = [r[key] for r in rows if r[key] is not None]
        return {"largest": max(vals), "atOrAbove15": sum(1 for v in vals if v >= 15), "atOrAbove20": sum(1 for v in vals if v >= 20), "atOrAbove26": sum(1 for v in vals if v >= 26)}
    long_reg = [r for r in reg if (r.get("distKm") or 0) >= 10]; long_alt = [r for r, a in zip(alt, reg) if (a.get("distKm") or 0) >= 10]
    rerounded = sum(1 for (a, b), (c, d) in zip(bp, dp) if None not in (a, b, c, d) and (d - c) != (b - a))
    return {"nRows": len(reg), "nBatPeakChanged": len(ch_b), "nDeltaPeakChanged": len(ch_d),
            "batPeakByAbsDiff": {"1": sum(1 for x in ch_b if abs(x) == 1), "2": sum(1 for x in ch_b if abs(x) == 2), "3+": sum(1 for x in ch_b if abs(x) >= 3)},
            "nBatPeakLower": sum(1 for x in ch_b if x < 0), "nBatPeakHigher": sum(1 for x in ch_b if x > 0), "nBatPeak2COrMore": sum(1 for x in ch_b if abs(x) >= 2),
            "largestAbsBatPeakChange": max([abs(x) for x in ch_b], default=0), "nDeltaPeakRerounded": rerounded,
            "deltaPeakRegistered": census(reg, "deltaPeak"), "deltaPeakAllFour": census(alt, "deltaPeak"),
            "longDrives10kmOrMore": {"nRows": len(long_reg), "deltaPeakRegistered": census(long_reg, "deltaPeak") if long_reg else None, "deltaPeakAllFour": census(long_alt, "deltaPeak") if long_alt else None}}


def build_block(stats, basis, m799):
    return {"sourceSpec": "analyses/M817_spec.md Rev 2 (follow-up of M815)",
            "definition": {"registered": "peak = maximum of the 1 s pack-mean series that includes seconds with fewer than four sensors (compute_summary_arrays._battery_temp_traj)",
                           "allFourSeconds": "peak = maximum of the pack mean on 1 s grid seconds where all four sensors have a value (tools/pm_peakmin_diagnostic.py variant A); drives without an all-four second keep the registered value",
                           "deltaPeak": "peak pack mean minus the END ambient reading (a bare integer rounding of an integer minus a float, ties to even); deltaStart = first pack mean minus the START ambient reading"},
            "basis": basis, "listRows": stats, "m799StartEndCounts": m799,
            "scope": "descriptive sensitivity of the per-drive list on the Thermal tab; the registered values stay in the list; neither convention is preferred; the master T_pack_mean_max (Records) is not touched",
            "status": "report only; a redefinition would need its own spec, Director review and the owner's decision (all four of start, end, peak and minimum)"}


def splice_block(A, block, md5):
    """Add the top-level block and its _artifactStamps entry; every other leaf must stay byte-identical."""
    B = copy.deepcopy(A)
    skip = (KEY, "_artifactStamps")
    before = {k: json.dumps(v, sort_keys=True) for k, v in A.items() if k not in skip}
    stamps_before = {k: json.dumps(v, sort_keys=True) for k, v in A["_artifactStamps"].items() if k != KEY}
    B[KEY] = block
    st = copy.deepcopy(A["_artifactStamps"]["fuelContract"])
    st.update(corpusHash=md5, generatedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(), computationStatus="computed",
              computationStatusNote="M817: computed by tools/battery_ambient_peak_sensitivity.py from the raw bytes; additive, no published value recomputed; not M299-reproducible.",
              upstreamHashes={"driveMasterMd5": md5})
    st.pop("carriedForward", None)
    st["includedInReleaseAt"] = st["computedAt"] = st["generatedAt"]
    B["_artifactStamps"][KEY] = st
    if before != {k: json.dumps(v, sort_keys=True) for k, v in B.items() if k not in skip}:
        raise Stop("splice changed a leaf outside the new block")
    if stamps_before != {k: json.dumps(v, sort_keys=True) for k, v in B["_artifactStamps"].items() if k != KEY}:
        raise Stop("splice changed another stamp")
    return B


def main():
    os.chdir(ROOT); sys.path.insert(0, ROOT)
    import compute_summary_arrays as C
    import drive_raw_cache as drc
    import regen_seasonal_raw as R
    import pm_peakmin_diagnostic as D
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    md5 = hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest()
    if md5 != REGISTERED_MASTER:
        raise Stop("master MD5 %s differs from the registered master" % md5)
    A = json.load(open(ARR, encoding="utf-8")); cfg = json.load(open("summary_config.json", encoding="utf-8"))
    ambient = cfg.get("ambientByDrive")
    fl = drc.make_frame_loader()
    traj = C._battery_temp_traj(dm, R.raw_loader, frame_loader=fl)
    rows_reg = C._battery_vs_ambient(dm, traj, ambient)
    if json.loads(json.dumps(rows_reg, default=float)) != A["batteryVsAmbient"]:
        raise Stop("V0 failed: the registered run differs from the published batteryVsAmbient list")
    cols = list(C._T_SENS_RAW)
    traj_alt = copy.deepcopy(traj)
    n_four = changed = 0
    for fn in dm["file"]:
        if fn not in traj or "pm_peak" not in traj[fn]:
            continue
        try:
            fr = fl(fn)
        except Exception:
            fr = None
        if fr is None or "time" not in fr.columns:
            continue
        use = [c for c in cols if c in fr.columns]
        if len(use) != 4:
            continue
        g = pd.DataFrame({"t": C._ft(fr["time"], mixed=True)})
        for c in use:
            v = pd.to_numeric(fr[c], errors="coerce"); v[(v < -40) | (v > 80)] = np.nan; g[c] = v
        g = g.dropna(subset=["t"]).set_index("t")
        q = D.quantities(D.series(g, use, "A"))
        if q is None:
            continue
        n_four += 1
        if q["pm_peak"] != traj[fn]["pm_peak"]:
            changed += 1
        traj_alt[fn]["pm_peak"] = q["pm_peak"]
    m815 = json.load(open(os.path.join("analyses", "M815_pm_peakmin_diagnostic.json"), encoding="utf-8"))["results"]["A"]["pm_peak"]
    if (changed, n_four) != (m815["nChanged"], m815["nCompared"]):
        raise Stop("V1 failed: %s drives changed of %s, M815 recorded %s of %s" % (changed, n_four, m815["nChanged"], m815["nCompared"]))
    rows_alt = C._battery_vs_ambient(dm, traj_alt, ambient)
    stats = row_stats(json.loads(json.dumps(rows_reg, default=float)), json.loads(json.dumps(rows_alt, default=float)))
    m = A["heatSoakCarryover"]["startConventionSensitivity"]
    block = build_block(stats, {"driveMasterMd5": md5, "nDrivesWithAllFourSensors": n_four, "nDrivesPeakChangedAllDrives": changed,
                                "V0": "the registered run equals the published batteryVsAmbient list leaf for leaf", "V1": "the number of drives with a changed peak equals the M815 count (%d of %d)" % (changed, n_four),
                                "script_sha256": hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest()},
                        {"pmStartChangedDrives": m["pmStartChangedDrives"], "pmEndChangedDrives": m["pmEndChangedDrives"], "nDrivesWithAlternative": m["basis"]["nDrivesWithAlternative"]})
    block = json.loads(json.dumps(block, default=float))
    with open(REC, "w", encoding="utf-8", newline="\n") as f:
        json.dump(block, f, indent=1, ensure_ascii=False, sort_keys=True)
    print(json.dumps({"basis": block["basis"], "stats": {k: block["listRows"][k] for k in ("nRows", "nBatPeakChanged", "nDeltaPeakChanged", "nBatPeakLower", "nBatPeak2COrMore", "nDeltaPeakRerounded")}}, indent=1))
    if "--splice" in sys.argv:
        B = splice_block(A, block, md5)
        with open(ARR, "w", encoding="utf-8", newline="\n") as f:
            json.dump(B, f, ensure_ascii=False, indent=1)
        print("spliced", KEY)


if __name__ == "__main__":
    try:
        main()
    except Stop as e:
        print("STOP:", e); sys.exit(3)
