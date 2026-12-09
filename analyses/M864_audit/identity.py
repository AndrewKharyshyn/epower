import sys, os
sys.path.insert(0, os.path.join(os.getcwd(), 'analyses', 'M864_audit'))
import audit as A, pickle, numpy as np, compute_drive_summary_v6 as D
rows = pickle.load(open('analyses/M864_audit/rows.pkl', 'rb'))
mx = 0
for r in rows[::40]:
    df, tt = D._prep_bytes(A.load(r['file']))
    df1 = A.thin(df, 1, 0)
    # force the full thinning code path with f=1
    out = df.copy()
    for c in df.columns:
        if c == 'time': continue
        m = df[c].notna().to_numpy(); k = np.cumsum(m) - 1
        out[c] = out[c].mask(m & (k % 1 != 0)) if out[c].dtype != object else out[c]
    import energy_packets as EP
    e = A.drive_ext(out, tt, 1, 0); n = r[(1, 0)]
    for W in n: mx = max(mx, abs(e[W][0]-n[W][0]), abs(e[W][1]-n[W][1]))
print('identity max abs diff', mx, 'drives', len(rows[::40]))
