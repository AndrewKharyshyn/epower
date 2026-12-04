import pickle, numpy as np, pandas as pd, sys
from scipy.optimize import least_squares
R="C:/Users/AndriiKharyshyn/Downloads/X-Trail Investigation/Repo/xtrail-repo/"
fr=pickle.load(open('frame.pkl','rb'))
m=pd.read_csv(R+'drive_master.csv',encoding='utf-8',usecols=['file','time_start','date'])
tsd=dict(zip(m.file,m.time_start))
def hms(s):
    h,mi,se=s.split(':'); return int(h)*3600+int(mi)*60+float(se)
D=[]
for d in fr:
    if d['clean']!=False: continue
    t=d['t']; I=np.nan_to_num(d['I']); Tm=d['Tm']
    n=int(t[-1]//10)+1
    b=np.minimum((t//10).astype(int),n-1)
    cnt=np.bincount(b,minlength=n).astype(float)
    # time-weighted via hold: simple mean per bin w/ ffill for empty bins
    sI=np.bincount(b,I,minlength=n); sI2=np.bincount(b,I*I,minlength=n); sA=np.bincount(b,np.abs(I),minlength=n)
    Tv=np.where(np.isnan(Tm),0,Tm); sT=np.bincount(b,Tv,minlength=n); sTn=np.bincount(b,(~np.isnan(Tm)).astype(float),minlength=n)
    with np.errstate(all='ignore'):
        I2=sI2/cnt; A=sA/cnt; To=sT/sTn
    I2=pd.Series(I2).ffill().fillna(0).values; A=pd.Series(A).ffill().fillna(0).values
    To=pd.Series(To).ffill().values
    day=pd.Timestamp(d['date']); t0=(day-pd.Timestamp('2026-01-01')).days*86400+hms(tsd[d['file']])
    D.append(dict(file=d['file'],date=d['date'],t0=t0,dur=n*10.0,I2=I2,Ah=A*10/3600,To=To,amb=d['amb']))
D.sort(key=lambda x:x['t0'])
print(len(D),sum(len(x['I2']) for x in D))
pickle.dump(D,open('slices.pkl','wb'))
