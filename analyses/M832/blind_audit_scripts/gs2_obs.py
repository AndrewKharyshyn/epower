import pandas as pd, numpy as np
d=pd.read_csv("analyses/M713/exposure_drives.csv",encoding="utf-8")
d['day']=pd.to_datetime(d['day'].astype(str)); d['m']=d.day.dt.month
TL=['<0','0-5','5-10','10-15','15-20','20-25','25-30','30-35','35-40','40-45','>=45']
print(TL)
bins=[c for c in d.columns if c.startswith('ahc_T_')]; print(bins)
d['ahT']=sum(d['ahc_T_'+b.split('ahc_T_')[1]]+d['ahd_T_'+b.split('ahc_T_')[1]] for b in bins)
for name,sel in [('SepNov',d.m.isin([9,10,11])),('all',d.m>0)]:
    s=d[sel]; hot=s[['ahc_T_35-40','ahd_T_35-40','ahc_T_40-45','ahd_T_40-45','ahc_T_>=45','ahd_T_>=45']].sum().sum()
    print(name,len(s),s.day.nunique(),'starts<15',(s.T_start<15).sum(),'ahT',s.ahT.sum(),'ah-ah_noT',(s.ah-s.ah_noT).sum(),'hot',hot,hot/s.ahT.sum(),'afah50',s.afah_50.sum(), 'Tstart nan',s.T_start.isna().sum())
