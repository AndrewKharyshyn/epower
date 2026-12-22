"""Extract I/V/SoC series per eligible drive to a scratch pickle (outside repo)."""
import os, re, sys, glob, pickle, numpy as np, pandas as pd
REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
OUT = sys.argv[1]
m = pd.read_csv(os.path.join(REPO, 'drive_master.csv'), usecols=['file', 'ens_outlier_v2'])
CI, CV, CS = '[BMS] HV Battery Current (A)', '[BMS] HV Battery voltage (V)', '[BMS] HV State of charge (%)'
CMX, CMN = '[BMS] Max Cell Voltage (V)', '[BMS] Min Cell Voltage (V)'
res = {}
for f, flag in zip(m.file, m.ens_outlier_v2):
    if flag is True or flag == 'True':
        continue
    dd = re.sub(r'\D', '', f)[:14]; d, t = dd[:8], dd[8:]
    rf = os.path.join(REPO, 'raw', f'{d[:4]}-{d[4:6]}-{d[6:]} {t[:2]}-{t[2:4]}-{t[4:]}.csv')
    if not os.path.exists(rf):
        print('missing', rf); continue
    df = pd.read_csv(rf, encoding='utf-8', encoding_errors='replace', usecols=lambda c: c in ('time', CI, CV, CS, CMX, CMN), low_memory=False)
    tt = pd.to_timedelta(df['time'].astype(str)).dt.total_seconds().values
    # unwrap midnight
    dt = np.diff(tt, prepend=tt[0]); tt = tt + 86400 * np.cumsum(dt < -43200)
    out = {'date': f'{d[:4]}-{d[4:6]}-{d[6:]}', 'nan_flag': not isinstance(flag, (bool, np.bool_))}
    for k, c in (('I', CI), ('V', CV), ('S', CS), ('Vmax', CMX), ('Vmin', CMN)):
        x = pd.to_numeric(df[c], errors='coerce').values if c in df else np.array([])
        ok = np.isfinite(x)
        out[k] = (tt[ok], x[ok]) if len(x) else (np.array([]), np.array([]))
    res[f] = out
with open(OUT, 'wb') as fh:
    pickle.dump(res, fh)
print(len(res), 'drives extracted')
