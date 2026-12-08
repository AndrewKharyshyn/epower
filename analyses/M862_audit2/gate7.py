import sys; sys.path.insert(0,'analyses/M862_audit2')
from common import *
data={}
for fn in dm.file:
    f=L(fn); ts=tsec(f); c=[x for x in f.columns if x.startswith(RPM[:8])][0]
    data[fn]=(ts,f[c].to_numpy(float))
inv=['20260513_182950.csv','20260813_144601.csv']
def rel(ts,v,agg,lim,how):
    rt=ts-ts[0]
    idx=(np.floor(rt) if how=='floor' else np.round(rt)).astype(int); n=idx.max()+1
    s=pd.Series(v,index=idx); s=s[~s.isna()]
    if agg=='last': s=s[~s.index.duplicated(keep='last')]
    elif agg=='first': s=s[~s.index.duplicated(keep='first')]
    else: s=s.groupby(level=0).mean()
    return s.reindex(range(n)).ffill(limit=lim).to_numpy()
for agg in ('mean','last','first'):
  for how in ('floor','round'):
    for mr in (2,3):
        tot=0;iv=0
        for fn,(ts,v) in data.items():
            k=len(onsets(rel(ts,v,agg,15,how),mr)); tot+=k
            if fn in inv: iv+=k
        print(agg,how,mr,tot,iv,flush=True)
