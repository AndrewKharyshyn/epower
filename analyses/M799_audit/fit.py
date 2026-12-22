import pandas as pd, numpy as np, json, itertools
D=pd.read_csv('analyses/M799_audit/drives.csv',encoding='utf-8',parse_dates=['ts','te'])
def pairs(conv):
    s,e=('rs','re_') if conv=='reg' else ('as_','ae')
    R=[]
    for i in range(len(D)-1):
        a,b=D.iloc[i],D.iloc[i+1]
        if pd.isna(a[e]) or pd.isna(b[s]) or pd.isna(b.amb): continue
        g=(b.ts-a.te).total_seconds()/3600
        if g<0: continue
        ie=a[e]-b.amb; re=b[s]-b.amb
        R.append(dict(prev=a.file,next=b.file,gap=g,ie=ie,re=re,day=str(b.ts)[:10]))
    P=pd.DataFrame(R); F=P[(P.ie>3.0)&(P.re>0.5)].copy(); F['y']=np.log(F.re/F.ie); return P,F.reset_index(drop=True)
def sen(x,y):
    x=np.asarray(x);y=np.asarray(y); i,j=np.triu_indices(len(x),1); dx=x[j]-x[i]; m=dx!=0
    return float(np.median((y[j]-y[i])[m]/dx[m]))
def sen_o(x,y):
    x=np.asarray(x);y=np.asarray(y); m=x>0; return float(np.median(y[m]/x[m]))
EDG=[0,1,3,6,12,24,1e9]
def bidx(x): return np.clip(np.searchsorted(EDG,x,side='right')-1,0,5)
def cv(F,slope=sen,k=10):
    days=sorted(F.day.unique()); blocks=np.array_split(np.arange(len(days)),k)
    n=len(F); pred={m:np.full(n,np.nan) for m in ['M','B0','B1m','B1a','B2m','B2a']}; skipped=0
    x=F.gap.values;y=F.y.values;bi=bidx(x)
    for bl in blocks:
        hd=set(days[i] for i in bl); te=F.day.isin(hd).values; tr=~te
        if tr.sum()<8 or len(np.unique(x[tr]))<3: skipped+=1; continue
        sl=slope(x[tr],y[tr]); pred['M'][te]=sl*x[te]; pred['B0'][te]=0
        m1=np.median(y[tr]);a1=y[tr].mean(); pred['B1m'][te]=m1;pred['B1a'][te]=a1
        for t in np.where(te)[0]:
            mk=tr&(bi==bi[t])
            pred['B2m'][t]=np.median(y[mk]) if mk.sum()>=5 else m1
            pred['B2a'][t]=y[mk].mean() if mk.sum()>=5 else a1
    return pred,skipped
def skills(idx,y,pred):
    yy=y[idx];out={}
    ex=np.exp(yy)
    for B,(nm,nm_a) in {'B0':('B0','B0'),'B1':('B1m','B1a'),'B2':('B2m','B2a')}.items():
        mae=lambda p:np.mean(np.abs(ex-np.exp(p[idx])))
        med=lambda p:np.median(np.abs(yy-p[idx]))
        mse=lambda p:np.mean((yy-p[idx])**2)
        def sk(f,pb):
            d=f(pb); 
            return np.nan if d==0 else 1-f(pred['M'])/d
        out[B]=(sk(mae,pred[nm]),sk(med,pred[nm]),sk(mse,pred[nm_a]))
    return out
def cell(F,pred,mask,B=4000):
    y=F.y.values; ok=mask&~np.isnan(pred['M']); idx=np.where(ok)[0]
    pt=skills(idx,y,pred); days=F.day.values[idx]; ud=sorted(set(days)); grp=[idx[days==u] for u in ud]
    rng=np.random.default_rng(42);K=len(grp); res=[];zd=0;zdany=0
    for _ in range(B):
        ii=np.concatenate([grp[j] for j in rng.integers(0,K,K)]); s=skills(ii,y,pred)
        res.append([s[b][m] for b in ['B0','B1','B2'] for m in range(3)])
    res=np.array(res); zd=int(np.isnan(res[:,0:3]).any(axis=1).sum())
    zmed=int(np.isnan(res[:,1]).sum())
    ci=[(float(np.nanpercentile(res[:,c],2.5)),float(np.nanpercentile(res[:,c],97.5))) for c in range(9)]
    return dict(n=len(idx),days=K,point={b:[None if np.isnan(v) else round(float(v),4) for v in pt[b]] for b in pt},ci=ci,zd_medae_B0=zmed,zd_by_col=[int(np.isnan(res[:,c]).sum()) for c in range(9)])
if __name__=='__main__':
    out={}
    for conv in ['reg','alt']:
        P,F=pairs(conv)
        sl=sen(F.gap,F.y); slo=sen_o(F.gap,F.y)
        print(conv,'pairs',len(P),'fitN',len(F),'days',F.day.nunique(),'sen',round(sl,5),'median(y/x)',round(slo,5))
        F.to_csv(f'analyses/M799_audit/fitset_{conv}.csv',index=False,encoding='utf-8')
