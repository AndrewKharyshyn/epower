"""RC stream (audit 2026-10-23): INDEPENDENT re-implementation of the principal per-drive quantities of drive_master.csv
from the raw Car Scanner CSVs. No production estimator is imported here. Production code reused: NONE (own CSV reader call
via pandas.read_csv, own HH:MM:SS parser and own midnight unwrap, own SoC-spike rule re-implemented from the M390 spec text,
own nearest-neighbour pairing, own integrators, own rainflow counter). Production code is imported ONLY in rc_synthetic.py
(known-answer / invariance tests of the production integrator) and nowhere in this module.

Definitions mirror the DOCUMENTED semantics (code comments / CHANGELOG) of drive_master columns so that a reproduction can be
judged; alternative integrators are offered as separately named variants."""
import io, os, re, hashlib
import numpy as np
import pandas as pd

CAP_KWH = 2.1                # verified:false (study constant), used only to reproduce the legacy columns
CAP_AH_RATED = 5.0           # documentary rated Ah (Article 10), verified:false
DT_CAP = 5.0
COLS = {
    'I': '[BMS] HV Battery Current (A)',
    'V': '[BMS] HV Battery voltage (V)',
    'soc': '[BMS] HV State of charge (%)',
    'speed_vcm': '[VCM] Vehicle Speed (km/h)',
    'speed_obd': 'Швидкість автомобіля (km/h)',
    'rpm': 'Оберти двигуна (rpm)',
    'odo': 'Пройдений шлях(загальний) (km)',
    'trip': 'Пройдений шлях (km)',
    'ttq': '[VCM] Target Motor Torque (N⋅m)',
    'fuel_used': 'Використане паливо (L)',
    'fuel_rate': 'Витрати палива (L/h)',
}
TIME_RE = re.compile(r'^(\d{1,2}):(\d{2}):(\d{2}(?:\.\d+)?)$')


def digits_key(name):
    d = re.sub(r'\D', '', os.path.basename(name))
    return d[:8] + '_' + d[8:14] + '.csv' if len(d) >= 14 else None


def parse_clock(series):
    """'HH:MM:SS.fff' -> float seconds since 00:00 of the first day; +86400 at every backward step > 12 h (midnight rollover).
    Returns (seconds ndarray, n_unparsed, n_rollovers)."""
    s = series.astype(str).str.strip()
    m = s.str.extract(TIME_RE)
    ok = m[0].notna().to_numpy()
    sec = np.full(len(s), np.nan)
    sec[ok] = m[0][ok].astype(float).to_numpy() * 3600 + m[1][ok].astype(float).to_numpy() * 60 + m[2][ok].astype(float).to_numpy()
    v = sec[ok]
    back = np.diff(v) < -12 * 3600
    if back.any():
        add = np.concatenate([[0], np.cumsum(back)]) * 86400.0
        sec[ok] = v + add
    return sec, int((~ok).sum()), int(back.sum())


def read_raw(path):
    b = open(path, 'rb').read()
    df = pd.read_csv(io.BytesIO(b), low_memory=False)
    t, n_bad, n_roll = parse_clock(df['time'])
    return df, t, {'sha256': hashlib.sha256(b).hexdigest(), 'n_rows': len(df), 'n_time_unparsed': n_bad, 'n_rollovers': n_roll}


def channel(df, t, key, lo=None, hi=None, stable=True):
    """non-null numeric samples of one PID on native timestamps, bound-filtered, time-sorted (stable sort keeps file order on ties)."""
    col = COLS[key]
    if col not in df.columns:
        return None
    v = pd.to_numeric(df[col], errors='coerce').to_numpy(dtype=float)
    m = np.isfinite(v) & np.isfinite(t)
    if lo is not None:
        m &= v >= lo
    if hi is not None:
        m &= v <= hi
    if not m.any():
        return None
    tt, vv = t[m], v[m]
    o = np.argsort(tt, kind='mergesort' if stable else 'quicksort')
    return tt[o], vv[o]


def soc_despike(t, v):
    """Re-implementation of the documented M390 rule: interior sample b is a glitch iff |b-a|>=20, |b-c|>=20, |a-c|<=1 and the shorter of the two
    adjacent intervals is <= 5 s (both intervals non-negative)."""
    if len(v) < 3:
        return np.zeros(len(v), bool)
    a, b, c = v[:-2], v[1:-1], v[2:]
    dab, dbc = t[1:-1] - t[:-2], t[2:] - t[1:-1]
    k = (np.abs(b - a) >= 20) & (np.abs(b - c) >= 20) & (np.abs(a - c) <= 1.0) & (dab >= 0) & (dbc >= 0) & (np.minimum(dab, dbc) <= 5.0)
    out = np.zeros(len(v), bool)
    out[1:-1] = k
    return out


def nearest(t_base, t_other, v_other, tol):
    """value of the other series nearest in time to each base time, NaN if farther than tol (ties -> the later sample is NOT preferred: earlier wins)."""
    if t_other is None or len(t_other) == 0:
        return np.full(len(t_base), np.nan)
    j = np.searchsorted(t_other, t_base)
    jl = np.clip(j - 1, 0, len(t_other) - 1)
    jr = np.clip(j, 0, len(t_other) - 1)
    dl = np.abs(t_base - t_other[jl])
    dr = np.abs(t_other[jr] - t_base)
    pick = np.where(dr < dl, jr, jl)
    d = np.minimum(dl, dr)
    out = v_other[pick].astype(float)
    out[d > tol] = np.nan
    return out


def interp_lin(t_base, t_other, v_other, tol):
    if t_other is None or len(t_other) < 2:
        return np.full(len(t_base), np.nan)
    out = np.interp(t_base, t_other, v_other)
    j = np.searchsorted(t_other, t_base)
    jl = np.clip(j - 1, 0, len(t_other) - 1); jr = np.clip(j, 0, len(t_other) - 1)
    d = np.minimum(np.abs(t_base - t_other[jl]), np.abs(t_other[jr] - t_base))
    out[d > tol] = np.nan
    return out


# ---------------- integrators on a discharge-positive quantity x(t) ----------------
def integ_pwl_split(t, x, cap=DT_CAP):
    """Piecewise-linear x between knots; each interval's positive and negative areas computed exactly (zero crossing inside the
    interval located by linear interpolation). Step length clipped to cap. Returns (pos, neg, n_cross) in x*hours."""
    if len(t) < 2:
        return np.nan, np.nan, 0
    d = np.clip(np.diff(t), 0, cap) / 3600.0
    a, b = x[:-1], x[1:]
    cross = (a * b) < 0
    pos = np.where(a >= 0, np.where(b >= 0, (a + b) / 2, 0), 0) * d
    neg = np.where(a <= 0, np.where(b <= 0, -(a + b) / 2, 0), 0) * d
    # crossing intervals: fraction of the interval before the root = |a|/(|a|+|b|)
    f = np.abs(a) / np.where(cross, np.abs(a) + np.abs(b), 1.0)
    pa = 0.5 * np.abs(a) * f * d
    pb = 0.5 * np.abs(b) * (1 - f) * d
    pos = np.where(cross, np.where(a > 0, pa, pb), pos)
    neg = np.where(cross, np.where(a < 0, pa, pb), neg)
    return float(pos.sum()), float(neg.sum()), int(cross.sum())


def integ_trap_netsplit(t, x, cap=DT_CAP):
    """pre-M229 released method: interval mean (a+b)/2 assigned wholly to discharge or charge by its sign."""
    d = np.clip(np.diff(t), 0, cap) / 3600.0
    s = (x[:-1] + x[1:]) / 2 * d
    return float(s[s > 0].sum()), float(-s[s < 0].sum()), 0


def integ_zoh(t, x, cap=DT_CAP, side='left'):
    d = np.clip(np.diff(t), 0, cap) / 3600.0
    v = x[:-1] if side == 'left' else x[1:]
    s = v * d
    return float(s[s > 0].sum()), float(-s[s < 0].sum()), 0


def integ_grid(t, x, hz=1.0, cap=DT_CAP):
    """resample to a regular grid by linear interpolation (only inside intervals <= cap), then rectangle rule."""
    if len(t) < 2:
        return np.nan, np.nan, 0
    g = np.arange(t[0], t[-1], 1.0 / hz)
    xv = np.interp(g, t, x)
    j = np.searchsorted(t, g, side='right')
    j = np.clip(j, 1, len(t) - 1)
    okg = (t[j] - t[j - 1]) <= cap
    s = xv[okg] / hz / 3600.0
    return float(s[s > 0].sum()), float(-s[s < 0].sum()), 0


def rainflow_efc(series, floor=1.0):
    """Own ASTM E1049-85 three-point rainflow on turning points (half cycles counted 0.5). Returns (efc=sum(range/100*count) for range>=floor,
    n_cycles, efc_all_ranges_ge_0.5)."""
    x = np.asarray(series, float)
    if len(x) < 2:
        return 0.0, 0.0, 0.0
    # turning points: drop repeated values, keep first/last and every slope-sign change
    y = x[np.concatenate([[True], np.diff(x) != 0])]
    if len(y) < 2:
        return 0.0, 0.0, 0.0
    s = np.sign(np.diff(y))
    tp = np.concatenate([[True], s[1:] != s[:-1], [True]])
    r2 = list(y[tp])
    cycles = []
    stack = []
    for p in r2:
        stack.append(p)
        while len(stack) >= 3:
            X = abs(stack[-1] - stack[-2])
            Y = abs(stack[-2] - stack[-3])
            if X < Y:
                break
            if len(stack) == 3:
                cycles.append((Y, 0.5))
                stack.pop(0)
            else:
                cycles.append((Y, 1.0))
                last = stack.pop()
                stack.pop(); stack.pop()
                stack.append(last)
    for i in range(len(stack) - 1):
        cycles.append((abs(stack[i + 1] - stack[i]), 0.5))
    rng = np.array([c[0] for c in cycles]) if cycles else np.zeros(0)
    cnt = np.array([c[1] for c in cycles]) if cycles else np.zeros(0)
    k = rng >= floor
    k05 = rng >= 0.5
    return float((rng[k] / 100 * cnt[k]).sum()), float(cnt[k].sum()), float((rng[k05] / 100 * cnt[k05]).sum())


def drive_quantities(path):
    """All RC per-drive quantities for one raw CSV."""
    df, t, info = read_raw(path)
    r = dict(info)
    ft = t[np.isfinite(t)]
    r['duration_s'] = float(ft.max() - ft.min()) if len(ft) else np.nan
    # timestamp diagnostics on the file-order clock
    dtr = np.diff(ft)
    r['n_backward_steps'] = int((dtr < 0).sum())
    r['max_backward_s'] = float(-dtr.min()) if len(dtr) and dtr.min() < 0 else 0.0
    r['n_dup_time_rows'] = int((dtr == 0).sum())
    r['max_gap_any_s'] = float(dtr.max()) if len(dtr) else np.nan
    # ---- distance ----
    odo = channel(df, t, 'odo')
    if odo is not None and len(odo[0]) > 1:
        r['odo_start'] = round(float(odo[1][0]), 1); r['odo_end'] = round(float(odo[1][-1]), 1)
        r['distance_km'] = round(r['odo_end'] - r['odo_start'], 2)
        r['distance_unrounded_km'] = float(odo[1][-1] - odo[1][0])
        r['odo_nonmonotone_steps'] = int((np.diff(odo[1]) < 0).sum())
        r['odo_max_minus_min'] = float(odo[1].max() - odo[1].min())
    tr = channel(df, t, 'trip')
    if tr is not None and len(tr[0]) > 1:
        r['trip_meter_km'] = float(tr[1][-1] - tr[1][0])
        r['trip_meter_max_km'] = float(tr[1].max())
    for sk in ('speed_vcm', 'speed_obd'):
        sp = channel(df, t, sk, lo=0, hi=260)
        if sp is not None and len(sp[0]) > 2:
            d = np.clip(np.diff(sp[0]), 0, DT_CAP)
            r[sk + '_dist_km'] = float(((sp[1][:-1] + sp[1][1:]) / 2 * d).sum() / 3600.0)
            r[sk + '_n'] = int(len(sp[0]))
    # speed used by production for time-weighting: VCM if >=20 samples else OBD
    spv = channel(df, t, 'speed_vcm', lo=0, hi=260)
    spsrc = 'vcm'
    if spv is None or len(spv[0]) < 20:
        so = channel(df, t, 'speed_obd', lo=0, hi=260)
        if so is not None:
            spv, spsrc = so, 'obd_fallback'
    r['speed_source'] = spsrc
    if spv is not None and len(spv[0]) > 2:
        w = np.concatenate([[0.0], np.clip(np.diff(spv[0]), None, DT_CAP)])   # duration weight of the interval ENDING at each sample
        r['stationary_pct'] = round(float(w[spv[1] < 3].sum() / w.sum() * 100), 1)
    rpm = channel(df, t, 'rpm', lo=0)
    if rpm is not None and len(rpm[0]) > 2:
        w = np.concatenate([[0.0], np.clip(np.diff(rpm[0]), None, DT_CAP)])
        r['engine_on_pct'] = round(float(w[rpm[1] > 400].sum() / w.sum() * 100), 1)
    # ---- energy / charge ----
    I = channel(df, t, 'I')
    if I is not None:
        k = np.abs(I[1]) < 900
        I = (I[0][k], I[1][k])
    V = channel(df, t, 'V', lo=200, hi=450)
    r['n_I_samples'] = 0 if I is None else int(len(I[0]))
    if I is not None and V is not None and len(I[0]) > 2:
        Vn = nearest(I[0], V[0], V[1], 1.5)
        m = np.isfinite(Vn)
        te, Id, Ve = I[0][m], -I[1][m], Vn[m]          # discharge-positive (BMS current is charge-positive)
        r['n_pairs'] = int(m.sum())
        if len(te) >= 2:
            P = Id * Ve / 1000.0
            dis, chg, nx = integ_pwl_split(te, P)
            r.update(gross_discharge_kwh=dis, gross_charge_kwh=chg, n_sign_crossings=nx, gross_throughput_kwh=dis + chg, net_draw_kwh=dis - chg)
            ad, ac, _ = integ_pwl_split(te, Id)
            r.update(ah_discharge=ad, ah_charge=ac, ah_throughput=ad + ac, ah_net=ad - ac)
            r['integr_time_h'] = float(np.clip(np.diff(te), 0, DT_CAP).sum() / 3600)
            r['span_paired_h'] = float((te[-1] - te[0]) / 3600)
            r['V_pack_median'] = float(np.median(V[1]))
            r['peak_discharge_kw'] = float(P.max()); r['peak_charge_kw'] = float(P.min())
            r['peak_I_discharge'] = float(Id.max()); r['peak_I_charge'] = float(Id.min())
            # alternatives (throughput kWh and net kWh)
            alts = {
                'trap_netsplit': integ_trap_netsplit(te, P),
                'zoh_left': integ_zoh(te, P, side='left'),
                'zoh_right': integ_zoh(te, P, side='right'),
                'pwl_nocap': integ_pwl_split(te, P, cap=1e9),
                'pwl_cap2': integ_pwl_split(te, P, cap=2.0),
                'pwl_cap10': integ_pwl_split(te, P, cap=10.0),
                'grid1hz': integ_grid(te, P, 1.0),
            }
            Vl = interp_lin(I[0], V[0], V[1], 1.5)
            ml = np.isfinite(Vl)
            if ml.sum() >= 2:
                alts['pwl_Vlinear'] = integ_pwl_split(I[0][ml], -I[1][ml] * Vl[ml] / 1000.0)
            # unpaired-I variant: keep every I sample, V nearest without tolerance
            Vu = nearest(I[0], V[0], V[1], 1e9)
            alts['pwl_allI_Vnearest_notol'] = integ_pwl_split(I[0], -I[1] * Vu / 1000.0)
            for k2, (a, b, _) in alts.items():
                r['alt_' + k2 + '_thr'] = a + b
                r['alt_' + k2 + '_net'] = a - b
            # charge split by engine state & torque
            eng = nearest(te, rpm[0], rpm[1], 3.0) if rpm is not None else np.full(len(te), np.nan)
            on = np.nan_to_num(eng, nan=0.0) > 400
            tq = channel(df, t, 'ttq')
            tqa = nearest(te, tq[0], tq[1], 1.5) if tq is not None else np.full(len(te), np.nan)
            br = np.nan_to_num(tqa, nan=0.0) < -15
            # interval-level charge magnitude attributed to the END sample state (production convention)
            d = np.clip(np.diff(te), 0, DT_CAP) / 3600.0
            a_, b_ = P[:-1], P[1:]
            cross = a_ * b_ < 0
            f = np.abs(a_) / np.where(cross, np.abs(a_) + np.abs(b_), 1.0)
            neg = np.where(cross, np.where(a_ < 0, 0.5 * np.abs(a_) * f * d, 0.5 * np.abs(b_) * (1 - f) * d),
                           np.where((a_ + b_) < 0, -(a_ + b_) / 2 * d, 0.0))
            neg_full = np.concatenate([[0.0], neg])
            r['charge_eng_on_kwh'] = float(neg_full[on].sum()); r['charge_eng_off_kwh'] = float(neg_full[~on].sum())
            if tq is not None:
                r['charge_pure_regen_kwh'] = float(neg_full[~on & br].sum()); r['charge_dual_kwh'] = float(neg_full[on & br].sum())
                r['charge_eng_only_kwh'] = float(neg_full[on & ~br].sum()); r['charge_lowtq_engoff_kwh'] = float(neg_full[~on & ~br].sum())
            # start-sample attribution alternative
            neg_start = np.concatenate([neg, [0.0]])
            r['alt_charge_eng_off_startstate_kwh'] = float(neg_start[~on].sum())
    # ---- SoC ----
    s = channel(df, t, 'soc')
    if s is not None and len(s[0]) > 1:
        sp = soc_despike(s[0], s[1])
        r['n_soc_spikes'] = int(sp.sum())
        st, sv = s[0][~sp], s[1][~sp]
        r['soc_start'] = round(float(sv[0]), 1); r['soc_end'] = round(float(sv[-1]), 1)
        r['soc_min'] = round(float(sv.min()), 1); r['soc_max'] = round(float(sv.max()), 1)
        r['soc_start_raw'] = float(s[1][0]); r['soc_end_raw'] = float(s[1][-1])
        r['soc_step_min'] = float(np.min(np.abs(np.diff(sv))[np.abs(np.diff(sv)) > 0])) if (np.abs(np.diff(sv)) > 0).any() else np.nan
        r['soc_resid_frac'] = float(np.mean(np.abs(sv * 2 - np.round(sv * 2)) > 1e-9))   # share of samples not on a 0.5 pp grid
        r['soc_delta_kwh'] = (r['soc_start'] - r['soc_end']) / 100 * CAP_KWH
        if 'net_draw_kwh' in r:
            r['energy_residual_kwh'] = r['net_draw_kwh'] - r['soc_delta_kwh']
        if len(sv) >= 10:
            e1, nc, e05 = rainflow_efc(sv, 1.0)
            r['rf_efc'] = e1; r['rf_n_cycles'] = nc; r['rf_efc_f05'] = e05
    # ---- fuel (logged/app-calculated) ----
    fu = channel(df, t, 'fuel_used')
    if fu is not None and len(fu[0]) >= 2:
        r['fuel_counter_L'] = float(fu[1][-1] - fu[1][0])
        r['fuel_counter_min_step'] = float(np.diff(fu[1]).min())
        fr = channel(df, t, 'fuel_rate')
        if fr is not None and len(fr[0]) >= 2:
            win = (fr[0] >= fu[0][0]) & (fr[0] <= fu[0][-1])
            d = np.concatenate([[0.0], np.clip(np.diff(fr[0]), 0, DT_CAP)])
            r['fuel_rate_int_L_zohright'] = float((fr[1] * d)[win].sum() / 3600)
            dd = np.clip(np.diff(fr[0]), 0, DT_CAP)
            mid = (fr[1][:-1] + fr[1][1:]) / 2
            w2 = win[1:] & win[:-1]
            r['fuel_rate_int_L_trap'] = float((mid * dd)[w2].sum() / 3600)
    return r
