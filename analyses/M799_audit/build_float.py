import pandas as pd, numpy as np, json, os, re, sys
sys.path.insert(0,'tools')
from ambient_protocol import mean_reading
dm=pd.read_csv('drive_master.csv',encoding='utf-8')
cols=['[BMS] HV Battery Temperature Sensor %d (\u2103)'%i for i in range(1,5)]
RAW={}
for x in os.listdir('raw'):
    k=''.join(re.findall(r'\d+',x))[-14:]; RAW.setdefault(k,[]).append(x)
def rawname(f):
    k=''.join(re.findall(r'\d+',f))[-14:]; c=RAW.get(k,[None])
    if len(c)>1: c=[y for y in c if not y.startswith('e4')] or c
    return c[0]
def pm(fn):
    try: df=pd.read_csv('raw/'+rawname(fn),usecols=['time']+cols,low_memory=False,encoding='utf-8')
    except Exception: return None
    t=pd.to_timedelta(df['time'].astype(str),errors='coerce'); ok=t.notna(); df=df[ok]; t=t[ok]
    day=(t.diff()< -pd.Timedelta(hours=12)).cumsum(); t=t+pd.to_timedelta(day,unit='D')
    g=pd.DataFrame({c:pd.to_numeric(df[c],errors='coerce') for c in cols}); g.index=pd.DatetimeIndex(pd.Timestamp('2000-01-01')+t)
    g=g.where((g>=-40)&(g<=80)); G=g.resample('1s').mean().ffill(limit=3)
    a=G.mean(axis=1).dropna()
    if not len(a): return None
    b=G.dropna().mean(axis=1)
    return a.iloc[0],a.iloc[-1],(b.iloc[0],b.iloc[-1]) if len(b) else (np.nan,np.nan)
d=dm.copy(); dd=pd.to_datetime(d['date'])
d['ts']=dd+pd.to_timedelta(d['time_start'].astype(str)); d['te']=dd+pd.to_timedelta(d['time_end'].astype(str))
w=d.te<d.ts; d.loc[w,'te']+=pd.Timedelta(days=1)
d=d.dropna(subset=['ts']).sort_values('ts').reset_index(drop=True)
amb=json.load(open('summary_config.json',encoding='utf-8'))['ambientByDrive']
al=pd.read_csv('analyses/M797_audit/per_drive_pm.csv',encoding='utf-8'); AL={''.join(re.findall(r'\d+',r))[-14:]:(a,b) for r,a,b in zip(al.raw_file,al.pm_start,al.pm_end)}
rows=[]
for f,ts,te in zip(d.file,d.ts,d.te):
    r=pm(f); a=AL.get(''.join(re.findall(r'\d+',f))[-14:])
    rows.append(dict(file=f,ts=ts,te=te,rsf=r and r[0],ref=r and r[1],asf=r and r[2][0],aef=r and r[2][1],amb=mean_reading(amb.get(f))))
pd.DataFrame(rows).to_csv('analyses/M799_audit/drives_float.csv',index=False,encoding='utf-8')
print(len(rows))
