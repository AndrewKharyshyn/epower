import pickle, numpy as np, pandas as pd, json
from scipy.optimize import least_squares
D=pickle.load(open('slices.pkl','rb'))
TAU=9.105; OFF=0.469
# ---- ambient: day mean + diurnal cos, amp/hpk fitted on all readings (whole corpus)
rd=[]
for x in D:
    a=x['amb']
    if a is None: continue
    if not isinstance(a,list): a=[a]
    day=int(x['t0']//86400)
    pairs=[(a[0],x['t0'])]+([(a[1],x['t0']+x['dur'])] if len(a)>=2 else [])
    for val,tt in pairs:
        if val is not None and not np.isnan(val): rd.append((day,(tt%86400)/3600,val))
rd=pd.DataFrame(rd,columns=['day','h','v'])
days=sorted(rd.day.unique()); idx={d:i for i,d in enumerate(days)}
X=np.zeros((len(rd),len(days)+2))
for k,(d,h,v) in enumerate(rd.itertuples(index=False)):
    X[k,idx[d]]=1; X[k,-2]=np.cos(2*np.pi*h/24); X[k,-1]=np.sin(2*np.pi*h/24)
beta=np.linalg.lstsq(X,rd.v.values,rcond=None)[0]
AMP=np.hypot(beta[-2],beta[-1]); HPK=(np.arctan2(beta[-1],beta[-2])*24/(2*np.pi))%24
dm=dict(zip(days,beta[:-2]))
print('amp',AMP,'hpk',HPK,'ndays amb',len(days))
alld=sorted(set(int(x['t0']//86400) for x in D)|set(days))
# fill missing day means by interpolation
s=pd.Series({d:dm.get(d,np.nan) for d in range(min(alld),max(alld)+1)}).interpolate(limit_direction='both')
def amb(t):
    d=int(t//86400); return s[d]+AMP*np.cos(2*np.pi*((t%86400)/3600-HPK)/24)
def Rfac(T,Ea=17600.0): 
    return np.exp(Ea/8.314*(1/(T+273.15)-1/298.15))
def drive(T0,x,p,n=None):
    alpha,c0,c1,taud=p
    I2=x['I2']; T=T0; out=np.empty(len(I2)); t=x['t0']
    for k in range(len(I2)):
        out[k]=T
        a=amb(t+5)
        T+=10*(alpha*I2[k]*Rfac(T)-(T-(c0+c1*a))/taud)
        t+=10
    return out,T
def fit(sel,p0=(1e-6,0.0,1.0,1500.0)):
    xs=[x for x in D if sel(x) and not np.isnan(x['To']).all()]
    def res(p):
        r=[]
        for x in xs:
            To=x['To']; k0=np.argmax(~np.isnan(To))
            sub=dict(x); sub['I2']=x['I2'][k0:]; sub['t0']=x['t0']+10*k0
            sim,_=drive(To[k0],sub,p); o=To[k0:]
            ok=~np.isnan(o); r.append((sim-o)[ok][::3])
        return np.concatenate(r)
    sol=least_squares(res,p0,x_scale=(1e-6,1,0.3,500),bounds=((0,-40,0,200),(1e-3,60,1.5,20000)))
    return sol.x, np.sqrt(np.mean(sol.fun**2))
if __name__=='__main__':
    import sys
    for lab,sel in (('all',lambda x:True),('MayAug',lambda x:x['date']<'2026-09-01')):
        p,rm=fit(sel); print(lab,p,rm)
        pickle.dump(p,open('p_%s.pkl'%lab,'wb'))
