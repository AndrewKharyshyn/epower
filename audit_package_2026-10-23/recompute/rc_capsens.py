"""RC stream: sensitivity of the SoC-anchored offset, the corrected residual domain rule (|res| > 0.35 kWh) and the canonical exclusion count to the
SoC-bookkeeping capacity (2.1 kWh study constant vs the payload's own capacityBasis.kWhPer100 point). Independent recomputation (rc_perdrive.csv)
with the documented two-pass rule re-implemented. Writes rc_capsens.json. Usage: python rc_capsens.py <work_dir>"""
import sys, os, json
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import rc_lib
work = sys.argv[1]
R = pd.read_csv(os.path.join(HERE, 'rc_perdrive.csv'), low_memory=False); R['key'] = R.file.map(rc_lib.digits_key); R = R.set_index('key')
M = pd.read_csv(os.path.join(work, 'drive_master.csv'), low_memory=False); M['key'] = M.file.map(rc_lib.digits_key); M = M.set_index('key').reindex(R.index)
S = json.load(open(os.path.join(work, 'summary_arrays.json'), encoding='utf-8'))
kpt = S['capacityBasis']['kWhPer100']['point']
h = R['integr_time_h']; V = R['V_pack_median']
dist = M['distance_km']
def rules(res):
    return (((dist.fillna(0) > 5) & (R['gross_throughput_kwh'] < 0.3)) | (dist.fillna(0) < 0.2) | M['sign_check'].eq('ANOMALY')
            | ((R['n_I_samples'] < 100) & (R['duration_s'] > 600)) | (res.abs() > 0.35))
out = {}
for cap in (2.1, kpt, 1.8):
    res = R['net_draw_kwh'] - (R['soc_start'] - R['soc_end']) / 100 * cap
    m = res.notna() & V.notna()
    Vw = (V[m] * h[m]).sum() / h[m].sum()
    io = R['gross_throughput_kwh'].notna()
    excl = M['f_domain'].astype(str).eq('True')
    for _ in range(5):
        mm = m & ~excl
        i2 = res[mm].sum() * 1000 / (h[mm].sum() * Vw)
        r2 = res - i2 * V * h / 1000
        f = pd.Series(False, index=R.index); f[io] = rules(r2)[io]
        if f.equals(excl): break
        excl = f
    out[str(round(cap, 4))] = {'offset2pA': round(float(i2), 4), 'nDomainExcluded': int(excl.sum()), 'excludedFiles': sorted(excl[excl].index),
                               'corrNetSumKwh': round(float((R['net_draw_kwh'] - i2 * V * h / 1000)[m].sum()), 3)}
out['_published'] = {'I_offset_2p_A_applied': float(M['I_offset_2p_A_applied'].dropna().iloc[0]), 'nEnsOutlierV2': int(M['ens_outlier_v2'].astype(str).eq('True').sum()),
                     'filesEnsOutlierV2': sorted(M.index[M['ens_outlier_v2'].astype(str).eq('True')]), 'capacityBasis_kWhPer100': S['capacityBasis']['kWhPer100']}
json.dump(out, open(os.path.join(HERE, 'rc_capsens.json'), 'w', encoding="utf-8"), indent=1)
print(json.dumps(out, indent=0)[:3000])
