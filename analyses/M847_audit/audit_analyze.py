import json,numpy as np,pandas as pd,sys
sys.path.insert(0,".")
from eligibility import flag_true
R=json.load(open("analyses/M847_audit/extract.json",encoding="utf-8"))
dm=pd.read_csv("drive_master.csv",low_memory=False)
sd=pd.read_csv("seasonal_drive_master.csv",low_memory=False)[["file","thermal_regime_raw"]]
print("seasonal file overlap",dm.file.isin(sd.file).sum(), sd.file.duplicated().sum())
dm=dm.merge(sd,on="file",how="left")
dm["clean"]=~(flag_true(dm.ens_outlier_v2)|flag_true(dm.ens_invalid))
print("clean",dm.clean.sum(),"class NaN among clean",dm[dm.clean].thermal_regime_raw.isna().sum())
rec={}
for r in R: rec[r["file"]]=r
LAB=["<40","40-50","50-55","55-60","60-63","63-66","66-69","69-72","72-100"]
rows=[]
for _,d in dm.iterrows():
    r=rec[d.file]
    base=dict(file=d.file,day=d.date,cls=d.thermal_regime_raw,clean=d.clean,km=d.distance_km)
    if r.get("has_motor"):
        for k,(e,m) in r["h3"].items():
            rows.append(dict(base,kind="h3",band=int(k),a=e,b=m,era=None))
    if "h1" in r:
        for k,(tot,at) in r["h1"].items():
            rows.append(dict(base,kind="h1",band=int(k),a=tot,b=at,era=r["era"]))
T=pd.DataFrame(rows); T.to_csv("analyses/M847_audit/cells_long.csv",index=False,encoding="utf-8")
C=T[T.clean]
out={}
# coverage
mot=dm[dm.file.map(lambda f:rec[f].get("has_motor",False))]
out["motor_coverage"]={"all":int(len(mot)),"clean":int(mot.clean.sum()),"of":len(dm),"clean_total":int(dm.clean.sum())}
out["unsplit_total_motored_s"]={"all_drives":int(sum(rec[f]["mot_total"] for f in mot.file)),"canonical_clean":int(sum(rec[f]["mot_total"] for f in mot[mot.clean].file)),
 "eng_s_clean":int(sum(rec[f]["eng_total"] for f in mot[mot.clean].file)),"eng_s_all":int(sum(rec[f]["eng_total"] for f in mot.file)),
 "mot_in_band_clean":int(C[C.kind=="h3"].b.sum()),"mot_nosoc_clean":int(sum(rec[f]["mot_nosoc"] for f in mot[mot.clean].file))}
# H1
H1=C[(C.kind=="h1")]
print(H1.groupby("era").file.nunique(), H1.groupby(["era"]).apply(lambda x:x.groupby("file").first().day.min()))
def cellsup(x,minv=200):
    g=x[x.a>0]
    return dict(sec=float(x.a.sum()),drives=int(g.file.nunique()),days=int(g.day.nunique()))
rng=lambda: np.random.default_rng(42)
def boot_ratio(x,B=4000):
    # x: rows per drive (a=denom,b=num); cluster by day
    dd=x.groupby("day")[["a","b"]].sum(); A=dd.a.to_numpy(); Bn=dd.b.to_numpy(); n=len(dd)
    r=rng(); idx=r.integers(0,n,(B,n)); den=A[idx].sum(1); nu=Bn[idx].sum(1)
    v=np.where(den>0,nu/np.where(den>0,den,1),np.nan)
    return float(Bn.sum()/A.sum()), [float(np.nanpercentile(v,2.5)),float(np.nanpercentile(v,97.5))]
h1={}
for era in ("kW","hp"):
  for cls in ("warm","shoulder","cold"):
    for k in range(9):
        x=H1[(H1.era==era)&(H1.cls==cls)&(H1.band==k)]
        s=cellsup(x)
        if s["sec"]>0:
            p,ci=boot_ratio(x[x.a>0]); s.update(share=p,ci95=ci)
        h1["%s|%s|%s"%(era,cls,LAB[k])]=s
out["H1_all_cells"]=h1
out["H1_headline_warm_kW_72-100"]=h1["kW|warm|72-100"]; out["H1_shoulder_kW_72-100"]=h1["kW|shoulder|72-100"]
# pooled-class warm kW era, any band 72-100 across all classes
# H3
H3=C[C.kind=="h3"]
h3={}
for cls in ("warm","shoulder","cold"):
    for k in range(9):
        x=H3[(H3.cls==cls)&(H3.band==k)]
        s=cellsup(x)
        s["mot_s"]=float(x.b.sum())
        if s["sec"]>0:
            p,ci=boot_ratio(x.assign(a=x.a)[x.a>0] if False else x[x.a>0].rename(columns={}))
            s.update(ratio=p,ci95=ci)
        h3["%s|%s"%(cls,LAB[k])]=s
out["H3_cells"]=h3
sup=lambda s: s["sec"]>=200 and s["drives"]>=10 and s["days"]>=5
bands=[k for k in range(9) if sup(h3["cold|"+LAB[k]]) and sup(h3["warm|"+LAB[k]])]
out["joint_supported_bands"]=[LAB[k] for k in bands]
ref=H3.groupby("band").a.sum()  # pooled canonical-clean engine-seconds in band
w=np.array([ref[k] for k in bands],float); out["ref_mass_covered"]=float(w.sum()/ref.sum()); w=w/w.sum()
out["weights"]=dict(zip([LAB[k] for k in bands],map(float,w)))
def classarr(cls):
    x=H3[(H3.cls==cls)&(H3.band.isin(bands))]
    days=sorted(x.day.unique()); pv=x.groupby(["day","band"])[["a","b"]].sum().unstack("band").reindex(days).fillna(0)
    A=pv["a"].reindex(columns=bands).fillna(0).to_numpy(); Bm=pv["b"].reindex(columns=bands).fillna(0).to_numpy(); return A,Bm
def stdest(A,Bm): 
    return (np.where(A.sum(0)>0,Bm.sum(0)/np.where(A.sum(0)>0,A.sum(0),1),0)*w).sum()
Ac,Bc=classarr("cold"); Aw,Bw=classarr("warm"); As,Bs=classarr("shoulder")
pc,pw,ps=stdest(Ac,Bc),stdest(Aw,Bw),stdest(As,Bs)
r=rng(); res=[];resS=[]
for _ in range(4000):
    ic=r.integers(0,len(Ac),len(Ac)); iw=r.integers(0,len(Aw),len(Aw)); is_=r.integers(0,len(As),len(As))
    res.append(stdest(Ac[ic],Bc[ic])-stdest(Aw[iw],Bw[iw])); resS.append(stdest(As[is_],Bs[is_])-stdest(Aw[iw],Bw[iw]))
out["H3_std"]={"cold_std":pc,"warm_std":pw,"shoulder_std":ps,"diff_cold_minus_warm":pc-pw,"ci95":[float(np.percentile(res,2.5)),float(np.percentile(res,97.5))],
 "diff_shoulder_minus_warm":ps-pw,"ci95_shoulder":[float(np.percentile(resS,2.5)),float(np.percentile(resS,97.5))]}
for cls in ("cold","warm","shoulder"):
    x=H3[(H3.cls==cls)&(H3.band.isin(bands))]
    out["H3_std"]["n_"+cls]={"drives":int(x[x.a>0].file.nunique()),"days":int(x[x.a>0].day.nunique())}
# raw (unstandardised) cold - warm, all bands incl. no-soc excluded
def rawc(cls): 
    x=H3[H3.cls==cls]; return x.b.sum()/x.a.sum()
out["H3_raw_inband"]={c:float(rawc(c)) for c in ("warm","shoulder","cold")}
json.dump(out,open("analyses/M847_audit/audit_result.json","w",encoding="utf-8"),indent=1)
print(json.dumps({k:out[k] for k in ("motor_coverage","unsplit_total_motored_s","H1_headline_warm_kW_72-100","H1_shoulder_kW_72-100","joint_supported_bands","ref_mass_covered","H3_std","H3_raw_inband")},indent=1))
