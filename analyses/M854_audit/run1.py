import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fit import *
df = pd.read_pickle(os.path.join(ROOT, 'analyses/M854_audit', f'blocks_thr{int(THR)}_lim{LIM}'+os.environ.get('BLIP','')+'.pkl'))
cov = pd.read_pickle(os.path.join(ROOT, 'analyses/M854_audit', f'pedcov_thr{int(THR)}_lim{LIM}.pkl'))
def cnt(d): return dict(drives=d.file.nunique(), days=d.day.nunique(), onsets=int(d.y.sum()), blocks=len(d))
d0 = df[np.isfinite(df[['soc','spd','dur']]).all(axis=1)]
print('M0 all', cnt(d0))
for th in (0.9, 0.5):
    el = cov[cov > th].index
    d1 = df[df.file.isin(el) & np.isfinite(df[['soc','spd','dur','ped']]).all(axis=1)]
    print('M1 elig cov>',th, cnt(d1))
