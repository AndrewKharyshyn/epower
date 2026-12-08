# Blind audit M854: person-period construction + cloglog hazard + E1/E2 + tertiles. Own implementation from spec.
import pandas as pd, numpy as np, pickle, os, sys, json, warnings
import patsy, statsmodels.api as sm
warnings.filterwarnings('ignore')
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
THR = float(os.environ.get('THR', 400)); LIM = int(os.environ.get('LIM', 15)); EXCL = int(os.environ.get('EXCL', 60))
G = pickle.load(open(os.path.join(ROOT, 'analyses/M854_audit', f'grids_lim{LIM}.pkl'), 'rb'))
m = pd.read_csv(os.path.join(ROOT, 'drive_master.csv'), encoding='utf-8')
s = pd.read_csv(os.path.join(ROOT, 'seasonal_drive_master.csv'), encoding='utf-8', usecols=['file', 'thermal_regime'])
m = m.merge(s, on='file', how='left')
m = m[m.ens_outlier_v2 == False].reset_index(drop=True)

def drive_rows(f, g):
    n = g['n']
    if g['rpm'] is None or g['soc'] is None or g['spd'] is None: return None
    rpm = g['rpm']; on = rpm > THR; valid = np.isfinite(rpm)
    soc = g['soc']; spd = g['spd']
    ped = g['ped'] if g['ped'] is not None else np.full(n, np.nan)
    rows = []
    # spell id: new spell starts at an off second following an on second (or at 0)
    t = 0; spell_start = 0; prev_on = False
    # event: on[t] and on[t+1], with state off at start of t (prev not on)
    spell_start = 0
    for t in range(n):
        if not valid[t]:
            continue
        if on[t]:
            if (not prev_on) and t >= EXCL and t >= 1:
                ev = 1 if (t+1 < n and valid[t+1] and on[t+1]) else 0
                if ev == 1 or os.environ.get('BLIP') != 'drop': rows.append((t, t - spell_start, ev, 1))
            prev_on = True
            continue
        # off second
        if prev_on:
            spell_start = t; prev_on = False
        if t >= EXCL:
            rows.append((t, t - spell_start, 0, 0))
    if not rows: return None
    r = np.array(rows)
    tt = r[:, 0]
    # covariates up to t-1; pedal max over t-2..t-1
    soc_c = soc[tt-1]; spd_c = spd[tt-1]
    p1 = ped[tt-1]; p2 = ped[tt-2]
    ped_c = np.fmax(p1, p2)
    d = pd.DataFrame({'t': tt, 'dur': r[:, 1], 'y': r[:, 2], 'soc': soc_c, 'spd': spd_c, 'ped': ped_c, 'ped_ok': np.isfinite(ped_c)})
    return d

def blocks(d):
    # aggregate consecutive at-risk seconds within the same spell into 2 s blocks (width 1 or 2)
    sp = (d.t - d.dur)  # spell start identifier
    d = d.copy(); d['sp'] = sp
    d['k'] = d.groupby('sp').cumcount() // 2
    agg = d.groupby(['sp', 'k'], sort=False).agg(t=('t', 'first'), dur=('dur', 'first'), y=('y', 'max'), w=('y', 'size'),
        soc=('soc', 'first'), spd=('spd', 'first'), ped=('ped', 'first'), ped_ok=('ped_ok', 'first')).reset_index(drop=True)
    return agg

def build_all():
    out = []; cov = {}
    for i, r in m.iterrows():
        g = G[r.file]
        if isinstance(g, str): continue
        d = drive_rows(r.file, g)
        if d is None: continue
        d['file'] = r.file; d['day'] = r.date; d['therm'] = r.thermal_regime; d['dt'] = g['dt']
        cov[r.file] = d.ped_ok.mean()
        out.append(blocks(d).assign(file=r.file, day=r.date, therm=r.thermal_regime, dt=g['dt']))
    return pd.concat(out, ignore_index=True), cov

def wins(df, cols):
    lo = {c: df[c].quantile(.01) for c in cols}; hi = {c: df[c].quantile(.99) for c in cols}
    for c in cols: df[c] = df[c].clip(lo[c], hi[c])
    return df

def fit(df, pedal, label=''):
    cols = ['soc', 'spd', 'dur'] + (['ped'] if pedal else [])
    df = df[np.isfinite(df[cols]).all(axis=1)].copy()
    df = wins(df, cols)
    terms = ' + '.join(f"cr({c}, df=4, constraints='center')" for c in cols) + " + C(therm, Treatment('warm'))"
    y, X = patsy.dmatrices('y ~ ' + terms, df, return_type='dataframe')
    mod = sm.GLM(y, X, family=sm.families.Binomial(link=sm.families.links.CLogLog()), offset=np.log(df.w.values))
    res = mod.fit(maxiter=100)
    days = pd.factorize(df.day)[0]
    r1 = mod.fit(maxiter=100, cov_type='cluster', cov_kwds={'groups': days})
    r0 = mod.fit(maxiter=100, cov_type='cluster', cov_kwds={'groups': days, 'use_correction': False})
    return dict(df=df, X=X, res=res, rc=r1, rn=r0, cols=cols, di=X.design_info, days=days, mod=mod)

def design_at(F, spdvals, soc=None, dur=None, ped=None, therm='warm'):
    df = F['df']
    base = {c: np.nanmedian(df[c]) for c in F['cols']}
    n = len(spdvals)
    nd = pd.DataFrame({c: np.full(n, base[c]) for c in F['cols']})
    nd['spd'] = spdvals
    if soc is not None: nd['soc'] = soc
    nd['therm'] = therm
    nd['y'] = 0
    X = patsy.build_design_matrices([F['di']], nd)[0]
    return np.asarray(X)

def e1(F, cov='cluster', v1=50., v0=30.):
    X = design_at(F, np.array([v1, v0]))
    c = X[0] - X[1]
    b = F['res'].params.values
    V = (F['rc'] if cov == 'cluster' else F['rn']).cov_params().values
    est = c @ b; se = np.sqrt(c @ V @ c)
    return np.exp(est), np.exp(est - 1.96*se), np.exp(est + 1.96*se)

def e2(F, cov='cluster'):
    up = np.arange(40, 61, 2.); lo = np.arange(20, 39, 2.)
    Xu = design_at(F, up); Xl = design_at(F, lo)
    b = F['res'].params.values
    def f(b):
        hu = 1 - np.exp(-np.exp(Xu @ b)); hl = 1 - np.exp(-np.exp(Xl @ b))
        return np.log(hu.mean() / hl.mean())
    est = f(b)
    # numeric gradient
    gr = np.array([(f(b + e) - f(b - e)) / 2e-6 for e in np.eye(len(b)) * 1e-6])
    V = F['rc'].cov_params().values
    se = np.sqrt(gr @ V @ gr)
    return np.exp(est), np.exp(est - 1.96*se), np.exp(est + 1.96*se)

if __name__ == '__main__':
    df, cov = build_all()
    df.to_pickle(os.path.join(ROOT, 'analyses/M854_audit', f'blocks_thr{int(THR)}_lim{LIM}{os.environ.get("BLIP","")}.pkl'))
    pd.Series(cov).to_pickle(os.path.join(ROOT, 'analyses/M854_audit', f'pedcov_thr{int(THR)}_lim{LIM}.pkl'))
    print('all blocks', len(df), 'drives', df.file.nunique(), 'onsets', df.y.sum())
