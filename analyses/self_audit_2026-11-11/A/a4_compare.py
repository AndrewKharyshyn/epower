import json,numpy as np,pandas as pd
A='analyses/self_audit_2026-11-11/A/'
r=pd.read_csv(A+'a3_rawpass.csv'); d=pd.read_csv('drive_master.csv'); S=json.load(open('summary_arrays.json',encoding='utf-8'))
x=d.merge(r,on='file'); x['date']=pd.to_datetime(x.date); out={}
if 'err' in x: out['errs']=x.err.dropna().tolist()[:5]
def boot(df,f,n=2000,seed=11):
    rng=np.random.default_rng(seed); days=df.date.values; ud=np.unique(days); idx={u:np.where(days==u)[0] for u in ud}; v=[]
    for _ in range(n):
        ii=np.concatenate([idx[u] for u in rng.choice(ud,len(ud))]); v.append(f(df.iloc[ii]))
    return [round(float(q),4) for q in np.nanpercentile(v,[2.5,97.5])]
e=x.dropna(subset=['gross_throughput_kwh','dis_drop'])
out['energy']={'n':len(e),'master_dis':round(e.gross_discharge_kwh.sum(),2),'master_chg':round(e.gross_charge_kwh.sum(),2),
 'own_drop':[round(e.dis_drop.sum(),2),round(e.chg_drop.sum(),2)],'own_cap':[round(e.dis_cap.sum(),2),round(e.chg_cap.sum(),2)],'own_rect':[round(e.dis_rect.sum(),2),round(e.chg_rect.sum(),2)],
 'thr_pct_drop':round(100*((e.dis_drop+e.chg_drop).sum()/e.gross_throughput_kwh.sum()-1),3),'thr_pct_cap':round(100*((e.dis_cap+e.chg_cap).sum()/e.gross_throughput_kwh.sum()-1),3),
 'thr_pct_rect':round(100*((e.dis_rect+e.chg_rect).sum()/e.gross_throughput_kwh.sum()-1),3),
 'net_master':round(e.net_draw_kwh.sum(),2),'net_drop':round((e.dis_drop-e.chg_drop).sum(),2),'net_cap':round((e.dis_cap-e.chg_cap).sum(),2),
 'gap_share':round(e.gap_s.sum()/e.span_s.sum(),4),'published_MC_p2.5_97.5':[S['energyUncertaintyMC']['grossThroughputMC']['throughputKwh'][k] for k in('p2_5','p97_5')]}
pd_=(100*((e.dis_cap+e.chg_cap)/e.gross_throughput_kwh-1)).abs()
out['energy']['perdrive_abs_pct_cap']={'median':round(pd_.median(),3),'p95':round(pd_.quantile(.95),3),'max':round(pd_.max(),2),'worst':e.loc[pd_.idxmax(),'file']}
out['gtc']={'own_ah_gross/5':round(e.ah_gross.sum()/5,1),'pub':S['meta']['gtcSum'],'own_kwh/2.1':round((e.dis_cap+e.chg_cap).sum()/2.1,1)}
k=x.dropna(subset=['km_speed']); out['distance']={'n':len(k),'own_speed_int':round(k.km_speed.sum(),1),'master':round(k.distance_km.sum(),1),'pct':round(100*(k.km_speed.sum()/k.distance_km.sum()-1),2),'src':x.distance_source.value_counts().to_dict()}
# capacity whole-drive: Ah per 100 SoC
c=x[~x.ens_outlier_v2.astype(str).str.lower().isin(['true','1','1.0'])].dropna(subset=['ah_net_dis','soc0','soc1']).copy()
c['dsoc']=c.soc1-c.soc0; c['ah_chg']=-c.ah_net_dis; c['h']=(c.soc_t1-c.soc_t0)/3600
def capfit(df):
    X=np.column_stack([df.dsoc/100,df.h]); b=np.linalg.lstsq(X,df.ah_chg,rcond=None)[0]; return b[0]
def capfit_rev(df):
    X=np.column_stack([df.ah_chg,df.h]); b=np.linalg.lstsq(X,df.dsoc/100,rcond=None)[0]; return 1/b[0]
big=c[c.dsoc.abs()>=5]
out['capacity']={'n':len(c),'own_wholeDrive_ah100':round(capfit(c),3),'ci':boot(c,capfit),'own_reverse':round(capfit_rev(c),3),'own_absdsoc>=5':[len(big),round(capfit(big),3)],
  'own_offset_A':round(float(np.linalg.lstsq(np.column_stack([c.dsoc/100,c.h]),c.ah_chg,rcond=None)[0][1]),4),
  'pub_point':S['capacityBasis']['ahPer100']['point'],'pub_ci':S['capacityBasis']['ahPer100']['bootstrapCI95'],'pub_whole_drive':S['capacityBasis']['ahPer100']['methodRangeEntries']['whole_drive'],'pub_range':S['capacityBasis']['ahPer100']['methodRange']}
# regen
g=x.dropna(subset=['rg_dv2']).copy(); g=g[g.rg_dv2>0]; g['mass']=np.where(g.drive_type.isin(['highway','mixed_highway']),2000,1890)
KF=0.5/3.6**2/3.6e6; g['ke']=KF*g.mass*g.rg_dv2
f=lambda df:100*df.rg_chg.sum()/df.ke.sum()
out['regen']={}
for nm,sub in [('fast',g[g.ev_rpm_dt_med_s<1.0]),('slow',g[g.ev_rpm_dt_med_s>=1.0])]:
    pub=S['regenDisplayV2']['cohorts']['all']['strata'][nm]['totals']
    out['regen'][nm]={'own_eff':round(f(sub),2),'own_ci':boot(sub,f),'n_drives':len(sub),'days':sub.date.nunique(),'ke_kwh':round(sub.ke.sum(),1),'pub_eff':pub['eff'],'pub_ci':pub['ci95'],'pub_drives':pub['drives'],'pub_ke':pub['keKwh']}
# GTR
fr=pd.read_csv('fuel_recon_master.csv'); q=x[x.file.isin(fr.file)].dropna(subset=['trac_250_0.5']).copy(); 
gt={'n_pub':len(fr),'n_own':len(q),'pub_fgen':S['generatorTractionRecon']['gtrClosure']['fGen']}
w=fr.distance_km
gt['recheck_from_fuel_recon_master']={'fgen':round((fr.gen_to_traction_kWh_100*w).sum()/(fr.traction_gross_kWh_100*w).sum(),4),'gen100':round((fr.generator_kWh_100*w).sum()/w.sum(),2),'trac100':round((fr.traction_gross_kWh_100*w).sum()/w.sum(),2),'fuelL100':round((fr.fuel_L_per_100km*w).sum()/w.sum(),3),'km':round(w.sum(),1),
   'mean_of_drive_fgen':round(fr.f_gen.mean(),4),'median_drive_fgen':round(fr.f_gen.median(),4)}
for b in (230,250,270):
    for pa in (0.5,1.2):
        ff=lambda df,b=b,pa=pa: df[f'g2t_{b}_{pa}'].sum()/df[f'trac_{b}_{pa}'].sum()
        gt[f'own_fgen_bsfc{b}_paux{pa}']=[round(ff(q),4)]+(boot(q,ff,1000) if (b,pa)==(250,0.5) else [])
gt['own_fuelL100']=round(100*q.fuel_L.sum()/q.distance_km.sum(),3); gt['own_fuelL100_counter']=round(100*q.fuel_used.sum()/q.loc[q.fuel_used.notna(),'distance_km'].sum(),3)
gt['own_gen100_b250']=round(100*q.gen_250.sum()/q.distance_km.sum(),2); gt['own_trac100_b250_p0.5']=round(100*q['trac_250_0.5'].sum()/q.distance_km.sum(),2)
gt['fuel_subset_bias']={'fuel_km_share':round(q.distance_km.sum()/x.distance_km.sum(),3),'type_mix_fuel':q.drive_type.value_counts(normalize=True).round(3).to_dict(),'type_mix_all_km':(x.groupby('drive_type').distance_km.sum()/x.distance_km.sum()).round(3).to_dict(),'type_mix_fuel_km':(q.groupby('drive_type').distance_km.sum()/q.distance_km.sum()).round(3).to_dict(),'fuel_dates':[str(q.date.min())[:10],str(q.date.max())[:10]]}
out['gtr']=gt
eo=x.dropna(subset=['eng_on_s']); out['engineOn']={'own_h':round(eo.eng_on_s.sum()/3600,1),'own_share_valid':round(eo.eng_on_s.sum()/eo.rpm_valid_s.sum(),4),'pub_h':S['meta']['engineOnHours'],'master_gate300_share':round((eo.engine_on_pct/100*eo.duration_s).sum()/eo.duration_s.sum(),4)}
json.dump(out,open(A+'a4_compare.json','w', encoding="utf-8"),indent=1,default=str); print(json.dumps(out,default=str))
