import sys,json; sys.path.insert(0,'analyses/M799_audit')
import fit
from fit import *
def cv_lodo(F):
    days=sorted(F.day.unique()); n=len(F); x=F.gap.values;y=F.y.values;bi=bidx(x)
    pred={m:np.full(n,np.nan) for m in ['M','B0','B1m','B1a','B2m','B2a']}
    for dd in days:
        te=(F.day==dd).values;tr=~te
        if tr.sum()<8 or len(np.unique(x[tr]))<3: continue
        sl=sen(x[tr],y[tr]);pred['M'][te]=sl*x[te];pred['B0'][te]=0
        m1=np.median(y[tr]);a1=y[tr].mean();pred['B1m'][te]=m1;pred['B1a'][te]=a1
        for t in np.where(te)[0]:
            mk=tr&(bi==bi[t]); pred['B2m'][t]=np.median(y[mk]) if mk.sum()>=5 else m1; pred['B2a'][t]=y[mk].mean() if mk.sum()>=5 else a1
    return pred
for conv in ['reg','alt']:
    P,F=pairs(conv);pred=cv_lodo(F);x=F.gap.values
    for cn,mask in [('pooled',np.ones(len(F),bool)),('gapLt1h',x<1)]:
        r=cell(F,pred,mask); ci=r['ci']
        print(conv,cn,'S1 lo',round(ci[0][0],4),'S2 lo',round(ci[3][0],4),'S3 hi',round(ci[6][1],4),'| S2',('est' if ci[3][0]>0 else 'not est'),'S3',('worse' if ci[6][1]<0 else 'not shown'),'pts',r['point']['B1'][0],r['point']['B2'][0])
