"""M902 Rev 3.2 follow-ups (Director): Path B drop-one for the merged-current partition, verdict-field supersession,
raw/master energy-ratio explanation. Appends to analyses/M902_rev32.json and annotates analyses/M902_warmup_factors.json."""
import json
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import m902_rev32 as R  # noqa: E402
import m902_warmup_factors as W  # noqa: E402


def main():
    F = W.finish(pd.read_csv(os.path.join(ROOT, "audit", "tmp", "m902_feats.csv"), encoding="utf-8"))
    days = F["date"].to_numpy()
    groups = R.partition("P1")
    out = {}
    for rn, y in (("dT", (F["T1"] - F["T0"]).to_numpy(float)), ("T_end", F["T1"].to_numpy(float))):
        reps = []
        for sd in range(20):
            folds = W.make_folds(days, 100 + sd)
            names = list(groups)
            k = len(names)
            r2s = {frozenset(): 0.0}
            import itertools
            for r in range(1, k + 1):
                for S in itertools.combinations(range(k), r):
                    cols = [c for i in S for c in groups[names[i]]]
                    r2s[frozenset(S)] = float(W.r2(y, W.oof_predictions(F[cols].to_numpy(float), y, folds, "gb", seed=sd)))
            full = frozenset(range(k))
            phi = W.shapley(r2s, k)
            reps.append({"R2_full": r2s[full], "phi": dict(zip(names, map(float, phi))),
                         "unique": {n: float(r2s[full] - r2s[full - {i}]) for i, n in enumerate(names)}})
        out[rn] = {"nFoldSeedRepeats": 20,
                   "R2_full_median": float(np.median([r["R2_full"] for r in reps])),
                   "shapley_median": {g: float(np.median([r["phi"][g] for r in reps])) for g in groups},
                   "unique_median": {g: float(np.median([r["unique"][g] for r in reps])) for g in groups},
                   "unique_range": {g: [float(min(r["unique"][g] for r in reps)), float(max(r["unique"][g] for r in reps))] for g in groups}}
        print(rn, "done", flush=True)
    p32 = os.path.join(ROOT, "analyses", "M902_rev32.json")
    d = json.load(open(p32, encoding="utf-8"))
    d["pathB_merged_current_dropone"] = out
    d["rawMasterEnergyRatioNote"] = ("raw/master gross-energy ratio ~1.03 in the Rev 3.1 gate comes from the integration rule: the gate uses a per-sample rectangle "
                                     "rule, the master uses trapezoid with sign-crossing split (same 5 s cap). Re-integrated with the master rule on a random 60 drives "
                                     "the median ratio is 1.0001 (audit/tmp/m902_ratio_check.py, not a registered output).")
    json.dump(d, open(p32, "w", encoding="utf-8"), indent=1)
    p31 = os.path.join(ROOT, "analyses", "M902_warmup_factors.json")
    e = json.load(open(p31, encoding="utf-8"))
    e["decision"]["status"] = ("SUPERSEDED by Rev 3.2 (Director ruling): the field 'verdict' ignored the registered partition flip (R3.1-4); "
                               "no current>ambient or ambient>current verdict is supported. See analyses/M902_rev32.json.")
    json.dump(e, open(p31, "w", encoding="utf-8"), indent=1)
    print("written")


if __name__ == "__main__":
    main()
