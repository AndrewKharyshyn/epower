import pandas as pd, numpy as np, glob, os, re, json, datetime as dt
P=[f'[BMS] HV Battery Temperature Sensor {i} (℃)' for i in range(1,5)]
SOC='[BMS] HV State of charge (%)'; CO='[VCM] HV Coolant Temperature (℃)'
TOT='Пройдений шлях(загальний) (km)'; SPD='Швидкість автомобіля (km/h)'
def load(f):
    b=os.path.basename(f)[:-4]; st=dt.datetime.strptime(b,'%Y-%m-%d %H-%M-%S')
    d=pd.read_csv(f,encoding='utf-8')
    t=pd.to_timedelta(d['time'])
    d['t']=t.dt.total_seconds().values
    base=st.replace(hour=0,minute=0,second=0)
    d['abs']=[base+dt.timedelta(seconds=s) for s in d['t']]
    return b,st,d
def endpoint(d,last):
    idx=d.index if not last else d.index[::-1]
    # per-probe
    pp={}
    for p in P:
        s=d[p].dropna()
        if len(s)==0: pp[p]=None; continue
        r=s.index[-1] if last else s.index[0]
        pp[p]=(float(s[r]),d.loc[r,'abs'])
    # all-4 within window: use last/first row where each probe has value, then mean of per-probe values
    vals=[v for v in pp.values() if v]
    m=np.mean([v[0] for v in vals]) if len(vals)==4 else np.nan
    return pp,m
def ctx(d,last):
    out={}
    for k,c in [('soc',SOC),('cool',CO),('tot',TOT)]:
        s=d[c].dropna()
        out[k]=None if len(s)==0 else float(s.iloc[-1] if last else s.iloc[0])
    return out
files=sorted(glob.glob('raw/2026-1[12]-*.csv'))
files=[f for f in files if '2026-11-21'<=os.path.basename(f)[:10]<='2026-12-01']
D=[load(f) for f in files]
rows=[]
for (b1,s1,d1),(b2,s2,d2) in zip(D,D[1:]):
    if s1.date()!=s2.date(): continue
    e1=d1['abs'].iloc[-1]; s2a=d2['abs'].iloc[0]
    gap=(s2a-e1).total_seconds()/60
    pp1,m1=endpoint(d1,True); pp2,m2=endpoint(d2,False)
    c1=ctx(d1,True); c2=ctx(d2,False)
    r=dict(a=b1,b=b2,gap_min=round(gap,1),m_end=round(m1,2),m_start=round(m2,2),rise=round(m2-m1,2),
      age_end_s=[round((e1-v[1]).total_seconds(),1) if v else None for v in pp1.values()],
      age_start_s=[round((v[1]-s2a).total_seconds(),1) if v else None for v in pp2.values()],
      end_probes=[v[0] if v else None for v in pp1.values()],start_probes=[v[0] if v else None for v in pp2.values()],
      soc_end=c1['soc'],soc_start=c2['soc'],cool_end=c1['cool'],cool_start=c2['cool'],tot_end=c1['tot'],tot_start=c2['tot'],
      soc_first5=d2[SOC].dropna().iloc[:5].tolist())
    rows.append(r)
json.dump(rows,open('analyses/M827_audit_restart/pairs.json','w',encoding='utf-8'),default=str,indent=1,ensure_ascii=False)
print(len(rows),'same-day pairs')
for r in rows:
    if r['gap_min']<60 and (r['rise']>=2 or (r['a'].startswith('2026-11-28 09'))): print(json.dumps(r,default=str,ensure_ascii=False))
print('n gap<60:',sum(r['gap_min']<60 for r in rows),' ge2:',sum(r['gap_min']<60 and r['rise']>=2 for r in rows),' nan:',sum(np.isnan(r['rise']) for r in rows))
