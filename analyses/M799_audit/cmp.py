import sys,json; sys.path.insert(0,'analyses/M799_audit')
import fit
from fit import *
pub=json.load(open('summary_arrays.json',encoding='utf-8'))['heatSoakCarryover']['soakFitQuality']['cells']
M=json.load(open('analyses/M799_pm_convention_sensitivity.json',encoding='utf-8'))
names=['skillMAE_B0','skillMedAElog_B0','skillMSElog_B0','skillMAE_B1','skillMedAElog_B1','skillMSElog_B1','skillMAE_B2','skillMedAElog_B2','skillMSElog_B2']
# order in my ci: B0:[MAE,Med,MSE],B1..,B2..
out={}
for conv in ['reg','alt']:
    P,F=pairs(conv); pred,_=cv(F); x=F.gap.values;y=F.y.values
    # B3
    days=sorted(F.day.unique()); blocks=np.array_split(np.arange(len(days)),10); b3=np.full(len(F),np.nan)
    for bl in blocks:
        te=F.day.isin(set(days[i] for i in bl)).values;tr=~te
        sl=sen(x[tr],y[tr]); ic=np.median(y[tr]-sl*x[tr]); b3[te]=sl*x[te]+ic
    for cn,mask in [('pooled',np.ones(len(F),bool)),('gapLt1h',x<1),('gapGe1h',x>=1)]:
        idx=np.where(mask)[0]; ex=np.exp(y)
        pt=skills(idx,y,pred)
        # B3 skill bootstrap
        days_=F.day.values[idx]; ud=sorted(set(days_)); grp=[idx[days_==u] for u in ud]
        rng=np.random.default_rng(42);K=len(grp);bs=[]
        f=lambda ii:1-np.mean(np.abs(ex[ii]-np.exp(pred['M'][ii])))/np.mean(np.abs(ex[ii]-np.exp(b3[ii])))
        for _ in range(4000):
            ii=np.concatenate([grp[j] for j in rng.integers(0,K,K)]); bs.append(f(ii))
        out[(conv,cn)]=(f(idx),np.percentile(bs,[2.5,97.5]).tolist(),pt)
        pub_pt=pub[cn]['point']; 
        if conv=='reg':
            print(cn,'B3 mine',round(f(idx),4),np.round(out[(conv,cn)][1],4),'pub',pub_pt['skillMAE_B3'],pub[cn]['ci95']['skillMAE_B3'])
            allv=[pt[b][m] for b in ['B0','B1','B2'] for m in range(3)]
            print('  max|point diff| vs pub',max(abs(v-pub_pt[n]) for v,n in zip(allv,names) if v==v and pub_pt[n] is not None), {n:(round(v,4),pub_pt[n]) for v,n in zip(allv,names) if v==v and pub_pt[n] is not None and abs(v-pub_pt[n])>0.004})
        else:
            print(conv,cn,'B3',round(f(idx),4),np.round(out[(conv,cn)][1],4))
