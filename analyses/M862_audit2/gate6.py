import sys; sys.path.insert(0,'analyses/M862_audit2')
from common import *
data={}
for fn in dm.file:
    f=L(fn); ts=tsec(f); c=[x for x in f.columns if x.startswith(RPM[:8])][0]
    data[fn]=(ts,f[c].to_numpy(float))
inv=['20260513_182950.csv','20260813_144601.csv']
def asof(ts,v,variant,lim=15):
    t0=np.floor(ts[0]) if variant[1]=='floor' else ts[0]
    n=int(np.floor(ts[-1]-t0))+1
    g=t0+np.arange(n)
    if variant[0]=='dropnan':
        m=~np.isnan(v); tt=ts[m]; vv=v[m]
    else: tt=ts; vv=v
    j=np.searchsorted(tt,g,side='right')-1
    out=np.full(n,np.nan); ok=j>=0
    age=np.where(ok,g-tt[np.clip(j,0,None)],np.inf)
    ok&=age<=lim
    out[ok]=vv[j[ok]]
    return out
for var in [('dropnan','floor'),('dropnan','first'),('keep','floor'),('keep','first')]:
  for lim in (15,):
    for mr in (2,3):
        tot=0;iv=0
        for fn,(ts,v) in data.items():
            k=len(onsets(asof(ts,v,var,lim),mr)); tot+=k
            if fn in inv: iv+=k
        print(var,lim,mr,tot,iv,flush=True)
