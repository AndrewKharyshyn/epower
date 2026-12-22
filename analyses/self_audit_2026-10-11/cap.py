import pandas as pd,numpy as np,sys
rng=np.random.default_rng(42)
m=pd.read_pickle(sys.argv[1]+'/m.pkl')
m=m[~m.ens_outlier_v2.fillna(False).astype(bool)].copy(); print('n clean',len(m),'days',m.date.nunique())
m['dsoc']=m.soc_end-m.soc_start; m['net_ind']=-m.net_10
x=-m.dsoc/100; y=m.net_ind
def slope(df):
    xx=-(df.soc_end-df.soc_start)/100; yy=df.net_ind
    return (xx*yy).sum()/(xx*xx).sum()
s0=slope(m); days=m.date.unique(); g={k:v for k,v in m.groupby('date')}
bs=[slope(pd.concat([g[k] for k in rng.choice(days,len(days))])) for _ in range(2000)]
print('indep kWh per 100pct SoC (origin regression):',round(s0,2),np.percentile(bs,[2.5,97.5]).round(2))
y2=m.net_draw_kwh_corr; print('with pipeline-corrected net:',round((x*y2).sum()/(x*x).sum(),2))
print('corr',np.corrcoef(x,y)[0,1].round(3),'dSoC sd',m.dsoc.std().round(2))
thr=m.gross_throughput_kwh.sum(); print('throughput',round(thr,1),'FCE@2.1',round(thr/4.2,1),'FCE@indep',round(thr/(2*s0),1))
def kwh100(df): return 100*df.net_draw_kwh_corr.sum()/df.distance_km.sum()
bs=[kwh100(pd.concat([g[k] for k in rng.choice(days,len(days))])) for _ in range(2000)]
print('net corr kWh/100km',round(kwh100(m),3),np.percentile(bs,[2.5,97.5]).round(3))
print('offset A',m.I_offset_A_applied.describe().round(3).to_dict())
print('resid corr',m.energy_residual_kwh_corr.mean().round(4),m.energy_residual_kwh_corr.std().round(4))
r=m.net_ind-(-m.dsoc/100*2.1); print('indep resid (net - dSoC*2.1)',r.mean().round(3),r.std().round(3))
