import json,sys
S=json.load(open(sys.argv[1],encoding='utf-8'))
def sk(o,d,maxd,pre=''):
    if isinstance(o,dict):
        for k,v in o.items():
            if isinstance(v,(dict,list)) and d<maxd and not (isinstance(v,list) and (len(v)>6 or not v or not isinstance(v[0],(dict,list)))):
                print(pre+str(k)+':'); sk(v,d+1,maxd,pre+'  ')
            else:
                s=json.dumps(v,ensure_ascii=True); print(pre+f'{k}: {s[:int(sys.argv[4]) if len(sys.argv)>4 else 160]}')
    elif isinstance(o,list):
        for i,v in enumerate(o[:6]): print(pre+f'[{i}]'); sk(v,d+1,maxd,pre+'  ')
o=S
for p in sys.argv[2].split('.'):
    if p: o=o[int(p)] if isinstance(o,list) else o[p]
sk(o,0,int(sys.argv[3]))
