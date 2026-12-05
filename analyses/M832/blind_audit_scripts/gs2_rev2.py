exec(open("audit/gs2_fit.py",encoding="utf-8").read().split("rows=mk(")[0])
import json
W=2*np.pi/24
AMP={'summer':(6.656,15.936),'autumn':(4.771,15.387)}
seas=lambda m:'summer' if 5<=m<=8 else 'autumn'
d['t0']=pd.to_datetime(d.start); d['t1']=pd.to_datetime(d.end)
d['h0']=d.t0.dt.hour+d.t0.dt.minute/60+d.t0.dt.second/3600
d['h1']=d.h0+d.dur_h
d['ic']=z['icov']
oc=json.load(open("analyses/M713/odometer_check.json",encoding="utf-8"))
excl=set(oc['unloggedDays'])|set(oc['noOdometerCoverDays'])
d['Abs']=[d.rs[i]-AMP[seas(d.month[i])][0]*np.cos(W*(d.h0[i]-AMP[seas(d.month[i])][1])) for i in range(len(d))]
d['Abe']=[d.re[i]-AMP[seas(d.month[i])][0]*np.cos(W*(d.h1[i]-AMP[seas(d.month[i])][1])) for i in range(len(d))]
d['bad']=(d.ic<0.5)|~np.isfinite(d.T_start)|~np.isfinite(d.rs)|~np.isfinite(d.re)
daybad=d.groupby('day').bad.any()
def elig_days(lo,hi,force=()):
    return sorted(x for x in d.day.unique() if lo<=x<=hi and x not in excl and (not daybad[x] or x in force))
def park_T(Tend,g,Ab0,Ab1,c0,m,tau,off):
    a,h=AMP[seas(m)]; slope=(Ab1-Ab0)/g; Gf=1/np.sqrt(1+(W*tau)**2); phi=np.arctan(W*tau)
    part=lambda x: Ab0+slope*x+off-slope*tau+Gf*a*np.cos(W*(c0+x-h)-phi)
    return part(g)+(Tend-part(0))*np.exp(-g/tau)
def simmid(p,T0,A,dur,i2):
    al,tau,c0,c1=p; dt=dur/K; Tc=c0+c1*A; T=T0; mid=[]
    for k in range(K):
        ik=0 if not np.isfinite(i2[k]) else i2[k]
        Tn=T+al*fR(T)*ik*dt+(Tc-T)*(1-np.exp(-dt/tau)); mid.append((T+Tn)/2); T=Tn
    return np.array(mid),T
def replay(p,tau,off,days,detail=False):
    idx={dy:j for j,dy in enumerate(days)}
    sub=d[d.day.isin(idx)].sort_values('key') if False else d[d.day.isin(idx)]
    prev=None; Tend=None; out={}
    for i in sub.index:
        c0=24*idx[d.day[i]]+d.h0[i]; c1=c0+d.dur_h[i]
        if prev is None: T0=d.Abs[i]+off
        else: T0=park_T(Tend,max(c0-pc1,1e-9),d.Abe[prev],d.Abs[i],pc1%24 if False else pc1,d.month[prev],tau,off)
        A=(d.rs[i]+d.re[i])/2
        mid,Te=simmid(p,T0,A,d.dur_h[i],I2[i])
        ah=np.nan_to_num(z['ahc'][i]+z['ahd'][i])
        o=out.setdefault(d.day[i],[0,0.0,0.0]); o[0]+=T0<15; o[1]+=ah.sum(); o[2]+=ah[mid>=35].sum()
        prev=i; Tend=Te; pc1=c1
    return out
def obs(days):
    s=d[d.day.isin(days)]
    hot=sum((s['ahc_T_'+x]+s['ahd_T_'+x]).sum() for x in ['35-40','40-45','>=45']); tot=sum((s['ahc_T_'+x]+s['ahd_T_'+x]).sum() for x in ['<0','0-5','5-10','10-15','15-20','20-25','25-30','30-35','35-40','40-45','>=45'])
    return int((s.T_start<15).sum()),hot/tot*100
def score(out,days):
    ss=sum(out[x][0] for x in days); ah=sum(out[x][1] for x in days); hot=sum(out[x][2] for x in days)
    os_,oh=obs(days); return dict(n_days=len(days),sim_starts=int(ss),obs_starts=os_,D1=ss/os_-1,D2=hot/ah*100-oh,sim_hot=hot/ah*100,obs_hot=oh)
def fitdrive(days_sel,weights=None):
    rows=[(i,(d.rs[i]+d.re[i])/2) for i in np.where(days_sel)[0] if np.isfinite(d.T_start[i]) and z['icov'][i]>0.8 and np.isfinite(Tobs[i]).all() and np.isfinite(d.rs[i]) and np.isfinite(d.re[i])]
    return rows
def fit_p(rows,wt=None,x0=(0.002,1,25,0.3)):
    wt=wt if wt is not None else np.ones(len(rows))
    def res(p):
        r=[]
        for (i,A),w in zip(rows,wt):
            if w==0: r.append(np.zeros(K+1)); continue
            mid,Te=simmid(p,d.T_start[i],A,d.dur_h[i],I2[i])
            r.append(np.sqrt(w)*np.concatenate([(mid-Tobs[i])/np.sqrt(K),[Te-d.T_end[i]]]))
        return np.concatenate(r)
    return least_squares(res,x0,loss='soft_l1',f_scale=1.5,bounds=([0,0.05,-20,-1],[0.1,20,60,2]))
if __name__=='__main__':
    p=[0.011750,0.837570,27.645,0.13591]
    rows=fitdrive((d.month<=8).values); r=fit_p(rows); print('fit',r.x,len(rows))
    days=elig_days('2026-09-01','2026-11-30'); print(len(days))
    for nm,pp in (('claimed-ish',p),('myfit',r.x)):
        out=replay(pp,9.223,-0.248,days); print(nm,score(out,days))
        for m in ('09','10','11'):
            dm=[x for x in days if x[5:7]==m]; print('  month',m,score(out,dm))
    days2=elig_days('2026-09-01','2026-11-30',force=('2026-09-06',)); print('sep06 forced',score(replay(r.x,9.223,-0.248,days2),days2))
