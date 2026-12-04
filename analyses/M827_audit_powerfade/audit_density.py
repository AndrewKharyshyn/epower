# Independent recomputation of the logging-density covariates from raw files (auditor's own code).
# eff_dt_s: median positive inter-sample interval < 20 s between consecutive rows with a HV-current sample.
# coverage_frac: fraction of logged rows carrying a HV-current sample. n_I, duration_s as the sidecar describes.
import os, re, sys, json
import numpy as np, pandas as pd
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
OUT = os.path.dirname(__file__)
m = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), encoding="utf-8")
ok = (m["ens_outlier_v2"] == False) & m["vreg_R_pack_mohm"].notna() & m["T_pack_mean_avg"].notna() & m["vreg_I_p95_A"].notna()
rows = []
for f in m.loc[ok, "file"]:
    k = "".join(re.findall(r"\d", f))[:14]
    cand = [r for r in os.listdir(os.path.join(ROOT, "raw")) if "".join(re.findall(r"\d", r))[:14] == k]
    raw = os.path.join(ROOT, "raw", cand[0]) if cand else "NA"
    if not os.path.exists(raw):
        rows.append(dict(file=f, reason="missing raw")); continue
    d = pd.read_csv(raw, encoding="utf-8", usecols=[0, 1])
    t = pd.to_timedelta(d.iloc[:, 0].astype(str), errors="coerce").dt.total_seconds().to_numpy()
    # midnight rollover: unwrap
    t = np.where(np.isnan(t), np.nan, t)
    dt = np.diff(t); wrap = np.where(dt < -43200)[0]
    for w in wrap: t[w + 1:] += 86400
    cur = d.iloc[:, 1].notna().to_numpy()
    n_rows = len(d); n_I = int(cur.sum())
    tc = t[cur]; iv = np.diff(tc); iv = iv[(iv > 0) & (iv < 20)]
    rows.append(dict(file=f, n_I=n_I, n_rows=n_rows, duration_s=float(np.nanmax(t) - np.nanmin(t)) if False else float(t[-1] - t[0]),
                     eff_dt_s=float(np.median(iv)) if len(iv) else np.nan, coverage_frac=n_I / n_rows, reason=""))
pd.DataFrame(rows).to_csv(os.path.join(OUT, "density_independent.csv"), index=False, encoding="utf-8")
print(len(rows))
