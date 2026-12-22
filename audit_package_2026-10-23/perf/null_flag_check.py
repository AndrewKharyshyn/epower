"""PF stream: drives with a null canonical-exclusion flag and the eligibility families they enter (read-only). Usage: python null_flag_check.py REPO OUT_JSON"""
import json, sys
import pandas as pd
d = pd.read_csv(sys.argv[1] + "/drive_master.csv", low_memory=False)
tb = lambda s: s.astype(str).str.strip().str.lower().eq("true")
nul = d["ens_outlier_v2"].isna()
typed = d["drive_type"].notna() & (d["drive_type"] != "unknown")
res = {"nNullFlag": int(nul.sum()), "files": sorted(d.loc[nul, "file"]), "nullFlagWithIVSamples": int((nul & (d["n_I_samples"].fillna(0) > 2)).sum()),
       "inTypedClean": int((nul & typed).sum()), "inEvCensus": int((nul & tb(d["ev_valid"])).sum()), "kmInEvCensus": round(float(d.loc[nul & tb(d["ev_valid"]), "distance_km"].sum()), 1),
       "inCurrentIntegral": int((nul & d["gross_throughput_kwh"].notna()).sum()),
       "semantics": {"eligibility.py": "missing ens_outlier_v2 -> EligibilityError (never treated as clean), fuel-instrumented rows only",
                     "compute_summary_arrays._audit_eligibility / _as_bool": "NaN -> not excluded (clean)"}}
json.dump(res, open(sys.argv[2], "w", encoding="utf-8"), indent=1); print(res)
