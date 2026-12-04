import pandas as pd, json
S='[BMS] HV State of charge (%)'
for f in ['raw/2026-11-28 09-55-15.csv','raw/2026-11-28 10-14-44.csv']:
    d=pd.read_csv(f,encoding='utf-8')
    print(f,'cool first/last',d['[VCM] HV Coolant Temperature (℃)'].dropna().iloc[[0,-1]].tolist())
    amb=[c for c in d.columns if 'оточ' in c]; print(' amb',[ (c,d[c].dropna().iloc[[0,-1]].tolist()) for c in amb if d[c].notna().any()])
    t=d[['time',S,'[BMS] HV Battery voltage (V)','[BMS] HV Battery Current (A)','Швидкість автомобіля (km/h)']].dropna(subset=[S])
    print(t.iloc[[0,1,2,-3,-2,-1]].to_string())
    print(' last speed rows',d['Швидкість автомобіля (km/h)'].dropna().iloc[-3:].tolist())
r=json.load(open('analyses/M827_audit_restart/pairs.json',encoding='utf-8'))
print('near>=1:',[(x['a'][-8:],x['gap_min'],x['rise'],x['soc_end'],x['soc_start']) for x in r if x['gap_min']<60 and x['rise']>=1.0])
print('odo step:',[(x['a'],round(x['tot_start']-x['tot_end'],3)) for x in r if x['gap_min']<60 and abs(x['tot_start']-x['tot_end'])>0.05])
print('SOC drops <=-3 (gap<60):',[(x['a'][-8:],x['soc_start']-x['soc_end']) for x in r if x['gap_min']<60 and x['soc_start']-x['soc_end']<=-3])
print('SOC deltas dist gap<60:',sorted(round(x['soc_start']-x['soc_end'],1) for x in r if x['gap_min']<60))
