"""ST stream: Path A (road-load) vs Path B (fuel/BSFC) on the carried crossval.csv (pre-M366 basis, 82 drives; labelled historic in the payload).
Checks whether r = 0.997 is a scale (trip-size) artefact: correlation of totals vs of per-km intensities; ratio-of-sums with a day-clustered bootstrap.
Writes st_crossval_results.json."""
import json, os, sys
import numpy as np
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import st_common as C

cv = pd.read_csv(os.path.join(C.WORK, "crossval.csv"))
cv["day"] = cv["file"].str[:8]
out = {"n": int(len(cv)), "nDays": int(cv.day.nunique())}
for a, b, lab in (("E_gen_fuel", "E_gen_roadload", "generator"), ("E_trac_fuel", "E_trac_roadload", "traction")):
    pk_a, pk_b = cv[a] / cv["dist"], cv[b] / cv["dist"]
    ci, _ = C.boot_ratio(cv[b].to_numpy(), cv[a].to_numpy(), cv.day.to_numpy(), 4000, 42)
    out[lab] = {"pearsonTotals": round(float(cv[a].corr(cv[b])), 4), "pearsonPerKm": round(float(pk_a.corr(pk_b)), 4),
                "spearmanPerKm": round(float(pk_a.corr(pk_b, method="spearman")), 4),
                "ratioOfSumsRoadloadOverFuel": round(float(cv[b].sum() / cv[a].sum()), 4), "ci95DayCluster": [round(ci[0], 4), round(ci[1], 4)],
                "medianPerDriveRatio": round(float((cv[b] / cv[a]).median()), 4)}
json.dump(out, open(os.path.join(HERE, "st_crossval_results.json"), "w", encoding="utf-8"), indent=1)
print(json.dumps(out, indent=1))
