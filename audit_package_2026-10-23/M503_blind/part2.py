import pandas as pd,re,os,numpy as np
D=pd.read_csv('audit_package_2026-10-23/M503_blind/steps.csv',dtype={'ts':str})
D['coarse']=(D.cv==0.1)
D['curcoarse']=D.ci.isin([1.0,0.1])
print((D.coarse==D.curcoarse).all(), D.coarse.sum())
D=D.sort_values('ts').reset_index(drop=True)
c=D[D.coarse];print(c.ts.min(),c.ts.max())
lo,hi=c.index.min(),c.index.max()
inside=D.loc[lo:hi]
print('in span',len(inside),'coarse',inside.coarse.sum()); print(inside[~inside.coarse][['raw','ci','nci','cv','ncv']])
print('undef current:',D[D.ci.isna()][['raw','nci','cv','ncv','n']].to_string())
print('sparse v undef',D[D.cv.isna()][['raw','nci','ncv','n']])
print('1.0 drives with 0.1:',D[D.ci==0.1].ts.tolist())
# drives 0.1 current: check
m=pd.read_csv('drive_master.csv',low_memory=False)
m['ts']=m.file.astype(str).str.replace(r'\D','',regex=True).str[:14]
print('master dup ts',m.ts.duplicated().sum(), 'in D',m.ts.isin(D.ts).sum(),len(m))
print(m.ens_outlier_v2.value_counts(dropna=False))
m=m.merge(D[['ts','coarse']],on='ts',how='left')
print('unmatched',m.coarse.isna().sum())
clean=m.ens_outlier_v2.astype(str).str.lower()!='true'
cs=clean&m.cell_spread_loaded_p95_mv.notna()
print('cell',cs.sum(),(cs&(m.coarse==True)).sum())
pf=pd.read_csv('powerfade_density.csv');pf['ts']=pf.file.astype(str).str.replace(r'\D','',regex=True).str[:14]
ok=pf[np.isfinite(pf.eff_dt_s)&np.isfinite(pf.coverage_frac)].ts
s1=clean&m.vreg_R_pack_mohm.notna()&m.T_pack_mean_avg.notna()&m.vreg_I_p95_A.notna()&m.date.notna()&m.ts.isin(ok)
print('S1',s1.sum(),(s1&(m.coarse==True)).sum())
