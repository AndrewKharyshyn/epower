import json,numpy as np,pandas as pd
from scipy import stats
d=pd.read_csv('drive_master.csv'); S=json.load(open('summary_arrays.json',encoding='utf-8'))
out={}
m=S['meta']
d['date']=pd.to_datetime(d['date'])
def tb(s): return s.astype(str).str.lower().isin(['true','1','1.0'])
out['totals']={'km':[round(d.distance_km.sum(),1),m['totalKm']],'hours':[round(d.duration_s.sum()/3600,1),m['totalHours']],
 'gross':[round(d.gross_throughput_kwh.sum(),1),m['grossThroughputKwh']],'days':[d.date.nunique(),m['loggedDates']],
 'span':[(d.date.max()-d.date.min()).days,m['daysSpan']],'gtc_master':[round(d.gtc.sum(),1),m['gtcSum']],'fce_master':[round(d.fce.sum(),1),m['fceSum']],
 'rf':[round(d.rf_efc.sum(),1),m['rfEfcSum']],'excl':[int(tb(d.ens_outlier_v2).sum()),m['exclTotal'],int(tb(d.ens_invalid).sum()),int(tb(d.ens_extreme).sum())],
 'engH':[round((d.engine_on_pct/100*d.duration_s).sum()/3600,1),m['engineOnHours']],
 'gross/2.1':round(d.gross_throughput_kwh.sum()/2.1,1),'annualKm':[round(m['odometer']/m['carAgeNow']),m['annualKm']],
 'movH':[round(((1-d.stationary_pct/100)*d.duration_s).sum()/3600,1),m['movingHours']],'peakI':[d.peak_I_discharge.max(),d.peak_I_charge.max()],
 'file_dates_vs_date':int((pd.to_datetime(d.file.str.replace('-','').str[:8],errors='coerce')!=d.date).sum()),'dupfiles':int(d.file.duplicated().sum())}
c=d[~tb(d.ens_outlier_v2)].copy()
def trend(y,T,I,label,pub):
    x=c[[y,T,I,'date']].dropna().copy(); x['mo']=(x.date-x.date.min()).dt.days/30.4375
    X=np.column_stack([np.ones(len(x)),x.mo,x[T],x[I]]); Y=x[y].values
    b=np.linalg.lstsq(X,Y,rcond=None)[0]
    days=x.date.values; ud=np.unique(days); idx={u:np.where(days==u)[0] for u in ud}
    rng=np.random.default_rng(7); bs=[]
    for _ in range(3000):
        ii=np.concatenate([idx[u] for u in rng.choice(ud,len(ud))])
        bs.append(np.linalg.lstsq(X[ii],Y[ii],rcond=None)[0][1])
    bs=np.array(bs)
    # day-mean regression (one obs per day), HAC-free
    g=x.groupby('date').agg(y=(y,'mean'),mo=('mo','first'),T=(T,'mean'),I=(I,'mean'))
    Xg=np.column_stack([np.ones(len(g)),g.mo,g['T'],g['I']]); bg=np.linalg.lstsq(Xg,g.y.values,rcond=None)[0]
    rg=g.y.values-Xg@bg; ac=np.corrcoef(rg[:-1],rg[1:])[0,1]
    # huber
    import statsmodels.api as sm
    hub=sm.RLM(Y,X,M=sm.robust.norms.HuberT()).fit().params[1]
    # Theil-Sen on residualised day medians
    ts=stats.theilslopes(g.y.values-bg[2]*g['T'].values-bg[3]*g['I'].values,g.mo.values)
    # weekly-block bootstrap
    wk=(x.date.dt.isocalendar().week.values.astype(int)); uw=np.unique(wk); widx={u:np.where(wk==u)[0] for u in uw}; bw=[]
    for _ in range(3000):
        ii=np.concatenate([widx[u] for u in rng.choice(uw,len(uw))]); bw.append(np.linalg.lstsq(X[ii],Y[ii],rcond=None)[0][1])
    # split pre/post Oct 1 ; and step model
    st=(x.date>='2026-10-01').values.astype(float); Xs=np.column_stack([X,st]); bsx=np.linalg.lstsq(Xs,Y,rcond=None)[0]
    # no covariates
    b0=np.polyfit(x.mo,Y,1)[0]
    # drop T (T trend collinear with months?)
    out[label]={'pub':pub,'n':len(x),'days':len(ud),'ols':round(b[1],4),'dayboot95':[round(v,4) for v in np.percentile(bs,[2.5,97.5])],'dayboot_se':round(bs.std(),4),
     'weekboot95':[round(v,4) for v in np.percentile(bw,[2.5,97.5])],'daymean_ols':round(bg[1],4),'daymean_resid_ac1':round(ac,3),'huber':round(hub,4),'theilsen':[round(v,4) for v in (ts[0],ts[2],ts[3])],
     'with_step_oct1':{'slope':round(bsx[1],4),'step':round(bsx[4],3)},'nocov':round(b0,4),'corr_mo_T':round(np.corrcoef(x.mo,x[T])[0,1],3),'corr_mo_I':round(np.corrcoef(x.mo,x[I])[0,1],3),
     'vif_mo':round(1/(1-sm.OLS(x.mo.values,np.column_stack([np.ones(len(x)),x[T],x[I]])).fit().rsquared),2)}
dt=S['degradationTrends']
trend('cell_spread_loaded_p95_mv','T_pack_mean_avg','peak_I_discharge','cellSpread',{'slope':dt['cellSpread']['clusterRobustOLS']['slope'],'ci':dt['cellSpread']['clusterRobustOLS']['ci95']})
trend('vreg_R_pack_mohm','T_pack_mean_avg','vreg_I_p95_A','resistance',{'slope':dt['resistanceVreg']['clusterRobustOLS']['slope'],'ci':dt['resistanceVreg']['clusterRobustOLS']['ci95'],'pf':S['powerFade']['ci95MohmPerMo']})
json.dump(out,open('analyses/self_audit_2026-11-11/A/a1_master.json','w', encoding="utf-8"),indent=1,default=str); print(json.dumps(out,indent=1,default=str))
