import pandas as pd, numpy as np, warnings, json
import statsmodels.api as sm
warnings.filterwarnings('ignore')
m=pd.read_csv('drive_master.csv',encoding='utf-8')
sd=pd.read_csv('seasonal_drive_master.csv',encoding='utf-8')
sc=pd.read_csv('driving_mix_sidecar.csv',encoding='utf-8')[['file','ens_outlier_v2','drive_type']].rename(columns={'ens_outlier_v2':'cl','drive_type':'dt'})
ty=pd.read_csv('analyses/M733_tyre_snapshots.csv',encoding='utf-8')
ty['kpa']=ty[['fl_kpa','fr_kpa','rl_kpa','rr_kpa']].mean(axis=1)
tyf=ty.groupby('file').kpa.mean()
d=m[['file','date','distance_km','gross_throughput_kwh','speed_mean','speed_mean_moving','pct_urban','pct_highway']].merge(
  sd[['file','local_iso','thermal_regime','ambient_time_mean_c','logged_gap_h','calendar_month']],on='file').merge(sc,on='file')
d['kpa']=d.file.map(tyf)
d=d[(d.cl==False)&(d.dt!='unknown')&(d.distance_km>=1)&d.gross_throughput_kwh.notna()].copy()
print('eligible drives',len(d))
d['short']=(d.distance_km<5).astype(float)
d['cold6']=(d.logged_gap_h>=6).astype(float).where(d.logged_gap_h.notna())
d=d.sort_values('local_iso')
g=d.groupby('date')
first_gap=g.logged_gap_h.first().clip(upper=72)
days=pd.DataFrame({'km':g.distance_km.sum(),'kwh':g.gross_throughput_kwh.sum(),'nd':g.size(),
 'ms':g.apply(lambda x:np.average(x.speed_mean,weights=x.distance_km)),'short':g.short.mean(),'cold6':g.cold6.mean(),
 'amb':g.ambient_time_mean_c.mean(),'month':g.calendar_month.first(),'th':g.thermal_regime.agg(lambda x:x.mode()[0]),
 'kpa':g.kpa.mean(),'soak':first_gap,
 'hwy':g.apply(lambda x:np.average(x.dt.isin(['highway','mixed_highway']),weights=x.distance_km))})
days['y']=100*days.kwh/days.km
days['date']=pd.to_datetime(days.index)
days['wk']=days.date.dt.isocalendar().week.astype(int)+100*days.date.dt.isocalendar().year.astype(int)
days['weekend']=(days.date.dt.dayofweek>=5).astype(float)
days['route']=(days.hwy>0.5).astype(float)
print('days',len(days),'tyre coverage days',days.kpa.notna().mean(),'drive cov',d.kpa.notna().mean())
rng=np.random.default_rng(42)
wks=days.wk.unique(); rng.shuffle(wks); fold={w:i%5 for i,w in enumerate(wks)}
days['fold']=days.wk.map(fold)
def design(df,cols,cats,ref=None):
    X=pd.DataFrame(index=df.index)
    for c in cats:
        X=X.join(pd.get_dummies(df[c],prefix=c).astype(float))
    for c in cols: X[c]=df[c]
    return X
def fit_pred(tr,te,cols,cats):
    allx=design(pd.concat([tr,te]),cols,cats)
    if not cols or True:
        pass
    # standardize numeric
    for c in cols:
        mu,sdv=allx.loc[tr.index,c].mean(),allx.loc[tr.index,c].std()
        allx[c]=(allx[c]-mu)/(sdv if sdv>0 else 1)
    if not cats: allx['const']=1.0
    else: pass
    Xtr=allx.loc[tr.index];Xte=allx.loc[te.index]
    keep=[c for c in Xtr if Xtr[c].abs().sum()>0]
    r=sm.GLM(tr.y,Xtr[keep],family=sm.families.Gamma(sm.families.links.Log())).fit()
    return r.predict(Xte[keep].reindex(columns=keep).fillna(0))
core_cats=['th','route_s']
days['route_s']=days.route.astype(int).astype(str)
cands={'meanSpeed':(['ms'],[]),'shortTripShare':(['short'],[]),'month':([],['month']),'weekend':([],['weekend']),
 'ambient':(['amb'],[]),'soakGapH':(['soak'],[]),'coldStartShare':(['cold6'],[]),'tyreKpa':(['kpa'],[])}
res={}
def oof(sub,cols,cats):
    p=pd.Series(index=sub.index,dtype=float)
    for f in range(5):
        tr=sub[sub.fold!=f];te=sub[sub.fold==f]
        p[te.index]=fit_pred(tr,te,cols,cats)
    return p
base=pd.Series(index=days.index,dtype=float)
for f in range(5): base[days.fold==f]=days[days.fold!=f].y.median()
for name,(cols,cats) in cands.items():
    cc=(cols+cats)
    sub=days.dropna(subset=cc).copy()
    cov=len(sub)/len(days)
    if cov<0.8: res[name]={'cov':round(cov,2),'verdict':'rejected coverage'};continue
    pc=oof(sub,[],core_cats); pk=oof(sub,cols,core_cats+cats)
    mb=(sub.y-base[sub.index]).abs().mean()
    e0=(sub.y-pc).abs();e1=(sub.y-pk).abs()
    gain=(e0.mean()-e1.mean())/mb
    # day-cluster bootstrap (each row = a day)
    n=len(sub);bs=np.empty(4000);r2=np.random.default_rng(42);dd=(e0-e1).values
    for b in range(4000):
        i=r2.integers(0,n,n);bs[b]=dd[i].mean()/mb
    p=(bs<=0.02).mean()   # H0: gain<=2%
    p0=(bs<=0).mean()
    res[name]={'cov':round(cov,2),'gain':round(gain,4),'ci':[round(np.percentile(bs,2.5),4),round(np.percentile(bs,97.5),4)],'p_gain<=0':p0,'p_gain<=2pct':p,'MAE_base':round(mb,3),'MAE_core':round(e0.mean(),3)}
# Holm on p0 over tested
tested=[k for k in res if 'p_gain<=0' in res[k]]
order=sorted(tested,key=lambda k:res[k]['p_gain<=0']);mn=len(order);run=0
for i,k in enumerate(order):
    adj=min(1,(mn-i)*res[k]['p_gain<=0']);run=max(run,adj);res[k]['holm_p']=round(run,4)
    res[k]['enters']=bool(res[k]['gain']>=0.02 and run<0.05)
for k,v in res.items(): print(k,v)
json.dump(res,open('analyses/M852_audit/stage0_result.json','w',encoding='utf-8'),indent=1,default=float)
