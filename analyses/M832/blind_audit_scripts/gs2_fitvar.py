exec(open("audit/gs2_fit.py",encoding="utf-8").read().split("rows=mk(")[0])
rows=mk((d.month<=8).values,'raw')
def run(mode,Tinit,Aform):
    def res(p):
        r=[]
        for i,A in rows:
            T0=d.T_start[i] if Tinit=='Ts' else Tobs[i][0]
            s=sim(p,T0,A,d.dur_h[i],I2[i])
            if mode=='pre': pr=s[:K]
            elif mode=='post': pr=s[1:K+1]
            else: pr=(s[:K]+s[1:K+1])/2
            r.append((pr-Tobs[i])/np.sqrt(K)); r.append([s[K]-d.T_end[i]])
        return np.concatenate(r)
    return least_squares(res,[0.002,1,25,0.3],loss='soft_l1',f_scale=1.5,bounds=([0,0.05,-20,-1],[0.1,20,60,2])).x
for m in ('pre','post','mid'):
    for ti in ('Ts','To'):
        print(m,ti,np.round(run(m,ti,'raw'),5))
print('claim 0.01175 0.8376 27.65 0.1359')
