import pandas as pd, numpy as np, sys, json, os
R='../../raw/'
m=pd.read_csv('../../drive_master.csv')
V='[VCM] Vehicle Speed (km/h)'; O='Швидкість автомобіля (km/h)'; S='[BMS] HV State of charge (%)'; E='Оберти двигуна (rpm)'
def tosec(t):
    p=t.str.split(':',expand=True).astype(float); s=p[0]*3600+p[1]*60+p[2]
    d=s.diff().fillna(0); wrap=(d<-43200).cumsum()*86400
    return s+wrap
def drive(f,lim):
    df=pd.read_csv(R+f,usecols=lambda c:c in ('time',V,O,S,E))
    if E not in df or S not in df: return None
    v=pd.to_numeric(df.get(V),errors='coerce') if V in df else None
    if v is None or v.notna().sum()<20:
        if O not in df: return None
        v=pd.to_numeric(df[O],errors='coerce')
    sec=tosec(df['time']); sec=np.floor(sec-sec.iloc[0]).astype(int)
    g=pd.DataFrame({'v':v,'s':pd.to_numeric(df[S],errors='coerce'),'e':pd.to_numeric(df[E],errors='coerce'),'t':sec}).groupby('t').mean()
    g=g.reindex(np.arange(g.index.min(),g.index.max()+1))
    g=(g.ffill(limit=lim) if lim>0 else g).dropna()
    # need consecutive seconds
    if len(g)<2: return None
    idx=g.index.values; on=(g.e.values>500)
    prev_ok=np.r_[False,np.diff(idx)==1]; prev_off=np.r_[False,~on[:-1]]
    r=prev_ok&prev_off
    v=g.v.values[r]; s=g.s.values[r]; k=on[r]
    b=np.clip(np.floor(s/5)*5,35,90).astype(int)
    band=np.where(v>=60,'hi',np.where(v<5,'st','x'))
    q=pd.DataFrame({'b':b,'band':band,'k':k})
    q=q[q.band!='x']
    return q.groupby(['b','band']).k.agg(['sum','count'])
def run(lim):
    rows=[]
    for f,d in zip(m.file,m.date):
        dg=''.join(c for c in f[:-4] if c.isdigit()); rf=f"{dg[:4]}-{dg[4:6]}-{dg[6:8]} {dg[8:10]}-{dg[10:12]}-{dg[12:14]}.csv"
        if not os.path.exists(R+rf): print('missing',rf,file=sys.stderr);continue
        t=drive(rf,lim)
        if t is None: continue
        t=t.reset_index(); t['day']=d; t['file']=f; rows.append(t)
    return pd.concat(rows)
if __name__=='__main__':
    for lim in (5,0,2,10):
        a=run(lim); a.to_pickle(f'tab_{lim}.pkl'); print(lim,len(a))
