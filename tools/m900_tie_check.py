#!/usr/bin/env python3
"""M900 pre-run check (spec analyses/M900_spec.md section 7, written before any thinned run): script-counted tied time stamps in the flow, rpm and speed series of the 568 fuel_recon_master files (raw_only basis, native),
NaT times inside a series, and the files that take the time-parse fallback. The released series builder sorts with an unstable quicksort, so a tie would leave the order of tied rows undefined.
Usage: python tools/m900_tie_check.py OUT.json   (reads the staged raw_only directory exactly as tools/gtr_recon_decimation.py does)"""
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT)
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import pandas as pd
import gtr_recon_decimation as G            # stages XT_RAW_DIR (raw_only) exactly as the bracket tool does
import recon_engine as RE

SERIES = (("flow", "tiedFlow"), ("rpm", "tiedRpm"), ("speed", "tiedSpeed"))


def main(out):
    files = list(pd.read_csv("fuel_recon_master.csv")["file"])
    res = {"nFiles": len(files), "rawBase": RE.BASE, "tiedFlow": {}, "tiedRpm": {}, "tiedSpeed": {}, "nanTimeInSeries": {}, "fallbackParse": [], "notFound": []}
    for fn in files:
        p = RE.BASE + fn
        if not os.path.exists(p):
            res["notFound"].append(fn)
            continue
        df = pd.read_csv(p, low_memory=False, usecols=lambda c: c in RE._USECOLS)
        try:
            pd.to_datetime(df["time"], format="%H:%M:%S.%f", errors="raise")
        except (ValueError, TypeError):
            res["fallbackParse"].append(fn)
        t = RE._parse_time(df["time"])
        if RE.CH["flow"] not in df.columns and RE.FLOW_ALIAS in df.columns:
            df[RE.CH["flow"]] = df[RE.FLOW_ALIAS]
        for name, key in SERIES:
            col = RE.CH[name]
            if col not in df.columns:
                continue
            v = pd.to_numeric(df[col], errors="coerce")
            m = v.notna().values
            tt = t[m]
            if tt.isna().any():
                res["nanTimeInSeries"].setdefault(name, []).append(fn)
            n = int(tt.dropna().duplicated().sum())
            if n:
                res[key][fn] = n
    res["summary"] = {"filesWithTiedFlow": len(res["tiedFlow"]), "tiedFlowRows": sum(res["tiedFlow"].values()), "filesWithTiedRpm": len(res["tiedRpm"]), "tiedRpmRows": sum(res["tiedRpm"].values()),
                      "filesWithTiedSpeed": len(res["tiedSpeed"]), "tiedSpeedRows": sum(res["tiedSpeed"].values()),
                      "filesWithNaTInFlowSeries": len(res["nanTimeInSeries"].get("flow", [])), "filesWithNaTInRpmSeries": len(res["nanTimeInSeries"].get("rpm", [])),
                      "filesWithNaTInSpeedSeries": len(res["nanTimeInSeries"].get("speed", [])), "filesFallbackParse": len(res["fallbackParse"]), "notFound": len(res["notFound"])}
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(res, f, indent=1)
    print(json.dumps(res["summary"]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
