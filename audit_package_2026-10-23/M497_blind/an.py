import pandas as pd, numpy as np, json, statsmodels.api as sm
def prep(lim):
    a=pd.read_pickle(f'tab_{lim}.pkl'); return a
def mh(t, bins):
    k=t.pivot_table(index='b',columns='band',values='sum',aggfunc='sum').reindex(bins).fillna(0)
    n=t.pivot_table(index='b',columns='band',values='count',aggfunc='sum').reindex(bins).fillna(0)
    N=n.hi+n.st; num=(k.hi*n.st/N).sum(); den=(k.st*n.hi/N).sum()
    return num/den if den>0 else np.nan
def elig(a):
    n=a.pivot_table(index='b',columns='band',values='count',aggfunc='sum').fillna(0)
    return [b for b in n.index if n.loc[b,'hi']>=30 and n.loc[b,'st']>=30]
def boot(a,bins,key,B=4000):
    rng=np.random.default_rng(42)
    g={u:d for u,d in a.groupby(key)}; keys=list(g); 
    agg={u:d.groupby(['b','band'])[['sum','count']].sum().reset_index() for u,d in g.items()}
    out=[]
    for _ in range(B):
        pick=rng.integers(0,len(keys),len(keys))
        t=pd.concat([agg[keys[i]] for i in pick]); out.append(mh(t.groupby(['b','band'])[['sum','count']].sum().reset_index(),bins))
    out=np.array(out); return np.nanpercentile(out,[2.5,97.5]).tolist(), int(np.isnan(out).sum())
def pois(a,bins):
    t=a[a.b.isin(bins)&a.band.isin(['hi','st'])].copy()
    d=t.groupby(['day','b','band'])[['sum','count']].sum().reset_index()
    X=pd.get_dummies(d.b,prefix='b',dtype=float); X['hi']=(d.band=='hi').astype(float)
    m=sm.GLM(d['sum'],X,family=sm.families.Poisson(),offset=np.log(d['count'])).fit(cov_type='cluster',cov_kwds={'groups':pd.factorize(d.day)[0]})
    c=m.params['hi'];se=m.bse['hi']; return float(np.exp(c)),[float(np.exp(c-1.96*se)),float(np.exp(c+1.96*se))]
res={}
a5=prep(5); bins=elig(a5)
print('bins',bins)
t=a5.groupby(['b','band'])[['sum','count']].sum(); print(t.unstack())
for lim in (5,0,2,10):
    a=prep(lim); a['wk']=pd.to_datetime(a.day).dt.strftime('%G-%V')
    t=a.groupby(['b','band'])[['sum','count']].sum().reset_index()
    sel=t[t.b.isin(bins)]
    r={'bins':bins,'k_st':int(sel[sel.band=='st']['sum'].sum()),'k_hi':int(sel[sel.band=='hi']['sum'].sum()),
       'n_st':int(sel[sel.band=='st']['count'].sum()),'n_hi':int(sel[sel.band=='hi']['count'].sum()),'R':mh(t,bins),
       'n_days':int(a.day.nunique()),'n_drives':int(a.file.nunique()),'pois':pois(a,bins)}
    if lim in (5,):
        r['day_ci']=boot(a,bins,'day'); r['wk_ci']=boot(a,bins,'wk')
    else: r['day_ci']=boot(a,bins,'day',1000)
    # eligibility under this lim
    r['elig_own']=elig(a)
    res[lim]=r; print(lim,r,flush=True)
json.dump(res,open('audit_full.json','w', encoding="utf-8"),default=float,indent=1)
