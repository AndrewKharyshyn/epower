import sys,json; sys.path.insert(0,'analyses/M799_audit')
from fit import *
out={}
for conv in ['reg','alt']:
    P,F=pairs(conv); pred,sk=cv(F)
    for nm,mask in [('pooled',np.ones(len(F),bool)),('gapLt1h',F.gap.values<1),('gapGe1h',F.gap.values>=1)]:
        r=cell(F,pred,mask); r['skipped']=sk
        ci=r['ci']; r['S1']='established' if ci[0][0]>0 else 'not established'
        r['S3']='worse than gap bins' if ci[6][1]<0 else 'not shown worse'
        r['S2']='established' if ci[3][0]>0 else 'not established'
        out[f'{conv}|{nm}']=r; print(conv,nm,json.dumps(r))
json.dump(out,open('analyses/M799_audit/mine_cv.json','w',encoding='utf-8'),indent=1)
