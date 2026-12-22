import pandas as pd, numpy as np, json
d=pd.read_csv('drive_master.csv',usecols=['file','date','ens_outlier_v2','vreg_R_pack_mohm','vreg_I_p95_A','T_pack_mean_avg'])
den=pd.read_csv('powerfade_density.csv',usecols=['file','eff_dt_s','coverage_frac'])
s=pd.read_csv('seasonal_drive_master.csv',usecols=['file','pack_temp_start_c','ambient_time_mean_c'])
d=d[d.ens_outlier_v2.astype(str)!='True'].dropna(subset=['vreg_R_pack_mohm','T_pack_mean_avg','vreg_I_p95_A','date'])
d['date']=pd.to_datetime(d.date)
d['months']=(d.date-d.date.min()).dt.days/30.44
d=d.merge(den,on='file').merge(s,on='file',how='left')
d=d[np.isfinite(d.eff_dt_s)&np.isfinite(d.coverage_frac)].reset_index(drop=True)
print(len(d),d.date.nunique())
T=d.T_pack_mean_avg
k1,k2=T.quantile([1/3,2/3])
d['Tc']=T-T.mean(); d['Tc2']=d.Tc**2; d['h1']=np.maximum(T-k1,0); d['h2']=np.maximum(T-k2,0)
base=['months']; ctl=['vreg_I_p95_A','eff_dt_s','coverage_frac']
specs={'T0':['T_pack_mean_avg'],'T1':['Tc','Tc2'],'T2':['T_pack_mean_avg','h1','h2'],'T3':['pack_temp_start_c'],'T4':['ambient_time_mean_c'],'T5':['T_pack_mean_avg','ambient_time_mean_c']}
def fit(df,cols):
    X=np.column_stack([np.ones(len(df))]+[df[c].values for c in cols]); y=df.vreg_R_pack_mohm.values
    return np.linalg.lstsq(X,y,rcond=None)[0]
def boot(df,cols,key,B=4000):
    rng=np.random.default_rng(42); g=dict(tuple(df.groupby(key))); ks=list(g); out=[]
    for _ in range(B):
        idx=rng.integers(0,len(ks),len(ks)); b=pd.concat([g[ks[i]] for i in idx])
        out.append(fit(b,cols)[1])
    return np.percentile(out,[2.5,97.5])
d['day']=d.date.dt.strftime('%F'); d['wk']=d.date.dt.strftime('%G-%V')
print('weeks',d.wk.nunique())
res={}
for n,t in specs.items():
    cols=['months']+t+ctl; dd=d.dropna(subset=cols)
    b=fit(dd,cols)[1]; res[n]=dict(n=len(dd),days=dd.day.nunique(),slope=b,day=boot(dd,cols,'day').tolist(),wk=boot(dd,cols,'wk').tolist())
    print(n,res[n],flush=True)
# tipping
cols=['months','T_pack_mean_avg']+ctl; b0=fit(d,cols); bT=b0[2]; s0=b0[1]
tau=fit(d.assign(y=0).rename(columns={}).assign(vreg_R_pack_mohm=d.T_pack_mean_avg),['months']+ctl)[1]
print('bT',bT,'tau',tau,'dzero',s0/tau)
grid=[]
for dl in [-1,-.75,-.5,-.471,-.25,0,.25,.5]:
    dd=d.assign(vreg_R_pack_mohm=d.vreg_R_pack_mohm-(bT+dl)*d.T_pack_mean_avg)
    grid.append((dl,fit(dd,['months']+ctl)[1],s0-dl*tau))
print(grid)
# T3 influence
cols=['months','pack_temp_start_c']+ctl; dd=d.dropna(subset=cols).reset_index(drop=True)
full=fit(dd,cols)[1]; inf={}
for day,g in dd.groupby('day'):
    inf[day]=fit(dd[dd.day!=day],cols)[1]-full
top=sorted(inf.items(),key=lambda x:-abs(x[1]))[:5]; print('T3 full',full,top)
ex=dd[~dd.day.isin([t[0] for t in top[:3]])]; print('drop top3',fit(ex,cols)[1],boot(ex,cols,'day',1000))
print(dd[['months','pack_temp_start_c','T_pack_mean_avg']].corr()); 
X=dd[['pack_temp_start_c']+ctl]; 
print('tau3',fit(dd.assign(vreg_R_pack_mohm=dd.pack_temp_start_c),['months']+ctl)[1], 'n startT nan',d.pack_temp_start_c.isna().sum())
print(d[['pack_temp_start_c','T_pack_mean_avg']].describe())
# leverage
X=np.column_stack([np.ones(len(dd))]+[dd[c] for c in cols]);H=np.diag(X@np.linalg.inv(X.T@X)@X.T);print('max lev',H.max(),'p/n',X.shape[1]/len(dd))
json.dump(res,open('audit_package_2026-10-23/M499_blind/res.json','w', encoding="utf-8"),default=float)
