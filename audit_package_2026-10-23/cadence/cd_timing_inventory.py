#!/usr/bin/env python3
"""CD stream (audit 2026-10-23, section 5): independent per-drive timing inventory of the raw CSVs.
Independent of the production parser: own time parse (HH:MM:SS.fff -> seconds, own midnight unwrap), own nearest-neighbour pairing.
Usage: python -I cd_timing_inventory.py <work_dir> <out_csv>
Reads <work_dir>/drive_master.csv (file list) and <work_dir>/raw/*.csv (read-only). Writes one row per master drive."""
import sys, os, re, hashlib, json
import numpy as np, pandas as pd
from concurrent.futures import ProcessPoolExecutor

PID = {'I': '[BMS] HV Battery Current (A)', 'V': '[BMS] HV Battery voltage (V)', 'vmax': '[BMS] Max Cell Voltage (V)',
       'vmin': '[BMS] Min Cell Voltage (V)', 'soc': '[BMS] HV State of charge (%)', 'T1': '[BMS] HV Battery Temperature Sensor 1 (℃)',
       'spd': '[VCM] Vehicle Speed (km/h)'}


def raw_path(work, key):
    dg = re.sub(r'\D', '', key)
    if len(dg) != 14:
        return None
    y, mo, d, h, mi, s = dg[:4], dg[4:6], dg[6:8], dg[8:10], dg[10:12], dg[12:14]
    for c in (f'{y}-{mo}-{d} {h}-{mi}-{s}.csv', f'{y}-{mo}-{d}_{h}-{mi}-{s}.csv', key):
        p = os.path.join(work, 'raw', c)
        if os.path.exists(p):
            return p
    return None


def parse_t(ts):
    """own parse: 'HH:MM:SS[.f+]' -> seconds of day (float), NaN if malformed; returns (t, n_frac_digits array)"""
    s = ts.astype(str)
    m = s.str.extract(r'^(\d{1,2}):(\d{2}):(\d{2})(?:\.(\d+))?$')
    ok = m[0].notna()
    frac = m[3].fillna('')
    t = m[0].astype(float) * 3600 + m[1].astype(float) * 60 + m[2].astype(float) + pd.to_numeric('0.' + frac.where(frac != '', '0'), errors='coerce')
    t[~ok] = np.nan
    return t.values, frac.str.len().values, int((~ok).sum())


def unwrap(t):
    """own midnight unwrap: add 86400 after each backward step > 12 h"""
    t = t.copy(); ok = np.isfinite(t)
    tv = t[ok]
    d = np.diff(tv)
    back = d < -43200
    add = np.concatenate([[0], np.cumsum(back)]) * 86400.0
    t[ok] = tv + add
    return t, int(back.sum())


def nn_gap(ta, tb):
    """for each ta, signed offset to nearest tb (tb - ta)"""
    if len(ta) == 0 or len(tb) == 0:
        return np.array([])
    tb = np.sort(tb)
    j = np.searchsorted(tb, ta)
    j0 = np.clip(j - 1, 0, len(tb) - 1); j1 = np.clip(j, 0, len(tb) - 1)
    d0 = tb[j0] - ta; d1 = tb[j1] - ta
    return np.where(np.abs(d0) <= np.abs(d1), d0, d1)


def decimals(sv):
    s = sv.dropna().astype(str)
    if not len(s):
        return np.nan
    f = s.str.split('.').str[1].fillna('')
    return int(f.str.len().max())


def one(args):
    work, key, man = args
    p = raw_path(work, key)
    r = {'file': key}
    if p is None:
        r['status'] = 'missing'; return r
    b = open(p, 'rb').read()
    r['raw_name'] = os.path.basename(p)
    kk = re.sub(r'\D', '', key)
    r['sha256_match'] = (hashlib.sha256(b).hexdigest() == man.get(kk)) if man.get(kk) else None
    import io
    df = pd.read_csv(io.BytesIO(b), dtype=str, low_memory=False)
    r['n_rows'] = len(df); r['n_cols_nonempty'] = int(df.notna().any().sum())
    t, nd, nbad = parse_t(df['time'])
    r['time_bad'] = nbad
    r['time_frac_digits_mode'] = int(pd.Series(nd).mode().iloc[0]) if len(nd) else np.nan
    r['time_frac_digits_min'] = int(np.min(nd)); r['time_frac_digits_max'] = int(np.max(nd))
    tu, nwrap = unwrap(t)
    r['midnight_wraps'] = nwrap
    dt = np.diff(tu[np.isfinite(tu)])
    r['row_dt_dup'] = int((dt == 0).sum()); r['row_dt_back'] = int((dt < 0).sum())
    r['row_dt_back_max_s'] = float(-dt[dt < 0].min()) if (dt < 0).any() else 0.0
    r['row_dt_median_s'] = float(np.median(dt)) if len(dt) else np.nan
    r['row_gap_max_s'] = float(dt.max()) if len(dt) else np.nan
    r['duration_s'] = float(np.nanmax(tu) - np.nanmin(tu))
    ser = {}
    for k, c in PID.items():
        if c not in df.columns:
            r[f'{k}_n'] = 0; continue
        m = df[c].notna().values & np.isfinite(tu)
        v = pd.to_numeric(df[c][m], errors='coerce').values; tt = tu[m]
        r[f'{k}_n'] = int(len(tt))
        if k in ('I', 'V', 'vmax', 'vmin'):
            r[f'{k}_dec'] = decimals(df[c][m])
            uv = np.unique(v[np.isfinite(v)]); dd = np.diff(uv)
            r[f'{k}_quantum'] = float(np.min(dd[dd > 1e-9])) if len(dd) and (dd > 1e-9).any() else np.nan
        if len(tt) < 3:
            continue
        o = np.argsort(tt, kind='stable'); tt = tt[o]; v = v[o]
        ser[k] = (tt, v)
        d = np.diff(tt)
        r[f'{k}_dt_med'] = float(np.median(d)); r[f'{k}_dt_p10'] = float(np.percentile(d, 10)); r[f'{k}_dt_p90'] = float(np.percentile(d, 90))
        r[f'{k}_dt_p99'] = float(np.percentile(d, 99)); r[f'{k}_gap_max'] = float(d.max())
        r[f'{k}_frac_gt2s'] = float((d > 2).mean()); r[f'{k}_frac_gt5s'] = float((d > 5).mean()); r[f'{k}_dup_t'] = int((d == 0).sum())
        r[f'{k}_rep_frac'] = float((np.diff(v) == 0).mean())
        n3 = len(d) // 3
        if n3 >= 10:
            a, z = np.median(d[:n3]), np.median(d[-n3:])
            r[f'{k}_dt_med_first3'] = float(a); r[f'{k}_dt_med_last3'] = float(z)
        # rolling medians over 50-sample windows: within-drive cadence range
        if len(d) >= 100:
            rm = pd.Series(d).rolling(50).median().dropna().values
            r[f'{k}_dt_rollmed_min'] = float(rm.min()); r[f'{k}_dt_rollmed_max'] = float(rm.max())
    if 'vmax' in ser and 'vmin' in ser:
        g = nn_gap(ser['vmax'][0], ser['vmin'][0])
        r['spread_pair_absgap_med'] = float(np.median(np.abs(g))); r['spread_pair_absgap_p95'] = float(np.percentile(np.abs(g), 95))
        r['spread_pair_signed_med'] = float(np.median(g)); r['spread_pair_frac_le300ms'] = float((np.abs(g) <= 0.3).mean())
        if 'I' in ser:
            gi = nn_gap(ser['vmax'][0], ser['I'][0])
            r['spread_to_I_absgap_med'] = float(np.median(np.abs(gi))); r['spread_to_I_frac_le1500'] = float((np.abs(gi) <= 1.5).mean())
            r['spread_to_I_signed_med'] = float(np.median(gi))
    if 'I' in ser and 'V' in ser:
        g = nn_gap(ser['I'][0], ser['V'][0])
        r['IV_absgap_med'] = float(np.median(np.abs(g))); r['IV_absgap_p95'] = float(np.percentile(np.abs(g), 95))
        r['IV_signed_med'] = float(np.median(g)); r['IV_frac_le1500'] = float((np.abs(g) <= 1.5).mean())
        # V reuse: how many I samples share one V sample (held-value pairing under merge_asof nearest)
        tb = np.sort(ser['V'][0]); j = np.searchsorted(tb, ser['I'][0]); j0 = np.clip(j - 1, 0, len(tb) - 1); j1 = np.clip(j, 0, len(tb) - 1)
        jn = np.where(np.abs(tb[j0] - ser['I'][0]) <= np.abs(tb[j1] - ser['I'][0]), j0, j1)
        r['IV_V_reuse_frac'] = float(1 - len(np.unique(jn)) / len(jn))
    if 'soc' in ser and 'I' in ser:
        g = nn_gap(ser['I'][0], ser['soc'][0]); r['Isoc_frac_le1500'] = float((np.abs(g) <= 1.5).mean())
    r['status'] = 'ok'
    return r


def main():
    work, out = sys.argv[1], sys.argv[2]
    dm = pd.read_csv(os.path.join(work, 'drive_master.csv'), low_memory=False)
    man = json.load(open(os.path.join(work, 'raw_manifest.json'), encoding='utf-8'))
    recs = man.get('files') or man.get('records') or [v for v in man.values() if isinstance(v, list)][0]
    shamap = {re.sub(r'\D', '', x['canonical']): x['sha256'] for x in recs if isinstance(x, dict) and 'canonical' in x and x.get('role') == 'canonical'}
    jobs = [(work, f, shamap) for f in dm['file']]
    with ProcessPoolExecutor(10) as ex:
        rows = list(ex.map(one, jobs, chunksize=4))
    res = pd.DataFrame(rows)
    res = res.merge(dm[['file', 'date', 'time_start', 'I_sample_period_s', 'iv_alignment_gap_s', 'n_I_samples', 'ens_outlier_v2']], on='file', how='left')
    res.to_csv(out, index=False, lineterminator='\n')
    print('rows', len(res), res['status'].value_counts().to_dict())


if __name__ == '__main__':
    main()
