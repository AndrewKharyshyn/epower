exec(open("audit/gs2_rev2.py",encoding="utf-8").read().split("if __name__")[0])
pr=pd.read_csv("analyses/M709/restart_pairs.csv",encoding="utf-8")
pr['pk']=pr.p_key.astype(str); pr['nk']=pr.n_key.astype(str)
ix={k:i for i,k in enumerate(d.k)}
m=pr[(pr.elig==True)&(pr.flagged==False)].copy()
m['ip']=m.pk.map(ix); m['inx']=m.nk.map(ix)
m=m.dropna(subset=['ip','inx']); m['ip']=m.ip.astype(int); m['inx']=m.inx.astype(int)
m=m[np.isfinite(d.T_end.values[m.ip])&np.isfinite(d.T_start.values[m.inx])&np.isfinite(d.Abe.values[m.ip])&np.isfinite(d.Abs.values[m.inx])]
m['nm']=pd.to_datetime(m.n_day).dt.month
print(len(m),(m.nm<=8).sum(), m.n_day[m.nm<=8].nunique())
def predict(tau,off,rows):
    ip=rows.ip.values; inx=rows.inx.values; g=rows.gap_h.values
    out=[]
    for a,b,gg in zip(ip,inx,g):
        out.append(park_T(d.T_end[a],max(gg,1e-6),d.Abe[a],d.Abs[b],d.h1[a],d.month[a],tau,off))
    return np.array(out)
def fitpark(rows,w=None):
    y=d.T_start.values[rows.inx.values]; w=np.ones(len(rows)) if w is None else w
    f=lambda q: np.sqrt(w)*(predict(q[0],q[1],rows)-y)
    return least_squares(f,[9,0.5],bounds=([0.5,-10],[60,15])).x
tr=m[m.nm<=8]; print('May-Aug park fit',fitpark(tr),'claim 9.223 -0.248', len(tr))
tra=m; print('full',fitpark(tra),'(9.105,0.469 earlier corpus)')
e=pd.read_csv("analyses/M709/restart_endpoints.csv",encoding="utf-8"); e['k']=e.key.astype(str)
print([c for c in e.columns if 'e' in c][:0])
ee=e.set_index('k')
for tcol_s,tcol_e in (('T_start','T_end'),):
    pass
# variants of observed endpoints
def build(sc,ec,rows):
    ys=[];Te=[]
    for a,b in zip(rows.pk,rows.nk):
        ys.append(ee.loc[b,sc] if b in ee.index else np.nan); Te.append(ee.loc[a,ec] if a in ee.index else np.nan)
    return np.array(ys),np.array(Te)
for sc,ec in (('T1_s','T1_e'),('Tcool_s','Tcool_e'),('T2_s','T2_e'),('T3_s','T3_e'),('T4_s','T4_e')):
    ys,Te=build(sc,ec,tr); ok=np.isfinite(ys)&np.isfinite(Te)
    r=tr[ok]; ysr=ys[ok]; Ter=Te[ok]
    def f(q):
        return np.array([park_T(t,max(g,1e-6),d.Abe[a],d.Abs[b],d.h1[a],d.month[a],q[0],q[1]) for t,g,a,b in zip(Ter,r.gap_h,r.ip,r.inx)])-ysr
    x=least_squares(f,[9,0.5],bounds=([0.5,-10],[60,15])).x; print(sc,ec,ok.sum(),x)
ys=d.T_start.values[tr.inx]; 
for loss in ('soft_l1',):
    x=least_squares(lambda q:predict(q[0],q[1],tr)-ys,[9,0.5],bounds=([0.5,-10],[60,15]),loss=loss,f_scale=1.5).x; print(loss,x)
