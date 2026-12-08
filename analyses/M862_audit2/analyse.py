import sys,json; sys.path.insert(0,'analyses/M862_audit2')
import numpy as np,pandas as pd
from scipy.stats import binomtest
E=pd.read_csv('analyses/M862_audit2/events.csv',encoding='utf-8'); Dv=pd.read_csv('analyses/M862_audit2/drives.csv',encoding='utf-8')
sm=pd.read_csv('seasonal_drive_master.csv',encoding='utf-8',low_memory=False).set_index('file')
cr=pd.read_csv('cadence_regime.csv',encoding='utf-8').set_index('file')
E['thermal']=E.file.map(sm.thermal_regime); E['regime']=E.file.map(cr.regime)
E['gate']=E.file.map(Dv.set_index('file').gateInt)
print('events',len(E),'motored(mean<12)',E.motored.sum(),'motoredAny',E.motoredAny.sum(),'rev',E.rev.sum(),'keyon<60 dropped',(~E.keyon).sum())
print('drops all events (no filters):',E.status.value_counts().to_dict(),'gridPRE:',E.gstatus.value_counts().to_dict())
F=E[E.keyon&~E.rev&~E.motored]
print('after filters',len(F),F.status.value_counts().to_dict(),'gridPRE',F.gstatus.value_counts().to_dict())
print('preAbove',int(F.preAbove.sum()) if 'preAbove' in F else None)
V=F[F.status=='ok'].copy()
V['inel']=V[['spd','soc','cool','thermal','regime']].isna().any(axis=1)
print('valid',len(V),'ineligible',V.inel.sum(),'regimes',V.regime.value_counts(dropna=False).to_dict())
print('gate dist',(Dv.gateInt<=1.5).sum(),len(Dv))
def run(V,hdcol='hd10',stratum='fast',sameday_only=False,caliper=False,verbose=True):
    A=V[(V.regime==stratum)&(V.gate<=1.5)&~V.inel].copy()
    A['day']=pd.to_datetime(A.date).map(lambda d:d.toordinal())
    A['cool60']=A.cool>=60; A['sb']=np.floor(A.spd/10).astype(int)
    H=A[A[hdcol]&(A.spd>=5)].sort_values(['day','file','off'])
    C=A[~A[hdcol]].copy()
    used=set(); pairs=[]
    Cd=C.to_dict('records')
    for h in H.to_dict('records'):
        best=None
        for c in Cd:
            if c['_k'] in used if '_k' in c else False: continue
        # vectorised
        pass
    C['_k']=range(len(C)); C=C.reset_index(drop=True)
    avail=np.ones(len(C),bool)
    cs=C.spd.to_numpy(); ssoc=C.soc.to_numpy(); 
    for h in H.itertuples():
        m=avail&(C.thermal.to_numpy()==h.thermal)&(C.cool60.to_numpy()==h.cool60)&(np.abs(ssoc-h.soc)<=2.0)
        if caliper: m&=(np.abs(cs-h.spd)<=10)
        else: m&=(C.sb.to_numpy()==h.sb)
        if sameday_only: m&=(C.day.to_numpy()==h.day)
        idx=np.where(m)[0]
        if len(idx)==0: continue
        sd=idx[C.day.to_numpy()[idx]==h.day]
        pool=sd if len(sd) else idx
        dist=np.abs(86400.0*(C.day.to_numpy()[pool]-h.day)+(C.off.to_numpy()[pool]-h.off))
        order=sorted(range(len(pool)),key=lambda q:(dist[q],C.file.iloc[pool[q]],C.off.iloc[pool[q]]))
        j=pool[order[0]]; avail[j]=False
        c=C.iloc[j]
        pairs.append(dict(day=h.day,hf=h.file,cf=c.file,r1h=h.r1,r1c=c.r1,diff=h.r1-c.r1,resH=h.resolved,resC=c.resolved,platH=h.plat,platC=c.plat,sameday=bool(c.day==h.day)))
    P=pd.DataFrame(pairs)
    return A,H,C,P
def infer(P,col='diff',seed=42):
    out={}
    if len(P)==0: return out
    days=P.day.unique(); out['nPairs']=len(P); out['nDays']=len(days)
    out['median']=float(np.median(P[col]))
    grp={d:g[col].to_numpy() for d,g in P.groupby('day')}
    rng=np.random.default_rng(seed); keys=list(grp)
    meds=[]
    for _ in range(4000):
        pick=rng.integers(0,len(keys),len(keys))
        meds.append(np.median(np.concatenate([grp[keys[k]] for k in pick])))
    out['ci']=[float(np.percentile(meds,2.5)),float(np.percentile(meds,97.5))] if len(keys)>=7 else None
    dm_=np.array([np.median(v) for v in grp.values()]); dm_=dm_[dm_!=0]
    pos=int((dm_>0).sum()); neg=int((dm_<0).sum())
    out['sign']=dict(pos=pos,neg=neg,p=float(binomtest(pos,pos+neg,0.5).pvalue) if pos+neg else None)
    return out
if __name__=='__main__':
    A,H,C,P=run(V)
    print('fast gate-passing eligible events',len(A),'HD',len(H),'comp pool',len(C),'pairs',len(P),'unmatched share',1-len(P)/max(len(H),1))
    r=infer(P); print(json.dumps(r))
    res=np.concatenate([P.resH.to_numpy(),P.resC.to_numpy()]).astype(float); print('resolved share',res.mean())
    print('pair drives: HD',P.hf.nunique(),'all',len(set(P.hf)|set(P.cf)),'days',P.day.nunique(),'sameday share',P.sameday.mean())
    print('R1 med HD',P.r1h.median(),'comp',P.r1c.median())
    # raw unmatched
    print('raw unmatched median diff',H.r1.median()-C.r1.median(),H.r1.median(),C.r1.median())
    # plateau-conditioned
    Q=P[(P.platH==P.platC)&P.platH.notna()]; print('plateau-conditioned',len(Q),json.dumps(infer(Q)))
    # slow stratum
    A2,H2,C2,P2=run(V,stratum='slow'); print('slow',len(A2),len(H2),len(P2),json.dumps(infer(P2)))
    P.to_csv('analyses/M862_audit2/pairs_fast.csv',index=False,encoding='utf-8')
