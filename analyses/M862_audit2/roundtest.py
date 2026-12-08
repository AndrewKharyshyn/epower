import sys; sys.path.insert(0,'analyses/M862_audit2')
import events as ev
from events import *
import collections
def gridcol_r(ts,f,key,t0,n,how):
    cc=[x for x in f.columns if x.startswith(key[:12])]
    sec=np.round(ts-t0) if how=='round' else np.floor(ts-t0)
    idx=sec.astype(int); n=max(n,idx.max()+1)
    s=pd.Series(f[cc[0]].to_numpy(float),index=idx); s=s[~s.isna()]
    s=s[~s.index.duplicated(keep='last')] if how=='roundlast' else s.groupby(level=0).mean()
    return s.reindex(range(n)).ffill(limit=15).to_numpy()
for how in ('round',):
    cnt=collections.Counter();tot=0
    for fn,e in zip(dm.file,dm.ens_outlier_v2):
        if e==True: continue
        D=process(fn); D['rpm']=gridcol_r(tsec(L(fn)),L(fn),RPM,D['t0'],D['n'],how)
        on=onsets_thr(D['rpm'],400.0); tot+=len(on)
        for i in on:
            if i<60: continue
            cnt[native(D,i)['status']]+=1
    print(how,tot,dict(cnt))
