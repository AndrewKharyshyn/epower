import sys, os, re, json
import numpy as np, pandas as pd
sys.path.insert(0, ".")
import project_paths
KEYMAP={re.sub(r'[^0-9]','',x):os.path.join('raw',x) for x in os.listdir('raw') if not x.startswith('e4')}
EDG=[40,50,55,60,63,66,69,72,100]
def band(v):
    v=np.asarray(v,float); b=np.digitize(v,EDG)  # 0:<40 ... 8: 72-100 ; >=100 ->9
    b=np.where(np.isnan(v),-1,np.minimum(b,8)); return b
def tsec(s):
    x=s.astype(str)
    if x.str.contains(r"\d{4}-\d{2}-\d{2}").any():
        t=pd.to_datetime(x,errors="coerce"); return ((t-t.iloc[0]).dt.total_seconds()).to_numpy()
    p=x.str.extract(r"(\d+):(\d+):(\d+(?:\.\d+)?)").astype(float)
    sec=(p[0]*3600+p[1]*60+p[2]).to_numpy()
    d=np.diff(sec,prepend=sec[0]); wrap=np.cumsum(d< -43200)
    return sec+86400*wrap
def run(f):
    p=project_paths.resolve_raw(f)
    if p is None:
        k=re.sub(r'[^0-9]','',f); p=KEYMAP.get(k)
    if p is None: return None
    df=pd.read_csv(p,low_memory=False)
    if "time" not in df: return None
    t=tsec(df["time"]); ok=np.isfinite(t); df=df[ok].reset_index(drop=True); t=t[ok]
    o=np.argsort(t,kind="stable"); df=df.iloc[o].reset_index(drop=True); t=t[o]
    num=lambda c: pd.to_numeric(df[c],errors="coerce") if c in df else pd.Series(np.nan,index=df.index)
    soc=num("[BMS] HV State of charge (%)"); soc[(soc<0)|(soc>100)]=np.nan
    out={"file":f}
    # grid 1 s
    sec=np.floor(t-t[0]).astype(int); n=sec.max()+1
    g=pd.DataFrame({"s":sec,"rpm":num("Оберти двигуна (rpm)"),"boost":num("Розрахунковий наддув (bar)"),
        "load":num("Розрахункове значення навантаження на двигун (%)"),"soc":soc})
    g=g.groupby("s").last()  # last sample of each second (NaN-aware: last non-null)
    g=g.reindex(range(n))
    socg=g["soc"].ffill(limit=5)
    has=("Розрахунковий наддув (bar)" in df) and ("Розрахункове значення навантаження на двигун (%)" in df) and ("Оберти двигуна (rpm)" in df)
    out["has_motor"]=bool(has)
    if has:
        rpm=g["rpm"].ffill(limit=2); bo=g["boost"].ffill(limit=2); ld=g["load"].ffill(limit=2)
        eng=(rpm>400)
        mot=(rpm>2000)&(bo<-0.70)&(ld<8)&bo.notna()&ld.notna()
        b=band(socg.to_numpy())
        res={}
        for k in range(0,9):
            m=(b==k)
            res[k]=[int((eng&m).sum()),int((mot&m).sum())]
        out["h3"]=res; out["eng_total"]=int(eng.sum()); out["mot_total"]=int(mot.sum()); out["mot_total_eng"]=int((mot&eng).sum())
        out["eng_nosoc"]=int((eng&(b<0)).sum()); out["mot_nosoc"]=int((mot&(b<0)).sum())
    # BMS
    col=None
    for c,fac,era in (("[BMS] Input possible power (kW)",1.0,"kW"),("[BMS] Input possible power (hp)",0.7457,"hp")):
        if c in df: col=(c,fac,era); break
    if col:
        pp=num(col[0])*col[1]
        m=pp.notna().to_numpy()
        tp=t[m]; pv=pp.to_numpy()[m]
        if len(tp)>0:
            gn=np.diff(tp); med=np.median(gn) if len(gn) else 1.0
            w=np.append(np.minimum(gn,15.0),min(med,15.0))
            ts=t[soc.notna().to_numpy()]; sv=soc.dropna().to_numpy()
            if len(ts):
                idx=np.clip(np.searchsorted(ts,tp),1,len(ts)-1) if len(ts)>1 else np.zeros(len(tp),int)
                if len(ts)>1:
                    l=idx-1; r=idx; pick=np.where(np.abs(ts[l]-tp)<=np.abs(ts[r]-tp),l,r)
                else: pick=idx
                dist=np.abs(ts[pick]-tp); s=np.where(dist<=5,sv[pick],np.nan)
            else: s=np.full(len(tp),np.nan)
            bb=band(s)
            res={}
            for k in range(0,9):
                mk=bb==k
                res[k]=[float(w[mk].sum()),float(w[mk&(pv>=63.70)].sum())]
            out["h1"]=res; out["era"]=col[2]; out["pp_max"]=float(np.nanmax(pv)); out["h1_total"]=[float(w.sum()),float(w[pv>=63.70].sum())]
    return out
if __name__=="__main__":
    dm=pd.read_csv("drive_master.csv",low_memory=False)
    res=[]
    for i,f in enumerate(dm["file"]):
        try: r=run(f)
        except Exception as e: r={"file":f,"err":repr(e)}
        res.append(r)
    json.dump(res,open("analyses/M847_audit/extract.json","w",encoding="utf-8"))
    print(len(res), sum(1 for r in res if r is None), sum(1 for r in res if r and "err" in r))
