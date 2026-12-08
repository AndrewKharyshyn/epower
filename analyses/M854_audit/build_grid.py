# Blind audit M854: build 1 s grids per clean drive (LOCF limit 15 s per channel). Own implementation.
import pandas as pd, numpy as np, re, os, pickle, sys
from concurrent.futures import ProcessPoolExecutor
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
COLS = {'soc': '[BMS] HV State of charge (%)', 'rpm': 'Оберти двигуна (rpm)', 'spd': 'Швидкість автомобіля (km/h)',
        'ped': 'Положення педалі акселератора D (%)', 'cool': 'Температура охолодної рідини (℃)'}
LIM = int(os.environ.get('LIM', 15))
def rawname(f):
    d = re.findall(r'\d+', f)
    s = ''.join(d)
    return f"{s[0:4]}-{s[4:6]}-{s[6:8]} {s[8:10]}-{s[10:12]}-{s[12:14]}.csv"
def tsec(s):
    p = s.astype(str).str.extract(r'(\d+):(\d+):(\d+(?:\.\d+)?)').astype(float)
    t = (p[0]*3600+p[1]*60+p[2]).to_numpy()
    d = np.diff(t, prepend=t[0])
    t = t + 86400*np.cumsum(d < -3600)
    return t
def build(f, lim=LIM):
    fn = os.path.join(ROOT, 'raw', rawname(f))
    hdr = pd.read_csv(fn, encoding='utf-8', nrows=0).columns
    use = ['time'] + [c for c in COLS.values() if c in hdr]
    df = pd.read_csv(fn, encoding='utf-8', usecols=use)
    t = tsec(df['time']); t = t - t[0]
    ok = np.isfinite(t)
    n = int(np.floor(np.nanmax(t))) + 1
    out = {'n': n}
    for k, c in COLS.items():
        if c not in df.columns: out[k] = None; continue
        v = pd.to_numeric(df[c], errors='coerce').to_numpy()
        m = np.isfinite(v) & ok
        if m.sum() == 0: out[k] = None; continue
        s = pd.Series(v[m], index=np.floor(t[m]).astype(int))
        s = s[~s.index.duplicated(keep='last')]
        g = s.reindex(range(n))
        # age
        idx = pd.Series(np.where(g.notna(), np.arange(n), np.nan)).ffill()
        age = np.arange(n) - idx.to_numpy()
        g = g.ffill(limit=lim)
        out[k] = g.to_numpy(); out[k+'_age'] = age
    # raw sample period
    out['dt'] = float(np.nanmedian(np.diff(t[ok])))
    return out
def job(f):
    try: return f, build(f)
    except Exception as e: return f, repr(e)
if __name__ == '__main__':
    m = pd.read_csv(os.path.join(ROOT, 'drive_master.csv'), encoding='utf-8')
    m = m[m.ens_outlier_v2 == False]
    files = m.file.tolist()
    with ProcessPoolExecutor(6) as ex:
        res = dict(ex.map(job, files, chunksize=8))
    bad = {k: v for k, v in res.items() if isinstance(v, str)}
    print('built', len(res)-len(bad), 'bad', len(bad), list(bad.items())[:5])
    pickle.dump(res, open(os.path.join(ROOT, 'analyses/M854_audit', f'grids_lim{LIM}.pkl'), 'wb'))
