"""RC stream: duplicate-timestamp and out-of-band sample scan of all canonical raw files (independent code). For every file with duplicate
timestamps in the current channel, recompute gross throughput with the duplicate order reversed to bound the order sensitivity. Writes rc_dupscan.json.
Usage: python rc_dupscan.py <work_dir>"""
import sys, os, json
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rc_lib
work = sys.argv[1]
rc = pd.read_csv(os.path.join(HERE, 'rc_perdrive.csv'), low_memory=False)
out = {'files': [], 'totals': {}}
nV_out = nI_art = 0; nV_tot = nI_tot = 0
for f, rp in zip(rc['file'], rc['raw_path']):
    df, t, _ = rc_lib.read_raw(os.path.join(work, 'raw', rp))
    for key, lo, hi in (('V', 200, 450), ('I', -900, 900)):
        col = rc_lib.COLS[key]
        if col in df.columns:
            v = pd.to_numeric(df[col], errors='coerce').dropna()
            if key == 'V':
                nV_tot += len(v); nV_out += int(((v < lo) | (v > hi)).sum())
            else:
                nI_tot += len(v); nI_art += int((v.abs() >= 900).sum())
    I = rc_lib.channel(df, t, 'I'); V = rc_lib.channel(df, t, 'V', 200, 450)
    if I is None or V is None or len(I[0]) < 3:
        continue
    d = np.diff(I[0]) == 0
    if not d.any():
        continue
    conflict = int((d & (np.diff(I[1]) != 0)).sum())
    res = {}
    for nm, sgn in (('fileOrder', 1), ('reversedTies', -1)):
        o = np.lexsort((sgn * np.arange(len(I[0])), I[0]))
        ti, vi = I[0][o], I[1][o]
        k = np.abs(vi) < 900; ti, vi = ti[k], vi[k]
        Vn = rc_lib.nearest(ti, V[0], V[1], 1.5); m = np.isfinite(Vn)
        a, b, _ = rc_lib.integ_pwl_split(ti[m], -vi[m] * Vn[m] / 1000)
        res[nm] = a + b
    out['files'].append({'file': f, 'nDupI': int(d.sum()), 'nConflictingDupI': conflict, 'thr_fileOrder': res['fileOrder'], 'thr_reversedTies': res['reversedTies'],
                         'absDiffKwh': abs(res['fileOrder'] - res['reversedTies'])})
F = pd.DataFrame(out['files'])
out['totals'] = {'nFilesDupI': int(len(F)), 'nFilesConflictingDupI': int((F.nConflictingDupI > 0).sum()) if len(F) else 0, 'maxAbsDiffKwh': float(F.absDiffKwh.max()) if len(F) else 0.0,
                 'sumAbsDiffKwh': float(F.absDiffKwh.sum()) if len(F) else 0.0, 'nVSamples': nV_tot, 'nVOutside200_450': nV_out, 'nISamples': nI_tot, 'nIArtifact_ge900A': nI_art}
json.dump(out, open(os.path.join(HERE, 'rc_dupscan.json'), 'w', encoding="utf-8"), indent=1)
print(json.dumps(out['totals']))
