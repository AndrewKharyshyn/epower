import pandas as pd,numpy as np,re,os,json
m_={re.sub(r'\D','',f)[:14]:f for f in os.listdir('raw') if f.endswith('.csv')}
D=pd.read_csv('audit_package_2026-10-23/M503_blind/steps.csv',dtype={'ts':str})
out=[]
for _,r in D.iterrows():
    f=pd.read_csv('raw/'+m_[r.ts],dtype=str,usecols=lambda c:c in('[BMS] HV Battery Current (A)','[BMS] HV Battery voltage (V)'),keep_default_na=False)
    for ch,g in(('I',[1.0,0.1]),('V',[0.1])):
        c='[BMS] HV Battery Current (A)' if ch=='I' else '[BMS] HV Battery voltage (V)'
        if c not in f: continue
        x=pd.to_numeric(f[c],errors='coerce').dropna().round(6)
        if len(x)==0: continue
        vc=x.value_counts()
        res={}
        for gs in (1.0,0.1,0.05):
            res[gs]=float((np.abs(x/gs-np.round(x/gs))<1e-6).mean())
        out.append(dict(ts=r.ts,ch=ch,step=r.ci if ch=='I' else r.cv,nvals=len(x),ndist=len(vc),on1=res[1.0],on01=res[0.1],on005=res[0.05],
          decimals_max=int(f[c].str.extract(r'\.(\d+)')[0].str.len().max() if f[c].str.contains(r'\.').any() else 0)))
O=pd.DataFrame(out);O.to_csv('audit_package_2026-10-23/M503_blind/grid_fractions.csv',index=False)
I=O[O.ch=='I']
coarse=I[I.step.isin([1.0,0.1])];fine=I[I.step<=0.05]
print('coarse1.0 min on1',I[I.step==1.0].on1.min(),'coarse0.1 min on01',I[I.step==0.1].on01.min())
print('coarse1.0 ndist min',I[I.step==1.0].ndist.min())
print('fine: on1 max',fine.on1.max(),'  fine with on1>0.9:',(fine.on1>0.9).sum(),' ndist min',fine.ndist.min())
print(fine.sort_values('on1',ascending=False).head(8))
print('fine min ndist',fine.sort_values('ndist').head(5))
V=O[O.ch=='V']
print(V[V.step==0.16].on01.describe());print(V[V.step==0.1].on01.min())
print('V 0.16 max decimals',V[V.step==0.16].decimals_max.max(), 'I fine dec',fine.decimals_max.value_counts().to_dict())
