import pandas as pd,numpy as np,sys
rng=np.random.default_rng(42)
m=pd.read_pickle(sys.argv[1]+'/m.pkl'); m=m[~m.ens_outlier_v2.fillna(False).astype(bool)].copy()
m=m[(m.soc_end.notna())&(m.soc_start.notna())]
m['x']=-(m.soc_end-m.soc_start)/100; m['z']=m.V_pack_median*m.duration_s/3600/1000   # kW*h per amp
def fit(df,col):
    X=np.column_stack([df.x,df.z]); b=np.linalg.lstsq(X,df[col],rcond=None)[0]; return b
days=m.date.unique(); g={k:v for k,v in m.groupby('date')}
for col,lab in [('net_10','indep net (10 s cap)'),('net_draw_kwh','pipeline net')]:
    mm=m.copy(); mm[col]=(-mm[col] if col=='net_10' else mm[col])
    g={k:v for k,v in mm.groupby('date')}
    b=fit(mm,col); bs=np.array([fit(pd.concat([g[k] for k in rng.choice(days,len(days))]),col) for _ in range(2000)])
    print(lab,'cap kWh/100%%: %.2f [%.2f,%.2f]  offset A: %.3f [%.3f,%.3f]'%(b[0],*np.percentile(bs[:,0],[2.5,97.5]),b[1],*np.percentile(bs[:,1],[2.5,97.5])), 'n',len(mm))
