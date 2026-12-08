import sys, os, numpy as np, pandas as pd, pickle
sys.path.insert(0, os.getcwd()); sys.path.insert(0, os.path.join(os.getcwd(), "tools"))
import compute_summary_arrays as C
from drive_raw_cache import make_frame_loader, fast_time
fl = make_frame_loader()
d = pd.read_csv("drive_master.csv", encoding="utf-8")
print(d.ens_outlier_v2.astype(str).value_counts().to_dict())
cl = d[(d.ens_outlier_v2.astype(str) != "True") & (d.distance_km > 0)]
print("clean+dist+class", len(cl))
THR = 400.0

def prep(fn):
    df = fl(fn)
    if df is None: return None
    df, _ = C._apply_speed_priority(df)
    df = df.rename(columns={k: v for k, v in C.RAW_MAP.items() if k in df.columns})
    t = fast_time(df["time"], mixed=True)
    df = df.assign(_t=t).dropna(subset=["_t"])
    return df

def grid_rpm(df, lim=15):
    s = pd.to_numeric(df["eng_rpm"], errors="coerce") if "eng_rpm" in df else pd.Series(np.nan, index=df.index)
    s = s.ffill(limit=lim).where(lambda x: x >= 0)
    g = pd.DataFrame({"rpm": s.values}, index=pd.DatetimeIndex(df["_t"].values))
    r = g.resample("1s").mean().ffill(limit=lim)
    return r["rpm"].values

def onsets(rpm):
    on = np.nan_to_num(rpm) > THR
    e = np.diff(np.concatenate([[0], on.astype(int), [0]]))
    s = np.where(e == 1)[0]; ln = np.where(e == -1)[0] - s
    return s[ln >= 2]

tot = 0; per = {}; ntr = 0
for fn in cl.file:
    df = prep(fn)
    if df is None: continue
    rpm = grid_rpm(df)
    n = len(onsets(rpm)); per[fn] = n; tot += n; ntr += 1
print("drives", ntr, "starts", tot)
pickle.dump(per, open("analyses/M862_audit/per_drive_starts.pkl", "wb"))
