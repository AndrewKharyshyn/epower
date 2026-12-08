import sys; sys.path.insert(0,'analyses/M862_audit2')
from common import *
res=[]
for fn,e in zip(dm.file,dm.ens_outlier_v2):
    f=L(fn)
    for mode in ('mean','last'):
        t0,ts,g=grid(f,mode); r=g['rpm']
        for mr in (2,3):
            o=onsets(r,mr)
            res.append((fn,e,mode,mr,len(o),int(len(o)>0 and o[0]==0)))
df=pd.DataFrame(res,columns=['file','e','mode','mr','n','lc'])
df.to_csv('analyses/M862_audit2/gate4.csv',index=False,encoding='utf-8')
c=df[df.e!=True].groupby(['mode','mr'])[['n','lc']].sum(); print(c)
