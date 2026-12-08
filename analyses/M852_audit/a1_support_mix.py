import pandas as pd, numpy as np, json
m=pd.read_csv('drive_master.csv',encoding='utf-8')
s=pd.read_csv('driving_mix_sidecar.csv',encoding='utf-8')
print(m.columns[:3].tolist(), [c for c in m.columns if 'date' in c.lower()])
d=m.merge(s[['file','date','distance_km','ens_outlier_v2','drive_type']],on='file',suffixes=('','_sc'))
print(len(d),(d.distance_km-d.distance_km_sc).abs().max(),(d.drive_type!=d.drive_type_sc).sum())
print(d.ens_outlier_v2.isna().sum(), d.ens_outlier_v2_sc.value_counts(dropna=False).to_dict(), d.ens_outlier_v2.value_counts(dropna=False).to_dict())
d['month']=pd.to_datetime(d.date).dt.month
for label,mask in [('all',d.month>0)]:
    pass
cl=d[(d.ens_outlier_v2_sc==False)]
print(len(cl))
def eff(x):
    c=x.groupby('date').size().values.astype(float); return c.sum()**2/(c**2).sum()
def effkm(x):
    c=x.groupby('date').distance_km_sc.sum().values; return c.sum()**2/(c**2).sum()
for mo,g in cl.groupby('month'):
    print(mo,len(g),g.date.nunique(),round(eff(g),2),round(effkm(g),2),round(g.distance_km_sc.sum(),1))
