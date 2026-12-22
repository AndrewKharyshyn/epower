"""Cross-tabulate the two logger-cadence stratifications (HV-current PID rule of loggerCadence vs RPM PID rule of regenDisplayV2). Read-only."""
import json, os, sys
import pandas as pd
root = sys.argv[1]
dm = pd.read_csv(os.path.join(root, "drive_master.csv"), low_memory=False)
i = dm["I_sample_period_s"]; r = dm["ev_rpm_dt_med_s"]
a = pd.Series(pd.NA, index=dm.index, dtype="object"); a[i < 1.05] = "fast_I"; a[i >= 1.05] = "slow_I"
b = pd.Series(pd.NA, index=dm.index, dtype="object"); b[r < 1.0] = "fast_rpm"; b[r >= 1.0] = "slow_rpm"
ct = pd.crosstab(a.fillna("null_I"), b.fillna("null_rpm"))
out = {"crosstab": ct.to_dict(), "nDisagree": int(((a == "fast_I") & (b == "slow_rpm")).sum() + ((a == "slow_I") & (b == "fast_rpm")).sum()), "n": int(len(dm))}
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "cadence_crosstab.json"), "w", encoding="utf-8"), indent=1)
print(json.dumps(out))
