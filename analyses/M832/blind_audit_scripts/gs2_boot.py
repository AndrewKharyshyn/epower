import pandas as pd, numpy as np, warnings
warnings.filterwarnings("ignore")
d=pd.read_csv("analyses/M713/exposure_drives.csv",encoding="utf-8")
d['day']=d['day'].astype(str)
pre=lambda t,b:[f'{t}_T_{x}' for x in b]
TL=['<0','0-5','5-10','10-15','15-20','20-25','25-30','30-35','35-40','40-45','>=45']
d['ahT']=sum(d['ahc_T_'+b]+d['ahd_T_'+b] for b in TL)
d['hot']=sum(d['ahc_T_'+b]+d['ahd_T_'+b] for b in TL[8:])
d['st']=(d.T_start<15).astype(float)
og=d.groupby('day')[['st','ahT','hot','afah_50']].sum()
def run(f,hotbins_sim,ea=True):
    t=pd.read_csv(f,encoding="utf-8").set_index('day')
    print(f,len(t),'sim starts',t.sim_starts_lt15.sum(),'obs starts',t.obs_starts_lt15.sum(),'sim ah',t.sim_ah.sum(),'obs_ah_T',t.obs_ah_T.sum())
    o=og.reindex(t.index).fillna(0)
    print(' my obs starts',o.st.sum(),'ahT',o.ahT.sum(),'hot',o.hot.sum(),'afah',o.afah_50.sum(),'days w/o obs',(~t.index.isin(og.index)).sum(), 'diff col obs_starts',(t.obs_starts_lt15-o.st).abs().max(),'obs_ah_T',(t.obs_ah_T-o.ahT).abs().max(),'afah',(t.obs_afah_50-o.afah_50).abs().max())
    hs=t[[f'sim_ah_T_{b}' for b in TL[8:]]].sum(axis=1).values
    ho=t[[f'obs_ah_T_{b}' for b in TL[8:]]].sum(axis=1).values
    print(' hot obs col vs mine',np.abs(ho-o.hot.values).max())
    sa=t.sim_ah.values; oa=t.obs_ah_T.values  # denominators
    ss=t.sim_starts_lt15.values; os_=o.st.values
    sc=t.sim_arr_cyc_Ea50.values; oc=o.afah_50.values
    def stat(ix):
        D1=ss[ix].sum()/os_[ix].sum()-1
        D2=100*(hs[ix].sum()/sa[ix].sum()-ho[ix].sum()/oa[ix].sum())
        D3=sc[ix].sum()/oc[ix].sum()-1
        return D1,D2,D3,ho[ix].sum()/oa[ix].sum()
    n=len(t); pt=stat(np.arange(n)); print(' point D1,D2,D3,obs hot share',pt, 'hot relerr',pt[1]/100/pt[3])
    rng=np.random.default_rng(42); R=[]
    for _ in range(4000):
        ix=rng.integers(0,n,n)
        if os_[ix].sum()==0: continue
        R.append(stat(ix))
    R=np.array(R); print(' draws',len(R)); 
    for i,nm in enumerate(['D1','D2','D3']): print(' ',nm,np.percentile(R[:,i],[2.5,97.5]))
    print(' hot relerr CI',np.percentile(R[:,1]/100/R[:,3],[2.5,97.5]))
    # also alternative rng.choice
    return t
t=run("analyses/M832/gs2b_daily_tallies.csv",1)
t2=run("analyses/M832/gs2_daily_tallies.csv",1)
print(t.index.min(),t.index.max())
# which sep-nov days with drives are missing from tallies
sn=sorted(set(og.index[(og.index>='2026-09-01')&(og.index<='2026-11-30')]))
print(len(sn),[x for x in sn if x not in t.index])
print((t.sim_starts_lt15%1!=0).sum())
