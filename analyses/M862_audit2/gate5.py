import sys; sys.path.insert(0,'analyses/M862_audit2')
from common import *
import pickle
data={}
for fn in dm.file:
    f=L(fn); ts=tsec(f); c=[x for x in f.columns if x.startswith(RPM[:8])][0]
    data[fn]=(ts,f[c].to_numpy(float))
inv=['20260513_182950.csv','20260813_144601.csv']
def build(ts,v,agg,rnd,lim):
    if rnd=='floor': sec=np.floor(ts); 
    else: sec=np.round(ts)
    t0=sec[0]; idx=(sec-t0).astype(int); n=idx.max()+1
    s=pd.Series(v,index=idx); s=s[~s.isna()]
    if agg=='last': s=s[~s.index.duplicated(keep='last')]
    elif agg=='first': s=s[~s.index.duplicated(keep='first')]
    elif agg=='max': s=s.groupby(level=0).max()
    else: s=s.groupby(level=0).mean()
    s=s.reindex(range(n))
    if lim: s=s.ffill(limit=lim)
    return s.to_numpy()
for agg in ('mean','last','first','max'):
  for rnd in ('floor','round'):
    for lim in (0,3,5,10,15,20):
      for mr in (2,3):
        tot=0;iv=0
        for fn,(ts,v) in data.items():
            k=len(onsets(build(ts,v,agg,rnd,lim),mr)); tot+=k
            if fn in inv: iv+=k
        print(agg,rnd,lim,mr,tot,iv,flush=True)
