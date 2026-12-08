import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fit import *
df = pd.read_pickle(os.path.join(ROOT, 'analyses/M854_audit', f'blocks_thr{int(THR)}_lim{LIM}.pkl'))
d0 = df[np.isfinite(df[['soc','spd','dur']]).all(axis=1)]
cov = pd.read_pickle(os.path.join(ROOT, 'analyses/M854_audit', f'pedcov_thr{int(THR)}_lim{LIM}.pkl'))
d1 = df[df.file.isin(cov[cov>.9].index) & np.isfinite(df[['soc','spd','dur','ped']]).all(axis=1)]
for nm, d in (('M1', d1), ('M0', d0)):
    for lab, sub in (('low', d[d.soc < 60.5]), ('high', d[d.soc >= 67.5]), ('all', d)):
        bands = pd.cut(sub.spd, [0,10,20,30,40,50,60,80,200], right=False)
        g = sub.groupby(bands).agg(sec=('w','sum'), ev=('y','sum'), drives=('file','nunique'), days=('day','nunique'), soc=('soc','median'))
        g['rate_per_1000s'] = 1000*g.ev/g.sec
        print(nm, lab); print(g.round(2).to_string())
