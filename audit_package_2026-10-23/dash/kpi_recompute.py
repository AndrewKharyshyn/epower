"""DB audit 2026-10-23: independent recomputation of headline dashboard KPIs from drive_master.csv /
seasonal_drive_master.csv (pandas only, no project code) and comparison with (a) the payload value in
summary_arrays.json and (b) the rendered text in tabtext/ (dump_tabs.js output) of the isolated copy.
Run with cwd = isolated work copy:  python -I <path>/kpi_recompute.py <out.json>
"""
import json, sys, os, re, glob
import pandas as pd

OUT = sys.argv[1]
dm = pd.read_csv('drive_master.csv', low_memory=False)
sd = pd.read_csv('seasonal_drive_master.csv', low_memory=False)
A = json.load(open('summary_arrays.json', encoding='utf-8'))
m = A['meta']
T = {os.path.basename(f)[:-4]: open(f, encoding='utf-8').read() for f in glob.glob('tabtext/*.txt')}

def rendered(s, tabs=None):
    hits = [k for k, v in T.items() if s in v and (tabs is None or any(k.startswith(t) for t in tabs))]
    return hits

rows = []
def add(name, indep, payload, fmt, tabs, unit='', note=''):
    disp = fmt(indep) if indep is not None else None
    hits = rendered(disp, tabs) if disp else []
    agree = None
    if indep is not None and payload is not None:
        try:
            agree = abs(float(indep) - float(payload)) <= max(1e-9, 0.051 * (1 if abs(float(payload)) < 1000 else 1))
        except Exception:
            agree = str(indep) == str(payload)
    rows.append(dict(kpi=name, independent=indep, payload=payload, displayString=disp, renderedIn=hits[:6],
                     nRenderedFiles=len(hits), payloadAgrees=agree, unit=unit, note=note))

dm['date'] = pd.to_datetime(dm['date'])
add('totalDrives', int(len(dm)), m['totalDrives'], lambda v: f'{v}', ['overview'], 'drives')
add('totalKm (Kpi, 0 dp)', round(dm.distance_km.sum(), 1), m['totalKm'], lambda v: f'{v:.0f}', ['overview'], 'km')
add('totalKm (1 dp)', round(dm.distance_km.sum(), 1), m['totalKm'], lambda v: f'{v:.1f}', ['overview'], 'km')
add('totalHours', round(dm.duration_s.sum() / 3600, 1), m['totalHours'], lambda v: f'{v:.1f}', ['overview'], 'h')
st_h = (dm.duration_s * dm.stationary_pct / 100).sum() / 3600
add('stationaryHours', round(st_h, 1), m['stationaryHours'], lambda v: f'{v}h stationary', ['overview'], 'h', 'duration_s*stationary_pct')
add('movingHours', round(dm.duration_s.sum() / 3600 - st_h, 1), m['movingHours'], lambda v: f'{v}h moving', ['overview'], 'h')
add('loggedDates', int(dm.date.dt.date.nunique()), m['loggedDates'], lambda v: f'{v} logged dates', ['overview'], 'days')
add('gtcSum', round(dm.gtc.sum(), 1), m['gtcSum'], lambda v: f'{v}', None, 'GTC')
add('fceSum', round(dm.fce.sum(), 1), m['fceSum'], lambda v: f'{v}', None, 'FCE')
add('rfEfcSum', round(dm.rf_efc.sum(), 1), m['rfEfcSum'], lambda v: f'{v}', None, 'RF-EFC')
add('grossThroughputKwh', round(dm.gross_throughput_kwh.sum(), 1), m['grossThroughputKwh'], lambda v: f'{v:,.1f}', None, 'kWh')
add('peakDischargeA', round(dm.peak_I_discharge.abs().max(), 1), m['peakDischargeA'], lambda v: f'{v}', None, 'A')
add('peakChargeA', round(dm.peak_I_charge.abs().max(), 1), m['peakChargeA'], lambda v: f'{v}', None, 'A')
add('tPeakC (T1_peak max)', float(dm.T1_peak.max()), m['tPeakC'], lambda v: f'{v:.0f}', None, 'C')
add('engineOnHours', round((dm.duration_s * dm.engine_on_pct / 100).sum() / 3600, 1), m['engineOnHours'], lambda v: f'{v}', None, 'h')
add('engineHoursPer10k', round((dm.duration_s * dm.engine_on_pct / 100).sum() / 3600 / dm.distance_km.sum() * 10000, 2), m['engineHoursPer10k'], lambda v: f'{v}', None, 'h/10k km')
add('longDrivesN (>60 min)', int((dm.duration_s > 3600).sum()), m['longDrivesN'], lambda v: f'{v}', None, 'drives')
add('exclInvalid (ens_invalid)', int(dm.ens_invalid.astype(str).str.lower().isin(['true', '1', '1.0']).sum()), m['exclInvalid'], lambda v: f'{v}', None, 'drives')
add('exclExtreme (ens_extreme)', int(dm.ens_extreme.astype(str).str.lower().isin(['true', '1', '1.0']).sum()), m['exclExtreme'], lambda v: f'{v}', None, 'drives')
add('ens_outlier_v2 count', int(dm.ens_outlier_v2.astype(str).str.lower().isin(['true', '1', '1.0']).sum()), m['exclTotal'], lambda v: f'{v}', None, 'drives', 'canonical exclusion')
add('logged share of odometer %', round(dm.distance_km.sum() / m['odometer'] * 100, 1), round(m['totalKm'] / m['odometer'] * 100, 1), lambda v: f'{v:.1f}', ['overview'], '%', 'odometer external')
add('dateRange first', str(dm.date.min().date()), A['cohortMeta']['all']['dateFrom'], lambda v: v, None)
add('dateRange last', str(dm.date.max().date()), A['cohortMeta']['all']['dateTo'], lambda v: v, None)
# cohorts
for c in ['warm', 'shoulder', 'cold']:
    sub = sd[sd.thermal_regime == c]
    cm = A['cohortMeta'][c]
    add(f'cohort {c} n', int(len(sub)), cm['n'], lambda v: f'{v}', None, 'drives')
    add(f'cohort {c} km', round(sub.distance_km.sum(), 1), cm['km'], lambda v: f'{v:,.1f}', None, 'km')
    add(f'cohort {c} days', int(pd.to_datetime(sub.date).dt.date.nunique()), cm['nDaysObserved'], lambda v: f'{v}', None, 'days')
    add(f'cohort {c} dateFrom', str(pd.to_datetime(sub.date).min().date()), cm['dateFrom'], lambda v: v, None)
    add(f'cohort {c} dateTo', str(pd.to_datetime(sub.date).max().date()), cm['dateTo'], lambda v: v, None)
    # threshold check on physical regime
    amb = sub.ambient_time_mean_c
    rows.append(dict(kpi=f'cohort {c} ambient_time_mean range', independent=[round(amb.min(), 2), round(amb.max(), 2)], payload=A['seasonalCharts']['_meta']['thresholds'][c],
                     note=f"overrides in cohort: {int(sub.thermal_regime_override.notna().sum()) if 'thermal_regime_override' in sub else 'n/a'}"))
# drive type mix
mix = dm.drive_type.value_counts().to_dict()
rows.append(dict(kpi='drive_type counts', independent=mix, payload=None))
# session groups ledger vs master
C = json.load(open('summary_config.json', encoding='utf-8'))
sg = C['sessionGroups']
rows.append(dict(kpi='sessionGroups sums', independent=dict(drives=int(len(dm)), km=round(dm.distance_km.sum(), 1)),
                 payload=dict(drives=sum(g['drives'] for g in sg), km=round(sum(g['km'] for g in sg), 1), maxGroupKm=max(g['km'] for g in sg), barScaleKm=1100)))
# energy rates: canonical-clean eligible
json.dump(rows, open(OUT, 'w', encoding='utf-8'), indent=1, default=str)
bad = [r for r in rows if r.get('payloadAgrees') is False]
print('rows', len(rows), 'payload disagreements', len(bad))
for r in rows:
    print(r['kpi'], '| indep', r['independent'], '| payload', r['payload'], '| agree', r.get('payloadAgrees'), '| rendered', r.get('nRenderedFiles'))
