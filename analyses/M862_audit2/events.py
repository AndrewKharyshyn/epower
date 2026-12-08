import sys,json,glob,os,pickle; sys.path.insert(0,'analyses/M862_audit2')
from common import *
LOAD='Розрахункове значення навантаження на двигун (%)'
sm=pd.read_csv('seasonal_drive_master.csv',encoding='utf-8',low_memory=False).set_index('file')
cr=pd.read_csv('cadence_regime.csv',encoding='utf-8').set_index('file')
man=json.load(open('raw_manifest.json',encoding='utf-8'))
sha={}
for k,v in man.items():
    if isinstance(v,list):
        for r in v:
            if isinstance(r,dict) and 'sha256' in r and r.get('role')=='canonical': sha[r['canonical']]=r['sha256']
rev={}
for p in sorted(glob.glob('reverse_mask_cache/*_v2_*.json')):
    j=json.load(open(p,encoding='utf-8')); rev[os.path.basename(p).split('_v')[0]]=[(e['tStart'],e['tStart']+e['duration']) for e in (j.get('episodes') or [])]
def gridcol(ts,f,key,t0,n):
    cc=[x for x in f.columns if x.startswith(key[:12])]
    if not cc: return np.full(n,np.nan)
    idx=np.floor(ts-t0).astype(int)
    s=pd.Series(f[cc[0]].to_numpy(float),index=idx); s=s[~s.isna()].groupby(level=0).mean()
    return s.reindex(range(n)).ffill(limit=15).to_numpy()
def process(fn,THRv=400.0):
    f=L(fn); ts=tsec(f); t0=np.floor(ts[0]); n=int(np.floor(ts[-1]-t0))+1
    rpm=gridcol(ts,f,RPM,t0,n); spd=gridcol(ts,f,SPD,t0,n); soc=gridcol(ts,f,SOC,t0,n)
    cool=np.clip(gridcol(ts,f,COOL,t0,n),-40,150); load=gridcol(ts,f,LOAD,t0,n)
    c=[x for x in f.columns if x.startswith(RPM[:8])][0]
    v=f[c].to_numpy(float); ms=np.round(ts*1000).astype(np.int64)
    m=~np.isnan(v); ms=ms[m]; v=v[m]
    # last per equal ms, stable sort
    if len(ms):
        df=pd.DataFrame({'ms':ms,'v':v}); df=df.drop_duplicates('ms',keep='last').sort_values('ms',kind='stable')
        ms=df.ms.to_numpy(); v=df.v.to_numpy()
    return dict(t0=t0,ts0=ts[0],n=n,rpm=rpm,spd=spd,soc=soc,cool=cool,load=load,ms=ms,v=v)
def onsets_thr(rpm,thr,mr=3):
    on=np.where(np.isnan(rpm),False,rpm>thr); res=[];i=0;n=len(on)
    while i<n:
        if on[i]:
            j=i
            while j<n and on[j]: j+=1
            if j-i>=mr: res.append(i)
            i=j
        else: i+=1
    return res
def native(D,i,thr=400.0,pre_from_grid=False):
    """returns dict(status=..., ...)"""
    ms,v=D['ms'],D['v']; g=int(D['t0']*1000)+i*1000
    a=np.searchsorted(ms,g,side='left'); 
    k=None
    for q in range(a,len(ms)):
        if ms[q]>=g+1000: break
        if v[q]>thr: k=q;break
    if k is None: return dict(status='noNativeOnset')
    ton=ms[k]
    ref=g if pre_from_grid else ton
    if k==0 or (ref-ms[k-1])>2000: return dict(status='noPre')
    # pre strictly before onset sample
    p=k-1
    lo=np.searchsorted(ms,ton+3000,side='left'); hi=np.searchsorted(ms,ton+4000,side='right')
    if hi<=lo: return dict(status='noPost')
    q=lo
    prerpm=v[p]; 
    # plateau
    end=len(ms)
    for z in range(k+1,len(ms)):
        if v[z]<=thr: end=z;break
    seg=v[k:end]; sms=ms[k:end]
    bins=np.floor(seg/250.0+0.5)
    plat=None; s=0
    for z in range(1,len(seg)+1):
        if z==len(seg) or bins[z]!=bins[s]:
            if (sms[z-1]-sms[s])>=3000: plat=k+s; pbin=bins[s]; break
            s=z
    resolved=False
    if plat is not None:
        resolved=(plat-1-p)>=1   # samples strictly between PRE (p) and plateau first sample (plat)
    r1=(v[q]-v[p])/((ms[q]-ms[p])/1000.0)
    # R2: from PRE to last native sample at or before ton+5000
    last=np.searchsorted(ms,ton+5000,side='right')-1
    best=-np.inf
    for z in range(p,last):
        dt=(ms[z+1]-ms[z])/1000.0
        if dt>0: best=max(best,(v[z+1]-v[z])/dt)
    return dict(status='ok',r1=r1,dr=v[q]-v[p],dt=(ms[q]-ms[p])/1000.0,r2=best,resolved=bool(resolved),plat=(None if plat is None else float(pbin)),
                preAbove=bool(v[p]>thr))
