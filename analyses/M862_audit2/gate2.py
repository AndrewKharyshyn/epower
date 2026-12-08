import sys; sys.path.insert(0,'analyses/M862_audit2')
from common import *
import itertools
frames={}
for fn in dm.file:
    f=L(fn)
    if f is not None: frames[fn]=f
print(len(frames))
def g2(f,how,rnd):
    ts=tsec(f); t0=np.floor(ts[0]) if rnd=='floor' else np.round(ts[0]); 
    idx=(np.floor(ts-t0) if rnd=='floor' else np.round(ts-t0)).astype(int); n=idx.max()+1
    c=[x for x in f.columns if x.startswith(RPM[:8])][0]
    s=pd.Series(f[c].to_numpy(float),index=idx); s=s[~s.isna()]
    if how=='last': s=s[~s.index.duplicated(keep='last')]
    elif how=='first': s=s[~s.index.duplicated(keep='first')]
    else: s=s.groupby(level=0).mean()
    return s.reindex(range(n)).ffill(limit=15).to_numpy()
for how in ('last','first','mean'):
  for rnd in ('floor','round'):
    for mr in (2,3):
        tot=0;tot_clean=0
        for fn,f in frames.items():
            r=g2(f,how,rnd); k=len(onsets(r,mr)); tot+=k
        print(how,rnd,mr,tot,flush=True)
