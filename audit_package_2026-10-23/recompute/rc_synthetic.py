"""RC stream: synthetic known-answer and invariance tests run against BOTH the independent implementation (rc_lib.drive_quantities) and the
PRODUCTION per-drive builder (compute_drive_summary_v6._v5_analyze_bytes, imported from the isolated work copy and called on synthetic CSV
bytes) and the production Ah integrator (tools/ah_throughput.ah_from_bytes). Writes rc_synthetic.json.
Usage: python rc_synthetic.py <work_dir>"""
import sys, os, io, json, tempfile, importlib.util
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rc_lib
work = sys.argv[1]
os.chdir(work); sys.path.insert(0, work)
import compute_drive_summary_v6 as V6                        # production (work copy)
spec = importlib.util.spec_from_file_location('ah_tp', os.path.join(work, 'tools', 'ah_throughput.py'))
AH = importlib.util.module_from_spec(spec); spec.loader.exec_module(AH)

C = rc_lib.COLS


def clock(sec):
    sec = np.asarray(sec, float) % 86400
    h = (sec // 3600).astype(int); m = ((sec % 3600) // 60).astype(int); s = sec % 60
    return ['%02d:%02d:%06.3f' % (a, b, c) for a, b, c in zip(h, m, s)]


def make_csv(t, I=None, V=None, soc=None, odo=None, ttq=None, rpm=None, t_soc=None, t_odo=None, sparse=False, order=None, t_V=None):
    """wide logger-like CSV. dense: one row per t with I and V; sparse: separate rows per PID (as the Car Scanner logger writes)."""
    rows = []
    def add(tt, col, vals):
        for a, b in zip(tt, vals):
            rows.append({'_t': a, col: b})
    if sparse:
        if I is not None: add(t, C['I'], I)
        if V is not None: add(t if t_V is None else t_V, C['V'], V)
        if ttq is not None: add(t, C['ttq'], ttq)
        if rpm is not None: add(t, C['rpm'], rpm)
    else:
        for i, a in enumerate(t):
            r = {'_t': a}
            if I is not None: r[C['I']] = I[i]
            if V is not None and t_V is None: r[C['V']] = V[i]
            if ttq is not None: r[C['ttq']] = ttq[i]
            if rpm is not None: r[C['rpm']] = rpm[i]
            rows.append(r)
        if V is not None and t_V is not None: add(t_V, C['V'], V)
    if soc is not None: add(t if t_soc is None else t_soc, C['soc'], soc)
    if odo is not None: add(t if t_odo is None else t_odo, C['odo'], odo)
    df = pd.DataFrame(rows)
    df = df.sort_values('_t', kind='mergesort').reset_index(drop=True) if order is None else df.iloc[order(len(df))].reset_index(drop=True)
    df.insert(0, 'time', clock(df.pop('_t').to_numpy()))
    return df.to_csv(index=False).encode('utf-8')


def run_both(b):
    p = V6._v5_analyze_bytes(b, 'synthetic.csv')
    a = AH.ah_from_bytes(b)
    with tempfile.NamedTemporaryFile(delete=False, suffix='.csv') as fh:
        fh.write(b); path = fh.name
    try:
        r = rc_lib.drive_quantities(path)
    finally:
        os.unlink(path)
    return p, a, r


KEYS = ['gross_discharge_kwh', 'gross_charge_kwh', 'gross_throughput_kwh', 'net_draw_kwh', 'n_sign_crossings', 'integr_time_h', 'duration_s', 'distance_km', 'soc_start', 'soc_end', 'rf_efc']


def pick(p, a, r):
    o = {'prod': {k: p.get(k) for k in KEYS if k in p}, 'prodAh': {k: a.get(k) for k in ('ah_discharge', 'ah_charge', 'reason')},
         'rc': {k: r.get(k) for k in KEYS + ['ah_discharge', 'ah_charge'] if k in r}}
    o['prod']['energy_null_reason'] = p.get('energy_null_reason')
    return o


def close(x, y, tol):
    if x is None or y is None or (isinstance(x, float) and np.isnan(x)) or (isinstance(y, float) and np.isnan(y)):
        return x is None and y is None or (x is not None and y is not None and np.isnan(x) and np.isnan(y))
    return abs(float(x) - float(y)) <= tol


T = {}
base = 12 * 3600.0
# T1 constant discharge 10 A at 360 V, 1 Hz, 3600 samples -> 3599 s span
t = base + np.arange(3600.0)
b = make_csv(t, I=np.full(3600, -10.0), V=np.full(3600, 360.0))
p, a, r = run_both(b)
exp = 10 * 360 / 1000 * 3599 / 3600
T['T1_constant_known_answer'] = {'expected_kwh': exp, 'expected_ah': 10 * 3599 / 3600, **pick(p, a, r),
                                 'pass_prod': close(p['gross_discharge_kwh'], exp, 5e-5) and close(a['ah_discharge'], 10 * 3599 / 3600, 1e-9),
                                 'pass_rc': close(r['gross_discharge_kwh'], exp, 1e-9) and close(r['ah_discharge'], 10 * 3599 / 3600, 1e-9)}
# T2 single crossing interval +10 kW -> -10 kW in 1 s (documented M229 example: gross 0.00138889 kWh)
t = base + np.array([0.0, 1.0]); V = np.array([400.0, 400.0]); I = -np.array([25.0, -25.0])
for extra in range(1):
    t3 = base + np.array([0.0, 1.0, 2.0]); I3 = -np.array([25.0, -25.0, -25.0]); V3 = np.full(3, 400.0)   # 3 samples (production needs > 2 I samples)
b = make_csv(t3, I=I3, V=V3)
p, a, r = run_both(b)
exp_d, exp_c = 10 * 0.5 / 2 / 3600, 10 * 0.5 / 2 / 3600 + 10 * 1 / 3600
T['T2_zero_crossing_known_answer'] = {'expected_discharge_kwh': exp_d, 'expected_charge_kwh': exp_c, **pick(p, a, r),
                                      'pass_prod': close(p['gross_discharge_kwh'], exp_d, 5e-5) and close(p['gross_charge_kwh'], exp_c, 5e-5) and p['n_sign_crossings'] == 1,
                                      'pass_rc': close(r['gross_discharge_kwh'], exp_d, 1e-12) and close(r['gross_charge_kwh'], exp_c, 1e-12)}
# T3 sinusoid: piecewise-linear |P| integral vs analytic continuous value (convergence with cadence)
conv = {}
for dt in (0.25, 1.0, 2.0, 4.0):
    t = base + np.arange(0, 600 + 1e-9, dt)
    P = 20 * np.sin(2 * np.pi * (t - base) / 30.0)          # kW, 30 s period
    I = -P * 1000 / 360.0
    b = make_csv(t, I=I, V=np.full(len(t), 360.0))
    p, a, r = run_both(b)
    exact = 20 * 2 / np.pi * 600 / 3600                      # mean |sin| = 2/pi
    conv[str(dt)] = {'exact_gross_kwh': exact, 'prod': p['gross_throughput_kwh'], 'rc': r['gross_throughput_kwh'], 'rc_zoh_left': r['alt_zoh_left_thr'],
                     'prod_rel_err': p['gross_throughput_kwh'] / exact - 1, 'zoh_rel_err': r['alt_zoh_left_thr'] / exact - 1}
T['T3_sinusoid_cadence_convergence'] = conv
# T4 interval subdivision (redundant interpolated knots) on a piecewise-linear current with crossings, constant V
t = base + np.arange(0, 120.0, 2.0); rng = np.random.default_rng(42); I = rng.normal(0, 40, len(t))
b0 = make_csv(t, I=I, V=np.full(len(t), 355.0))
tm = np.sort(np.concatenate([t, t[:-1] + 1.0])); Im = np.interp(tm, t, I)
b1 = make_csv(tm, I=Im, V=np.full(len(tm), 355.0))
p0, a0, r0 = run_both(b0); p1, a1, r1 = run_both(b1)
T['T4_subdivision_invariance'] = {'prod_before': p0['gross_throughput_kwh'], 'prod_after': p1['gross_throughput_kwh'], 'rc_before': r0['gross_throughput_kwh'], 'rc_after': r1['gross_throughput_kwh'],
                                  'prodAh_before': a0['ah_discharge'] + a0['ah_charge'], 'prodAh_after': a1['ah_discharge'] + a1['ah_charge'],
                                  'pass_prod': close(p0['gross_throughput_kwh'], p1['gross_throughput_kwh'], 1e-4) and close(a0['ah_discharge'], a1['ah_discharge'], 1e-9),
                                  'pass_rc': close(r0['gross_throughput_kwh'], r1['gross_throughput_kwh'], 1e-12),
                                  'note': 'midpoints inserted exactly on the linear interpolant: an exact piecewise-linear integrator must be invariant (crossings included)'}
# T4b subdivision with VARYING voltage (P = I*V is not linear between knots; nearest-V pairing)
Vv = 340 + 20 * np.sin((t - base) / 10)
b0 = make_csv(t, I=I, V=Vv); Vm = np.interp(tm, t, Vv); b1 = make_csv(tm, I=Im, V=Vm)
p0, _, r0 = run_both(b0); p1, _, r1 = run_both(b1)
T['T4b_subdivision_varyingV'] = {'prod_before': p0['gross_throughput_kwh'], 'prod_after': p1['gross_throughput_kwh'], 'rc_before': r0['gross_throughput_kwh'], 'rc_after': r1['gross_throughput_kwh'],
                                 'relChange_prod': p1['gross_throughput_kwh'] / p0['gross_throughput_kwh'] - 1, 'note': 'expected small change: the product of two linear signals is quadratic'}
# T5 timestamp shift: +3 h, and a shift that makes the drive cross midnight
t = base + np.arange(0, 1800.0, 1.0); I = -30 + 20 * np.sin((t - base) / 50); soc = 60 - (t - base) / 1800 * 5
odo = 100 + (t - base) / 1800 * 20
b0 = make_csv(t, I=I, V=np.full(len(t), 360.0), soc=np.round(soc * 2) / 2, odo=odo)
res5 = {}
for nm, sh in (('plus3h', 3 * 3600.0), ('crossMidnight', 86400 - base - 900.0), ('startAt0000', 86400 - base)):
    b1 = make_csv(t + sh, I=I, V=np.full(len(t), 360.0), soc=np.round(soc * 2) / 2, odo=odo)
    p0, _, r0 = run_both(b0); p1, _, r1 = run_both(b1)
    res5[nm] = {'prod_equal': all(close(p0.get(k), p1.get(k), 1e-9) for k in ('gross_throughput_kwh', 'duration_s', 'distance_km', 'soc_end', 'integr_time_h')),
                'rc_equal': all(close(r0.get(k), r1.get(k), 1e-9) for k in ('gross_throughput_kwh', 'duration_s', 'distance_km', 'soc_end', 'integr_time_h')),
                'prod_duration': p1['duration_s'], 'prod_thr': p1['gross_throughput_kwh'], 'rc_duration': r1['duration_s']}
T['T5_timestamp_shift'] = res5
# T6 unit scaling: I x 2 -> energy and Ah x 2; V within band x 1.1 -> energy x 1.1
b2 = make_csv(t, I=2 * I, V=np.full(len(t), 360.0)); b3 = make_csv(t, I=I, V=np.full(len(t), 396.0))
p0, a0, r0 = run_both(b0); p2, a2, r2 = run_both(b2); p3, _, r3 = run_both(b3)
T['T6_unit_scaling'] = {'prod_ratio_I2': p2['gross_throughput_kwh'] / p0['gross_throughput_kwh'], 'prodAh_ratio_I2': (a2['ah_discharge'] + a2['ah_charge']) / (a0['ah_discharge'] + a0['ah_charge']),
                        'prod_ratio_V1p1': p3['gross_throughput_kwh'] / p0['gross_throughput_kwh'], 'rc_ratio_I2': r2['gross_throughput_kwh'] / r0['gross_throughput_kwh'],
                        'rc_ratio_V1p1': r3['gross_throughput_kwh'] / r0['gross_throughput_kwh']}
# T6b voltage above the 450 V band (e.g. a logger that reports in a different unit/scale) silently drops pairs
b4 = make_csv(t, I=I, V=np.full(len(t), 460.0)); p4, a4, r4 = run_both(b4)
T['T6b_voltage_outside_band'] = {'prod_thr': p4.get('gross_throughput_kwh'), 'prod_null_reason': p4.get('energy_null_reason'), 'prodAh_reason': a4['reason'], 'rc_thr': r4.get('gross_throughput_kwh')}
# T7 row order: shuffle all rows (no midnight), sparse layout
bs = make_csv(t, I=I, V=np.full(len(t), 360.0), soc=np.round(soc * 2) / 2, odo=odo, sparse=True)
bsh = make_csv(t, I=I, V=np.full(len(t), 360.0), soc=np.round(soc * 2) / 2, odo=odo, sparse=True, order=lambda n: np.random.default_rng(7).permutation(n))
p0, _, r0 = run_both(bs); p1, _, r1 = run_both(bsh)
T['T7_row_order_shuffle'] = {k: {'prod': [p0.get(k), p1.get(k)], 'rc': [r0.get(k), r1.get(k)]} for k in ('gross_throughput_kwh', 'duration_s', 'distance_km', 'soc_start', 'soc_end')}
T['T7_row_order_shuffle']['pass_prod'] = all(close(p0.get(k), p1.get(k), 1e-9) for k in ('gross_throughput_kwh', 'duration_s', 'distance_km', 'soc_start', 'soc_end'))
T['T7_row_order_shuffle']['time_start_string_prod'] = [p0.get('time_start'), p1.get('time_start')]
# T7b shuffled rows ACROSS midnight (row order defines the rollover)
bsm = make_csv(t + (86400 - base - 900), I=I, V=np.full(len(t), 360.0), sparse=True, order=lambda n: np.random.default_rng(7).permutation(n))
pm, _, rm = run_both(bsm)
T['T7b_shuffle_across_midnight'] = {'prod_duration': pm['duration_s'], 'prod_thr': pm.get('gross_throughput_kwh'), 'rc_duration': rm['duration_s'], 'rc_thr': rm.get('gross_throughput_kwh'), 'true_duration': float(t[-1] - t[0]), 'true_thr': p0['gross_throughput_kwh']}
# T8 redundant knots: exact duplicate rows; then a conflicting duplicate (same timestamp, different current) in two file orders
dup_order = lambda n: np.repeat(np.arange(n), 2)
bd = make_csv(t, I=I, V=np.full(len(t), 360.0), order=dup_order)
pd_, ad_, rd_ = run_both(bd)
T['T8_exact_duplicate_rows'] = {'prod': [p0['gross_throughput_kwh'], pd_['gross_throughput_kwh']], 'rc': [r0['gross_throughput_kwh'], rd_['gross_throughput_kwh']],
                               'pass_prod': close(p0['gross_throughput_kwh'], pd_['gross_throughput_kwh'], 1e-12), 'pass_rc': close(r0['gross_throughput_kwh'], rd_['gross_throughput_kwh'], 1e-12)}
tt = np.sort(np.concatenate([t, t[::50]])); II = np.interp(tt, t, I).copy()
first = np.concatenate([[False], np.diff(tt) == 0])
IIa = II.copy(); IIa[first] = II[first] + 80          # conflicting value written AFTER the original
ordA = make_csv(tt, I=IIa, V=np.full(len(tt), 360.0))
IIb = II.copy(); idx = np.where(first)[0]
IIb[idx], IIb[idx - 1] = II[idx], II[idx] + 80          # same pairs, conflicting value written BEFORE the original
ordB = make_csv(tt, I=IIb, V=np.full(len(tt), 360.0))
pA, _, rA = run_both(ordA); pB, _, rB = run_both(ordB)
T['T8b_conflicting_duplicates_file_order'] = {'prod': [pA['gross_throughput_kwh'], pB['gross_throughput_kwh']], 'rc': [rA['gross_throughput_kwh'], rB['gross_throughput_kwh']],
                                              'note': 'zero-length intervals carry no area, but the conflicting value becomes the endpoint of the neighbouring interval, so the result depends on which duplicate the (unstable) sort puts last'}
# T9 gap cap: constant 10 kW, one 60 s gap -> production credits 5 s of it
t9 = np.concatenate([base + np.arange(0, 100.0), base + 160 + np.arange(0, 100.0)])
b9 = make_csv(t9, I=np.full(len(t9), -10000 / 360.0), V=np.full(len(t9), 360.0)); p9, _, r9 = run_both(b9)
T['T9_gap_cap'] = {'true_kwh_if_power_constant': 10 * (t9[-1] - t9[0]) / 3600, 'capped_expected_kwh': 10 * (99 + 5 + 99) / 3600, 'prod': p9['gross_discharge_kwh'], 'rc': r9['gross_discharge_kwh'],
                   'prod_integr_time_h': p9['integr_time_h'], 'prod_duration_s': p9['duration_s']}
# T10 I/V co-timing: V samples offset from I by 1.6 s -> no pairs
tI = base + np.arange(0, 300.0, 4.0); tV = tI + 1.6
b10 = make_csv(tI, I=np.full(len(tI), -20.0), V=np.full(len(tV), 360.0), t_V=tV, sparse=True); p10, a10, r10 = run_both(b10)
T['T10_iv_offset_beyond_tolerance'] = {'prod_thr': p10.get('gross_throughput_kwh'), 'prod_reason': p10.get('energy_null_reason'), 'prodAh_reason': a10['reason'], 'rc_thr': r10.get('gross_throughput_kwh'), 'rc_pairs': r10.get('n_pairs')}
# T11 sign convention: BMS charge-positive current -> gross_charge; sign_check needs torque > 50 & rpm < 400 with discharge
t11 = base + np.arange(0, 60.0)
b11 = make_csv(t11, I=np.full(60, -50.0), V=np.full(60, 360.0), ttq=np.full(60, 100.0), rpm=np.zeros(60)); p11, _, r11 = run_both(b11)
b11b = make_csv(t11, I=np.full(60, 50.0), V=np.full(60, 360.0), ttq=np.full(60, 100.0), rpm=np.zeros(60)); p11b, _, _ = run_both(b11b)
T['T11_sign_convention'] = {'negBMS_current_is_discharge_prod': p11['gross_discharge_kwh'] > 0 and p11['gross_charge_kwh'] == 0, 'sign_check_neg': p11['sign_check'],
                            'posBMS_current_with_propulsion_torque_sign_check': p11b['sign_check'], 'rc_discharge': r11['gross_discharge_kwh']}
# T12 SoC single-sample spike and quantisation
ts = base + np.arange(0, 20.0); sv = np.full(20, 60.0); sv[10] = 85.0
b12 = make_csv(ts, I=np.full(20, -5.0), V=np.full(20, 360.0), soc=sv); p12, _, r12 = run_both(b12)
sv2 = sv.copy(); sv2[-1] = 85.0                                  # last-sample excursion is never a spike
b12b = make_csv(ts, I=np.full(20, -5.0), V=np.full(20, 360.0), soc=sv2); p12b, _, r12b = run_both(b12b)
T['T12_soc_spike'] = {'prod_soc_max': p12['soc_max'], 'rc_soc_max': r12['soc_max'], 'prod_lastSampleSpike_soc_end': p12b['soc_end'], 'rc_lastSampleSpike_soc_end': r12b['soc_end'],
                      'prod_soc_delta_kwh_lastSpike': p12b.get('soc_delta_kwh'), 'note': 'an excursion on the LAST sample is kept by design and moves soc_end / soc_delta_kwh / residual'}
# T13 rainflow known answer: 50,60,50,60,50 -> 2 cycles of 10 pp -> 0.2 ; floor at 1 pp
ts = base + np.arange(0, 50.0); seq = np.interp(np.arange(50), [0, 12, 24, 36, 49], [50, 60, 50, 60, 50]); seq = np.round(seq * 2) / 2
b13 = make_csv(ts, I=np.full(50, -5.0), V=np.full(50, 360.0), soc=seq); p13, _, r13 = run_both(b13)
T['T13_rainflow_known_answer'] = {'expected_rf_efc': 0.2, 'prod': p13['rf_efc'], 'rc': r13['rf_efc'], 'pass_prod': close(p13['rf_efc'], 0.2, 1e-9), 'pass_rc': close(r13['rf_efc'], 0.2, 1e-9)}
# T14 distance endpoint rounding
t14 = base + np.arange(0, 100.0); od = np.linspace(100.04, 102.36, 100)
b14 = make_csv(t14, I=np.full(100, -5.0), V=np.full(100, 360.0), odo=od); p14, _, r14 = run_both(b14)
T['T14_distance_endpoint_rounding'] = {'true_km': 102.36 - 100.04, 'prod_distance_km': p14['distance_km'], 'rc_distance_km(production rule)': r14['distance_km'], 'rc_unrounded_km': r14['distance_unrounded_km']}
# T15 nearest tie-breaking of the torque alignment (equidistant samples)
t15 = base + np.arange(0, 20.0, 2.0); tq_t = base + np.arange(1, 21.0, 2.0)
rows = make_csv(t15, I=np.full(10, 20.0), V=np.full(10, 360.0))
df15 = pd.read_csv(io.BytesIO(rows))
add = pd.DataFrame({'time': clock(tq_t - 1.0 + 0.0), C['ttq']: np.where(np.arange(10) % 2 == 0, -100.0, 0.0)})
add2 = pd.DataFrame({'time': clock(tq_t - 1.0 + 2.0), C['ttq']: np.where(np.arange(10) % 2 == 0, 0.0, -100.0)})
T['T15_note'] = 'pandas merge_asof(direction=nearest) resolves an exact tie to the EARLIER sample (below), as rc_lib does; the two corpus drives that differ in charge_dual/eng_only (rc_compare.json) have an I sample exactly midway between two torque samples on the millisecond clock: production (datetime64 ns, exact) and rc_lib (float seconds, ~1e-11 s rounding) break the tie on opposite sides, i.e. one interval (~1.5 Wh) changes class'
tie = pd.merge_asof(pd.DataFrame({'t': [1.0]}), pd.DataFrame({'t': [0.0, 2.0], 'v': ['earlier', 'later']}), on='t', direction='nearest')
T['T15_pandas_tie_side'] = str(tie['v'].iloc[0])

summary = {k: {kk: vv for kk, vv in v.items() if kk.startswith('pass')} for k, v in T.items() if isinstance(v, dict) and any(kk.startswith('pass') for kk in v)}
T['_passSummary'] = summary
T['_env'] = {'production_module': os.path.join(work, 'compute_drive_summary_v6.py'), 'production_functions': ['compute_drive_summary_v6._v5_analyze_bytes', 'tools/ah_throughput.ah_from_bytes'],
             'pandas': pd.__version__, 'numpy': np.__version__}
json.dump(T, open(os.path.join(HERE, 'rc_synthetic.json'), 'w', encoding="utf-8"), indent=1, default=lambda o: o.item() if hasattr(o, 'item') else str(o))
print(json.dumps(T, default=str, indent=0)[:9000])
