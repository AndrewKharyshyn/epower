import pandas as pd,numpy as np,json
d=pd.read_csv('drive_master.csv',low_memory=False)
s=pd.read_csv('seasonal_drive_master.csv',low_memory=False)[['file','thermal_regime','pack_temp_start_c']]
d=d.drop(columns=[c for c in ['thermal_regime','pack_temp_start_c'] if c in d]).merge(s,on='file',how='left')
ok=lambda c:(d[c].astype(str)!='True')
dt=d.drive_type.astype(str).str.lower().replace({'city':'urban'})
d=d[ok('ens_invalid')&ok('ens_outlier_v2')&(dt=='urban')&d.thermal_regime.isin(['warm','shoulder'])&d.gross_throughput_kwh.notna()&(d.distance_km>0)].copy()
d['day']=d.date.astype(str)
t=d.time_start.astype(str).str.split(':',expand=True).astype(float);d['hr']=t[0]+t[1]/60
d['W']=d.thermal_regime.str.lower()=='warm'
print(d.W.value_counts(), d.groupby('W').day.nunique())
def est(x):
    r={}
    for k,g in x.groupby('W'): r[k]=100*g.gross_throughput_kwh.sum()/g.distance_km.sum()
    return r[False]-r[True]
def boot(x,seed=42,n=4000):
    rng=np.random.default_rng(seed);days=np.array(sorted(x.day.unique()))
    gd={k:g for k,g in x.groupby('day')}
    # precompute per-day sums
    a=x.groupby(['day','W']).agg(e=('gross_throughput_kwh','sum'),k=('distance_km','sum')).unstack(fill_value=0).reindex(days).fillna(0)
    eW,kW,eS,kS=[a[('e',True)].values,a[('k',True)].values,a[('e',False)].values,a[('k',False)].values]
    out=[]
    for _ in range(n):
        i=rng.integers(0,len(days),len(days))
        if kW[i].sum()==0 or kS[i].sum()==0: continue
        out.append(100*eS[i].sum()/kS[i].sum()-100*eW[i].sum()/kW[i].sum())
    return np.percentile(out,[2.5,97.5])
def rep(nm,x,seed=42):
    c=x.groupby('W').size();dd=x.groupby('W').day.nunique()
    ci=boot(x,seed);print(nm,dict(c),dict(dd),round(est(x),3),ci.round(2));return dict(nW=int(c.get(True,0)),nS=int(c.get(False,0)),dW=int(dd.get(True,0)),dS=int(dd.get(False,0)),est=est(x),ci=list(ci))
R={}
R['all']=rep('all',d)
for nm,m in [('<3',d.distance_km<3),('3-10',(d.distance_km>=3)&(d.distance_km<10)),('>=10',d.distance_km>=10)]: R[nm]=rep(nm,d[m])
both=set(d[d.W].day)&set(d[~d.W].day);D1=d[d.day.isin(both)];R['D1']=rep('D1',D1)
def supp(x,q=(5,95),vars=('hr','soc_start','pack_temp_start_c'),method='linear'):
    m=pd.Series(True,index=x.index)
    for v in vars:
        a=x[x.W][v].dropna();b=x[~x.W][v].dropna()
        lo=max(np.percentile(a,q[0],method=method),np.percentile(b,q[0],method=method));hi=min(np.percentile(a,q[1],method=method),np.percentile(b,q[1],method=method))
        m&=(x[v]>=lo)&(x[v]<=hi)
    return m
D2=d[supp(d)];R['D2']=rep('D2',D2)
D3=D1[supp(D1)] ; R['D3_sup_in_D1']=rep('D3 support recomputed in D1',D3)
D3b=D2[D2.day.isin(set(D2[D2.W].day)&set(D2[~D2.W].day))];R['D3_both']=rep('D3 = D1&D2 (intersect)',D3b)
D3c=D1[D1.index.isin(D2.index)];R['D3_D1capD2']=rep('D3 D1 and D2 rows',D3c)
# alt D2: bounds from union / strict inequality / quantile each variable on dropna rows jointly
m=supp(d,method='lower');print('D2 lower',m.groupby(d.W).sum().to_dict())
m=supp(d,method='nearest');print('D2 nearest',m.groupby(d.W).sum().to_dict())
Dj=d.dropna(subset=['hr','soc_start','pack_temp_start_c']);print('nan drop',len(d)-len(Dj));m=supp(Dj);print('D2 complete-case bounds',Dj[m].groupby('W').size().to_dict())
# SMD
d['doy']=pd.to_datetime(d.day).dt.dayofyear;d['wk']=(pd.to_datetime(d.day).dt.dayofweek>=5).astype(float)
def smd(v,x=d):
    a=x[~x.W][v].dropna();b=x[x.W][v].dropna()
    if v=='wk': return (a.mean()-b.mean())/np.sqrt((a.mean()*(1-a.mean())+b.mean()*(1-b.mean()))/2)
    return (a.mean()-b.mean())/np.sqrt((a.var()+b.var())/2)
R['smd']={v:smd(v) for v in ['doy','hr','soc_start','pack_temp_start_c','T_pack_mean_avg','speed_mean_moving','distance_km','wk']};print(R['smd'])
# seed sensitivity D1
sd={}
for s_ in range(8): sd[s_]=boot(D1,s_).tolist()
sd[42]=boot(D1,42).tolist();sd[1234]=boot(D1,1234).tolist();sd[2024]=boot(D1,2024).tolist()
print(sd);R['d1_seeds']=sd
R['d1_share_excl0']=float(np.mean([v[1]<0 or v[0]>0 for v in sd.values()]))
# larger draws
R['d1_100k']=list(boot(D1,42,100000));print(R['d1_100k'])
json.dump(R,open('audit_package_2026-10-23/M504_blind/repro_out.json','w', encoding="utf-8"),default=float,indent=1)
