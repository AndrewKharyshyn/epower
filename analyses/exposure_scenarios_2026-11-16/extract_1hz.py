"""Independent 1 Hz extractor for the exposure-scenario study (2026-11-16).
Own code: reads raw CSVs read-only, writes a compact cache OUTSIDE the tracked tree (scratch dir, XT_EXPO_SCRATCH).
Sign: raw BMS current is charge-positive (checked against SoC change); stored as I (A, charge > 0).
Grid: floor of absolute clock second; I and V = mean in bin, other channels = last in bin;
ffill limits: I, V, speed, rpm, torque, accel 5 s; SoC 30 s; temperatures / power limits 120 s (sparse PIDs).
"""
import os, re, sys, glob
import numpy as np, pandas as pd
from multiprocessing import Pool

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RAW = os.environ.get("XT_RAW_DIR", os.path.join(REPO, "raw"))
SCR = os.environ.get("XT_EXPO_SCRATCH", ".")
C = {
 'I': '[BMS] HV Battery Current (A)', 'V': '[BMS] HV Battery voltage (V)', 'soc': '[BMS] HV State of charge (%)',
 'T1': '[BMS] HV Battery Temperature Sensor 1 (℃)', 'T2': '[BMS] HV Battery Temperature Sensor 2 (℃)',
 'T3': '[BMS] HV Battery Temperature Sensor 3 (℃)', 'T4': '[BMS] HV Battery Temperature Sensor 4 (℃)',
 'Tbin': '[BMS] HV Battery Intake Air Temperature (℃)',
 'Pin_hp': '[BMS] Input possible power (hp)', 'Pin_kw': '[BMS] Input possible power (kW)',
 'Pout_hp': '[BMS] Output possible power (hp)', 'Pout_kw': '[BMS] Output possible power (kW)',
 'Thvc': '[VCM] HV Coolant Temperature (℃)', 'Tmot': '[VCM] Traction motor temperature (℃)',
 'vmax': '[BMS] Max Cell Voltage (V)', 'vmin': '[BMS] Min Cell Voltage (V)',
 'spd_vcm': '[VCM] Vehicle Speed (km/h)',
 'spd_obd': 'Швидкість автомобіля (km/h)',
 'tq': '[VCM] Motor Torque (N⋅m)', 'tqt': '[VCM] Target Motor Torque (N⋅m)',
 'rpm': 'Оберти двигуна (rpm)',
 'acc': 'Прискорення (g)',
 'iat': 'Температура повітря, що всмоктується (℃)',
 'Tcool': 'Температура охолодної рідини (℃)',
 'alt': 'Висота (GPS) (m)', 'lat': 'Latitude', 'lon': 'Longtitude',
}
FAST = ['I', 'V', 'spd', 'rpm', 'tq', 'tqt', 'acc']
MEAN = ['I', 'V']
COLS = ['I', 'V', 'soc', 'T1', 'T2', 'T3', 'T4', 'Tbin', 'Pin', 'Pout', 'Thvc', 'Tmot', 'vmax', 'vmin',
        'spd', 'tq', 'tqt', 'rpm', 'acc', 'iat', 'Tcool', 'alt', 'lat', 'lon']


def key_digits(name):
    return re.sub(r"\D", "", os.path.basename(name))[:14]


def one(path):
    try:
        hdr = pd.read_csv(path, nrows=0).columns
        use = ['time'] + [v for v in C.values() if v in hdr]
        d = pd.read_csv(path, usecols=use, low_memory=False)
        t = pd.to_datetime(d['time'], format='%H:%M:%S.%f', errors='coerce')
        ok = t.notna().values
        d = d[ok].copy(); t = t[ok]
        sec = (t - pd.Timestamp('1900-01-01')).dt.total_seconds().values
        dj = np.diff(sec); wrap = np.concatenate([[0], np.cumsum(dj < -12 * 3600)])
        sec = sec + wrap * 86400.0
        inv = {v: k for k, v in C.items()}
        d = d.rename(columns=inv).drop(columns=['time'])
        for k in list(d.columns):
            d[k] = pd.to_numeric(d[k], errors='coerce')
        if 'spd_vcm' in d and d['spd_vcm'].notna().sum() >= 20:
            d['spd'] = d['spd_vcm']
        elif 'spd_obd' in d:
            d['spd'] = d['spd_obd']
        else:
            d['spd'] = np.nan
        if 'Pin_hp' in d:
            d['Pin'] = d['Pin_hp'] * 0.7457
            d['Pout'] = d['Pout_hp'] * 0.7457 if 'Pout_hp' in d else np.nan
        elif 'Pin_kw' in d:
            d['Pin'] = d['Pin_kw']
            d['Pout'] = d['Pout_kw'] if 'Pout_kw' in d else np.nan

        def mask(c, lo, hi):
            if c in d:
                d.loc[(d[c] < lo) | (d[c] > hi), c] = np.nan
        mask('I', -900, 900); mask('V', 200, 450); mask('soc', 0, 100)
        for c in ['T1', 'T2', 'T3', 'T4', 'Tbin', 'Thvc', 'Tmot', 'iat', 'Tcool']:
            mask(c, -40, 130)
        mask('spd', 0, 260); mask('rpm', 0, 9000); mask('vmax', 2, 5); mask('vmin', 2, 5)
        for c in COLS:
            if c not in d:
                d[c] = np.nan
        s0 = np.floor(sec).astype(np.int64)
        d['s'] = s0
        g = d.groupby('s')
        out = pd.DataFrame(index=np.arange(s0.min(), s0.max() + 1))
        out = out.join(g[MEAN].mean()).join(g[[c for c in COLS if c not in MEAN]].last())
        out['nI'] = g['I'].count().reindex(out.index).fillna(0)
        out['Imax'] = g['I'].max().reindex(out.index)
        out['Imin'] = g['I'].min().reindex(out.index)
        for c in COLS:
            lim = 5 if c in FAST else (30 if c == 'soc' else 120)
            out[c] = out[c].ffill(limit=lim)
        out = out.astype(np.float32)
        out['sec'] = out.index.values.astype(np.float64)
        out.insert(0, 'key', key_digits(path))
        ti = sec[d['I'].notna().values]
        dtI = float(np.median(np.diff(ti))) if len(ti) > 3 else np.nan
        meta = {'key': key_digits(path), 'path': os.path.basename(path), 'n_rows': int(len(d)), 'dtI': dtI,
                't0': float(sec[0]), 't1': float(sec[-1]), 'nI': int(len(ti))}
        return out.reset_index(drop=True), meta
    except Exception as e:
        return None, {'key': key_digits(path), 'path': os.path.basename(path), 'error': repr(e)}


if __name__ == '__main__':
    m = pd.read_csv(os.path.join(REPO, 'drive_master.csv'), usecols=['file'])
    keys = {re.sub(r"\D", "", f)[:14]: f for f in m['file']}
    files = [p for p in sorted(glob.glob(os.path.join(RAW, '*.csv')))
             if not os.path.basename(p).lower().startswith('e4orce') and 'comparison' not in p.lower()
             and key_digits(p) in keys]
    print(len(files), 'raw files matched of', len(keys), 'master keys', flush=True)
    with Pool(8) as p:
        res = p.map(one, files, chunksize=4)
    frames = [r[0] for r in res if r[0] is not None]
    meta = pd.DataFrame([r[1] for r in res])
    meta['file'] = meta['key'].map(keys)
    big = pd.concat(frames, ignore_index=True)
    big['key'] = big['key'].astype('category')
    big.to_pickle(os.path.join(SCR, 'grid1hz.pkl'))
    meta.to_csv(os.path.join(SCR, 'grid_meta.csv'), index=False)
    print(big.shape, 'errors:', int(meta['error'].notna().sum()) if 'error' in meta else 0)
