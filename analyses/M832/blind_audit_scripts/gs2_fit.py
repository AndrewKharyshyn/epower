import re, numpy as np, pandas as pd, json, warnings; warnings.filterwarnings("ignore")
from scipy.optimize import least_squares
d=pd.read_csv("analyses/M713/exposure_drives.csv",encoding="utf-8")
z=np.load("analyses/M713/exposure_slices.npz",allow_pickle=True)
amb=json.load(open("summary_config.json",encoding="utf-8"))['ambientByDrive']
d['k']=d.key.astype(str); d['fn']=d.k.str[:8]+'_'+d.k.str[8:]+'.csv'

A2={}
for k,v in amb.items():
    kk=re.sub(r'\D','',k)[:14]
    if isinstance(v,list): A2[kk]=(v[0],v[-1])
    else: A2[kk]=(v,v)
amb=A2
rs=np.array([amb.get(k,(np.nan,np.nan))[0] for f,k in zip(d.fn,d.k)]); re_=np.array([amb.get(k,(np.nan,np.nan))[1] for f,k in zip(d.fn,d.k)])

d['rs']=rs; d['re']=re_
d['month']=pd.to_datetime(d.day.astype(str)).dt.month
I2=z['i2']; Tobs=z['Tobs']; K=16
EaR=17337.0; R=8.314; 
fR=lambda T: np.exp(EaR/R*(1/(T+273.15)-1/298.15))
def sim(p,T0,A,dur,i2):
    al,tau,c0,c1=p; dt=dur/K; Tc=c0+c1*A; T=T0; out=[]
    for k in range(K):
        out.append(T)
        ik=0 if not np.isfinite(i2[k]) else i2[k]
        T=T+al*fR(T)*ik*dt+(Tc-T)*(1-np.exp(-dt/tau))
    out.append(T); return np.array(out)
def mk(sel,Amode):
    rows=[]
    for i in np.where(sel)[0]:
        if not (np.isfinite(d.T_start[i]) and z['icov'][i]>0.8 and np.isfinite(Tobs[i]).all() and np.isfinite(d.rs[i]) and np.isfinite(d.re[i])): continue
        A=(d.rs[i]+d.re[i])/2
        rows.append((i,A))
    return rows
def fit(rows,start_mode):
    def res(p):
        r=[]
        for i,A in rows:
            T0=d.T_start[i] if start_mode=='Tstart' else Tobs[i][0]
            s=sim(p,T0,A,d.dur_h[i],I2[i])
            r.append((s[:K]-Tobs[i])/np.sqrt(K)); r.append([s[K]-d.T_end[i]])
        return np.concatenate(r)
    return least_squares(res,[0.002,1,25,0.3],loss='soft_l1',f_scale=1.5,bounds=([0,0.05,-20,-1],[0.1,20,60,2]))
rows=mk((d.month<=8).values,'raw'); print(len(rows),len(set(d.day[[r[0] for r in rows]])))
for sm in ('Tstart','Tobs0'):
    r=fit(rows,sm); print(sm,r.x)
print('claim 0.01175 0.8376 27.65 0.1359; claimed n=285')
