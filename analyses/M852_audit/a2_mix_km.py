import pandas as pd, numpy as np, json, re
s=pd.read_csv('driving_mix_sidecar.csv',encoding='utf-8')
s=s[(s.ens_outlier_v2==False)&(s.distance_km>0)&(s.drive_type!='unknown')].copy()
s['mo']=s.date.str[5:7].astype(int)
s['cls']=s.drive_type.map({'urban':'city','mixed':'mixed','mixed_highway':'highway','highway':'highway'})
C=['city','mixed','highway']
sup=[6,7,8,9,10,11]
season={11:'cold',10:'shoulder',6:'warm',7:'warm',8:'warm',9:'warm'}
mix={mo:(s[s.mo==mo].groupby('cls').distance_km.sum().reindex(C).fillna(0)/s[s.mo==mo].distance_km.sum()*100) for mo in sup}
for mo in sup: print(mo,mix[mo].round(1).tolist())
sm={}
for se in ['cold','shoulder','warm']:
    sm[se]=pd.concat([mix[m] for m in sup if season[m]==se],axis=1).mean(axis=1)
    print(se,sm[se].round(1).tolist())
w={'cold':5,'shoulder':2,'warm':5}
allyr=sum(sm[k]*w[k] for k in w)/12
print('allyear exact',allyr.round(2).tolist())
mm=pd.concat([mix[m] for m in sup],axis=1)
print('bracket',mm.min(axis=1).round(1).tolist(),mm.max(axis=1).round(1).tolist())
# S1 variants
cl=json.load(open('analyses/M776_cloud_monthly.json',encoding='utf-8'))['months']
cm={int(x['month'][5:]):x for x in cl if re.match(r'\d{4}-\d\d$',x['month'])}
wkm={mo:cm[mo]['obdKm']+cm[mo]['cloudOutsideKm'] for mo in sup}
print({k:round(v,1) for k,v in wkm.items()})
# within-season km weights, calendar between seasons
sk={}
for se in w:
    ms=[m for m in sup if season[m]==se]; ww=np.array([wkm[m] for m in ms])
    sk[se]=sum(mix[m]*wkm[m] for m in ms)/ww.sum()
print('S1 within-season km, calendar between',(sum(sk[k]*w[k] for k in w)/12).round(2).tolist())
print('S1 pooled km',(sum(mix[m]*wkm[m] for m in sup)/sum(wkm.values())).round(2).tolist())
# also obdKm-only weights
print('pooled obdKm only',(sum(mix[m]*cm[m]['obdKm'] for m in sup)/sum(cm[m]['obdKm'] for m in sup)).round(2).tolist())
# annual km
ndays={6:30,7:31,8:31,9:30,10:31,11:30}
perday={mo:s[s.mo==mo].distance_km.sum()/ndays[mo] for mo in sup}
perday2={mo:(s[s.mo==mo].distance_km.sum()+cm[mo]['cloudOutsideKm'])/ndays[mo] for mo in sup}
def ann(pd_):
    se_={se:np.mean([pd_[m] for m in sup if season[m]==se]) for se in w}
    return 151*se_['cold']+61*se_['shoulder']+153*se_['warm'], se_
print('annual km',ann(perday),'S2',ann(perday2))
print('annual km using obd-only month km (rolls)',)

tot=sum(mix[m] for m in sup)
print('gap bracket lo',((tot+6*mm.min(axis=1))/12).round(1).tolist(),'hi',((tot+6*mm.max(axis=1))/12).round(1).tolist())
