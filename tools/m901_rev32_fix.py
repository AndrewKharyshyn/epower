"""M901 Rev 3.2 corrections after the scoped blind check: fold-seed range of the merged-current estimates (Path A, 30 fold seeds)
and a T_start definition sensitivity that uses the SAME sensor definition at both ends (mean-sensor, max-sensor). Appends to analyses/M901_rev32.json."""
import json
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import m901_rev32 as R  # noqa: E402
import m901_warmup_factors as W  # noqa: E402


def main():
    F = W.finish(pd.read_csv(os.path.join(ROOT, "audit", "tmp", "m901_feats.csv"), encoding="utf-8"))
    days = F["date"].to_numpy()
    y = (F["T1"] - F["T0"]).to_numpy(float)
    yT = F["T1"].to_numpy(float)
    gp = R.partition("P1")
    reps = {"dT": [], "T_end": []}
    for sd in range(30):
        folds = W.make_folds(days, 1000 + sd)
        for rn, yy in (("dT", y), ("T_end", yT)):
            reps[rn].append(R.one(F, yy, folds, gp))
    rng = {rn: {"current_unique_range": [float(min(r["unique"]["current"] for r in v)), float(max(r["unique"]["current"] for r in v))],
                "current_unique_median": float(np.median([r["unique"]["current"] for r in v])),
                "current_shapley_range": [float(min(r["phi"]["current"] for r in v)), float(max(r["phi"]["current"] for r in v))],
                "sse_full_range": [float(min(r["sse_full"] for r in v)), float(max(r["sse_full"] for r in v))]} for rn, v in reps.items()}
    Fm = F.copy()
    Fm["T0"] = Fm["T0_maxsensor"]
    Fm["gap0"] = Fm["T0"] - Fm["T_amb_start"]
    ymax = (Fm["T1_maxsensor"] - Fm["T0_maxsensor"]).to_numpy(float)
    sens = {}
    for tag, D_, yy in (("mean_sensor_both_ends_primary", F, y), ("max_sensor_both_ends", Fm, ymax)):
        pt = R.one(D_, yy, W.make_folds(days, 42), R.BASE)
        sens[tag] = {"R2_full": pt["R2_full"], "current_share": pt["phi"]["G1_discharge"] + pt["phi"]["G2_charge_engoff"] + pt["phi"]["G3_charge_engon"],
                     "initial_state_share": pt["phi"]["G8_initial_state"], "note": "sum of 7-group current Shapley values, point estimate, no CI"}
    p32 = os.path.join(ROOT, "analyses", "M901_rev32.json")
    d = json.load(open(p32, encoding="utf-8"))
    d["foldSeedRange_merged_current_PathA_30seeds"] = rng
    d["T_start_definition_sensitivity_dT"] = {"superseded_note": "the earlier entry mixed a max-sensor start with a mean-sensor end (blind check); use this block",
                                              **sens, "earlier_mixed_definition": d["T_start_definition_sensitivity_dT"]}
    json.dump(d, open(p32, "w", encoding="utf-8"), indent=1)
    print(json.dumps({"rng": rng, "sens": sens}, indent=1))


if __name__ == "__main__":
    main()
