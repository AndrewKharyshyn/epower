import pandas as pd, numpy as np, os, json, time, sys
os.chdir(r"C:\Users\AndriiKharyshyn\Downloads\X-Trail Investigation\Repo\xtrail-repo")
man={r['canonical']:r['raw_name'] for r in json.load(open('raw_manifest.json', encoding="utf-8"))['records'] if r['role']=='canonical'} if 'records' in json.load(open('raw_manifest.json', encoding="utf-8")) else None
if man is None:
    j=json.load(open('raw_manifest.json', encoding="utf-8")); k=[k for k,v in j.items() if isinstance(v,list) and v and isinstance(v[0],dict) and 'canonical' in v[0]][0]
    man={r['canonical']:r['raw_name'] for r in j[k] if r['role']=='canonical'}
d=pd.read_csv('drive_master.csv')
I='[BMS] HV Battery Current (A)'; V='[BMS] HV Battery voltage (V)'
rows=[]
for f in d.file:
    out=dict(file=f)
    nm=f[:4]+'-'+f[4:6]+'-'+f[6:8]; hh=f[9:11]+'-'+f[11:13]+'-'+f[13:15]
    cand=[f,f.replace('_',' '),man.get(f,''),nm+' '+hh+'.csv',nm+'_'+hh+'.csv']
    cand=[c for c in cand if c and os.path.exists('raw/'+c)]
    if not cand: out['err']='nofile'; rows.append(out); continue
    r=pd.read_csv('raw/'+cand[0],usecols=lambda c:c in ('time',I,V),encoding_errors='replace')
    if I not in r or V not in r: out['err']='nocols'; rows.append(out); continue
    ts=pd.to_timedelta(r['time'],errors='coerce').dt.total_seconds().values
    ts=np.unwrap(ts,period=86400) if np.isfinite(ts).all() else ts
    mi=r[I].notna().values&np.isfinite(ts); mv=r[V].notna().values&np.isfinite(ts)
    ti,i=ts[mi],r[I].values[mi]; tv,v=ts[mv],r[V].values[mv]
    out['n_i']=len(ti)
    if len(ti)<2 or len(tv)<2: rows.append(out); continue
    vi=np.interp(ti,tv,v)
    for cap in (3,10):
        dt=np.diff(ti); w=(dt>0)&(dt<=cap)
        # power positive = discharge; I sign: pipeline convention tested via both
        p=(i*vi)/1000.0; pm=0.5*(p[1:]+p[:-1]); e=pm*dt/3600
        out[f'net_{cap}']=e[w].sum(); out[f'pos_{cap}']=e[w&(pm>0)].sum(); out[f'neg_{cap}']=-e[w&(pm<0)].sum()
        out[f'cov_{cap}']=dt[w].sum()/max(ti[-1]-ti[0],1)
    out['medDt']=np.median(np.diff(ti))
    rows.append(out)
pd.DataFrame(rows).to_csv(sys.argv[1],index=False); print('ok')
