import pickle, numpy as np, pandas as pd
fr=pickle.load(open('frame.pkl','rb'))
rows=[]
for d in fr:
    t,I,Tm=d['t'],d['I'],d['Tm']
    ok=~np.isnan(Tm)
    ts=Tm[ok][0] if ok.any() else np.nan
    dt=np.diff(t,append=0); dt=np.clip(dt,0,5)   # hold, cap 5 s
    ah=np.abs(np.nan_to_num(I))*dt/3600
    ge35=(ah[Tm>=35]).sum() if ok.any() else 0
    rows.append(dict(file=d['file'],date=d['date'],clean=d['clean'],Tstart=ts,ah=ah.sum(),ah35=ge35,dur=t[-1]))
o=pd.DataFrame(rows); o.to_pickle('obs.pkl')
print(o.clean.value_counts(dropna=False))
for lab,sel in [('clean',o.clean==False),('nonout',o.clean!=True),('all',o.clean.notna()|True)]:
    x=o[sel]; print(lab,len(x),x.date.nunique(),'starts<15',(x.Tstart<15).sum(),'ah35 share',x.ah35.sum()/x.ah.sum())
    h=x[x.date>='2026-09-01']; h=h[h.date<'2026-12-01']; print('  SepNov',len(h),h.date.nunique(),(h.Tstart<15).sum(),h.ah35.sum()/h.ah.sum())
    h=x[x.date<'2026-09-01']; print('  MayAug',len(h),h.date.nunique(),(h.Tstart<15).sum(),h.ah35.sum()/h.ah.sum())
print(o.Tstart.isna().sum())
