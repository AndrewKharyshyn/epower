import pandas as pd, numpy as np
m=pd.read_csv('drive_master.csv',encoding='utf-8')
s=pd.read_csv('driving_mix_sidecar.csv',encoding='utf-8')[['file','date','ens_outlier_v2','drive_type','distance_km']].rename(columns={'distance_km':'dk'})
d=m.merge(s,on='file',suffixes=('','_sc'))
d['mo']=d.date_sc.str[5:7].astype(int) if 'date_sc' in d else d.date.str[5:7].astype(int)
sup=[6,7,8,9,10,11]; season={11:'cold',10:'shoulder',6:'warm',7:'warm',8:'warm',9:'warm'}
nd={6:30,7:31,8:31,9:30,10:31,11:30}; sd={'cold':151,'shoulder':61,'warm':153}
bands=lambda t: pd.cut(t,[-99,10,25,35,99],right=False,labels=['<10','10-25','25-35','>=35'])
def run(name,mask):
    x=d[mask&d.mo.isin(sup)&d.T_pack_mean_avg.notna()].copy()
    x['b']=bands(x.T_pack_mean_avg); x['h']=x.duration_s/3600
    H={mo:x[x.mo==mo].groupby('b',observed=False).h.sum()/nd[mo] for mo in sup}
    S={se:pd.concat([H[m] for m in sup if season[m]==se],axis=1).mean(axis=1) for se in sd}
    A=sum(S[se]*sd[se] for se in sd)
    sh=A/A.sum()
    out={}
    for lo,mid,hi in [(1.5,2,2.5)]:
        pass
    r=[]
    for wv in (1.5,2.0,2.5):
        wt=pd.Series([wv,1,1,wv],index=A.index); r.append(round((sh*wt).sum(),3))
    print(name,len(x),A.round(1).tolist(),round(A.sum(),1),'stress lo/mid/hi',r)
base=(d.ens_outlier_v2_sc==False)
run('clean',base)
run('clean,known',base&(d.drive_type!='unknown'))
run('clean,known,dist>0',base&(d.drive_type!='unknown')&(d.dk>0))
run('clean,known,dist>=1',base&(d.drive_type!='unknown')&(d.dk>=1))
run('clean, master ens ok',base&(d.ens_outlier_v2==False))
