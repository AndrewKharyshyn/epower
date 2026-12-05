import time,sys
exec(open("audit/gs2_park.py",encoding="utf-8").read().split("tr=m[m.nm<=8]")[0].replace("print(len(m)","pass #"))
tr=m[m.nm<=8].reset_index(drop=True)
rows=fitdrive((d.month<=8).values); rday=np.array([d.day[i] for i,_ in rows])
days_fit=sorted(set(d.day[(d.month<=8)]))   # all May-Aug calendar days with drives
days_sc=elig_days('2026-09-01','2026-11-30')
mode=sys.argv[1]  # 'plain' or 'centered'
p0=fit_p(rows).x; q0=fitpark(tr)
t=time.time()
rng=np.random.default_rng(42); res=[]; fails=0; bound=0
B=int(sys.argv[2])
for b in range(B):
    draw=rng.choice(days_fit,len(days_fit),replace=True)
    cnt=pd.Series(draw).value_counts()
    w=np.array([cnt.get(x,0) for x in rday],float)
    wp=np.array([cnt.get(x,0) for x in tr.n_day],float)
    try:
        r=fit_p(rows,w,x0=p0); q=fitpark(tr,wp)
    except Exception as ex: fails+=1; continue
    if mode=='centered': q=q-q0+np.array([9.223,-0.248])
    if np.any(np.isclose(r.x,[0,0.05,-20,-1])|np.isclose(r.x,[0.1,20,60,2])) or np.isclose(q[0],0.5) or np.isclose(q[0],60) or np.isclose(q[1],-10) or np.isclose(q[1],15): bound+=1
    out=replay(r.x,q[0],q[1],days_sc); s=score(out,days_sc); res.append((s['D1'],s['D2']))
    if b==0: print('first draw time',time.time()-t,flush=True)
R=np.array(res); ok1=np.abs(R[:,0])<=0.15; ok2=np.abs(R[:,1])<=8
print(mode,'draws',len(R),'fails',fails,'bound',bound)
print('D1 pct',np.percentile(R[:,0],[2.5,50,97.5]),'D2 pct',np.percentile(R[:,1],[2.5,50,97.5]))
print('share D1',ok1.mean(),'D2',ok2.mean(),'both',(ok1&ok2).mean())
