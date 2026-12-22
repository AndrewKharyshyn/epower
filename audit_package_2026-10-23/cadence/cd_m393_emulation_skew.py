#!/usr/bin/env python3
"""CD stream: does the production M379b/M393 emulation (tools/cadence_emulate.py, per-column independent thinning) change I-V co-timing?
Runs the PRODUCTION emulate() (work copy) on fast-regime clean drives with a vreg value, measures the I->V nearest-gap before/after and
re-estimates the vreg proxy with the own implementation on (a) the emulated bytes and (b) the emulated bytes with V re-interpolated at I times (sync).
Usage: python -I cd_m393_emulation_skew.py <work_dir> <out_json> [n_drives]"""
import sys, os, io, json
import numpy as np, pandas as pd
work, outp = sys.argv[1], sys.argv[2]; N = int(sys.argv[3]) if len(sys.argv) > 3 else 40
sys.path.insert(0, os.path.join(work, 'tools')); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import cadence_emulate as CE
import cd_raw_metrics as M
dm = pd.read_csv(os.path.join(work, 'drive_master.csv'), low_memory=False)
cr = pd.read_csv(os.path.join(work, 'cadence_regime.csv'))
dm = dm.merge(cr[['file', 'regime']], on='file')
cl = dm[(dm['ens_outlier_v2'].astype(str) != 'True') & dm['vreg_R_pack_mohm'].notna()]
fast = cl[cl['regime'] == 'fast'].sort_values('date')
slow = cl[cl['regime'] == 'slow']
rs = np.random.default_rng(7)
pool_files = [slow['file'].iloc[i] for i in sorted(rs.choice(len(slow), size=min(40, len(slow)), replace=False))]
pools = CE.build_pools([M.raw_path(work, f) for f in pool_files])
sel = fast.iloc[np.linspace(0, len(fast) - 1, min(N, len(fast))).astype(int)]
rows = []
def ivgap(df):
    t = M.tsec(df['time']); tI, _ = M.series(df, t, 'I'); tV, _ = M.series(df, t, 'V', 200, 450)
    if len(tI) < 3 or len(tV) < 3:
        return np.nan, np.nan
    j = np.searchsorted(tV, tI); j0 = np.clip(j - 1, 0, len(tV) - 1); j1 = np.clip(j, 0, len(tV) - 1)
    g = np.minimum(np.abs(tV[j0] - tI), np.abs(tV[j1] - tI))
    return (float(np.median(g)), float(np.mean(g > 0.3))), float(np.median(np.diff(tI)))
def vreg_of(df, mode):
    t = M.tsec(df['time'])
    S = {'I': M.series(df, t, 'I'), 'V': M.series(df, t, 'V', 200, 450), 'soc': M.series(df, t, 'soc')}
    return M.vreg(S, mode)[0]
for n, f in enumerate(sel['file']):
    b = open(M.raw_path(work, f), 'rb').read()
    df0 = pd.read_csv(io.BytesIO(b), low_memory=False)
    g0, p0 = ivgap(df0)
    rng = np.random.default_rng(n * 100003)
    eb, rep = CE.emulate(b, pools, rng)
    df1 = pd.read_csv(io.BytesIO(eb), low_memory=False)
    g1, p1 = ivgap(df1)
    rows.append({'file': f, 'iv_gap_med_orig': g0[0], 'iv_gap_med_emul': g1[0], 'iv_frac_gt300ms_orig': g0[1], 'iv_frac_gt300ms_emul': g1[1], 'I_dt_orig': p0, 'I_dt_emul': p1,
                 'R_orig_base': vreg_of(df0, 'base'), 'R_emul_base': vreg_of(df1, 'base'), 'R_orig_sync': vreg_of(df0, 'sync'), 'R_emul_sync': vreg_of(df1, 'sync')})
r = pd.DataFrame(rows)
both = r.dropna(subset=['R_emul_base', 'R_orig_base'])
bs = r.dropna(subset=['R_emul_sync', 'R_orig_sync'])
out = {'nDrives': len(r), 'poolDrives': len(pool_files), 'seedRule': 'rng(n*100003), pool rng(7) as M393',
       'ivGapMedian_orig_s': float(r['iv_gap_med_orig'].median()), 'ivGapMedian_emul_s': float(r['iv_gap_med_emul'].median()), 'ivFracGt300ms_orig_mean': float(r['iv_frac_gt300ms_orig'].mean()), 'ivFracGt300ms_emul_mean': float(r['iv_frac_gt300ms_emul'].mean()),
       'IdtMedian_orig_s': float(r['I_dt_orig'].median()), 'IdtMedian_emul_s': float(r['I_dt_emul'].median()),
       'nKeepProxyBase': int(len(both)), 'meanDiff_emul_minus_orig_base_mohm': float((both['R_emul_base'] - both['R_orig_base']).mean()),
       'nKeepProxySync': int(len(bs)), 'meanDiff_emul_minus_orig_sync_mohm': float((bs['R_emul_sync'] - bs['R_orig_sync']).mean()),
       'perDrive': rows}
json.dump(out, open(outp, 'w', encoding="utf-8"), indent=1, default=float)
print({k: v for k, v in out.items() if k != 'perDrive'})
