import pandas as pd, numpy as np, json, calendar, sys
m=pd.read_csv('drive_master.csv',encoding='utf-8',low_memory=False)
sc=pd.read_csv('driving_mix_sidecar.csv',encoding='utf-8')
ah=pd.read_csv('ah_throughput.csv',encoding='utf-8')
m['date']=pd.to_datetime(m['date'])
def truthy(s): return s.astype(str).str.lower().isin(['true','1','1.0'])
clean=~truthy(m['ens_outlier_v2'])
dt=m['drive_type'].astype(str)
base=m[clean].copy()
print('clean',len(base),'drive_type',base.drive_type.value_counts(dropna=False).to_dict())
lo,hi=m['date'].min(),m['date'].max()
elig=base[(base.drive_type.notna())&(~base.drive_type.astype(str).isin(['unknown','nan']))].copy()
elig['rate_ok']=(elig.distance_km>=1)&np.isfinite(elig.gross_throughput_kwh)&np.isfinite(elig.fce)
elig['mo']=elig.date.dt.month
print('eligible',len(elig),'days',elig.date.nunique(),'window',lo.date(),hi.date())
cls={'urban':'city','mixed':'mixed','mixed_highway':'highway','highway':'highway'}
elig['cls']=elig.drive_type.map(cls)
# calendar days of each month in window
alld=pd.date_range(lo,hi); cal=pd.Series(alld.month).value_counts().to_dict()
# support
sup=[]
for mo,g in elig.groupby('mo'):
    nd,ndy,km=len(g),g.date.nunique(),g.distance_km.sum()
    ok=nd>=10 and ndy>=5 and km>=100
    print(mo,nd,ndy,round(km,1),cal[mo],ok)
    if ok: sup.append(mo)
print('supported by floors',sup); sup=[x for x in sup if x!=5]; print('forced (May dropped, effective-day rule unknown)',sup)
mk=pd.read_csv('analyses/M852_kyiv_monthly_1991_2025.csv',encoding='utf-8',na_values=['MISSING'])
t9125=mk[[c for c in mk.columns if c not in('year','I-XII')]].mean().values
norm=[-3.2,-2.3,2.5,10.0,15.8,19.5,21.3,20.4,14.9,8.6,2.6,-1.8]
def seasons(t,c,w): return ['cold' if x<=c else 'warm' if x>=w else 'shoulder' for x in t]
def lrr(v,order):
    f=np.floor(v); r=int(100-f.sum()); idx=sorted(range(len(v)),key=lambda i:(-(v[i]-f[i]),order[i]))
    for i in idx[:r]: f[i]+=1
    return f
bands=lambda T: np.where(T<10,0,np.where(T<25,1,np.where(T<35,2,3)))
elig['band']=bands(elig.T_pack_mean_avg.values)
rated=ah.set_index('file')
elig['rated_fce']=elig.file.map(((rated.ah_discharge+rated.ah_charge)/5.0)/2)
def run(t,c,w,fcecol='fce',label=''):
    sn=seasons(t,c,w); seas={mo:sn[mo-1] for mo in range(1,13)}
    days={s:sum(calendar.monthrange(2001,mo)[1] for mo in range(1,13) if seas[mo]==s) for s in set(sn)}
    mix={};vec={}
    for mo in sup:
        g=elig[elig.mo==mo]; k=g.groupby('cls').distance_km.sum().reindex(['city','mixed','highway']).fillna(0)
        mix[mo]=(k/k.sum()).values*100
        e=g[g[fcecol].notna()&g.rate_ok]
        kmd=g.distance_km.sum()/cal[mo]
        v={'km':kmd,'fce':kmd*e[fcecol].sum()/e.distance_km.sum(),'hrs':g.duration_s.sum()/3600/cal[mo]}
        for b in range(4): v['b%d'%b]=g[g.band==b].duration_s.sum()/3600/cal[mo]
        vec[mo]=v
    annual={};smix={}
    for s in days:
        ms=[mo for mo in sup if seas[mo]==s]
        if not ms: continue
        smix[s]=np.mean([mix[mo] for mo in ms],axis=0)
        for key in vec[sup[0]]:
            annual[key]=annual.get(key,0)+days[s]*np.mean([vec[mo][key] for mo in ms])
    # all-year mix: months_s/12 x season mix (supported seasons) -- months actually supported
    num=sum(sum(1 for mo in range(1,13) if seas[mo]==s)*smix[s] for s in smix); den=sum(sum(1 for mo in range(1,13) if seas[mo]==s) for s in smix)
    comp=num/den
    # alt: all 12 months, months weighted by season
    H=np.array([annual['b0'],annual['b1'],annual['b2'],annual['b3']]);sh=H/H.sum()
    si=lambda w:(sh[1]+sh[2])*1+sh[0]*w+sh[3]*w
    out=dict(label=label,seasons={s:[mo for mo in range(1,13) if seas[mo]==s and mo in sup] for s in smix},comp=comp.round(2).tolist(),comp_rounded=lrr(comp,[0,1,2]).tolist(),km=round(annual['km']),fce=round(annual['fce'],1),stress=[round(si(w),3) for w in (1.5,2.0,2.5)])
    print(json.dumps(out)); return out
R={}
R['V0']=run(t9125,5,15,label='V0')
R['V1']=run(norm,5,15,label='V1')
R['V2']=run(t9125,7,18,label='V2')
R['V4']=run(t9125,5,15,fcecol='rated_fce',label='V4')
# ratio
b=elig[elig.rated_fce.notna()&(elig.fce>0)]
print('with rated',elig.rated_fce.notna().sum(),'of',len(elig),'sumratio',b.rated_fce.sum()/b.fce.sum())
r=(b.rated_fce/b.fce); print('ratio median',r.median(),'iqr',r.quantile(.25),r.quantile(.75),'min/max',r.min(),r.max())
R['ratio']=dict(median=r.median(),q25=r.quantile(.25),q75=r.quantile(.75),sumratio=b.rated_fce.sum()/b.fce.sum(),nrated=int(elig.rated_fce.notna().sum()),nelig=len(elig))
json.dump(R,open('analyses/M853_audit/result.json','w',encoding='utf-8'),indent=1,default=float)
