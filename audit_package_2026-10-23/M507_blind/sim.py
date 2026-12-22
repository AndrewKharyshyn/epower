import numpy as np, json
from scipy import stats
rng=np.random.default_rng(20261025)
R0=0.25*np.exp((0.15**2+0.25**2)/2)
Gs=[3,5,7,10,15,20,40]; REP=4000; B=4000
def sim(G,phi):
    e=np.empty(G); e[0]=rng.normal(0,.15)
    for i in range(1,G): e[i]=phi*e[i-1]+np.sqrt(1-phi**2)*.15*rng.normal()
    k=1+rng.poisson(2,G)
    N=np.zeros(G);D=np.zeros(G)
    for i in range(G):
        d=np.exp(rng.normal(np.log(4),.8,k[i])); u=rng.normal(0,.25,k[i])
        D[i]=d.sum(); N[i]=(d*.25*np.exp(e[i]+u)).sum()
    return N,D
res={}
for phi in (0,0.3):
  for G in Gs:
    cp=ct=0
    for r in range(REP):
        N,D=sim(G,phi); R=N.sum()/D.sum()
        idx=rng.integers(0,G,(B,G))
        rb=N[idx].sum(1)/D[idx].sum(1)
        lo,hi=np.percentile(rb,[2.5,97.5]); cp+=lo<=R0<=hi
        se=np.sqrt(G/(G-1)*((N-R*D)**2).sum())/D.sum()
        h=stats.t.ppf(.975,G-1)*se; ct+=R-h<=R0<=R+h
    res[f"{phi}_{G}"]=(cp/REP,ct/REP)
    print(phi,G,cp/REP,ct/REP,flush=True)
json.dump(res,open("raw_results.json","w", encoding="utf-8"))
