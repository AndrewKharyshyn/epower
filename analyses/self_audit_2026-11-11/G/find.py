import json,sys,re
S=json.load(open('summary_arrays.json',encoding='utf-8'))
pats=[float(x) for x in sys.argv[1:]]
def walk(o,p=''):
    if isinstance(o,dict):
        for k,v in o.items(): walk(v,p+'.'+k)
    elif isinstance(o,list):
        if len(o)<=40:
            for i,v in enumerate(o): walk(v,p+'[%d]'%i)
    elif isinstance(o,(int,float)) and not isinstance(o,bool):
        for x in pats:
            if abs(o-x)<=abs(x)*1e-3: print(x,p,o)
walk(S)
