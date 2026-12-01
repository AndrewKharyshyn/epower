import pandas as pd, numpy as np, json, os, sys
dm = pd.read_csv("drive_master.csv", encoding="utf-8", usecols=["file","date"])
cols=[f"[BMS] HV Battery Temperature Sensor {i} (\u2103)" for i in range(1,5)]
gate = sys.argv[1] if len(sys.argv)>1 else "pre"
lim = int(sys.argv[2]) if len(sys.argv)>2 else 15
lim = lim or None
rows=[];missing=[];nocol=[]
for f,d in zip(dm.file,dm.date):
    m=f[:-4]; p=os.path.join("raw",f"{m[:4]}-{m[4:6]}-{m[6:8]} {m[9:11]}-{m[11:13]}-{m[13:15]}.csv") if len(m)==15 and m[8]=="_" else os.path.join("raw",f)
    if not os.path.exists(p) and os.path.exists(os.path.join("raw",f.replace("_"," ",1))): p=os.path.join("raw",f.replace("_"," ",1))
    if not os.path.exists(p) and os.path.exists(os.path.join("raw",f)): p=os.path.join("raw",f)
    if not os.path.exists(p): missing.append(f);continue
    h=pd.read_csv(p,encoding="utf-8",nrows=0).columns
    if not all(c in h for c in cols): nocol.append(f);continue
    df=pd.read_csv(p,encoding="utf-8",usecols=cols)
    df=df.apply(pd.to_numeric,errors="coerce")
    if gate=="pre": df=df.where((df>=-40)&(df<=90))
    df=df.ffill(limit=lim)
    if gate=="post": df=df.where((df>=-40)&(df<=90))
    df=df.dropna()
    if len(df)==0: continue
    g=(df[cols[0]]-df[cols].mean(axis=1)).to_numpy()
    rows.append((f,str(d),g))
files=[r[0] for r in rows]
days=sorted(set(r[1] for r in rows))
di={d:i for i,d in enumerate(days)}
per=[[] for _ in days]
for f,d,g in rows: per[di[d]].append(g)
per=[np.concatenate(x) for x in per]
allg=np.concatenate(per)
med,p90,mx=np.median(allg),np.percentile(allg,90),allg.max()
rng=np.random.default_rng(42);n=len(days)
dm_=np.array([np.median(x) for x in per])
B=[];D=[]
for _ in range(4000):
    idx=rng.integers(0,n,n)
    s=np.concatenate([per[i] for i in idx])
    B.append((np.median(s),np.percentile(s,90)));D.append(np.median(dm_[idx]))
B=np.array(B)
ci=lambda a:[round(float(np.percentile(a,2.5)),3),round(float(np.percentile(a,97.5)),3)]
out=dict(gate=gate,limit=lim,nRows=int(len(allg)),nFiles=len(files),nDays=n,median=round(float(med),3),p90=round(float(p90),3),max=round(float(mx),3),
 medianCI=ci(B[:,0]),p90CI=ci(B[:,1]),dayMedian=round(float(np.median(dm_)),3),dayMedianCI=ci(D),missingFiles=len(missing),noColFiles=len(nocol))
print(json.dumps(out))
json.dump(out,open(f"analyses/M822_audit/out_{gate}_{lim}.json","w",encoding="utf-8"))
