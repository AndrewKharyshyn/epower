import sys; sys.path.insert(0,'analyses/M862_audit2')
from events import *
ev=[];drv=[]
for fn,e,date in zip(dm.file,dm.ens_outlier_v2,dm.date):
    if e==True: continue
    D=process(fn)
    on=onsets_thr(D['rpm'],400.0)
    # gate interval
    ints=[]
    for i in on:
        g=int(D['t0']*1000)+i*1000; ms=D['ms']
        a=np.searchsorted(ms,g-5000,side='left'); b=np.searchsorted(ms,g+5000,side='right')
        w=ms[a:b]
        if len(w)>1: ints+=list(np.diff(w)/1000.0)
    gi=float(np.median(ints)) if ints else np.nan
    drv.append(dict(file=fn,date=date,nOn=len(on),gateInt=gi))
    revep=rev.get(sha.get(fn),[])
    for i in on:
        N=native(D,i); N2=native(D,i,pre_from_grid=True)
        load3=D['load'][i:i+3]
        motored=bool(np.all(~np.isnan(load3)) and len(load3)>0 and np.nanmean(load3)<12) if True else False
        motored_any=bool(np.any(load3<12))
        rv=any(a<=i<=b for a,b in revep)
        # acceleration within +-3
        spd=D['spd']; acc={}
        def hd(w,thr=1.0,pre=False):
            rng=range(i-w,(i if pre else i+w)+1)
            for t in rng:
                if t-1<0 or t+1>=len(spd) or np.isnan(spd[t-1]) or np.isnan(spd[t+1]) or np.isnan(spd[t]): continue
                if (spd[t+1]-spd[t-1])/2/3.6>=thr and spd[t]>=5: return True
            return False
        ev.append(dict(file=fn,date=date,off=i,rev=rv,motored=motored,motoredAny=motored_any,keyon=i>=60,
            spd=D['spd'][i],soc=D['soc'][i],cool=D['cool'][i],hd10=hd(3,1.0),hd07=hd(3,.7),hd15=hd(3,1.5),hd2=hd(2),hd5=hd(5),hdpre=hd(3,1.0,True),
            status=N['status'],gstatus=N2['status'],**{k:N.get(k) for k in ('r1','dr','dt','r2','resolved','plat','preAbove')}))
pd.DataFrame(ev).to_csv('analyses/M862_audit2/events.csv',index=False,encoding='utf-8')
pd.DataFrame(drv).to_csv('analyses/M862_audit2/drives.csv',index=False,encoding='utf-8')
print(len(ev),len(drv))
