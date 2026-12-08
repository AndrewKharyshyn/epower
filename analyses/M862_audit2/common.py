import numpy as np, pandas as pd, drive_raw_cache as d
RPM='Оберти двигуна (rpm)'; SPD='Швидкість автомобіля (km/h)'; SOC='[BMS] HV State of charge (%)'
COOL='Температура охолодної рідини (℃)'
THR=400.0
dm=pd.read_csv('drive_master.csv',encoding='utf-8',low_memory=False)
L=d.make_frame_loader()
def tsec(f):
    t=pd.to_datetime(f['time'])
    s=(t-pd.Timestamp('1900-01-01')).dt.total_seconds().to_numpy()
    # unwrap midnight
    dif=np.diff(s); 
    adj=np.concatenate([[0],np.cumsum((dif<-43200)*86400.0)])
    return s+adj
def grid(f,mode='last'):
    ts=tsec(f); t0=np.floor(ts[0]); idx=np.floor(ts-t0).astype(int); n=idx[-1]+1
    out={}
    for name,c in (('rpm',RPM),('spd',SPD),('soc',SOC),('cool',COOL)):
        cc=[x for x in f.columns if x.startswith(c[:12])]
        if not cc: out[name]=np.full(n,np.nan); continue
        s=pd.Series(f[cc[0]].to_numpy(float),index=idx)
        s=s[~s.isna()]
        if mode=='last': s=s[~s.index.duplicated(keep='last')]
        else: s=s.groupby(level=0).mean()
        out[name]=s.reindex(range(n)).ffill(limit=15).to_numpy()
    return t0,ts,out
def onsets(rpm,minrun=2):
    on=np.where(np.isnan(rpm),False,rpm>THR)
    res=[];i=0;n=len(on)
    while i<n:
        if on[i]:
            j=i
            while j<n and on[j]: j+=1
            if j-i>=minrun: res.append(i)
            i=j
        else: i+=1
    return res
