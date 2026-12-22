#!/usr/bin/env python3
"""m943_limit_diff_scan.py (M943 inventory, read only): how many raw samples sit in the bands where a reader's OWN plausibility limit and the shared table (sample_bounds.py) disagree.
For each channel it counts, over all drives of the master and from the raw files, the valid (non-NaN) samples ABOVE each candidate upper threshold and BELOW each candidate lower threshold
(samples and drives). The band between a reader's limit and the table bound is then a difference of two counts, so the effect of routing a reader through the table is known before any code
changes. The thresholds are the limits found by the static inventory of the 42 readers without the table (analyses/M943_spec.md section 1). Writes analyses/M943_inventory.json. Raw files are read only."""
import glob
import json
import os
import re
import sys
import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, ROOT)
import sample_bounds as SB

# channel -> (candidate upper thresholds, candidate lower thresholds): the table bounds and every reader limit found by the inventory
THRESH = {
    "I": ([500, 900, 1000], [-500, -900, -1000]),
    "V": ([450, 500], [200, 150, 100]),
    "T1": ([70, 80, 90, 130], [-40]), "T2": ([70, 80, 90, 130], [-40]), "T3": ([70, 80, 90, 130], [-40]), "T4": ([70, 80, 90, 130], [-40]),
    "T_intake": ([80, 90, 130], [-40]),
    "T_coolant": ([120, 130, 150, 200], [-40]),
    "T_motor": ([130, 180, 200], [-40]),
    "T_eng_coolant": ([130, 150, 200], [-40]),
    "T_oil": ([160, 200], [-40]),
    "speed": ([180, 250, 260], [0]), "speed_obd": ([180, 250, 260], [0]),
    "eng_rpm": ([6500, 7000, 9000], [0]),
    "Vcell_max": ([4.3, 5.0], [2.5, 2.0]), "Vcell_min": ([4.3, 5.0], [2.5, 2.0]),
}


def digits(n):
    return re.sub(r"\D", "", os.path.basename(str(n)))[:14]


def main():
    import compute_drive_summary_v6 as v6
    dm = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), low_memory=False)
    raw_dir = os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw")
    idx = {digits(p): p for p in glob.glob(os.path.join(raw_dir, "*.csv"))}
    res = {c: {"above": {str(t): {"samples": 0, "drives": 0} for t in hi}, "below": {str(t): {"samples": 0, "drives": 0} for t in lo}, "nValid": 0} for c, (hi, lo) in THRESH.items()}
    n = 0
    for f in dm["file"].astype(str):
        path = idx.get(digits(f))
        if not path:
            continue
        df = pd.read_csv(path, low_memory=False)
        df = df.rename(columns={k: v for k, v in v6.COL_MAP.items() if k in df.columns})
        n += 1
        for c, (hi, lo) in THRESH.items():
            if c not in df.columns:
                continue
            v = pd.to_numeric(df[c], errors="coerce").to_numpy(float)
            v = v[np.isfinite(v)]
            if not len(v):
                continue
            if c == "T_intake":
                v = v[v != -100.0]                                   # the not-available code is its own reason code, not a range question
            res[c]["nValid"] += int(len(v))
            for t in hi:
                k = int((v > t).sum())
                if k:
                    res[c]["above"][str(t)]["samples"] += k
                    res[c]["above"][str(t)]["drives"] += 1
            for t in lo:
                k = int((v < t).sum())
                if k:
                    res[c]["below"][str(t)]["samples"] += k
                    res[c]["below"][str(t)]["drives"] += 1
    out = {"milestone": "M943", "purpose": "read-only inventory of the bands between each reader's own plausibility limit and the shared table", "boundsTableSha256": SB.table_sha256(),
           "nDrives": n, "tableBounds": {c: [SB.BOUNDS[c]["lo"], SB.BOUNDS[c]["hi"]] for c in THRESH if c in SB.BOUNDS}, "counts": res,
           "reading": "samples above t = valid samples with value > t; a reader limit hi_r above the table hi_t keeps (above(hi_t) - above(hi_r)) samples the table would drop; a reader limit below the table hi_t drops (above(hi_r) - above(hi_t)) samples the table would keep; lower bounds likewise with below()"}
    with open(os.path.join(ROOT, "analyses", "M943_inventory.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps({"nDrives": n}))


if __name__ == "__main__":
    main()
