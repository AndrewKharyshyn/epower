import sys; sys.argv=['x']
exec(open("audit/gs2_fit.py",encoding="utf-8").read().split("rows=mk(")[0])
import numpy as np
W=2*np.pi/24
AMP={'summer':(6.656,15.936),'autumn':(4.771,15.387)}
def seas(m): return 'summer' if 5<=m<=8 else 'autumn'
d['t0']=pd.to_datetime(d.start); d['t1']=pd.to_datetime(d.end)
d['clk0']=d.t0.dt.hour+d.t0.dt.minute/60+d.t0.dt.second/3600
d['clk1']=d.t1.dt.hour+d.t1.dt.minute/60+d.t1.dt.second/3600
def diur(clock,m,scale=1.0):
    a,h=AMP[seas(m)]; return scale*a*np.cos(W*(clock-h))
d['Abs']=[d.rs[i]-diur(d.clk0[i],d.month[i]) for i in range(len(d))]
d['Abe']=[d.re[i]-diur(d.clk1[i],d.month[i]) for i in range(len(d))]
def park_T(Tend,g,Ab0,Ab1,clock0,m,tau,off,amp_scale=1.0):
    a,h=AMP[seas(m)]; a*=amp_scale
    slope=(Ab1-Ab0)/g if g>0 else 0
    Gf=1/np.sqrt(1+(W*tau)**2); phi=np.arctan(W*tau)
    part=lambda x: Ab0+slope*x+off-slope*tau+Gf*a*np.cos(W*(clock0+x-h)-phi)
    return part(g)+(Tend-part(0))*np.exp(-g/tau)
TL=['<0','0-5','5-10','10-15','15-20','20-25','25-30','30-35','35-40','40-45','>=45']; ed=[-np.inf,0,5,10,15,20,25,30,35,40,45,np.inf]
bad_days=set(d.day[z['icov']<0.5])
def replay(p,tau,off,amp_scale=1.0,start0='obs'):
    n=len(d); Tend_prev=None; prev=None
    rec=[]
    for i in range(n):
        dd=d.day[i]
        g=d.gap_before_h[i]
        if prev is None or not np.isfinite(d.Abe[prev]) or not np.isfinite(d.Abs[i]):
            T0=d.T_start[i] if np.isfinite(d.T_start[i]) else np.nan
        else:
            T0=park_T(Tend_prev,max(g,1e-6),d.Abe[prev],d.Abs[i],d.clk1[prev],d.month[prev],tau,off,amp_scale)
        okd=(dd not in bad_days) and np.isfinite(d.rs[i]) and np.isfinite(d.re[i]) and np.isfinite(T0)
        if okd and np.isfinite(Tobs[i]).all() and z['icov'][i]>0.5:
            A=(d.rs[i]+d.re[i])/2
            s=sim(p,T0,A,d.dur_h[i],I2[i]); Te=s[K]
            ah=(z['ahc'][i]+z['ahd'][i]); b=np.digitize(s[:K],ed[1:-1])
            rec.append((i,dd,T0,Te,ah,b))
        else:
            Te=d.T_end[i] if np.isfinite(d.T_end[i]) else T0
        Tend_prev=Te; prev=i
    return rec
def score(rec,lo,hi):
    ss=0;ah=0;hot=0;obs_st=0;oah=0;ohot=0;days=set()
    for i,dd,T0,Te,a,b in rec:
        if lo<=dd<=hi:
            days.add(dd); ss+=T0<15; ah+=np.nansum(a); hot+=np.nansum(a[b>=8])
            obs_st+=d.T_start[i]<15
            oa=np.nansum([d['ahc_T_'+x][i]+d['ahd_T_'+x][i] for x in TL]); oah+=oa; ohot+=sum(d['ahc_T_'+x][i]+d['ahd_T_'+x][i] for x in TL[8:])
    return dict(days=len(days),sim_starts=int(ss),obs_starts=int(obs_st),sim_hot=hot/ah*100,obs_hot=ohot/oah*100,D1=ss/obs_st-1,D2=hot/ah*100-ohot/oah*100)
if __name__=='__main__':
    p=[0.01175,0.8376,27.65,0.1359]
    rec=replay(p,9.223,-0.248); print('claimed params',score(rec,'2026-09-01','2026-11-30'))
    rows=mk((d.month<=8).values,'raw'); p2=fit(rows,'Tstart').x
    rec=replay(p2,9.223,-0.248); print('my fit',p2,score(rec,'2026-09-01','2026-11-30'))
    for sc in (0.7,1.3): print('amp',sc,score(replay(p,9.223,-0.248,sc),'2026-09-01','2026-11-30'))
    for off in (0,0.469,1.0,2.7): print('off',off,score(replay(p,9.223,off),'2026-09-01','2026-11-30'))
