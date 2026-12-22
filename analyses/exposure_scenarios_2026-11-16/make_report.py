"""Builds report.md and the SVG figures from the result JSON files (every number in the report is read from a file a script wrote)."""
import os, json, numpy as np, pandas as pd
from common import *

L = lambda n: json.load(open(os.path.join(OUT, n), encoding='utf-8'))
DS = L('descriptives.json'); TP = L('thermal_params.json'); SC = L('scenario_results.json'); SE_ = L('sensitivity.json'); PV = L('predictive.json'); VA = L('validation.json'); OD = L('odo_check.json'); IR = L('integration_rule.json')
SA = json.load(open(os.path.join(REPO, 'summary_arrays.json'), encoding='utf-8'))
H, C, W, Y, F = DS['hot'], DS['cold'], DS['gapsWarmCool'], DS['dynamics'], DS['extraFactors']
COL = ['#2a78b5', '#e07b39', '#3a9a5c', '#b0457b', '#7a6fc0', '#888888']


def e(o, n=3, pct=False, dn=False):
    """est [lo, hi] from a bootstrap dict."""
    if o is None or o.get('est') is None:
        return 'n/a'
    k = 100 if pct else 1
    f = lambda v: f'{v * k:.{n}f}'
    s = f"{f(o['est'])} [{f(o['lo'])}, {f(o['hi'])}]" + (' %' if pct else '')
    if dn:
        s += f" (n = {o.get('n')}, {o.get('nDays')} days)"
    return s


def t3(v, n=0, k=1.0):
    return f'{v[0] * k:,.{n}f} [{v[1] * k:,.{n}f}, {v[2] * k:,.{n}f}]'


def svg_bars(path, cats, series, title, ylabel, w=760, h=330, fmt='{:.0f}'):
    m = dict(l=60, r=10, t=34, b=62); pw = w - m['l'] - m['r']; ph = h - m['t'] - m['b']
    ymax = max(max(v) for v in series.values()) * 1.12 or 1
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" font-family="sans-serif" font-size="11"><rect width="{w}" height="{h}" fill="white"/>',
         f'<text x="{m["l"]}" y="18" font-size="13" font-weight="bold">{title}</text>']
    for i in range(5):
        yv = ymax * i / 4; y = m['t'] + ph - ph * i / 4
        o.append(f'<line x1="{m["l"]}" x2="{w - m["r"]}" y1="{y:.1f}" y2="{y:.1f}" stroke="#ddd"/><text x="{m["l"] - 5}" y="{y + 4:.1f}" text-anchor="end">{fmt.format(yv)}</text>')
    o.append(f'<text x="14" y="{m["t"] + ph / 2}" transform="rotate(-90 14 {m["t"] + ph / 2})" text-anchor="middle">{ylabel}</text>')
    gw = pw / len(cats); bw = gw * 0.8 / len(series)
    for ci_, c_ in enumerate(cats):
        o.append(f'<text x="{m["l"] + gw * (ci_ + .5):.1f}" y="{m["t"] + ph + 14}" text-anchor="middle">{c_}</text>')
        for si, (sn, vals) in enumerate(series.items()):
            bh = ph * vals[ci_] / ymax
            o.append(f'<rect x="{m["l"] + gw * ci_ + gw * .1 + bw * si:.1f}" y="{m["t"] + ph - bh:.1f}" width="{bw:.1f}" height="{bh:.1f}" fill="{COL[si % len(COL)]}"/>')
    for si, sn in enumerate(series):
        o.append(f'<rect x="{m["l"] + 150 * si}" y="{h - 22}" width="11" height="11" fill="{COL[si % len(COL)]}"/><text x="{m["l"] + 150 * si + 15}" y="{h - 12}">{sn}</text>')
    o.append('</svg>'); open(path, 'w', encoding='utf-8').write('\n'.join(o))


def svg_whisker(path, rows, title, xlabel, w=760, logx=False, ref=None):
    """rows: list of (label, mean, lo, hi)."""
    hh = 60 + 24 * len(rows); m = dict(l=250, r=20, t=34, b=36); pw = w - m['l'] - m['r']
    xs = [v for r_ in rows for v in r_[1:]] + ([ref[1]] if ref else [])
    x0, x1 = (0 if min(xs) >= 0 else min(xs) * 1.1), max(xs) * 1.08
    X = lambda v: m['l'] + pw * (v - x0) / (x1 - x0)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {hh}" font-family="sans-serif" font-size="11"><rect width="{w}" height="{hh}" fill="white"/>',
         f'<text x="10" y="18" font-size="13" font-weight="bold">{title}</text>']
    for i in range(6):
        xv = x0 + (x1 - x0) * i / 5
        o.append(f'<line x1="{X(xv):.1f}" x2="{X(xv):.1f}" y1="{m["t"]}" y2="{hh - m["b"]}" stroke="#ddd"/><text x="{X(xv):.1f}" y="{hh - m["b"] + 13}" text-anchor="middle">{xv:,.3g}</text>')
    if ref:
        o.append(f'<line x1="{X(ref[1]):.1f}" x2="{X(ref[1]):.1f}" y1="{m["t"]}" y2="{hh - m["b"]}" stroke="#c00" stroke-dasharray="4 3"/><text x="{X(ref[1]) + 3:.1f}" y="{m["t"] + 10}" fill="#c00">{ref[0]}</text>')
    for i, (lab, mu, lo, hi) in enumerate(rows):
        y = m['t'] + 14 + 24 * i
        o.append(f'<text x="{m["l"] - 8}" y="{y + 4}" text-anchor="end">{lab}</text><line x1="{X(lo):.1f}" x2="{X(hi):.1f}" y1="{y}" y2="{y}" stroke="{COL[0]}" stroke-width="2"/><circle cx="{X(mu):.1f}" cy="{y}" r="4" fill="{COL[0]}"/>')
    o.append(f'<text x="{m["l"] + pw / 2}" y="{hh - 6}" text-anchor="middle">{xlabel}</text></svg>')
    open(path, 'w', encoding='utf-8').write('\n'.join(o))


def svg_tornado(path, bars, base, title, xlabel, w=760):
    bars = bars[:9]; hh = 60 + 24 * len(bars); m = dict(l=120, r=20, t=34, b=36); pw = w - m['l'] - m['r']
    xs = [b['atLo'] for b in bars] + [b['atHi'] for b in bars] + [base]; x0, x1 = min(xs), max(xs); pad = (x1 - x0) * 0.06 or 1; x0 -= pad; x1 += pad
    X = lambda v: m['l'] + pw * (v - x0) / (x1 - x0)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {hh}" font-family="sans-serif" font-size="11"><rect width="{w}" height="{hh}" fill="white"/>',
         f'<text x="10" y="18" font-size="13" font-weight="bold">{title}</text>']
    for i in range(6):
        xv = x0 + (x1 - x0) * i / 5
        o.append(f'<text x="{X(xv):.1f}" y="{hh - m["b"] + 13}" text-anchor="middle">{xv:,.3g}</text>')
    o.append(f'<line x1="{X(base):.1f}" x2="{X(base):.1f}" y1="{m["t"]}" y2="{hh - m["b"]}" stroke="#333"/>')
    for i, b in enumerate(bars):
        y = m['t'] + 6 + 24 * i
        for v, col in ((b['atLo'], COL[0]), (b['atHi'], COL[1])):
            xa, xb = sorted([X(base), X(v)])
            o.append(f'<rect x="{xa:.1f}" y="{y}" width="{max(xb - xa, 0.5):.1f}" height="14" fill="{col}"/>')
        o.append(f'<text x="{m["l"] - 8}" y="{y + 11}" text-anchor="end">{b["param"]}</text>')
    o.append(f'<text x="{m["l"] + pw / 2}" y="{hh - 6}" text-anchor="middle">{xlabel} (blue: low end of the assumption range, orange: high end)</text></svg>')
    open(path, 'w', encoding='utf-8').write('\n'.join(o))


def svg_line(path, series, title, xlabel, ylabel, w=760, h=330, vline=None):
    m = dict(l=60, r=10, t=34, b=58); pw = w - m['l'] - m['r']; ph = h - m['t'] - m['b']
    xs = [p[0] for s in series.values() for p in s['pts']]; ys = [p[1] for s in series.values() for p in s['pts']]
    x0, x1, y0, y1 = min(xs), max(xs), min(0, min(ys)), max(ys) * 1.1
    X = lambda v: m['l'] + pw * (v - x0) / (x1 - x0); Yf = lambda v: m['t'] + ph - ph * (v - y0) / (y1 - y0)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" font-family="sans-serif" font-size="11"><rect width="{w}" height="{h}" fill="white"/>',
         f'<text x="{m["l"]}" y="18" font-size="13" font-weight="bold">{title}</text>']
    for i in range(5):
        yv = y0 + (y1 - y0) * i / 4; o.append(f'<line x1="{m["l"]}" x2="{w - m["r"]}" y1="{Yf(yv):.1f}" y2="{Yf(yv):.1f}" stroke="#ddd"/><text x="{m["l"] - 5}" y="{Yf(yv) + 4:.1f}" text-anchor="end">{yv:.3g}</text>')
        xv = x0 + (x1 - x0) * i / 4; o.append(f'<text x="{X(xv):.1f}" y="{m["t"] + ph + 14}" text-anchor="middle">{xv:.3g}</text>')
    if vline is not None:
        o.append(f'<line x1="{X(vline[1]):.1f}" x2="{X(vline[1]):.1f}" y1="{m["t"]}" y2="{m["t"] + ph}" stroke="#c00" stroke-dasharray="4 3"/><text x="{X(vline[1]) + 3:.1f}" y="{m["t"] + 10}" fill="#c00">{vline[0]}</text>')
    for si, (sn, s) in enumerate(series.items()):
        pts = ' '.join(f'{X(a):.1f},{Yf(b):.1f}' for a, b in s['pts'])
        if s.get('line', True):
            o.append(f'<polyline points="{pts}" fill="none" stroke="{COL[si]}" stroke-width="2" {"stroke-dasharray=\'5 4\'" if s.get("dash") else ""}/>')
        if s.get('dots', False):
            o += [f'<circle cx="{X(a):.1f}" cy="{Yf(b):.1f}" r="3" fill="{COL[si]}"/>' for a, b in s['pts']]
        o.append(f'<rect x="{m["l"] + 190 * si}" y="{h - 20}" width="11" height="11" fill="{COL[si]}"/><text x="{m["l"] + 190 * si + 15}" y="{h - 10}">{sn}</text>')
    o.append(f'<text x="{m["l"] + pw / 2}" y="{h - 28}" text-anchor="middle">{xlabel}</text><text x="14" y="{m["t"] + ph / 2}" transform="rotate(-90 14 {m["t"] + ph / 2})" text-anchor="middle">{ylabel}</text></svg>')
    open(path, 'w', encoding='utf-8').write('\n'.join(o))


# ------------------------------------------------------------ figures ---------------------------------------------------------
S2 = SC['S2_balanced_owner_expected']; S0 = SC['S0_window_annualised_asLogged']; S3b = SC['S3b_cold_winter']; S3c = SC['S3c_severe_winter']
share = lambda s: [s[f'ah_T_{l}'][0] / s['ah_throughput'][0] * 100 for l in TLAB]
svg_bars(os.path.join(FIG, 'fig1_ah_by_pack_temperature.svg'), TLAB, {'S0 window annualised': share(S0), 'S2 balanced (primary)': share(S2), 'S3b cold winter': share(S3b), 'S3c severe winter': share(S3c)},
         'Share of annual Ah throughput by modelled pack-mean temperature bin (model-derived)', '% of Ah', fmt='{:.0f}')
names = [k for k in SC if k.startswith('S')]
svg_whisker(os.path.join(FIG, 'fig2_annual_gtc.svg'), [(k, *SC[k]['gtc_5Ah_rated']) for k in names], 'Annual gross capacity turnovers, 5 Ah rated basis (verified:false); day-block bootstrap 95 %', 'GTC per year (Ah throughput / 5 Ah)')
svg_whisker(os.path.join(FIG, 'fig3_cold_charge_stress.svg'), [(k, *SC[k]['coldChargeStress_AhxC_lt10']) for k in names], 'Cold-charge exposure index: charge Ah x C-rate at modelled pack mean below 10 C (exposure, not damage)', 'Ah x C per year')
svg_whisker(os.path.join(FIG, 'fig4_calendar_af.svg'), [(k, *SC[k]['arrCalendarAF_year_Ea50']) for k in names], 'Year-mean Arrhenius factor of the pack (drive + modelled parked), Ea 50 kJ/mol (assumption), ref 25 C', 'factor vs 25 C',
            ref=('M28 calendarAnnualFactor', SA['seasonalLife']['calendarAnnualFactor']))
for y, fn, xl in (('coldChargeStress_AhxC_lt10', 'fig5_tornado_cold_charge.svg', 'Ah x C per year'), ('calendarDose_hEq', 'fig6_tornado_calendar.svg', '25 C-equivalent hours per year'),
                  ('gtc_5Ah_rated', 'fig7_tornado_gtc.svg', 'GTC per year (5 Ah basis)'), ('ahShare_T_ge35', 'fig8_tornado_hot_share.svg', 'share of Ah at pack mean >= 35 C')):
    svg_tornado(os.path.join(FIG, fn), SE_['tornado'][y]['bars'], SE_['tornado'][y]['base'], f'One-at-a-time sensitivity: {y} (S2)', xl)
bl = C['bmsChargeLimit']; mids = {'[-5.0, 2.5)': 1.0, '[2.5, 5.0)': 3.75, '[5.0, 7.5)': 6.25, '[7.5, 10.0)': 8.75, '[10.0, 12.5)': 11.25, '[12.5, 15.0)': 13.75, '[15.0, 20.0)': 17.5, '[20.0, 25.0)': 22.5, '[25.0, 30.0)': 27.5, '[30.0, 35.0)': 32.5, '[35.0, 40.0)': 37.5}
rw = [x for x in bl['rows'] if x['tb'] in mids]
ft = bl['fit_lt20C']
svg_line(os.path.join(FIG, 'fig9_bms_charge_limit.svg'), {'median logged limit': {'pts': [(mids[x['tb']], x['pin_med']) for x in rw], 'dots': True}, '5th percentile': {'pts': [(mids[x['tb']], x['pin_p05']) for x in rw], 'dots': True},
                                                          'linear fit below 20 C at SoC 60 (extrapolated)': {'pts': [(t, max(ft['pin_at_0C_soc60_kW'][0] + ft['slope_kW_perC'][0] * t, 0)) for t in (-20, -10, 0, 10, 20)], 'dash': True}},
         'Logged BMS "input possible power" vs coldest probe (app-reported; saturates near 64.6 kW)', 'coldest probe, C', 'kW', vline=('lowest logged', 1.0))
pk = TP['park']['byGap']
svg_bars(os.path.join(FIG, 'fig10_cooldown_validation.svg'), [f"{x['gapH'][0]}-{x['gapH'][1]} h" for x in pk], {'MAE state model': [x['mae'] for x in pk], 'MAE persistence': [x['maePersistence'] for x in pk]},
         'Start-temperature prediction error by parking gap (C)', 'MAE, C', fmt='{:.1f}')
bm = W['byMonth']
svg_bars(os.path.join(FIG, 'fig11_month_structure.svg'), [str(x['month']) for x in bm], {'km per calendar day': [x['km'] / x['calendarDays'] for x in bm], 'drives per calendar day x10': [x['drives'] / x['calendarDays'] * 10 for x in bm],
                                                                                         'Ah per calendar day': [x['ah'] / x['calendarDays'] for x in bm]}, 'Logged window by month (May = 5 ... Nov = 11; partial months May and Nov)', 'per calendar day')

# ------------------------------------------------------------ report ----------------------------------------------------------
sl = SA['seasonalLife']; cl = SA['cycleLife']
R_ = TP['R_T']['T_soc_cadence']; pkp = TP['park']; drv = TP['drive']; fr = TP['freeRun']; ae = TP['ambientEffects']
rp = SC['replayValidation']
m = SC['meta']
def row(k, n=0, kk=1.0):
    return ' | '.join(t3(SC[s][k], n, kk) for s in names)
def tbl(metrics):
    hdr = '| metric | ' + ' | '.join(n.split('_')[0] for n in names) + ' |\n|---|' + '---|' * len(names) + '\n'
    return hdr + '\n'.join(f'| {lab} | {row(k, n, kk)} |' for lab, k, n, kk in metrics)
cb = {x['TminBand']: x for x in C['chargeByColdestProbe']}
def so(y, n=4):
    return ', '.join(f"{b['param']} {b['ST']:.2f}" for b in SE_['sobol']['outputs'][y]['indices'][:n])
zoh = VA['ahTotal_own'] / VA['ahProject_exposureVector']
gtc21_S2 = SC['S2_balanced_owner_expected']['gtc_2p1kWh_legacy']
T = []
A = T.append
A(f"""# Battery exposure scenarios: independent analysis and prototype scenario model (2026-11-16)

Status: exploratory, independent re-analysis; nothing here is a released figure. All quantities are estimated, reconstructed or model-derived from logged
(app-reported) OBD channels; none is measured. No end-of-life or 80 % SOH date is produced (retraction M114 stands). `CAP_KWH = 2.1` and the 20,000 GTC threshold are
`verified:false`; the rated 5 Ah (Nissan Article-10, documentary, verified:false) and the legacy 2.1 kWh bases are both shown and labelled. Lithium plating is a
mechanism-level risk and is not observable from pack-level data; every "cold-charge" number below is an exposure count, not damage.
Intervals: calendar day = resampling cluster, percentile bootstrap, seed 42, {m['draws']} draws (fewer where stated). Raw basis: `raw/` = sha256-verified originals (M366).

## 0. Data, own estimators and cross-checks

- Own extractor (`extract_1hz.py`): 665 raw files -> 1 Hz grid (absolute-second bins; current and voltage bin mean, 5 s hold; temperatures 120 s hold; the logger's 107 C sentinel values dropped).
  {VA['nDrives']} drives, {VA['nDays']} days, {VA['nWithCurrent']} drives with a current series, {VA['drivesWithPackT']} with pack probes, {VA['drivesWithPin']} with the BMS charge-limit channel.
- Cross-check against the project: distance {VA['km_own']:,} km (master {VA['km_master']:,} km); throughput {VA['ahTotal_own']:,} Ah on the own zero-order-hold grid vs {VA['ahProject_exposureVector']:,} Ah
  in `exposureVector` (linear, sign-aware rule): ratio {zoh:.3f}. A linear sign-aware rule on the same grid gives {IR['ah_linear_signAware']:,} Ah ({IR['linear_over_project']:.3f} x project; `results/integration_rule.json`), so most of the difference is the interpolation rule across sign changes.
  **Gross throughput is integration-rule dependent at the 4 % level**; all Ah / GTC values below are on the own rule (multiply by {1 / zoh:.3f} for the project rule).
- Sensor definition matters: Ah share at >= 35 C is {e(H['T1probe']['>=35C']['ahShare'], 1, True)} on probe T1 (the project's 55.9 % is reproduced) but {e(H['packMean']['>=35C']['ahShare'], 1, True)} on the pack mean of the four probes;
  at >= 40 C: {e(H['T1probe']['>=40C']['ahShare'], 1, True)} (T1) vs {e(H['packMean']['>=40C']['ahShare'], 1, True)} (pack mean). T1 reads {e(H['T1_minus_packMean_meanC'], 2)} C above the pack mean.
- Odometer check (dashboard readings stored in the repo history, `results/odo_check.json`): from 2026-07-24 the logged distance is {OD['total_from_2026-07-24']['share'] * 100:.1f} % of the odometer distance
  ({OD['total_from_2026-07-24']['loggedKm_own']:,.0f} of {OD['total_from_2026-07-24']['odoKm']:,} km). Interval 2026-10-17..11-03: odometer 467 km, logged 73.5 km. **The 14 empty days 2026-10-18..31 are unlogged driving, not a parked car**
  (the 351 h "gap" before 2026-11-01 is not a real park). Unlogged-distance factors used below: summer-pattern days {m['odoFactor']['summer']}, autumn-pattern days {m['odoFactor']['autumn']} (ASSUMPTION: unlogged km carry the same exposure per km).

## 1. Critique of the current exposure scenarios

1. **`cycleLife` (class x annual km x GTC/km).** One annual distance ({cl['annualKm']:,} km) times a class mix times class intensities. (a) The class is a per-drive label, but throughput is not proportional to km:
   an own per-drive decomposition gives Ah = {Y['scaling']['autumn']['perStart_Ah']} Ah per start + {Y['scaling']['autumn']['perKm_Ah']} Ah/km + {Y['scaling']['autumn']['perStoppedHour_Ah']} Ah per stopped hour in autumn
   (summer {Y['scaling']['summer']['perStart_Ah']} / {Y['scaling']['summer']['perKm_Ah']} / {Y['scaling']['summer']['perStoppedHour_Ah']}); the per-start term carries {Y['scaling']['autumn']['shareOfAh_fromPerStartTerm'] * 100:.0f} % of autumn Ah and {Y['scaling']['summer']['shareOfAh_fromPerStartTerm'] * 100:.0f} % of summer Ah.
   A per-km intensity therefore understates a short-trip season and cannot represent trip count. (b) The intensities are fitted on a summer-heavy window; GTC/km (5 Ah basis) is {e(W['summer']['gtcPerKm_5Ah'], 4)} in May-Aug vs {e(W['autumn']['gtcPerKm_5Ah'], 4)} in Sep-Nov.
   (c) "Observed logged mix" inherits the unlogged share (about 16 % of odometer km, more in autumn) and the holiday-trip weighting. (d) The scenario intervals are absent: class intensities are point values.
2. **`seasonalLife` (M28).** (a) Uniform monthly km and a two-level class mix by month; the data show a 7-fold monthly km swing and a season change in trip structure (median trip {e(W['summer']['tripKm_median'], 1)} km vs {e(W['autumn']['tripKm_median'], 1)} km; drives per calendar day {e(W['summer']['drivesPerCalendarDay'], 2)} vs {e(W['autumn']['drivesPerCalendarDay'], 2)}).
   (b) The cold throughput multiplier ({sl['monthly'][0]['throughputMult']['mid']} in January, slope 0.6-1.6 %/C) is not supported inside the observed range: per-drive Ah/km against ambient with trip-length and speed controls has slope
   {ae['ambient_lt20']['lnahkm']['slopePerC'] * 100:+.2f} %/C [{ae['ambient_lt20']['lnahkm']['ci'][0] * 100:+.2f}, {ae['ambient_lt20']['lnahkm']['ci'][1] * 100:+.2f}] below 20 C (n = {ae['ambient_lt20']['lnahkm']['n']}, {ae['ambient_lt20']['lnahkm']['nDays']} days), i.e. throughput per km does not rise as it gets colder (down to -1 C ambient); what rises is the engine-on share
   ({-ae['ambient_lt20']['eng']['slopePerC'] * 100:.2f} points per C of cooling [{-ae['ambient_lt20']['eng']['ci'][1] * 100:.2f}, {-ae['ambient_lt20']['eng']['ci'][0] * 100:.2f}]). These are associations (season, route and period move together), not temperature effects.
   (c) The winter pack temperature is a class constant (city {sl['monthly'][0]['tPackCityMidC']} C, highway {sl['monthly'][0]['tPackHighwayC']} C in January) and `platingShare` is a 0 / 0.672 step by month, giving `platingCycleShare` {sl['platingCycleShare']}.
   The sequence-aware state model below gives an Ah share below 10 C of {t3(S2['ahShare_T_lt10'], 1, 100)} % in the normal-winter primary scenario and {t3(S3c['ahShare_T_lt10'], 1, 100)} % in the severe one: **M28 overstates the cold-cycle share several-fold** because warm restarts and in-drive warm-up are ignored.
   (d) `calendarAnnualFactor` {sl['calendarAnnualFactor']} evaluates Arrhenius at monthly mean AMBIENT; the pack sits above ambient when parked (fitted asymptote +{pkp['offset_summer_C']} C summer, +{pkp['offset_autumn_C']} C autumn) and stays warm for hours after each drive (tau {pkp['tau_h']} h),
   and a mean of a convex function is above the function of the mean. Year-mean pack factor in the primary scenario: {t3(S2['arrCalendarAF_year_Ea50'], 2)} (Ea 50 kJ/mol), about {S2['arrCalendarAF_year_Ea50'][0] / sl['calendarAnnualFactor']:.1f} times the M28 value: **M28 understates the calendar thermal dose**.
   (e) Double counting: the hot-tail and the plating weights multiply the same GTC that the throughput multiplier already inflated, and `selectedConstant` carries the seasonal multiplier a second time through its mix.
3. **`kLadderScenarios` / `dodSocLevelSensitivity`.** Useful as sensitivity ladders, but (a) the DoD shape is assumed stationary forward ("forward DoD-shape ~ observed") while micro-cycle rate differs by season
   (own zig-zag half-cycles per hour {e(Y['microCycles']['summer']['halfCycles_perHour'], 1)} summer vs {e(Y['microCycles']['autumn']['halfCycles_perHour'], 1)} autumn); (b) 99.8 % of the k = 2 damage sits in one SoC band, so the SoC ladder has no leverage; (c) both multiply a threshold with no provenance.
4. **`exposureVector`.** Sound as a window description. Limits: T1 only (hottest-reading probe; pack-mean shares are about 11 points lower at 35 C), end-sample attribution, window not annualised, and the unlogged 16 % is absent.
5. **`parkedTimeBudget`.** Right idea, same conclusion as here (parked hours dominate). Weaknesses: ambient = mean of two daytime-biased dash readings without a diurnal term (own fit: amplitude {TP['diurnal']['all']['amp']} C [{TP['diurnal']['all']['amp_ci'][0]}, {TP['diurnal']['all']['amp_ci'][1]}], peak at {TP['diurnal']['all']['hpk']:.1f} h;
   overnight parks see a colder ambient than either reading), a single pack-vs-ambient offset (the fitted offset differs by season), unlogged-driving gaps counted as parks (6 gaps, 255 h flagged; the October block is confirmed by the odometer), no SoC weighting, no Arrhenius dose.
6. **Common structural gaps.** No sequence structure (gaps, warm restarts), no joint (T, SoC, C-rate) exposure, no separation of calendar and cycle dose, no check against the odometer, no out-of-sample validation, no assumption-sensitivity ranking.

## 2. High-temperature exposure (logged window, summer-heavy)

| threshold (pack mean) | time share | Ah share | charge-Ah share | summer Ah share | autumn Ah share |
|---|---|---|---|---|---|
""" + '\n'.join(f"| >= {t} C | {e(H['packMean'][f'>={t}C']['timeShare'], 1, True)} | {e(H['packMean'][f'>={t}C']['ahShare'], 1, True)} | {e(H['packMean'][f'>={t}C']['chargeAhShare'], 1, True)} | {e(H['packMean'][f'>={t}C']['bySeason']['summer']['ahShare'], 1, True)} | {e(H['packMean'][f'>={t}C']['bySeason']['autumn']['ahShare'], 1, True)} |" for t in (30, 35, 40, 45)) + f"""

(128 days with probe data; T1-probe version in `results/descriptives.json`.) Per-drive quantiles (5 / 25 / 50 / 75 / 95 / max), summer: start {H['perDriveQuantiles_p5_25_50_75_95_max']['summer']['T_start']}, end {H['perDriveQuantiles_p5_25_50_75_95_max']['summer']['T_end']}, T1 max {H['perDriveQuantiles_p5_25_50_75_95_max']['summer']['T1_max']};
autumn: start {H['perDriveQuantiles_p5_25_50_75_95_max']['autumn']['T_start']}, end {H['perDriveQuantiles_p5_25_50_75_95_max']['autumn']['T_end']}.

- **Who makes the hot tail.** By trip length: drives >= 100 km are {H['hotTailBy_tripKm'][4]['n']} of 665 drives, carry {H['hotTailBy_tripKm'][4]['shareAh'] * 100:.0f} % of Ah but {H['hotTailBy_tripKm'][4]['shareHotAh35'] * 100:.0f} % of the Ah at >= 35 C; trips < 3 km ({H['hotTailBy_tripKm'][0]['n']} drives) carry {H['hotTailBy_tripKm'][0]['shareHotAh35'] * 100:.0f} %.
  By speed bin: 60-90 km/h holds {[x for x in H['hotTailBy_sb'] if x['sb'] == '60-90'][0]['shareOfHotAh35'] * 100:.0f} % of the hot Ah and 40-60 km/h {[x for x in H['hotTailBy_sb'] if x['sb'] == '40-60'][0]['shareOfHotAh35'] * 100:.0f} %; above 120 km/h under 1 %. By power: 5-30 kW holds {([x for x in H['hotTailBy_pb'] if x['pb'] == '5-15'][0]['shareOfHotAh35'] + [x for x in H['hotTailBy_pb'] if x['pb'] == '15-30'][0]['shareOfHotAh35']) * 100:.0f} %.
  The hot tail is a **duration** effect (long summer trips reach thermal equilibrium), not a peak-power effect: Ah-weighted Arrhenius factor (Ea 50) rises from {H['hotTailBy_tripKm'][0]['AFcycle50']} (< 3 km) to {H['hotTailBy_tripKm'][4]['AFcycle50']} (>= 100 km).
- **Heating rate.** Own in-drive model (644 drives, 126 days): dT/dt = alpha fR(T) I^2 + (Tc - T)/tau_d with alpha = {drv['alpha_C_per_A2h'][0]:.4f} [{drv['alpha_C_per_A2h'][1]:.4f}, {drv['alpha_C_per_A2h'][2]:.4f}] C per A^2 h (about {drv['heat_at_Irms50A_C_per_h']} C/h at 50 A rms),
  tau_d = {drv['tau_d_h'][0]:.2f} h [{drv['tau_d_h'][1]:.2f}, {drv['tau_d_h'][2]:.2f}], Tc = {drv['c0_C'][0]:.1f} + {drv['c1'][0]:.2f} x ambient (effective coolant-air temperature; cabin air is not logged). End-temperature MAE {drv['mae_Tend_C']} C (persistence {drv['mae_persistence_C']} C).
- **Hot soak after key-off.** Gaps below 1 h (n = {H['hotSoak_gapsBelow1h']['n']}): mean change {e(H['hotSoak_gapsBelow1h']['meanDeltaC'], 2)} C; no systematic post-drive rise at the probes.
- **SoC and charge while hot.** Mean SoC at >= 35 C {H['socAtHighT']['meanSoc_ge35']} % vs {H['socAtHighT']['meanSoc_lt35']} % below; charge Ah at >= 35 C and above 10 C-rate: {e(H['chargeWhileHot']['chargeAhShare_ge35_and_gt10C'], 1, True)} of all charge Ah; at >= 40 C: {e(H['chargeWhileHot']['chargeAhShare_ge40_and_gt10C'], 1, True)}.
- **Arrhenius indices (ASSUMPTION Ea 40-60 kJ/mol, ref 25 C).** Drive time-weighted factor: {e(H['arrheniusDrive']['Ea40']['timeWeightedAF'], 2)} / {e(H['arrheniusDrive']['Ea50']['timeWeightedAF'], 2)} / {e(H['arrheniusDrive']['Ea60']['timeWeightedAF'], 2)} for Ea 40 / 50 / 60;
  Ah-weighted: {e(H['arrheniusDrive']['Ea40']['ahWeightedAF'], 2)} / {e(H['arrheniusDrive']['Ea50']['ahWeightedAF'], 2)} / {e(H['arrheniusDrive']['Ea60']['ahWeightedAF'], 2)}. Summer vs autumn (Ea 50, time): {e(H['arrheniusDrive']['Ea50']['bySeason_timeAF']['summer'], 2)} vs {e(H['arrheniusDrive']['Ea50']['bySeason_timeAF']['autumn'], 2)}.
- **Parked-hot exposure (MODELLED; no logger while parked; outdoors per owner).** Cool-down model anchored at each key-off: {H['parked']['parkedHours']:,} parked h vs {H['parked']['drivingHours']} driving h; mean parked pack temperature {H['parked']['meanParkedPackT']} C;
  modelled parked hours >= 30 / 35 / 40 C: {H['parked']['hours']['>=30']} / {H['parked']['hours']['>=35']} / {H['parked']['hours']['>=40']}; parked factor (Ea 50) {e(H['parked']['parkedAF_Ea50'], 2)}.
  **Parked time carries {e(H['parked']['parkedShareOfArrheniusTimeDose_Ea50'], 1, True)} of the Arrhenius time dose of the window** (Ea 40: {e(H['parked']['parkedShareOfArrheniusTimeDose_Ea40'], 1, True)}; Ea 60: {e(H['parked']['parkedShareOfArrheniusTimeDose_Ea60'], 1, True)}).
  Parked SoC (hours-weighted, end-of-drive SoC): mean {H['parked']['parkedSoc_hoursWeighted']['mean']} %, {H['parked']['parkedSoc_hoursWeighted']['shareHours_soc>=70'] * 100:.1f} % of hours at >= 70 %. Caveat: this window total still contains the unlogged-driving gaps.

## 3. Low and sub-zero exposure

- **What exists.** Lowest pack-mean start {C['inventory']['lowestPackMeanStartC']} C, lowest probe {C['inventory']['lowestProbeC']} C, lowest ambient reading {C['inventory']['lowestAmbientC']} C; **no sub-zero pack data**. Starts below 15 / 10 / 5 C: {C['inventory']['counts']['Tstart<15']['nDrives']} / {C['inventory']['counts']['Tstart<10']['nDrives']} / {C['inventory']['counts']['Tstart<5']['nDrives']} drives
  on {C['inventory']['counts']['Tstart<15']['nDays']} / {C['inventory']['counts']['Tstart<10']['nDays']} / {C['inventory']['counts']['Tstart<5']['nDays']} days. Ambient below 10 / 5 / 0 C: {C['inventory']['counts']['ambient<10']['nDrives']} / {C['inventory']['counts']['ambient<5']['nDrives']} / {C['inventory']['counts']['ambient<0']['nDrives']} drives. Ambient source: the vehicle sensor at drive start / end only (uncalibrated).
- **Warm-up from cold (starts below 15 C: n = {C['warmUp_from_Tstart_lt15']['n']}, {C['warmUp_from_Tstart_lt15']['nDays']} days; median trip {C['warmUp_from_Tstart_lt15']['medianDurationMin']} min).** Median rise after 5 / 10 / 20 min: {C['warmUp_from_Tstart_lt15']['riseAfter']['5min']['medianC']} / {C['warmUp_from_Tstart_lt15']['riseAfter']['10min']['medianC']} / {C['warmUp_from_Tstart_lt15']['riseAfter']['20min']['medianC']} C
  (n = {C['warmUp_from_Tstart_lt15']['riseAfter']['5min']['n']} / {C['warmUp_from_Tstart_lt15']['riseAfter']['10min']['n']} / {C['warmUp_from_Tstart_lt15']['riseAfter']['20min']['n']}). Share of such drives that reach 15 C before key-off: {C['warmUp_from_Tstart_lt15']['targets']['15C']['shareReachedWithinDrive'] * 100:.0f} %; reach 20 C: {C['warmUp_from_Tstart_lt15']['targets']['20C']['shareReachedWithinDrive'] * 100:.0f} %
  (among those that do: median {C['warmUp_from_Tstart_lt15']['targets']['20C']['amongReached_median']['minutes']} min, {C['warmUp_from_Tstart_lt15']['targets']['20C']['amongReached_median']['km']} km, {C['warmUp_from_Tstart_lt15']['targets']['20C']['amongReached_median']['ahThroughput']} Ah, {C['warmUp_from_Tstart_lt15']['targets']['20C']['amongReached_median']['kwhThroughput']} kWh throughput; censored medians).
  With tau_d about 1 h and 8-minute trips, **autumn-pattern trips end while the pack is still cold**; the pack is warmed mostly by chaining (warm restarts), not within a trip.
- **Cold-start fraction vs gap and ambient.** Table `startTemperatureByGapAndAmbient` in `results/descriptives.json`: at ambient 5-10 C the start is below 15 C in {[x for x in C['startTemperatureByGapAndAmbient'] if x['ambc'] == '5-10' and x['gapc'] == '<1h'][0]['share_lt15'] * 100:.0f} % of starts after < 1 h but {[x for x in C['startTemperatureByGapAndAmbient'] if x['ambc'] == '5-10' and x['gapc'] == '12-24h'][0]['share_lt15'] * 100:.0f} % after 12-24 h;
  at ambient < 5 C: {[x for x in C['startTemperatureByGapAndAmbient'] if x['ambc'] == '<5' and x['gapc'] == '<1h'][0]['share_lt15'] * 100:.0f} % after < 1 h (n = {[x for x in C['startTemperatureByGapAndAmbient'] if x['ambc'] == '<5' and x['gapc'] == '<1h'][0]['n']}).
- **Resistance vs temperature (own 1 s pulse proxy dV/dI, |dI| >= 20 A; reconstructed, not DCIR; n = {TP['R_T']['n']} drives, {TP['R_T']['nDays']} days, {TP['R_T']['T_range_C'][0]}-{TP['R_T']['T_range_C'][1]} C).** Arrhenius-in-T fit with SoC and cadence covariates:
  Ea_R = {R_['EaR_kJmol']} kJ/mol [{R_['EaR_ci'][0]}, {R_['EaR_ci'][1]}], R(25 C) = {R_['R25_mohm']} mOhm [{R_['R25_ci'][0]}, {R_['R25_ci'][1]}], local slope {TP['R_T']['localSlope_mohm_perC_at25C']} mOhm/C at 25 C (project `vreg_R_pack` about -3.1; correlation of the two proxies {TP['R_T']['corr_with_vreg_proxy']}).
  R(10 C)/R(25 C) = {R_['ratio_R_10C_vs_25C'][0]} [{R_['ratio_R_10C_vs_25C'][1]}, {R_['ratio_R_10C_vs_25C'][2]}] (inside the data). **Extrapolated** (single-Ea ASSUMPTION): R(0)/R(25) = {R_['ratio_R_0C_vs_25C'][0]} [{R_['ratio_R_0C_vs_25C'][1]}, {R_['ratio_R_0C_vs_25C'][2]}], R(-10)/R(25) = {R_['ratio_R_-10C_vs_25C'][0]} [{R_['ratio_R_-10C_vs_25C'][1]}, {R_['ratio_R_-10C_vs_25C'][2]}], R(-20)/R(25) = {R_['ratio_R_-20C_vs_25C'][0]}.
  The interval is statistical only; real cells usually steepen below 0 C, so the extrapolation is more likely low than high.
- **BMS derating IS visible in the data** (channel `[BMS] Input possible power`, {VA['drivesWithPin']} drives; fig. 9). Median limit {cb['[30, 40)']['pin_med_kW']} kW (channel ceiling) at 30-40 C, {cb['[10, 15)']['pin_med_kW']} kW at 10-15 C, {cb['[5, 10)']['pin_med_kW']} kW at 5-10 C, {cb['[-5, 5)']['pin_med_kW']} kW below 5 C (one drive).
  Linear fit below 20 C (coldest probe, SoC covariate; {ft['n_s']:,} s on {ft['nDays']} days): {ft['slope_kW_perC'][0]} kW/C [{ft['slope_kW_perC'][1]}, {ft['slope_kW_perC'][2]}], {ft['slope_kW_perSocPt'][0]} kW per SoC point [{ft['slope_kW_perSocPt'][1]}, {ft['slope_kW_perSocPt'][2]}],
  {ft['pin_at_0C_soc60_kW'][0]} kW at 0 C and SoC 60 % [{ft['pin_at_0C_soc60_kW'][1]}, {ft['pin_at_0C_soc60_kW'][2]}] (about {ft['pin_at_0C_soc60_kW'][0] * 1000 / 360 / 5:.0f} C on 5 Ah); the linear EXTRAPOLATION reaches zero near {ft['zeroCrossing_C_soc60']} C (assumption; the real map is unknown below 1 C).
- **What charge rate the cold pack receives.** Coldest probe 5-10 C ({cb['[5, 10)']['nDrives']} drives, {cb['[5, 10)']['nDays']} days, {cb['[5, 10)']['chargeAh']} Ah charge): charge C-rate p50 / p95 / p99 / max = {cb['[5, 10)']['chargeC_p50']} / {cb['[5, 10)']['chargeC_p95']} / {cb['[5, 10)']['chargeC_p99']} / {cb['[5, 10)']['chargeC_max']} C;
  {cb['[5, 10)']['chargeAh_engOn'] / cb['[5, 10)']['chargeAh'] * 100:.0f} % of that charge arrives with the engine running (regeneration with engine off: p99 {cb['[5, 10)']['regenC_p99']} C). At 30-40 C: {cb['[30, 40)']['chargeC_p50']} / {cb['[30, 40)']['chargeC_p95']} / {cb['[30, 40)']['chargeC_p99']} / {cb['[30, 40)']['chargeC_max']} C.
  Peak charge power reaches {cb['[5, 10)'].get('utilisation_max', float('nan')) * 100:.0f} % of the logged limit at 5-10 C and {cb['[-5, 5)'].get('utilisation_max', float('nan')) * 100:.0f} % below 5 C (share of charge seconds at >= 80 % of the limit: {cb['[-5, 5)'].get('shareChargeSeconds_ge80pctOfLimit', float('nan')) * 100:.1f} % below 5 C vs {cb['[20, 30)'].get('shareChargeSeconds_ge80pctOfLimit', float('nan')) * 100:.2f} % at 20-30 C):
  **in the cold the vehicle charges up to the BMS limit, mostly from the engine, at 16-19 C peaks.** The cold pack is therefore not protected by low demand; it is protected only by the limit map.
- **Cold-charge exposure in the window.** Charge Ah with the coldest probe below 15 / 10 / 5 / 0 C: {C['chargeAhShare_Tmin<15']['ah']} / {C['chargeAhShare_Tmin<10']['ah']} / {C['chargeAhShare_Tmin<5']['ah']} / {C['chargeAhShare_Tmin<0']['ah']} Ah = {e(C['chargeAhShare_Tmin<15'], 2, True)} / {e(C['chargeAhShare_Tmin<10'], 2, True)} / {e(C['chargeAhShare_Tmin<5'], 2, True)} / 0 of charge Ah
  ({C['chargeAhShare_Tmin<10']['nDrives']} drives on {C['chargeAhShare_Tmin<10']['nDays']} days below 10 C). Index (Ah x C-rate) below 10 C: {C['chargeAhShare_Tmin<10']['coldChargeStress_AhxC']}. Per cold start (start < 10 C, n = {C['perColdStart_Tstart_lt10']['n']}): median {C['perColdStart_Tstart_lt10']['chargeAhBelow10_median']} Ah charged below 10 C, peak {C['perColdStart_Tstart_lt10']['peakChargeC_below10_median']} C, trip {C['perColdStart_Tstart_lt10']['km_median']} km.
- **Scaling to a winter with autumn-like driving**: section 7 (scenarios S2, S3a-c).

## 4. Warm-up, cool-down, gap structure and the state model

| per calendar day | May-Aug | Sep-Nov |
|---|---|---|
| drives | {e(W['summer']['drivesPerCalendarDay'], 2)} | {e(W['autumn']['drivesPerCalendarDay'], 2)} |
| km (logged) | {e(W['summer']['kmPerCalendarDay'], 1)} | {e(W['autumn']['kmPerCalendarDay'], 1)} |
| Ah throughput | {e(W['summer']['ahPerCalendarDay'], 1)} | {e(W['autumn']['ahPerCalendarDay'], 1)} |
| drive hours | {e(W['summer']['driveHoursPerCalendarDay'], 2)} | {e(W['autumn']['driveHoursPerCalendarDay'], 2)} |
| starts after >= 4 h | {e(W['summer']['startsAfter>=4hPerDay'], 2)} | {e(W['autumn']['startsAfter>=4hPerDay'], 2)} |
| starts with pack < 15 C | {e(W['summer']['startsWithTstart<15PerDay'], 2)} | {e(W['autumn']['startsWithTstart<15PerDay'], 2)} |
| engine starts | {e(W['summer']['engineStartsPerDay'], 1)} | {e(W['autumn']['engineStartsPerDay'], 1)} |
| median trip km / min | {e(W['summer']['tripKm_median'], 1)} / {e(W['summer']['tripMin_median'], 1)} | {e(W['autumn']['tripKm_median'], 1)} / {e(W['autumn']['tripMin_median'], 1)} |
| trips < 3 km | {e(W['summer']['share_trips_lt3km'], 1, True)} | {e(W['autumn']['share_trips_lt3km'], 1, True)} |
| Ah per km | {e(W['summer']['ahPerKm'], 3)} | {e(W['autumn']['ahPerKm'], 3)} |
| gap quantiles 10/25/50/75/90 %, h | {list(W['summer']['gapQuantiles_h'].values())} | {list(W['autumn']['gapQuantiles_h'].values())} |
| gaps < 10 min | {e(W['summer']['gapShares']['<10min'], 1, True)} | {e(W['autumn']['gapShares']['<10min'], 1, True)} |
| gaps >= 12 h | {e(W['summer']['gapShares']['>=12h'], 1, True)} | {e(W['autumn']['gapShares']['>=12h'], 1, True)} |
| Ah in warm restarts (< 10 min) | {e(W['summer']['warmRestart<10min_shareOfAh'], 1, True)} | {e(W['autumn']['warmRestart<10min_shareOfAh'], 1, True)} |
| km share below 60 km/h | {W['summer']['urbanShareOfKm_speedBelow60'] * 100:.0f} % | {W['autumn']['urbanShareOfKm_speedBelow60'] * 100:.0f} % |

(Calendar days 113 / 70, logged days 74 / 56; empty days counted as zero here, which the odometer contradicts for 2026-10-18..31; weekday and hour-of-day tables in `results/descriptives.json`.)

- **Cool-down (park) model.** dT/dt = (A_eff(t) - T)/tau_p, A_eff = reconstructed daily-mean ambient + diurnal term + offset; closed form. Fit on {pkp['n']} gaps >= 0.5 h ({pkp['nDays']} days): tau_p = {pkp['tau_h']} h [{pkp['tau_ci'][0]}, {pkp['tau_ci'][1]}] (project 7.87 h),
  offset +{pkp['offset_summer_C']} C [{pkp['offset_summer_ci'][0]}, {pkp['offset_summer_ci'][1]}] summer, +{pkp['offset_autumn_C']} C [{pkp['offset_autumn_ci'][0]}, {pkp['offset_autumn_ci'][1]}] autumn; MAE {pkp['mae_C']} C, bias {pkp['bias_C']} C (fig. 10).
  The pack asymptote above the dash ambient in autumn (+3.4 C) is unexplained (sensor bias, sheltered parking or underbody heat): it is the main lever of winter cold exposure after the weather itself.
- **Out-of-sample by season (the test the winter will repeat).** All sub-models fitted on May-Aug only, then run freely through Sep-Nov without re-anchoring (360 drives): start-temperature MAE {fr['holdout_summerFit_autumnFreeRun']['mae_Tstart']} C (bias {fr['holdout_summerFit_autumnFreeRun']['bias_Tstart']} C), end-temperature MAE {fr['holdout_summerFit_autumnFreeRun']['mae_Tend']} C;
  predicted Ah share below 15 C {fr['holdout_summerFit_autumnFreeRun']['ahShare_lt15_sim'] * 100:.1f} % vs observed {fr['holdout_summerFit_autumnFreeRun']['ahShare_lt15_obs'] * 100:.1f} %; at >= 35 C {fr['holdout_summerFit_autumnFreeRun']['ahShare_ge35_sim'] * 100:.1f} % vs {fr['holdout_summerFit_autumnFreeRun']['ahShare_ge35_obs'] * 100:.1f} %. Summer-fitted park model on autumn gaps >= 6 h: bias {pkp['holdout_fitSummer_predictAutumn']['gaps>=6h']['bias']} C (the season offset).
  Full-window free run (665 drives, one initial temperature): start MAE {fr['mae_Tstart']} C, end MAE {fr['mae_Tend']} C; Ah share >= 35 C {fr['ahShare_ge35_sim'] * 100:.1f} % simulated vs {fr['ahShare_ge35_obs'] * 100:.1f} % observed, below 15 C {fr['ahShare_lt15_sim'] * 100:.2f} % vs {fr['ahShare_lt15_obs'] * 100:.2f} %. **The state model is biased low at both tails by a few points of Ah share** (it smooths peaks); scenario tails inherit this.
- **SoC while parked.** Start SoC minus previous end SoC: {H['parked']['socDriftWhileParked'][0]['meanPts']} points for gaps < 1 h, {H['parked']['socDriftWhileParked'][2]['meanPts']} for 6-24 h (BMS re-estimate / standby draw); the parked SoC used below is the key-off value (assumption).

## 5. Dynamics stress

| per 100 km | May-Aug | Sep-Nov |
|---|---|---|
| charge episodes > 10 C / > 20 C | {e(Y['summer']['episodes_chg_gt10C_per100km'], 0)} / {e(Y['summer']['episodes_chg_gt20C_per100km'], 1)} | {e(Y['autumn']['episodes_chg_gt10C_per100km'], 0)} / {e(Y['autumn']['episodes_chg_gt20C_per100km'], 1)} |
| discharge episodes > 10 C / > 20 C | {e(Y['summer']['episodes_dis_gt10C_per100km'], 0)} / {e(Y['summer']['episodes_dis_gt20C_per100km'], 1)} | {e(Y['autumn']['episodes_dis_gt10C_per100km'], 0)} / {e(Y['autumn']['episodes_dis_gt20C_per100km'], 1)} |
| engine starts | {e(Y['summer']['engineStarts_per100km'], 1)} | {e(Y['autumn']['engineStarts_per100km'], 1)} |
| hard accelerations (> 2 m/s2) | {e(Y['summer']['hardAccel_gt2ms2_per100km'], 1)} | {e(Y['autumn']['hardAccel_gt2ms2_per100km'], 1)} |
| micro half-cycles (own zig-zag, 0.05 Ah) | {e(Y['microCycles']['summer']['halfCycles_per100km'], 0)} | {e(Y['microCycles']['autumn']['halfCycles_per100km'], 0)} |
| **per drive hour** | | |
| charge episodes > 10 C / > 20 C | {e(Y['summer']['episodes_chg_gt10C_perHour'], 1)} / {e(Y['summer']['episodes_chg_gt20C_perHour'], 1)} | {e(Y['autumn']['episodes_chg_gt10C_perHour'], 1)} / {e(Y['autumn']['episodes_chg_gt20C_perHour'], 1)} |
| engine starts | {e(Y['summer']['engineStarts_perHour'], 1)} | {e(Y['autumn']['engineStarts_perHour'], 1)} |
| engine-on time share | {e(Y['summer']['engineOnTimeShare'], 1, True)} | {e(Y['autumn']['engineOnTimeShare'], 1, True)} |
| median peak charge / discharge C per drive | {e(Y['summer']['peak_c_chg_medianPerDrive'], 1)} / {e(Y['summer']['peak_c_dis_medianPerDrive'], 1)} | {e(Y['autumn']['peak_c_chg_medianPerDrive'], 1)} / {e(Y['autumn']['peak_c_dis_medianPerDrive'], 1)} |
| I rms, A | {Y['summer']['Irms_A']} | {Y['autumn']['Irms_A']} |

C-rates on the rated 5 Ah basis (verified:false), native per-second extremes. Engine-on = logged rpm > 400. Episode counts depend on the logger cadence (regime mix by season: {Y['regimeBySeason']}); cadence strata in the JSON.

- Episodes (all 665 drives): {Y['episodes']['chg_gt10C']['n']:,} charge episodes above 10 C (median {Y['episodes']['chg_gt10C']['duration_s_p50_p95_max'][0]:.0f} s, p95 {Y['episodes']['chg_gt10C']['duration_s_p50_p95_max'][1]:.0f} s, max {Y['episodes']['chg_gt10C']['duration_s_p50_p95_max'][2]:.0f} s; {Y['episodes']['chg_gt10C']['engineOnShare'] * 100:.0f} % with the engine on; SoC p5-p95 {Y['episodes']['chg_gt10C']['soc_p5_p50_p95'][0]}-{Y['episodes']['chg_gt10C']['soc_p5_p50_p95'][2]} %; {Y['episodes']['chg_gt10C']['share_T>=35'] * 100:.0f} % at pack mean >= 35 C, {Y['episodes']['chg_gt10C']['share_T<15'] * 100:.1f} % below 15 C);
  {Y['episodes']['chg_gt20C']['n']:,} above 20 C (peak max {Y['episodes']['chg_gt20C']['peakC_p50_p95_max'][2]} C; median speed {Y['episodes']['chg_gt20C']['speed_p50']:.0f} km/h); {Y['episodes']['dis_gt20C']['n']:,} discharge episodes above 20 C (median {Y['episodes']['dis_gt20C']['duration_s_p50_p95_max'][0]:.0f} s).
  Engine-start buffer impulse (max discharge current within 2 s of an rpm onset): median {e(Y['all']['startImpulse_median_A'], 1)} A.
- **What scales with what.** Per-km rates of charge episodes, engine starts and hard accelerations do not differ between the seasons within their intervals (they follow the speed/acceleration pattern); per-hour rates fall in autumn because more time is spent stopped or slow. Discharge episodes above 20 C per 100 km are lower in autumn ({e(Y['summer']['episodes_dis_gt20C_per100km'], 1)} vs {e(Y['autumn']['episodes_dis_gt20C_per100km'], 1)}), as is the engine-start impulse (median {e(Y['summer']['startImpulse_median_A'], 0)} vs {e(Y['autumn']['startImpulse_median_A'], 0)} A): peak discharge follows high-speed driving (and partly the logger cadence).
  Ah per km by speed bin is the same in both seasons (1-20 km/h: {[x for x in Y['bySpeedBin'] if x['season'] == 'summer' and x['speedBin'] == '1-20'][0]['ahPerKm']} vs {[x for x in Y['bySpeedBin'] if x['season'] == 'autumn' and x['speedBin'] == '1-20'][0]['ahPerKm']}; 60-90 km/h: {[x for x in Y['bySpeedBin'] if x['season'] == 'summer' and x['speedBin'] == '60-90'][0]['ahPerKm']} vs {[x for x in Y['bySpeedBin'] if x['season'] == 'autumn' and x['speedBin'] == '60-90'][0]['ahPerKm']}; 90-120 km/h: {[x for x in Y['bySpeedBin'] if x['season'] == 'summer' and x['speedBin'] == '90-120'][0]['ahPerKm']} vs {[x for x in Y['bySpeedBin'] if x['season'] == 'autumn' and x['speedBin'] == '90-120'][0]['ahPerKm']}):
  **throughput per km is a speed-bin property (7-fold from 1-20 to 90-120 km/h); the season changes the speed-bin and trip-length mix, not the per-bin intensity.** Trip-length-driven: per-start Ah, warm-up count, time below temperature thresholds, hot tail (long trips). Speed/acceleration-driven: C-rate episodes, engine starts per km, micro-cycles per km.
- SoC window (drive time): p1-p99 {Y['socWindow']['summer']['p1']}-{Y['socWindow']['summer']['p99']} % summer, {Y['socWindow']['autumn']['p1']}-{Y['socWindow']['autumn']['p99']} % autumn; time at SoC >= 75 %: {[x for x in Y['socDwell_driveTimeShare'] if x['socb'] == '>=75'][0]['summer'] * 100:.1f} % vs {[x for x in Y['socDwell_driveTimeShare'] if x['socb'] == '>=75'][0]['autumn'] * 100:.1f} %.

## 6. Missed factors

| factor | PID / column | computable now | size seen here | implementation |
|---|---|---|---|---|
| Parked calendar exposure at pack T | gaps, key-off T, dash ambient | yes (modelled) | {H['parked']['parkedShareOfArrheniusTimeDose_Ea50']['est'] * 100:.0f} % of the Arrhenius time dose | state model of this study; replace dash ambient by hourly reanalysis by date |
| Time at SoC x T (calendar) | end-of-drive SoC x parked path | yes (modelled) | parked mean SoC {H['parked']['parkedSoc_hoursWeighted']['mean']} %; SoC term moves the dose by the gamma assumption (sec. 7) | SoC-weighted parked dose; report gamma 0-2 ladder |
| Unlogged driving | odometer readings in config history | yes | 16 % of km since 2026-07-24; 84 % in 2026-10-17..11-03 | odometer-interval factor; mark gaps with odometer km as "not parked" |
| Integration rule of gross throughput | current samples | yes | 4.4 % (hold vs linear sign-aware) | report both rules as a bracket |
| Probe choice (T1 vs pack mean vs coldest) | 4 probes | yes | 11 points of Ah share at 35 C; T1 +{F['probeGradient']['T1_minus_mean_C']} C | exposure by hottest AND coldest probe |
| Cell temperature gradient | probe spread | yes | mean spread {e(F['probeGradient']['meanSpread_C'], 2)} C; p95 of drive maxima {F['probeGradient']['maxSpread_p95_C']} C | gradient-hours as an exposure axis |
| I^2 R heat / current rms | current, R(T) proxy | yes (model) | {F['i2rHeat']['kWh_total']} kWh in the window, {F['i2rHeat']['meanW_driving']} W mean while driving, {F['i2rHeat']['shareOfThroughputEnergy'] * 100:.1f} % of throughput energy | already inside the thermal model |
| Charge acceptance / BMS limits | Input / Output possible power | yes ({VA['drivesWithPin']} drives) | limit falls {ft['slope_kW_perC'][0]} kW per C below 20 C | derating map by (T, SoC); binding-share monitor in winter |
| Regen-while-cold vs engine-charge-while-cold | current, rpm | yes | {cb['[5, 10)']['chargeAh_engOn'] / cb['[5, 10)']['chargeAh'] * 100:.0f} % of charge below 10 C is engine-on | split the cold index by source |
| Idle / HVAC / standstill load | speed = 0 current | yes | standstill {F['standstill']['summer']['shareOfAh'] * 100:.1f} % (summer) / {F['standstill']['autumn']['shareOfAh'] * 100:.1f} % (autumn) of Ah; engine-on share at standstill {F['standstill']['summer']['engineOnShare'] * 100:.0f} % vs {F['standstill']['autumn']['engineOnShare'] * 100:.0f} % | per-stopped-hour Ah term by ambient |
| Coolant / intake temperatures | HV coolant, battery intake air, engine IAT | partly | HV coolant at start tracks pack start (r = {F['hvCoolantVsPack']['corr_Thvc_start_vs_Tstart']}); battery intake air on {F['channels']['drivesWithBatteryIntakeAir']} drives only (-100 sentinel later) | use as Tc input where present |
| Battery fan / heater state | not logged | no | unknown | look for a fan-duty PID; else infer from tau_d changes |
| Altitude / grade | GPS altitude | {F['channels']['drivesWithGpsAltitude']} drives only | median range {F['channels']['altRange_median_m']:.0f} m | grade-resolved regen only on those drives |
| Calendar age | registration 2024-08-07 | yes | {F['packCalendarAge']['ageAtWindowEnd_days']} days old; the window is {F['packCalendarAge']['windowShareOfAge'] * 100:.0f} % of the pack's life | state it; first two winters are unobserved |
| Day / night, weekday | clock | yes | night (21-06 h) Ah share {W['dayNight']['summer']['shareOfAh_night_21to06'] * 100:.0f} % / {W['dayNight']['autumn']['shareOfAh_night_21to06'] * 100:.0f} % | kept implicitly by whole-day resampling |
| Driver style | speed derivative | yes | correlation of positive kinetic energy per m with Ah/km: {F['driverStyle']['corr_pke_vs_ahPerKm']} | covariate in the per-drive throughput model |
| Micro-cycle depth spectrum | cumulative Ah | yes | median half-cycle {Y['microCycles']['summer']['depth_median_ah']['est']} Ah (3.6 % of 5 Ah) | depth histogram per season as exposure |
| Self-heating by resistance growth | R(T) x I^2 | model only | R doubles from 25 to 0 C (extrapolated) | inside the thermal model (fR) |
| Logger cadence | sampling period | yes | episode counts and R proxy shift with cadence (R: {PV['pulseResistance']['M2_plus_time_step']['slow'][0]} % in slow regime) | cadence covariate everywhere |

## 7. Adjusted scenario model (prototype, `scenario_model.py`)

**Design.** (a) Whole calendar days are the resampling blocks (drive sequence, clock times, gaps, per-slice current statistics stay intact). Pools: summer-pattern = May-Aug days ({m['pools']['summer']} eligible days, {m['poolDrives']['summer']} drives), autumn/cold-season pattern = Sep-Nov days ({m['pools']['autumn']} days, {m['poolDrives']['autumn']} drives).
Excluded days: {m['excludedDays']} ("ambiguous logging" 2026-05-19..06-08 is an ASSUMPTION; "unlogged" follows the odometer). Season map of the primary scenario: Jun-Aug summer pattern, May and Sep half/half, Oct-Apr autumn pattern (owner statement).
(b) Climate: the repo's own monthly normals (`seasonalLife.assumptions.monthlyTempC`, Kyiv, user-supplied external climatology; no external lookup was made), interpolated to the day; each source day keeps its own anomaly. The reconstructed window ambient is {m['windowAmbientBiasVsNormalC']} C vs those normals on average.
(c) Temperature transform of a source day placed in a target month: ambient shift = target daily mean - source daily mean, applied to every ambient reading of that day; pack temperature from the state model (park: tau_p, diurnal term, offset by season, winter offset = autumn fit; drive: I^2 fR(T) heating + relaxation to Tc = c0 + c1 x ambient);
R(T) scaling of the heat through the fitted Ea_R; throughput per km NOT raised in the cold by default (kappa = 0, data) with the M28 range as sensitivity; charge derating = the logged limit map linearly extrapolated in temperature, charge above the cap kept at the capped rate (exposure-conservative); the driving itself (speeds, currents, SoC) is unchanged.
Engine-on share is not transformed (it rises about 0.8 points per C of cooling in the data; its throughput consequence is inside kappa). (d) Annual distance: the primary scenario tilts the day draw (exponential tilt on day km) so that the expected distance equals the odometer lifetime mean {cl['annualKm']:,} km; the untilted version gives {t3(SC['S2u_balanced_untilted']['annual_km'])} km.

**Replay validation.** The observed eligible day sequence replayed with simulated (not read) pack temperature: Ah share >= 35 C {rp['ahShare_ge35_sim_obs'][0] * 100:.1f} % simulated vs {rp['ahShare_ge35_sim_obs'][1] * 100:.1f} % observed; below 15 C {rp['ahShare_lt15_sim_obs'][0] * 100:.2f} % vs {rp['ahShare_lt15_sim_obs'][1] * 100:.2f} %;
cycle Arrhenius factor (Ea 50) {rp['arrCycleAF_Ea50_sim_obs'][0]:.3f} vs {rp['arrCycleAF_Ea50_sim_obs'][1]:.3f}; starts below 15 C {rp['warmups_lt15_sim_obs'][0]:.0f} vs {rp['warmups_lt15_sim_obs'][1]}.

**Scenario grid** (mean [2.5 %, 97.5 %] over {m['draws']} day-block draws; the interval holds estimation and one-year realisation variability, NOT assumption uncertainty). Scenario notes:
""" + '\n'.join(f"- `{k}`: {SC[k]['note']}" for k in names) + "\n\n" + tbl([
    ('annual km', 'annual_km', 0, 1), ('drives per year', 'drives', 0, 1), ('Ah throughput', 'ah_throughput', 0, 1),
    ('GTC, 5 Ah rated basis', 'gtc_5Ah_rated', 0, 1), ('FCE, 5 Ah rated basis', 'fce_5Ah_rated', 0, 1), ('GTC, 2.1 kWh legacy basis', 'gtc_2p1kWh_legacy', 0, 1), ('FCE, 2.1 kWh legacy basis', 'fce_2p1kWh_legacy', 0, 1),
    ('GTC per km (5 Ah)', 'gtc_5Ah_per_km', 4, 1), ('Ah share, pack < 10 C, %', 'ahShare_T_lt10', 1, 100), ('Ah share, pack < 0 C, %', 'ahShare_T_lt0', 2, 100), ('Ah share, pack >= 35 C, %', 'ahShare_T_ge35', 1, 100),
    ('hot-tail Ah >= 35 C', 'hotTail_ah_ge35', 0, 1), ('hot-tail Ah >= 40 C', 'hotTail_ah_ge40', 0, 1), ('charge Ah, pack < 10 C', 'coldCharge_ah_lt10', 0, 1), ('charge Ah, pack < 0 C', 'coldCharge_ah_lt0', 0, 1),
    ('charge Ah, pack < -10 C', 'coldCharge_ah_lt-10', 1, 1), ('cold-charge index < 10 C, Ah x C (derated)', 'coldChargeStress_AhxC_lt10', 0, 1), ('same, no derating', 'coldChargeStress_AhxC_lt10_noDerating', 0, 1),
    ('cold-charge index < 0 C, Ah x C (derated)', 'coldChargeStress_AhxC_lt0', 0, 1), ('charge Ah above the extrapolated limit', 'chargeAh_aboveExtrapolatedLimit_lt10', 1, 1),
    ('starts with pack < 15 C', 'warmups_Tstart_lt15', 0, 1), ('starts with pack < 0 C', 'starts_Tstart_lt0', 0, 1), ('Ah while pack < 15 C', 'ah_in_warmup_lt15', 0, 1),
    ('cycle Arrhenius factor, Ea 50', 'arrCycleAF_Ea50', 3, 1), ('cycle dose, 25 C-equivalent Ah, Ea 50', 'arrCycleDose_AhEq_Ea50', 0, 1),
    ('calendar dose driving, 25 C-eq. h, Ea 50', 'arrCalendar_driveHoursEq_Ea50', 0, 1), ('calendar dose parked, 25 C-eq. h, Ea 50', 'arrCalendar_parkedHoursEq_Ea50', 0, 1),
    ('parked dose, SoC-weighted (gamma 1)', 'arrCalendar_parked_SoCweighted_hoursEq_Ea50', 0, 1), ('year-mean pack Arrhenius factor, Ea 40', 'arrCalendarAF_year_Ea40', 3, 1), ('Ea 50', 'arrCalendarAF_year_Ea50', 3, 1), ('Ea 60', 'arrCalendarAF_year_Ea60', 3, 1),
    ('parked share of calendar dose, %', 'parkedShareOfCalendarDose_Ea50', 1, 100), ('mean parked pack T, C', 'parked_meanPackT', 1, 1), ('parked hours < 0 C', 'parked_hours_lt0', 0, 1), ('parked hours >= 30 C', 'parked_hours_ge30', 0, 1),
    ('engine starts', 'engine_starts', 0, 1), ('charge episodes > 10 C', 'episodes_chg_gt10C', 0, 1), ('charge episodes > 20 C', 'episodes_chg_gt20C', 0, 1), ('discharge episodes > 20 C', 'episodes_dis_gt20C', 0, 1),
    ('coldest start of the year, C', 'coldest_start_T', 1, 1)]) + f"""

Ah by pack-temperature bin and by SoC bin for every scenario: `results/scenario_grid.csv` (metrics `ah_T_*`, `ah_SoC_*`); fig. 1-4.

**Reading.**
- Distance: the naive annualisation of the window (S0) gives {t3(S0['annual_km'])} km; the untilted balanced year {t3(SC['S2u_balanced_untilted']['annual_km'])} km (above the odometer lifetime mean {cl['annualKm']:,}: the Sep-Nov pool of {m['pools']['autumn']} eligible days contains one multi-day long trip, and the unlogged factor adds {(m['odoFactor']['autumn'] - 1) * 100:.0f} %); the interval ({(SC['S2u_balanced_untilted']['annual_km'][1] / SC['S2u_balanced_untilted']['annual_km'][0] - 1) * 100:+.0f} % / {(SC['S2u_balanced_untilted']['annual_km'][2] / SC['S2u_balanced_untilted']['annual_km'][0] - 1) * 100:+.0f} %) shows that **annual distance is not identified by a half-year window**, which is why the primary scenario is anchored on the odometer.
- Throughput: on the same {cl['annualKm']:,} km the balanced year needs {t3(S2['gtc_5Ah_rated'])} GTC (5 Ah) = {t3(gtc21_S2)} GTC (2.1 kWh basis), i.e. {S2['gtc_5Ah_per_km'][0]:.4f} GTC/km against {S0['gtc_5Ah_per_km'][0]:.4f} for the window annualisation: the autumn-pattern months raise the per-km intensity by {(S2['gtc_5Ah_per_km'][0] / S0['gtc_5Ah_per_km'][0] - 1) * 100:.0f} %.
- Comparison with the current blocks (2.1 kWh basis; own integration rule is {zoh:.3f} x the project rule, so divide own values by it): `cycleLife` {min(p['rate'] for p in cl['projections']):,}-{max(p['rate'] for p in cl['projections']):,} GTC/yr (observed mix {[p['rate'] for p in cl['projections'] if p['label'] == 'Observed logged mix'][0]:,}), `seasonalLife` {sl['rate']['lo']:,}-{sl['rate']['hi']:,}; S2 on the project rule: {gtc21_S2[0] / zoh:,.0f} [{gtc21_S2[1] / zoh:,.0f}, {gtc21_S2[2] / zoh:,.0f}].
  The point value for the owner-expected year is above the observed-mix row by {(gtc21_S2[0] / zoh / [p['rate'] for p in cl['projections'] if p['label'] == 'Observed logged mix'][0] - 1) * 100:.0f} % and above the M28 mid by {(gtc21_S2[0] / zoh / sl['rate']['mid'] - 1) * 100:.0f} %, **but the day-block interval contains both current values**: on annual throughput the current blocks are not contradicted, they are unsupported (no interval, and right for partly wrong reasons: M28 adds a cold multiplier the data do not show, while it misses the per-start term of short trips and the unlogged km).
  They **overstate the cold-cycle share** (M28 {sl['platingCycleShare'] * 100:.1f} % of cycles below 10 C vs {t3(S2['ahShare_T_lt10'], 1, 100)} % here; {t3(S3b['ahShare_T_lt10'], 1, 100)} % in a cold and {t3(S3c['ahShare_T_lt10'], 1, 100)} % in a severe winter), **overstate the hot share for a full year** (Ah at modelled pack mean >= 35 C: {t3(S0['ahShare_T_ge35'], 1, 100)} % for the annualised window vs {t3(S2['ahShare_T_ge35'], 1, 100)} % in S2; the state model reads about 6 points low at this tail, observed window {H['packMean']['>=35C']['ahShare']['est'] * 100:.0f} %) and **understate the calendar thermal dose** (M28 factor {sl['calendarAnnualFactor']} vs {t3(S2['arrCalendarAF_year_Ea50'], 2)}).
- Cold charge: a normal winter with autumn-like driving multiplies the window's cold-charge index (annualised S0: {t3(S0['coldChargeStress_AhxC_lt10'])} Ah x C below 10 C) by about {S2['coldChargeStress_AhxC_lt10'][0] / S0['coldChargeStress_AhxC_lt10'][0]:.0f}; charge below 0 C goes from zero observed to {t3(S2['coldCharge_ah_lt0'])} Ah per year (cold winter {t3(S3b['coldCharge_ah_lt0'])}, severe {t3(S3c['coldCharge_ah_lt0'])}).
  With the linearly extrapolated limit map only {t3(S2['chargeAh_aboveExtrapolatedLimit_lt10'], 1)} Ah per year would exceed the cap in S2 ({t3(S3c['chargeAh_aboveExtrapolatedLimit_lt10'], 1)} in the severe winter): with the extrapolated map the index below 10 C is {t3(S2['coldChargeStress_AhxC_lt10'])} against {t3(S2['coldChargeStress_AhxC_lt10_noDerating'])} without any cap in S2, and {t3(S3c['coldChargeStress_AhxC_lt10'])} against {t3(S3c['coldChargeStress_AhxC_lt10_noDerating'])} in the severe winter: the logged demand already sits at or below the limit, so derating as extrapolated barely changes the exposure count. Mechanism-level risk (plating) is not assessed.
- Calendar: parked time carries {t3(S2['parkedShareOfCalendarDose_Ea50'], 1, 100)} % of the Arrhenius time dose in every scenario; +3 C in summer raises the year factor by {(SC['S4_hot_summer_plus3']['arrCalendarAF_year_Ea50'][0] / S2['arrCalendarAF_year_Ea50'][0] - 1) * 100:.0f} %, a severe winter lowers it by {(1 - S3c['arrCalendarAF_year_Ea50'][0] / S2['arrCalendarAF_year_Ea50'][0]) * 100:.0f} %.
- Distance scenarios: 12k vs 25k km changes GTC by {SC['S5_high_km_25k']['gtc_5Ah_rated'][0] / SC['S6_low_km_12k']['gtc_5Ah_rated'][0]:.2f}x for {SC['S5_high_km_25k']['annual_km'][0] / SC['S6_low_km_12k']['annual_km'][0]:.2f}x the distance (GTC/km {SC['S6_low_km_12k']['gtc_5Ah_per_km'][0]:.3f} vs {SC['S5_high_km_25k']['gtc_5Ah_per_km'][0]:.3f}): extra distance comes as long trips with low per-km turnover but a larger hot tail ({t3(SC['S5_high_km_25k']['hotTail_ah_ge35'])} vs {t3(SC['S6_low_km_12k']['hotTail_ah_ge35'])} Ah >= 35 C).

**Global sensitivity to assumptions** (S2, one fixed day sequence; {SE_['sobol']['evaluations']:,} model runs; uniform ASSUMPTION ranges listed in `results/sensitivity.json`; fig. 5-8). Total-order Sobol indices (largest four) and the spread of each output over the assumption ranges:

| output | mean [2.5 %, 97.5 %] over assumptions | dominant assumptions (total-order index) |
|---|---|---|
""" + '\n'.join(f"| {y} | {SE_['sobol']['outputs'][y]['mean']:,.4g} [{SE_['sobol']['outputs'][y]['p2.5']:,.4g}, {SE_['sobol']['outputs'][y]['p97.5']:,.4g}] | {so(y)} |" for y in SE_['sobol']['outputs']) + f"""

Reading: winter ambient dominates every cold output, followed by the parked time constant and the winter parking offset; the charge-derating multiplier and the R(T) extrapolation are minor for the index as defined (they matter for mechanism, not for the count);
the hot share is governed by the in-drive coolant-air slope c1 (cabin air is unlogged); annual GTC by the unlogged-distance factor and the cold-throughput slope kappa; the calendar dose by tau_p, c1 and winter ambient. The ageing activation energy Ea changes the cycle dose strongly but the year-total calendar dose little (hot and cold halves of the year offset around the 25 C reference).
For the cold outputs the assumption spread (e.g. cold-charge index {SE_['sobol']['outputs']['coldChargeStress_AhxC_lt10']['p2.5']:,.0f}-{SE_['sobol']['outputs']['coldChargeStress_AhxC_lt10']['p97.5']:,.0f}) is several times wider than the day-block interval ({S2['coldChargeStress_AhxC_lt10'][1]:,.0f}-{S2['coldChargeStress_AhxC_lt10'][2]:,.0f}): **the scenario uncertainty is structural, not statistical.**

**Predictive layer for the observable proxies** (`predictive.py`, `results/predictive.json`). Model: ln R = a + (Ea_R/R)(1/T - 1/Tref) + b SoC + c cadence + beta t + delta step(2026-09-30).
- Own pulse proxy, {PV['pulseResistance']['M2_plus_time_step']['n']} drives / {PV['pulseResistance']['M2_plus_time_step']['nDays']} days: trend {PV['pulseResistance']['M1_plus_time']['t_days'][0]:+.1f} %/yr [{PV['pulseResistance']['M1_plus_time']['t_days'][1]:+.1f}, {PV['pulseResistance']['M1_plus_time']['t_days'][2]:+.1f}] without the step; with the step: trend {PV['pulseResistance']['M2_plus_time_step']['t_days'][0]:+.1f} %/yr [{PV['pulseResistance']['M2_plus_time_step']['t_days'][1]:+.1f}, {PV['pulseResistance']['M2_plus_time_step']['t_days'][2]:+.1f}], step {PV['pulseResistance']['M2_plus_time_step']['post'][0]:+.1f} % [{PV['pulseResistance']['M2_plus_time_step']['post'][1]:+.1f}, {PV['pulseResistance']['M2_plus_time_step']['post'][2]:+.1f}]. No trend is established and none is excluded (window too short).
- Loaded p95 cell spread (master column): trend {PV['cellSpread']['time_only']['t_days'][0]:+.1f} mV/yr [{PV['cellSpread']['time_only']['t_days'][1]:+.1f}, {PV['cellSpread']['time_only']['t_days'][2]:+.1f}] without the step, {PV['cellSpread']['time_and_step']['t_days'][0]:+.1f} [{PV['cellSpread']['time_and_step']['t_days'][1]:+.1f}, {PV['cellSpread']['time_and_step']['t_days'][2]:+.1f}] with it (step {PV['cellSpread']['time_and_step']['post'][0]:+.1f} mV [{PV['cellSpread']['time_and_step']['post'][1]:+.1f}, {PV['cellSpread']['time_and_step']['post'][2]:+.1f}]): {(1 - PV['cellSpread']['time_and_step']['t_days'][0] / PV['cellSpread']['time_only']['t_days'][0]) * 100:.0f} % of the apparent trend is absorbed by the step at the logger-change date. Model-derived association; cause unidentified.
- Hold-out by month (fit May-Aug, predict Sep-Nov resistance): mean log error {PV['holdoutByMonth_resistance']['test']['meanLogError_pct']['est']:+.2f} % [{PV['holdoutByMonth_resistance']['test']['meanLogError_pct']['lo']:+.2f}, {PV['holdoutByMonth_resistance']['test']['meanLogError_pct']['hi']:+.2f}]; but +{PV['holdoutByMonth_resistance']['test']['byTband'][0]['meanErr_pct']} % in the 5-15 C band (n = {PV['holdoutByMonth_resistance']['test']['byTband'][0]['n']}): the summer-fitted Arrhenius slope already under-predicts the coldest data, a first sign that one activation energy will not hold below 10 C.
- Identification: correlation of calendar time with cumulative Ah {PV['identification']['corr_calendarDays_vs_cumAh']}, with Arrhenius-weighted cumulative Ah {PV['identification']['corr_calendarDays_vs_cumArrheniusAh']}; variance inflation of the time term when cumulative Ah is added: {PV['identification']['VIF_time_when_cumAh_added']}. **Calendar and cycle ageing cannot be separated on one vehicle by regression**; only their sum is estimable, and the step shares variance with it (correlation {PV['identification']['corr_calendarDays_vs_step']}).
- Power: day-residual sd {PV['power']['dayResidual_sd_log'] * 100:.1f} %, lag-1 autocorrelation {PV['power']['dayResidual_lag1_autocorr']}. Minimum detectable resistance trend (80 % power): {PV['power']['projection']['span183d_withStep']['mde80_pctPerYear']} %/yr now with the step ({PV['power']['projection']['span183d_noStep']['mde80_pctPerYear']} without); {PV['power']['projection']['span365d_withStep']['mde80_pctPerYear']} %/yr at one year ({PV['power']['projection']['span365d_noStep']['mde80_pctPerYear']} without the step); {PV['power']['projection']['span730d_withStep']['mde80_pctPerYear']} %/yr at two years.
- Proposed form for the full year: a state-space model per proxy, y_t = f(T_t, SoC_t, I_t, cadence_t) + x_t + step_t + e_t, with latent x_t driven by the exposure doses of this study, x_t = x_(t-1) + beta_cal dDoseCal_t + beta_cyc dDoseCyc_t + w_t; because the two doses are collinear, fit beta on ONE combined dose with the split fixed by a prior ratio ladder (e.g. 30/50/70 % calendar) and report the ladder; a shared latent across resistance and spread; predictive intervals for the proxies only.
  What the full year adds: temperature range down to sub-zero (identifies R(T) curvature, the limit map and the parking offset), decorrelation of temperature from calendar time (the season returns: correlation of time with 1/T is {PV['identification']['corr_calendarDays_vs_invT']} now), a second pass through the same temperatures (May 2027 vs May 2026 at matched T is the cleanest trend test), and distance from the step date. What remains unidentified: calendar vs cycle split, capacity fade (no observable), cell-level behaviour, and any effect of the unlogged 16 %.

## 8. Recommendations (ranked) and what to pre-register now

1. **Anchor distance and coverage on the odometer.** Record the dash odometer at every ingestion (already standing) and add a per-interval logged-share stage; mark gaps that contain odometer km as "not parked". Largest single bias found (16 % of km; one false 351 h park).
2. **Parked temperature.** Add hourly reanalysis ambient by date (free, retroactive to 2024-08-07, covers the two unobserved winters) and a cheap in-car logger near the pack for 2-4 weeks per season to calibrate the offset (+1.2 / +3.4 C here) and tau_p. Parked time is about 90 % of the calendar dose and the offset is the second lever of cold exposure.
3. **Replace class x km by the day-block sequence model** with the state model; report the joint exposure (Ah by pack T, SoC, C-rate; parked hours by T and SoC), calendar and cycle dose separated, both capacity bases, odometer-anchored distance, and the assumption tornado beside every scenario.
4. **Cold monitoring from the first frost:** per drive the charge-limit map by (coldest probe, SoC), the share of charge seconds at >= 80 % of the limit, charge Ah and Ah x C below 10 / 5 / 0 / -10 C split engine-on vs regeneration, and the warm-up curve. Keep the limit PIDs in the logging profile at the highest affordable rate (they are sparse: 120 s hold here).
5. **Reference drive protocol** (monthly, same route, after >= 12 h park, noted ambient): gives matched-condition resistance / spread points and a clean cold-start warm-up curve; the cheapest gain in trend power.
6. **Report throughput as a bracket of integration rules** (hold vs linear sign-aware, 4.4 %), and exposure by pack mean, hottest and coldest probe.
7. **Fix the logging profile for the whole winter** (no PID-set or unit change; if unavoidable, log the date as a pre-declared step).
8. **Validation plan:** hold-out by month (done here for Sep-Nov: start MAE {fr['holdout_summerFit_autumnFreeRun']['mae_Tstart']} C); rolling-origin predictive checks each ingestion; update triggers below.

**Pre-register now (before winter data), so that winter is a true out-of-sample test** (frozen in `results/thermal_params.json`, `results/scenario_results.json`):
- Frozen parameters: tau_p {pkp['tau_h']} h, offsets +{pkp['offset_summer_C']} / +{pkp['offset_autumn_C']} C, alpha {drv['alpha_C_per_A2h'][0]:.5f}, tau_d {drv['tau_d_h'][0]:.3f} h, Tc = {drv['c0_C'][0]:.2f} + {drv['c1'][0]:.3f} A, Ea_R {R_['EaR_kJmol']} kJ/mol, limit map {ft['pin_at_0C_soc60_kW'][0]} + {ft['slope_kW_perC'][0]} T {ft['slope_kW_perSocPt'][0]:+} (SoC - 60) kW.
- Predictions to score on Dec-Feb drives (day-clustered): (P1) free-run start-temperature MAE <= 3 C and |bias| <= 2 C; (P2) Ah share below 10 C within the S2-S3b band for the realised ambient; (P3) resistance proxy at 0 C = {R_['ratio_R_0C_vs_25C'][0]} x R(25) [{R_['ratio_R_0C_vs_25C'][1]}, {R_['ratio_R_0C_vs_25C'][2]}] (expected to FAIL high if the slope steepens);
  (P4) charge limit at coldest probe 0 C and SoC 60 %: {ft['pin_at_0C_soc60_kW'][0]} kW [{ft['pin_at_0C_soc60_kW'][1]}, {ft['pin_at_0C_soc60_kW'][2]}], at -10 C: {ft['pin_at_0C_soc60_kW'][0] - 10 * ft['slope_kW_perC'][0]:.1f} kW; (P5) Ah per km at matched trip length and speed not higher than in autumn (kappa = 0) against the M28 alternative +6..16 % per 10 C;
  (P6) peak charge C-rate below 0 C <= the limit-map value; (P7) engine-on share +0.8 points per C of cooling.
- Update triggers: a prediction outside its band on >= 10 drives / 5 days; any pack reading below 0 C (first sub-zero data: refit R(T) and the limit map with a curvature term); a change of the logged-share factor by more than 5 points; the 2027-02-11 and 2027-05-11 looks (N-01).
- Decision rule: predictions are scored before any refit; refits are reported as new versions with the old predictions kept.

## Limits

One vehicle, one driver, one half-year; summer-heavy; parked temperature never logged; ambient from an uncalibrated vehicle sensor at drives only; cabin / coolant-air temperature and fan state unlogged; state model biased low at both temperature tails by a few points of Ah share; day anomalies treated as exchangeable across months; driving behaviour assumed unchanged in the cold
(owner expectation, untested); unlogged driving assumed to resemble logged driving; all thresholds are analysis bands, not identified BMS or damage thresholds; capacity bases and the 20,000 GTC threshold are verified:false; no ageing, life or SOH statement is made.

## Files (all under `analyses/exposure_scenarios_2026-11-16/`)

`extract_1hz.py`, `common.py`, `build_drives.py`, `build_slices.py`, `thermal.py`, `thermal_model.py`, `descriptives.py`, `scenario_model.py`, `sensitivity.py`, `predictive.py`, `make_report.py`;
`results/`: `drives.csv`, `crate_events.csv`, `pulse_R.csv`, `warmup_cold_starts.csv`, `slices.npz`, `validation.json`, `odo_check.json`, `thermal_params.json`, `descriptives.json`, `scenario_results.json`, `scenario_grid.csv`, `scenario_draws.npz`, `sensitivity.json`, `predictive.json`;
`figures/`: fig1-fig11 (SVG).

![fig1](figures/fig1_ah_by_pack_temperature.svg)
![fig2](figures/fig2_annual_gtc.svg)
![fig3](figures/fig3_cold_charge_stress.svg)
![fig4](figures/fig4_calendar_af.svg)
![fig5](figures/fig5_tornado_cold_charge.svg)
![fig6](figures/fig6_tornado_calendar.svg)
![fig7](figures/fig7_tornado_gtc.svg)
![fig8](figures/fig8_tornado_hot_share.svg)
![fig9](figures/fig9_bms_charge_limit.svg)
![fig10](figures/fig10_cooldown_validation.svg)
![fig11](figures/fig11_month_structure.svg)
""")
open(os.path.join(HERE, 'report.md'), 'w', encoding='utf-8').write(''.join(T))
print('report written', len(''.join(T)))
