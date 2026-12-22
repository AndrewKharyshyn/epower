import json,csv,re,collections,math
import pandas as pd
import os
R='raw/'
map_={re.sub(r'\D','',f)[:14]:f for f in os.listdir('raw') if f.endswith('.csv')}
m=json.load(open('raw_manifest.json', encoding="utf-8"))['files']
can=[x for x in m if x['role']=='canonical']
def step(s):
    v=sorted(set(round(float(t),6) for t in s if t.strip() not in ('','nan','NaN','-')))
    if len(v)<5: return None,len(v),None
    d=[b-a for a,b in zip(v,v[1:]) if b>a]
    return round(min(d),6),len(v),v
rows=[]
CI='[BMS] HV Battery Current (A)';VI='[BMS] HV Battery voltage (V)'
for x in can:
    df=pd.read_csv(R+map_[re.sub(r'\D','',x['raw_name'])[:14]],dtype=str,usecols=lambda c:c in(CI,VI),keep_default_na=False)
    ci,nci,vi_=step(df[CI]) if CI in df else (None,0,None)
    cv,ncv,_=step(df[VI]) if VI in df else (None,0,None)
    # robustness: step after dropping values occurring <1% of rows, and mode of diffs
    rows.append(dict(raw=x['raw_name'],ts=re.sub(r'\D','',x['raw_name'])[:14],ci=ci,nci=nci,cv=cv,ncv=ncv,n=len(df)))
D=pd.DataFrame(rows);D.to_csv('audit_package_2026-10-23/M503_blind/steps.csv',index=False)
print(len(D))
def cc(v):
    if v is None or (isinstance(v,float) and math.isnan(v)): return 'undef'
    return 'fine' if v<=0.05 else str(v)
print(D.ci.map(cc).value_counts());print(D.cv.map(cc).value_counts())
print(pd.crosstab(D.ci.map(cc),D.cv.map(cc)))
