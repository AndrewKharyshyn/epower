import json,numpy as np,pandas as pd,statsmodels.api as sm
d=pd.read_csv('drive_master.csv'); d['date']=pd.to_datetime(d['date'])
print('peak_I_charge desc',d.peak_I_charge.describe().round(2).to_dict())
c=d[~d.ens_outlier_v2.astype(str).str.lower().isin(['true','1','1.0'])]
out={}
for y,T,I in [('cell_spread_loaded_p95_mv','T_pack_mean_avg','peak_I_discharge'),('vreg_R_pack_mohm','T_pack_mean_avg','vreg_I_p95_A')]:
    x=c[[y,T,I,'date','vsag_soc_mean','soc_start','I_sample_period_s']].dropna(subset=[y,T,I]).copy(); x['mo']=(x.date-x.date.min()).dt.days/30.4375
    g=x.date.astype('category').cat.codes.values
    def fit(cols,sub=None):
        xx=x if sub is None else x[sub]; gg=g if sub is None else g[sub.values]
        X=sm.add_constant(xx[cols]); r=sm.OLS(xx[y],X).fit(cov_type='cluster',cov_kwds={'groups':gg})
        return [round(r.params['mo'],3),round(r.bse['mo'],3),len(xx),round(r.aic,1)]
    x['T2']=x[T]**2; x['arr']=np.exp(3000*(1/(x[T]+273.15)-1/298.15)); x['I2']=x[I]**2
    x['Tb']=pd.cut(x[T],[-50,10,15,20,25,30,35,60]).cat.codes
    res={'lin':fit(['mo',T,I]),'T2':fit(['mo',T,'T2',I]),'T2I2':fit(['mo',T,'T2',I,'I2']),'arrh':fit(['mo','arr',I])}
    Xb=pd.get_dummies(x['Tb'],prefix='tb',drop_first=True).astype(float); x=pd.concat([x,Xb],axis=1); res['Tbins']=fit(['mo',I]+list(Xb.columns))
    # common-support: restrict to T range seen in both halves
    h1=x[x.mo<x.mo.max()/2][T]; h2=x[x.mo>=x.mo.max()/2][T]; lo=max(h1.quantile(.05),h2.quantile(.05)); hi=min(h1.quantile(.95),h2.quantile(.95))
    res['T_overlap']=[round(lo,1),round(hi,1)]+fit(['mo',T,I],(x[T]>=lo)&(x[T]<=hi))
    res['Tmean_by_month']=x.groupby(x.date.dt.month)[T].mean().round(1).to_dict(); res['y_by_month']=x.groupby(x.date.dt.month)[y].median().round(1).to_dict(); res['n_by_month']=x.groupby(x.date.dt.month)[y].size().to_dict()
    res['pre_oct']=fit(['mo',T,I],x.date<'2026-10-01'); res['post_oct']=fit(['mo',T,I],x.date>='2026-10-01')
    out[y]=res
json.dump(out,open('analyses/self_audit_2026-11-11/A/a2_tnonlin.json','w', encoding="utf-8"),indent=1); print(json.dumps(out))
