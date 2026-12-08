import sys; sys.path.insert(0,'analyses/M862_audit2')
from common import *
for mode in ('last','mean'):
  for sel in ('notTrue',):
    tot=0;nd=0
    for fn,e in zip(dm.file,dm.ens_outlier_v2):
        if e is True or e==True: continue
        f=L(fn)
        if f is None or f[RPM].notna().sum()==0: continue
        t0,ts,g=grid(f,mode); nd+=1; tot+=len(onsets(g['rpm']))
    print(mode,sel,nd,tot)
