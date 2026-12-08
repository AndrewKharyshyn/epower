import sys; sys.path.insert(0,'analyses/M862_audit2')
from common import *
import pickle
rows=[]
for fn,e,dist in zip(dm.file,dm.ens_outlier_v2,dm.distance_km):
    f=L(fn)
    if f is None: rows.append((fn,e,dist,None,None)); continue
    t0,ts,g=grid(f,'mean')
    r=g['rpm']
    rows.append((fn,e,dist,len(onsets(r,2)),len(onsets(r,3)),f[RPM].notna().sum() if RPM in f else -1))
df=pd.DataFrame(rows,columns=['file','e','dist','n2','n3','nrpm'])
df.to_csv('analyses/M862_audit2/gate_perdrive.csv',index=False,encoding='utf-8')
print(df[df.e.isna()]); print(df[df.e==True])
print(df[['n2','n3']].sum(), df[df.e!=True][['n2','n3']].sum(), (df.e!=True).sum())
print(df[df.nrpm==0])
