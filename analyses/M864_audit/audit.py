import sys, os, json, time
sys.path.insert(0, os.getcwd()); sys.path.insert(0, os.path.join(os.getcwd(), 'tools'))
import numpy as np, pandas as pd
import compute_drive_summary_v6 as D
import energy_packets as EP
import ah_throughput as AH
from compute_summary_arrays import _canonical_bad
WS = [5, 10, 30, 60, 120]
dm = pd.read_csv('drive_master.csv', low_memory=False)
bad = _canonical_bad(dm)
nullr = dm['energy_null_reason'].notna()
anom = dm['sign_check'].astype(str).str.upper().eq('ANOMALY')
cr = pd.read_csv('cadence_regime.csv').set_index('file')['regime']
ok = dm[~bad & ~nullr & ~anom]
load = AH.raw_loader()

def thin(df, f, p):
    if f == 1: return df
    out = df.copy()
    for c in df.columns:
        if c == 'time' or c in ('Latitude', 'Longtitude', 'latitude', 'longitude'): continue
        m = df[c].notna().to_numpy()
        k = np.cumsum(m) - 1
        drop = m & ((k % f) != p)
        col = out[c].astype(float) if pd.api.types.is_numeric_dtype(out[c]) else out[c]
        out[c] = col.mask(drop)
    return out

def seg_ext(t, P):
    L = t[-1] - t[0]; t = t - t[0]
    res = {}
    cum = np.concatenate([[0], np.cumsum(0.5 * (P[1:] + P[:-1]) * np.diff(t))])
    def Pf(x): return np.interp(x, t, P)
    def E(x):
        i = np.clip(np.searchsorted(t, x, side='right') - 1, 0, len(t) - 2)
        dx = x - t[i]; sl = (P[i+1] - P[i]) / (t[i+1] - t[i])
        return cum[i] + P[i] * dx + 0.5 * sl * dx * dx
    for W in WS:
        if L < W: continue
        hi = L - W
        c = np.concatenate([[0, hi], t, t - W]); c = c[(c >= 0) & (c <= hi)]
        c = np.unique(c)
        # roots of D(s)=P(s+W)-P(s) between consecutive candidate breakpoints (D linear there)
        d = Pf(c + W) - Pf(c)
        r = []
        for j in range(len(c) - 1):
            if d[j] * d[j+1] < 0:
                r.append(c[j] + (c[j+1] - c[j]) * d[j] / (d[j] - d[j+1]))
        c = np.concatenate([c, r]) if r else c
        M = (E(c + W) - E(c)) / W
        res[W] = (max(0.0, M.max()), max(0.0, -M.min()))
    return res

def drive_ext(df, tt, f, p):
    ps = EP.pair_stream(df if f == 1 else thin(df, f, p), tt)
    if ps is None: return {}
    ts, P, _ = ps
    brk = np.where(np.diff(ts) > 5.0)[0] + 1
    out = {}
    for a, b in zip(np.split(ts, brk), np.split(P, brk)):
        if len(a) < 2: continue
        for W, (dd, cc) in seg_ext(a, b).items():
            o = out.get(W, (-1, -1)); out[W] = (max(o[0], dd), max(o[1], cc))
    return out

if __name__ == '__main__':
    t0 = time.time()
    VAR = [(1, 0), (2, 0), (2, 1), (3, 0), (3, 1), (3, 2)]
    rows = []
    miss = 0; noreg = 0; nostream = 0
    for _, r in ok.iterrows():
        f = r['file']
        reg = cr.get(f, np.nan)
        b = load(f)
        if b is None: miss += 1; continue
        df, tt = D._prep_bytes(b)
        if EP.pair_stream(df, tt) is None: nostream += 1; continue
        if pd.isna(reg): noreg += 1; continue
        rec = {'file': f, 'date': r['date'], 'reg': reg}
        for v in VAR: rec[v] = drive_ext(df, tt, *v)
        rows.append(rec)
    print('time', time.time() - t0, 'miss', miss, 'nostream', nostream, 'noreg', noreg, flush=True)
    import pickle; pickle.dump(rows, open('analyses/M864_audit/rows.pkl', 'wb'))
