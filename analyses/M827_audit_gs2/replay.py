import pickle, numpy as np, pandas as pd
from scipy.optimize import least_squares
import model as M
D=M.D
pA=pickle.load(open('p_all.pkl','rb')); pM=pickle.load(open('p_MayAug.pkl','rb'))
def park(T,t1,t2,tau,off):
    t=t1
    while t<t2:
        h=min(600,t2-t)
        T+=h*((M.amb(t+h/2)+off-T)/(tau*3600)); t+=h
    return T
def parkfast(T,t1,t2,tau,off):
    # exact-ish: coarse step 900 s
    t=t1
    while t<t2:
        h=min(900,t2-t); a=M.amb(t+h/2)+off
        T=a+(T-a)*np.exp(-h/(tau*3600)); t+=h
    return T
def replay(drives,p,tau,off,T_init=None,mode='chain'):
    st=[];ah=0;ah35=0;Ts=None;tprev=None;sims=[]
    for x in drives:
        To=x['To']; k0=np.argmax(~np.isnan(To)) if (~np.isnan(To)).any() else 0
        if Ts is None:
            T0=T_init if T_init is not None else (To[k0] if not np.isnan(To).all() else M.amb(x['t0'])+off)
        else:
            T0=parkfast(Ts,tprev,x['t0'],tau,off)
        sim,Ts=M.drive(T0,x,p); tprev=x['t0']+x['dur']
        st.append(T0); ah+=x['Ah'].sum(); ah35+=x['Ah'][sim>=35].sum(); sims.append(sim)
    return np.array(st),ah35/ah,ah
def obs(drives):
    st=[];ah=0;ah35=0
    for x in drives:
        To=x['To']; 
        if np.isnan(To).all(): continue
        k0=np.argmax(~np.isnan(To)); st.append(To[k0]); ok=~np.isnan(To)
        ah+=x['Ah'][ok].sum(); ah35+=x['Ah'][ok][To[ok]>=35].sum()
    return np.array(st),ah35/ah,ah
def rel(a,b): return (a-b)/b
# G-S2: in-sample
st,sh,_=replay(D,pA,M.TAU,M.OFF,mode='chain'); so,sho,_=obs(D)
n15s=(st<15).sum(); n15o=(so<15).sum()
print('G-S2 days',len(set(x['date'] for x in D)),'drives',len(D),'sim starts<15',n15s,'obs',n15o,'rel',rel(n15s,n15o),'| ah35 sim',sh,'obs',sho,'rel',rel(sh,sho))
# G-S2b: refit tau/off on May-Aug pairs (observed end->next start), driving params from May-Aug
pairs=[]
for a,b in zip(D[:-1],D[1:]):
    if b['date']>='2026-09-01': break
    Te=a['To'][~np.isnan(a['To'])]; Tb=b['To'][~np.isnan(b['To'])]
    if len(Te) and len(Tb) and (b['t0']-(a['t0']+a['dur']))<5*86400: pairs.append((Te[-1],a['t0']+a['dur'],b['t0'],Tb[0]))
def rs(q): return [parkfast(Te,t1,t2,q[0],q[1])-Tb for Te,t1,t2,Tb in pairs]
q=least_squares(rs,(9.0,0.5),bounds=((1,-5),(60,10))).x
print('MayAug park refit',q,len(pairs))
hold=[x for x in D if '2026-09-01'<=x['date']<'2026-12-01']
for lab,Tinit in (('fresh-steady',None),):
    st,sh,_=replay(hold,pM,q[0],q[1]); so,sho,_=obs(hold)
    print('G-S2b refit-park fresh start obs T',len(set(x['date'] for x in hold)),len(hold),(st<15).sum(),(so<15).sum(),rel((st<15).sum(),(so<15).sum()),sh,sho,rel(sh,sho), 'pp',100*(sh-sho))
# chained from May-Aug
pre=[x for x in D if x['date']<'2026-12-01']
st,sh,ah=replay([x for x in pre if x['date']<'2026-09-01'],pM,q[0],q[1])
# continue chain
allp=pre
Tall=[];
Ts=None;tprev=None;ahh=0;a35=0
for x in allp:
    if Ts is None: T0=x['To'][np.argmax(~np.isnan(x['To']))]
    else: T0=parkfast(Ts,tprev,x['t0'],q[0],q[1])
    sim,Ts=M.drive(T0,x,pM); tprev=x['t0']+x['dur']
    if x['date']>='2026-09-01': Tall.append(T0); ahh+=x['Ah'].sum(); a35+=x['Ah'][sim>=35].sum()
Tall=np.array(Tall); so,sho,_=obs(hold)
print('G-S2b continuing chain',(Tall<15).sum(),(so<15).sum(),rel((Tall<15).sum(),(so<15).sum()),a35/ahh,sho,rel(a35/ahh,sho))
# with M709 constants too
st,sh,_=replay(hold,pM,M.TAU,M.OFF); print('G-S2b M709 const fresh',(st<15).sum(),rel((st<15).sum(),(so<15).sum()),sh,rel(sh,sho))
