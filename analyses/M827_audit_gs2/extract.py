import pandas as pd, numpy as np, re, os, json, pickle
R="C:/Users/AndriiKharyshyn/Downloads/X-Trail Investigation/Repo/xtrail-repo/"
m=pd.read_csv(R+'drive_master.csv',encoding='utf-8')
rawfiles={re.sub(r'\D','',f):f for f in os.listdir(R+'raw')}
cfg=json.load(open(R+'summary_config.json',encoding='utf-8'))
amb=cfg['ambientByDrive']
out=[]
for i,r in m.iterrows():
    key=re.sub(r'\D','',r.file)
    f=rawfiles.get(key)
    if f is None: print('missing',r.file); continue
    d=pd.read_csv(R+'raw/'+f,encoding='utf-8',usecols=lambda c: c=='time' or c in('[BMS] HV Battery Current (A)',)or re.match(r'\[BMS\] HV Battery Temperature Sensor \d',c) is not None)
    ren={'[BMS] HV Battery Current (A)':'I','time':'t'}
    for k in range(1,5): ren['[BMS] HV Battery Temperature Sensor %d (℃)'%k]='T%d'%k
    d=d.rename(columns=ren)
    for k in ['I','T1','T2','T3','T4']:
        if k not in d: d[k]=np.nan
    t=pd.to_timedelta(d['t']).dt.total_seconds().values
    t=np.unwrap(t,period=86400)
    T=d[['T1','T2','T3','T4']].apply(pd.to_numeric,errors='coerce')
    Tf=T.ffill(); Tm=Tf.mean(axis=1,skipna=False)  # mean of 4 sensors once all have a reading
    if Tf.notna().all(axis=1).sum()==0: Tm=Tf.mean(axis=1,skipna=True)
    I=pd.to_numeric(d['I'],errors='coerce').ffill().values
    out.append(dict(file=r.file,date=r.date,i=i,t=t-t[0],t0=t[0],I=I,Tm=Tm.values,clean=r.ens_outlier_v2,amb=amb.get(r.file)))
pickle.dump(out,open('frame.pkl','wb'))
print(len(out))
