#!/usr/bin/env python3
"""CD stream: is the released cell-spread slope a persistent linear drift or a late-window level shift? Step (October) vs slope, rest-spread by month.
Usage: python -I cd_step_vs_slope.py <work_dir> <bands_csv> <out_json>"""
import sys, os, json
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cd_trend_confounding import fit, as_bool, MONTH_DAYS
work, bands, outp = sys.argv[1:4]
d = pd.read_csv(os.path.join(work, 'drive_master.csv'), low_memory=False).merge(pd.read_csv(bands), on='file', how='left')
d['date'] = pd.to_datetime(d['date']); d['day'] = d['date'].dt.strftime('%Y-%m-%d'); d['week'] = d['date'].dt.strftime('%G-W%V')
x = d[~as_bool(d['ens_outlier_v2'])].dropna(subset=['cell_spread_loaded_p95_mv', 'T_pack_mean_avg', 'peak_I_discharge']).copy()
x['months'] = (x['date'] - x['date'].min()).dt.total_seconds() / (MONTH_DAYS * 86400)
x['y'] = x['cell_spread_loaded_p95_mv']; x['T'] = x['T_pack_mean_avg']; x['I'] = x['peak_I_discharge']
x['oct'] = (x['day'] >= '2026-10-01').astype(float)
o = {'linear_released': fit(x, ['T', 'I']), 'linear_plus_october_step': fit(x, ['T', 'I', 'oct'])}
# coefficient of the October step itself (column index 4)
o['october_step_coefficient'] = fit(x, ['T', 'I', 'oct'], j=4)
# SSE comparison of the two nested descriptions (linear vs step-only)
def sse(cols):
    X = np.column_stack([np.ones(len(x))] + [x[c].values for c in cols]); b = np.linalg.lstsq(X, x['y'].values, rcond=None)[0]; e = x['y'].values - X @ b; return float(e @ e)
o['sse'] = {'months_T_I': sse(['months', 'T', 'I']), 'oct_T_I': sse(['oct', 'T', 'I']), 'months_oct_T_I': sse(['months', 'oct', 'T', 'I']), 'T_I_only': sse(['T', 'I'])}
o['step_only_coefficient'] = fit(x.assign(months=x['oct']), ['T', 'I'])   # coefficient of oct when it replaces months
o['rest_spread_median_by_month'] = x.groupby(x['date'].dt.strftime('%Y-%m'))['sp_median_rest'].median().round(2).to_dict()
o['loaded_p95_median_by_month'] = x.groupby(x['date'].dt.strftime('%Y-%m'))['y'].median().round(2).to_dict()
o['loaded_p95_median_by_isoweek_last8'] = x.groupby('week')['y'].median().round(2).iloc[-8:].to_dict()
json.dump(o, open(outp, 'w', encoding="utf-8"), indent=1, default=float)
for k in ('linear_released', 'linear_plus_october_step', 'october_step_coefficient', 'step_only_coefficient'):
    print(k, o[k]['slope'], o[k]['ci95'])
print(o['sse']); print(o['rest_spread_median_by_month']); print(o['loaded_p95_median_by_isoweek_last8'])
