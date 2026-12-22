# Independent raw pass (read-only on raw/). 1 Hz linear-interp grid; own integration.
import os,sys,re,json,numpy as np,pandas as pd
from multiprocessing import Pool
RAW='raw'
C={'I':'[BMS] HV Battery Current (A)','V':'[BMS] HV Battery voltage (V)','soc':'[BMS] HV State of charge (%)','spd':'[VCM] Vehicle Speed (km/h)','spd2':'Швидкість автомобіля (km/h)',
   'rpm':'Оберти двигуна (rpm)','flow':'Витрати палива (L/h)','used':'Використане паливо (L)'}
def tsec(s):
    p=s.astype(str).str.split(':',expand=True)
    t=p[0].astype(float)*3600+p[1].astype(float)*60+p[2].astype(float)
    t=t.values.copy(); d=np.diff(t,prepend=t[0]); t+=86400*np.cumsum(d<-43200); return t
def ser(df,t,c,lo=None,hi=None):
    if c not in df.columns: return None
    v=pd.to_numeric(df[c],errors='coerce').values; m=np.isfinite(v)&np.isfinite(t)
    if lo is not None: m&=v>=lo
    if hi is not None: m&=v<=hi
    if m.sum()<3: return None
    tt,vv=t[m],v[m]; o=np.argsort(tt,kind='stable'); tt,vv=tt[o],vv[o]
    k=np.concatenate([np.diff(tt)>0,[True]]); return tt[k],vv[k]
def split(p0,p1,dt):
    # exact pos/neg integrals of linear segment
    pos=np.zeros_like(p0);neg=np.zeros_like(p0)
    same=(p0*p1)>=0; a=(p0+p1)/2*dt
    pos[same]=np.maximum(a[same],0);neg[same]=np.maximum(-a[same],0)
    x=~same; f=np.abs(p0[x])/(np.abs(p0[x])+np.abs(p1[x]))
    e0=0.5*p0[x]*f*dt[x]; e1=0.5*p1[x]*(1-f)*dt[x]
    pos[x]=np.maximum(e0,0)+np.maximum(e1,0); neg[x]=np.maximum(-e0,0)+np.maximum(-e1,0)
    return pos,neg
def one(args):
    fn,key,ioff=args; r={'file':key}
    try:
        df=pd.read_csv(os.path.join(RAW,fn),usecols=lambda c:c=='time' or c in C.values(),low_memory=False)
        t=tsec(df['time']); I=ser(df,t,C['I'],-900,900); V=ser(df,t,C['V'],200,450)
        if I is None or V is None: return r
        # (a) native I base, V linearly interpolated (not nearest), gaps >5 s DROPPED
        ti,iv=I; vi=np.interp(ti,V[0],V[1]); 
        # V staleness: distance to nearest V sample
        j=np.searchsorted(V[0],ti).clip(1,len(V[0])-1); vgap=np.minimum(np.abs(ti-V[0][j-1]),np.abs(V[0][j]-ti))
        ok=vgap<=1.5
        P=-iv*vi/1000.0; dt=np.diff(ti); g=(dt<=5)&ok[1:]&ok[:-1]
        pos,neg=split(P[:-1],P[1:],dt/3600)
        r['dis_drop']=pos[g].sum(); r['chg_drop']=neg[g].sum()
        tk=ti[ok]; Pk=P[ok]; dk=np.clip(np.diff(tk),0,5)/3600; pc,nc=split(Pk[:-1],Pk[1:],dk); r['dis_cap']=pc.sum(); r['chg_cap']=nc.sum()
        r['gap_s']=float(np.diff(tk)[np.diff(tk)>5].sum()); r['span_s']=float(tk[-1]-tk[0]) if len(tk)>1 else 0
        # rectangle (left) rule for step-error
        r['dis_rect']=float((np.maximum(Pk[:-1],0)*dk).sum()); r['chg_rect']=float((np.maximum(-Pk[:-1],0)*dk).sum())
        ia=-iv; da=np.diff(ti); ga=da<=5
        r['ah_net_dis']=float(((ia[:-1]+ia[1:])/2*da)[ga].sum()/3600); r['ah_gross']=float((np.abs((ia[:-1]+ia[1:])/2)*da)[ga].sum()/3600)
        S=ser(df,t,C['soc'],0,100)
        if S is not None: r['soc0']=S[1][0]; r['soc1']=S[1][-1]; r['soc_t0']=S[0][0]; r['soc_t1']=S[0][-1]
        # 1 Hz grid
        sp=ser(df,t,C['spd'],0,260)
        if sp is None or len(sp[0])<20: sp=ser(df,t,C['spd2'],0,260)
        rp=ser(df,t,C['rpm'],0,None)
        t0,t1=ti[0],ti[-1]; G=np.arange(np.ceil(t0),np.floor(t1)+1.0)
        def gi(s,maxgap=5.0):
            v=np.interp(G,s[0],s[1]); j=np.searchsorted(s[0],G).clip(1,len(s[0])-1); gap=s[0][j]-s[0][j-1]
            v[(gap>maxgap)|(G<s[0][0])|(G>s[0][-1])]=np.nan; return v
        Ig=gi(I); Vg=gi(V); Pb=-(Ig)*Vg/1000.0   # discharge +, no offset
        if sp is not None:
            vg=gi(sp); r['km_speed']=float(np.nansum(vg)/3600)
            if rp is not None:
                rg=gi(rp); off=(rg<=300)
                v0,v1=vg[:-1],vg[1:]; m=off[:-1]&off[1:]&(v1<v0)&np.isfinite(Pb[:-1])&np.isfinite(Pb[1:])&(v0>=10)
                ps,ns=split(Pb[:-1],Pb[1:],np.full(len(v0),1/3600.0))
                r['rg_dv2']=float((v0[m]**2-v1[m]**2).sum()); r['rg_chg']=float(ns[m].sum()); r['rg_n']=int(m.sum())
                r['eng_on_s']=float(np.nansum(rg>400)); r['rpm_valid_s']=float(np.isfinite(rg).sum())
        fl=ser(df,t,C['flow'],0,200)
        if fl is not None and rp is not None and len(fl[0])>=10:
            fg=gi(fl); rg=gi(rp); on=(rg>400)&(fg>0)&np.isfinite(fg)
            r['fuel_L']=float(np.nansum(np.where(on,fg,0))/3600); r['fuel_L_all']=float(np.nansum(fg)/3600)
            u=ser(df,t,C['used'],0,None)
            if u is not None: r['fuel_used']=float(u[1][-1]-u[1][0])
            Pbo=np.nan_to_num(-(Ig+ (ioff if np.isfinite(ioff) else 0)*0)*Vg/1000.0 - (ioff if np.isfinite(ioff) else 0)*Vg/1000.0)
            for b in (230,250,270):
                Pgen=np.where(on,fg*751.0/b,0.0)*0.95*0.975
                for pa in (0.5,1.2):
                    Pt=Pgen+Pbo-pa; tp=np.maximum(Pt,0)
                    r[f'trac_{b}_{pa}']=float(tp.sum()/3600); r[f'g2t_{b}_{pa}']=float(np.minimum(Pgen,tp).sum()/3600)
            r['gen_250']=float((np.where(on,fg*751.0/250,0.0)*0.95*0.975).sum()/3600)
            r['grid_s']=len(G)
    except Exception as e:
        r['err']=repr(e)[:200]
    return r
if __name__=='__main__':
    dm=pd.read_csv('drive_master.csv',usecols=['file','I_offset_A_applied'])
    dig={re.sub(r'\D','',f):f for f in os.listdir(RAW) if f.endswith('.csv') and not f.startswith('e4')}
    jobs=[]
    for f,o in zip(dm.file,dm.I_offset_A_applied):
        k=re.sub(r'\D','',f)
        if k in dig: jobs.append((dig[k],f,o))
    print(len(jobs),'of',len(dm))
    with Pool(8) as p: res=p.map(one,jobs,chunksize=8)
    pd.DataFrame(res).to_csv('analyses/self_audit_2026-11-11/A/a3_rawpass.csv',index=False)
