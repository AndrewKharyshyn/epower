import numpy as np, pandas as pd, json, collections, re
KW='[BMS] Input possible power (kW)'; HP='[BMS] Input possible power (hp)'
m=pd.read_csv('drive_master.csv',usecols=['file','date','ev_rpm_dt_med_s'],encoding='utf-8')
def parse(s):
    s=str(s).strip(); mm=re.search(r'(\d+):(\d+):(\d+(?:\.\d+)?)\s*$',s)
    return int(mm[1])*3600+int(mm[2])*60+float(mm[3]) if mm else np.nan
def load(f):
    h=pd.read_csv('raw_only/'+f,nrows=0,encoding='utf-8').columns
    ch=KW if KW in h else HP if HP in h else None
    if ch is None: return None,None,None
    d=pd.read_csv('raw_only/'+f,usecols=['time',ch],encoding='utf-8')
    t=d['time'].map(parse).to_numpy(float); v=pd.to_numeric(d[ch],errors='coerce').to_numpy(float)
    ok=np.isfinite(t)
    t=t[ok]; v=v[ok]
    # midnight unroll
    off=np.concatenate([[0],np.cumsum(np.where(np.diff(t)<-43200,86400,0))]); t=t+off
    t=t-t[0]
    o=np.argsort(t,kind='stable'); t=t[o]; v=v[o]
    k=np.isfinite(v); t=t[k]; v=v[k]
    if ch==HP: v=v*0.73549875
    return ('kW' if ch==KW else 'hp'),t,v
rows=[];cen=collections.defaultdict(list);steps=collections.defaultdict(list)
cnt=collections.Counter();agg={}
for _,r in m.iterrows():
    era,t,v=load(r.file)
    cnt[era or 'none']+=1
    if era is None or len(v)==0: continue
    cen[era].append(round(float(v.max()),4))
    u=np.unique(np.round(v,10)); 
    if len(u)>1: steps[era].append(round(float(np.diff(u).min()),6))
    z=np.load('regen_cache/base/'+r.file+'.npz')
    st='fast' if (np.isfinite(r.ev_rpm_dt_med_s) and r.ev_rpm_dt_med_s<1.0) else 'slow' if np.isfinite(r.ev_rpm_dt_med_s) else 'unknown'
    for i in np.where(~z['iv_trimmed'])[0]:
        t0=float(z['iv_t0'][i]); t1=t0+float(z['iv_dt'][i])
        j=np.searchsorted(t,t0,side='right')-1
        vals=[]
        if j>=0 and t0-t[j]<=30: vals.append(v[j])
        a=np.searchsorted(t,t0,side='right'); b=np.searchsorted(t,t1,side='right')
        vals+=list(v[a:b])
        s='NONE' if not vals else 'BELOW' if min(vals)<63.5-1e-9 else 'ON'
        rows.append((era,st,s,float(z['iv_dv2'][i]),r.file,r.date,float(z['iv_tpack'][i]),float(z['iv_soc'][i])))
df=pd.DataFrame(rows,columns='era st s dv2 file date tp soc'.split())
out={'drives':dict(cnt),'census':{},'cells':{},}
for e in cen:
    c=collections.Counter(cen[e]).most_common(3)
    out['census'][e]={'n_files':len(cen[e]),'top':c,'step_median':float(np.median(steps[e])) if steps[e] else None}
for (e,st),g in df.groupby(['era','st']):
    on=g[g.s=='ON'];be=g[g.s=='BELOW'];ob=g[g.s!='NONE']
    out['cells'][f'{e}|{st}']=dict(n_state=int(len(ob)),ON=len(on),BELOW=len(be),NONE=int((g.s=='NONE').sum()),
      n_total_kept=len(g),below_ke_share=float(be.dv2.sum()/ob.dv2.sum()) if len(ob) and ob.dv2.sum()!=0 else None,
      below_drives=int(be.file.nunique()),below_days=int(be.date.nunique()))
c=df[(df.era=='kW')&(df.st=='fast')&(df.tp>=10)&(df.tp<20)&(df.soc>=55)&(df.soc<66)]
out['cell_kW_fast_10_20_55_66']={s:dict(n=int((c.s==s).sum()),drives=int(c[c.s==s].file.nunique()),days=int(c[c.s==s].date.nunique())) for s in ('ON','BELOW')}
json.dump(out,open('analyses/M825_blind_audit.json','w',encoding='utf-8'),indent=1,default=str)
print(json.dumps(out,indent=1,default=str))
