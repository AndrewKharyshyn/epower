#!/usr/bin/env python3
"""M897 stage-1 comparison (spec analyses/M897_spec.md Rev 2.1 section 6, C1 and C2): the auditor's endpoint tables against analyses/M881_traj_variants.csv and its pair tables and
counts against the main-session reference run. Writes analyses/M897_stage1_comparison.json. Usage: python tools/m897_stage1_compare.py SANDBOX_DIR"""
import hashlib
import json
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
RUNS = {"native": "native", "A_fast_3_2": "fast_3_2", "B_fast_2_1": "fast_2_1", "C_slow_2_1": "slow_2_1", "D_fast_2_0": "fast_2_0"}
FIELDS = ["pm_start", "pm_end", "coolant_start", "coolant_end", "oil_start", "oil_end"]


def close(a, b):
    return abs(a - b) <= 1e-9 * max(1.0, abs(a), abs(b))


def main(sb):
    work = os.path.join(sb, "work")
    aud = pd.read_csv(os.path.join(work, "stage1_endpoints.csv"), encoding="utf-8")
    csv = pd.read_csv("analyses/M881_traj_variants.csv", encoding="utf-8")
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    res = {"milestone": "M897", "stage": 1, "specSha256": hashlib.sha256(open("analyses/M897_spec.md", "rb").read()).hexdigest(),
           "manifestSha256": hashlib.sha256(open(os.path.join(work, "stage1_manifest.json"), "rb").read()).hexdigest(), "C1": {}, "C2": {}}
    for run, cv in RUNS.items():
        a = aud[aud["run"] == run].set_index("file")
        c = csv[csv["variant"] == cv].set_index("file")
        n = mism = 0
        examples = []
        for fn in dm["file"]:
            for fld in FIELDS:
                av = a[fld].get(fn) if fn in a.index else np.nan
                cvv = c[fld].get(fn) if fn in c.index else np.nan
                n += 1
                ok = (pd.isna(av) and pd.isna(cvv)) or (not pd.isna(av) and not pd.isna(cvv) and float(av) == float(cvv))
                if not ok:
                    mism += 1
                    if len(examples) < 8:
                        examples.append([fn, fld, None if pd.isna(av) else float(av), None if pd.isna(cvv) else float(cvv)])
        res["C1"][run] = {"fieldsCompared": n, "mismatches": mism, "examples": examples, "auditorRows": int(len(a))}
    counts = json.load(open(os.path.join(work, "stage1_counts.json"), encoding="utf-8"))
    res["auditorCountsRaw"] = counts
    for run in RUNS:
        ref = json.load(open(os.path.join("audit", "tmp", "m897_ref_%s.json" % run), encoding="utf-8"))
        ac = counts[run]
        r = {"nPairs": [ref["nPairs"], ac["nPairs"]], "nPairsAmbient": [ref["nPairsAmbient"], ac["nPairsAmbient"]],
             "nPairsEqual": ref["nPairs"] == ac["nPairs"], "nPairsAmbientEqual": ref["nPairsAmbient"] == ac["nPairsAmbient"]}
        if not (r["nPairsEqual"] and r["nPairsAmbientEqual"]):
            res.setdefault("countMismatch", []).append(run)
        for fit in ("pack", "coolant", "oil"):
            P = ref["fits"][fit]["pairs"][0]
            fn = os.path.join(work, "stage1_pairs_%s_%s.csv" % (run, fit))
            t = pd.read_csv(fn, encoding="utf-8", dtype={"arrivalDay": str, "departureDay": str})
            rows = {"nRef": len(P["gapH"]), "nAud": int(len(t))}
            if rows["nRef"] == rows["nAud"]:
                gx = [close(float(x), float(y)) for x, y in zip(P["gapH"], t["gap_h"])]
                yy = [close(float(x), float(y)) for x, y in zip(P["y"], t["y"])]
                ad = [str(x) == str(y) for x, y in zip(P["arrivalDay"], t["arrivalDay"])]
                dd = [str(x) == str(y) for x, y in zip(P["departureDay"], t["departureDay"])]
                rows.update({"gapMismatch": int(len(gx) - sum(gx)), "yMismatch": int(len(yy) - sum(yy)), "arrivalDayMismatch": int(len(ad) - sum(ad)), "departureDayMismatch": int(len(dd) - sum(dd))})
            res["C2"].setdefault(run, {})[fit] = rows
        res["C2"][run]["referenceCounts"] = r
    bad = sum(v["mismatches"] for v in res["C1"].values()) + len(res.get("countMismatch", []))
    for run, d in res["C2"].items():
        for fit in ("pack", "coolant", "oil"):
            x = d[fit]
            if x["nRef"] != x["nAud"] or any(x.get(k, 0) for k in ("gapMismatch", "yMismatch", "arrivalDayMismatch", "departureDayMismatch")):
                bad += 1
    res["stage1Equal"] = bad == 0
    res["problems"] = bad
    with open("analyses/M897_stage1_comparison.json", "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1)
    print(json.dumps({"C1": {k: v["mismatches"] for k, v in res["C1"].items()}, "C2": {k: {f: (v[f]["nRef"], v[f]["nAud"], v[f].get("gapMismatch"), v[f].get("yMismatch"), v[f].get("arrivalDayMismatch"), v[f].get("departureDayMismatch")) for f in ("pack", "coolant", "oil")} for k, v in res["C2"].items()}, "equal": res["stage1Equal"]}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
