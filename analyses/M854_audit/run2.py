import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fit import *
df = pd.read_pickle(os.path.join(ROOT, 'analyses/M854_audit', f'blocks_thr{int(THR)}_lim{LIM}'+os.environ.get('BLIP','')+'.pkl'))
cov = pd.read_pickle(os.path.join(ROOT, 'analyses/M854_audit', f'pedcov_thr{int(THR)}_lim{LIM}.pkl'))
el = cov[cov > .9].index
d1 = df[df.file.isin(el) & np.isfinite(df[['soc','spd','dur','ped']]).all(axis=1)]
d0 = df[np.isfinite(df[['soc','spd','dur']]).all(axis=1)]
out = {}
for name, d, ped in (('M1', d1, True), ('M0all', d0, False)):
    F = fit(d, ped)
    r = dict(n_drives=int(d.file.nunique()), n_days=int(d.day.nunique()), onsets=int(d.y.sum()),
             E1=e1(F), E1_nocorr=e1(F, 'n'), E2=e2(F))
    if ped:
        b = F['res'].params
    print(name, r, flush=True)
    out[name] = r
    # tertiles of at-risk rows by day-weighted SoC
    df_ = F['df']
    wt = 1.0 / df_.groupby('day')['y'].transform('size')
    o = np.argsort(df_.soc.values); cw = np.cumsum(wt.values[o]) / wt.sum()
    cuts = [df_.soc.values[o][np.searchsorted(cw, q)] for q in (1/3, 2/3)]
    print(' cuts', cuts)
    tert = np.digitize(df_.soc.values, cuts)
    for k, nm in enumerate(('low', 'mid', 'high')):
        sub = df_[tert == k]
        try:
            Ft = fit(sub, ped)
            rr = dict(n_drives=int(sub.file.nunique()), n_days=int(sub.day.nunique()), onsets=int(sub.y.sum()), E1=e1(Ft), E2=e2(Ft))
        except Exception as ex:
            rr = repr(ex)
        print(' ', nm, rr, flush=True); out[name+'_'+nm] = rr
json.dump(out, open(os.path.join(ROOT, 'analyses/M854_audit', 'run2.json'), 'w', encoding='utf-8'), default=float, indent=1)
