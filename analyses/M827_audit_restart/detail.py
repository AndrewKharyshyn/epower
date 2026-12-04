import pandas as pd, json
S='[BMS] HV State of charge (%)'
for f in ['raw/2026-11-28 09-55-15.csv','raw/2026-11-28 10-14-44.csv']:
    d=pd.read_csv(f,encoding='utf-8'); print(f,len(d),d['time'].iloc[0],d['time'].iloc[-1])
    s=d[S].dropna(); print(' SOC n',len(s),'first',s.iloc[:4].tolist(),'last',s.iloc[-6:].tolist(), 'min/max',s.min(),s.max())
    v=d['Швидкість автомобіля (km/h)'].dropna(); print(' speed max',v.max(),'sum km approx', (v*0.0).sum())
    print(' tot', d['Пройдений шлях(загальний) (km)'].dropna().iloc[[0,-1]].tolist(), 'trip',d['Пройдений шлях (km)'].dropna().iloc[[0,-1]].tolist())
    print(' volt', d['[BMS] HV Battery voltage (V)'].dropna().iloc[[0,-1]].tolist(),'cur first/last',d['[BMS] HV Battery Current (A)'].dropna().iloc[[0,-1]].tolist())
    print(' cool first/last',d['[VCM] HV Coolant Temperature (℃)'].dropna().iloc[[0,-1]].tolist(), 'ambient',d['Температура оточуючого повітря (℃)'].dropna().iloc[[0,-1]].tolist())
    print(' probes counts',[int(d[f'[BMS] HV Battery Temperature Sensor {i} (℃)'].notna().sum()) for i in range(1,5)])
r=json.load(open('analyses/M827_audit_restart/pairs.json',encoding='utf-8'))
print('near:',[(x['a'][-8:],x['gap_min'],x['rise'],x['soc_end'],x['soc_start']) for x in r if x['gap_min']<60 and x['rise']>=1.0])
print('SOC jumps start-end <-2 or >0 at gap<60:',sum(1 for x in r if x['gap_min']<60 and x['soc_start']-x['soc_end']<=-2), 'of', sum(1 for x in r if x['gap_min']<60))
print('odo step nonzero:',[(x['a'],x['tot_start']-x['tot_end']) for x in r if x['gap_min']<60 and abs(x['tot_start']-x['tot_end'])>0.05])
