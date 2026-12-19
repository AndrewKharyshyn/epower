#!/usr/bin/env python3
"""M734: cloud thermal forcing as a sensitivity of Q1, Q2, Q3 and the parked-pack model (auxiliary, report-only).
Spec: analyses/M734_spec.md Rev 2, amended by analyses/M842_spec.md Rev 1 (full temperature range, 796-drive master, stratum support rule instead of stop rule E1). Nothing published is changed: no payload, dashboard, seasonalFits or frozen winter file is written.
Writes analyses/M734_thermal_forcing.json, M734_ambient_drives.csv, M734_park_gaps.csv.
Usage: python tools/mynissan_thermal.py [--store DIR] [--out-dir analyses] [--raw-dir DIR] [--cache-dir DIR] [--nb 4000] [--control]
--control: reproduction control R0'' (M842 spec section 5): restrict to the 717 files of analyses/M837_basis717_files.json, Rev 2 group rule and gap source, write to --out-dir and compare every leaf with the registered 717 files (exit 3 on a difference)."""
import argparse, bisect, csv, glob, hashlib, json, math, os, re, sys
from datetime import datetime
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mynissan_import as mi
import mynissan_coverage as mc

ROOT = mi.ROOT
REGISTERED_717_MD5 = "d514d6009d6d9a0a168ad4fb09b9bb98"    # basis of the registered M734 result (control only)
READ_COLS = ("file", "date", "time_start", "local_iso", "duration_s", "distance_km", "drive_type", "ens_outlier_v2", "ens_invalid")   # columns of drive_master.csv this tool reads (M842 Rev 2.1)
BASIS717_FILE = os.path.join(ROOT, "analyses", "M837_basis717_files.json")
STRATA = (("below 0 C", -99.0, 0.0), ("0 to 5 C", 0.0, 5.0), ("5 to 15 C", 5.0, 15.0), ("15 C or warmer", 15.0, 99.0))
F_EPOCH = datetime(2026, 11, 17, 19, 1, 29, tzinfo=mc.KYIV).timestamp()
GAP35, PAD, MIN_N, MIN_COV = 35.0, 60.0, 5, 0.70
CUTOFFS = (120.0, 180.0, 300.0)
SEED, NB_DEFAULT = 42, 4000
MIN_DRIVES, MIN_DAYS = 10, 5
COOL_COL = "охолодної рідини"


# ------------------------------------------------------------------ pure cloud-series functions (known-answer tested)
def trap(samples):
    """samples [(t, v)] sorted -> (mean, covered_s, span_s, n): duration-weighted trapezoidal mean over adjacent samples at most 35 s apart."""
    area = cov = 0.0
    for (t0, v0), (t1, v1) in zip(samples, samples[1:]):
        dt = t1 - t0
        if 0 < dt <= GAP35:
            area += 0.5 * (v0 + v1) * dt; cov += dt
    span = samples[-1][0] - samples[0][0] if len(samples) > 1 else 0.0
    return (area / cov if cov > 0 else None), cov, span, len(samples)


def movement_start(speed, thr=0.0):
    """first time of a run of >= 3 consecutive samples (gap <= 35 s) with speed above thr; None if absent."""
    for i in range(len(speed) - 2):
        a, b, c = speed[i], speed[i + 1], speed[i + 2]
        if a[1] > thr and b[1] > thr and c[1] > thr and b[0] - a[0] <= GAP35 and c[0] - b[0] <= GAP35:
            return a[0]
    return None


CLIP_WINDOW = False   # M930a item 3: True = the coverage window is intersected with the analysis window (main() sets it for the live run; the permanent 717 control keeps the registered rule)


def trap_window(samples, lo, hi):
    """M930a item 3: trapezoidal mean over [lo, hi] only. Adjacent samples at most 35 s apart contribute the part of their interval inside the window,
    values linearly interpolated at the clipped ends. Returns (mean, covered_s, n_inside); covered_s <= hi - lo by construction."""
    area = cov = 0.0
    for (t0, v0), (t1, v1) in zip(samples, samples[1:]):
        dt = t1 - t0
        if not (0 < dt <= GAP35):
            continue
        a, b = max(t0, lo), min(t1, hi)
        if b <= a:
            continue
        va = v0 + (v1 - v0) * (a - t0) / dt
        vb = v0 + (v1 - v0) * (b - t0) / dt
        area += 0.5 * (va + vb) * (b - a); cov += b - a
    return (area / cov if cov > 0 else None), cov, sum(1 for t, _ in samples if lo <= t <= hi)


def screened_mean(amb, m0, t_end, cutoff, quantum=1.0, clip=None):
    """in-drive ambient after m0 + cutoff: needs >= 5 samples and >= 70 % of (t_end - (m0 + cutoff)) represented; drift flag-only.
    clip (default CLIP_WINDOW): the registered rule reads samples up to t_end + PAD and the trapezoid may extend past t_end, so `represented` can exceed 1;
    the M930a rule integrates only inside [m0 + cutoff, t_end]."""
    if m0 is None or t_end <= m0 + cutoff:
        return None
    if CLIP_WINDOW if clip is None else clip:
        lo, hi = m0 + cutoff, t_end
        s = [x for x in amb if lo - GAP35 <= x[0] <= hi + GAP35]
        mean, cov, n = trap_window(s, lo, hi)
        if n < MIN_N or mean is None or cov / (hi - lo) < MIN_COV:
            return None
        last = [v for t, v in s if hi - 60.0 <= t <= hi]
        return {"mean": mean, "n": n, "represented": cov / (hi - lo), "drift": bool(len(last) > 0 and max(last) - min(last) > max(1.0, quantum))}
    s = [x for x in amb if m0 + cutoff <= x[0] <= t_end + PAD]
    if len(s) < MIN_N:
        return None
    mean, cov, span, n = trap(s)
    if mean is None or cov / (t_end - (m0 + cutoff)) < MIN_COV:
        return None
    last = [v for t, v in s if t >= s[-1][0] - 60.0]
    return {"mean": mean, "n": n, "represented": cov / (t_end - (m0 + cutoff)), "drift": bool(max(last) - min(last) > max(1.0, quantum))}


def baseline_mean(amb, lo, hi):
    """handoff baseline: >= 5 samples in the window, >= 70 % of the sample span represented by adjacent samples <= 35 s apart."""
    s = [x for x in amb if lo <= x[0] <= hi]
    if len(s) < MIN_N:
        return None
    mean, cov, span, n = trap(s)
    if mean is None or span <= 0 or cov / span < MIN_COV:
        return None
    return {"mean": mean, "n": n, "represented": cov / span}


def endpoint_mean(amb, lo, hi):
    """ten-minute endpoint ambient used for gaps (T3): same rule as the baseline on the selected window."""
    return baseline_mean(amb, lo, hi)


def f3_pred(T0, A0, A1, g, tau):
    """exact solution of dT/dt = -k (T - A(t)), A(t) = A0 + b t, b = (A1 - A0)/g, k = 1/tau."""
    b = (A1 - A0) / g
    k = 1.0 / tau
    return A0 + b * g - b / k + (T0 - A0 + b / k) * np.exp(-k * g)


def f_const_pred(T0, A, g, tau):
    return A + (T0 - A) * np.exp(-g / tau)


def conformal_q(abs_resid, alpha):
    r = np.sort(np.asarray(abs_resid, float))
    n = len(r)
    k = int(math.ceil((n + 1) * (1 - alpha)))
    return float("inf") if k > n or n == 0 else float(r[k - 1])


def fit_tau(predmat, y, lo=0.2, hi=200.0):
    """L1 tau on a log grid then local refinement (as n02_seasonal_fits.l1_tau); predmat(taus) -> n x m."""
    grid = np.exp(np.linspace(np.log(lo), np.log(hi), 200))
    L = np.abs(predmat(grid) - y[:, None]).sum(0)
    i = int(np.argmin(L))
    a, b = grid[max(i - 1, 0)], grid[min(i + 1, len(grid) - 1)]
    fine = np.exp(np.linspace(np.log(a), np.log(b), 80))
    return float(fine[int(np.argmin(np.abs(predmat(fine) - y[:, None]).sum(0)))])


def audit_case(c):
    """closed list of alternative explanations (spec T3); each criterion is script-written. None = not assessable."""
    out = {}
    out["A1_ambient_rise_ge_2C"] = None if c.get("dA") is None else bool(c["dA"] >= 2.0)
    out["A2_first_probe_after_60s"] = bool(c.get("first_probe_lag_s", 0) > 60.0) if c.get("first_probe_lag_s") is not None else None
    out["A3_probe_spread_gt_2C"] = None if c.get("spread") is None else bool(c["spread"] > 2.0)
    out["A4_cloud_speed_in_gap"] = None if c.get("gap_speed_max") is None else bool(c["gap_speed_max"] > 0)
    out["unexplained"] = bool(all(v is False for v in out.values()))
    return out


def _sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for ch in iter(lambda: f.read(1 << 20), b""):
            h.update(ch)
    return h.hexdigest()


def _sha256_text(t):
    return hashlib.sha256(t.encode("utf-8")).hexdigest()


ACCEPTED_STATE = os.path.join(ROOT, "analyses", "M842_accepted_state.json")


def escalation(res, reg, accepted=None):
    """M842 spec 3d / R1 / Rev 3 / Rev 3.1: triggers that make the result go to the Director (script-written; the stage never decides by itself). Keyed to TRANSITIONS against the last
    accepted state (statuses per stratum, pooled interval, T2 flag); without an accepted state the Rev 3 absolute rule applies (sub-zero stratum leaving 'not estimable')."""
    trig = []
    fr = res.get("fullRangeClaim", {})
    t3 = res.get("T3_parked_forcing", {})
    s3 = (t3.get("strata_Ac_primary") or {}).get("strata") or {}
    s1 = (res.get("T1_ambient") or {}).get("strata") or {}
    if fr.get("T3", {}).get("fullRangeClaim"):
        trig.append("full-range claim armed for T3: blind audit and Director before merge")
    if fr.get("T1", {}).get("fullRangeClaim"):
        trig.append("full-range claim armed for T1: blind audit and Director before merge")
    if (t3.get("strata_Ac_primary") or {}).get("anySignDisagreement"):
        trig.append("sign disagreement across supported strata (T3)")
    if accepted:
        for tag, cur in (("T1", s1), ("T3", s3)):
            for nm, c in cur.items():
                old = ((accepted.get("statuses") or {}).get(tag) or {}).get(nm)
                if old is not None and old != c.get("status"):
                    trig.append("%s stratum '%s' changed status %s -> %s against the accepted state: blind audit and Director before merge" % (tag, nm, old, c.get("status")))
    else:
        for nm, c in s3.items():
            if nm == STRATA[0][0] and c.get("status") != "not estimable":
                trig.append("sub-zero stratum left 'not estimable' (now %s): blind audit and Director before merge" % c.get("status"))
    try:
        pt = t3["contrasts"]["F2_cloud_const_minus_F0"]["mean_abs_error_difference"]
        r0 = reg["T3_parked_forcing"]["contrasts"]["F2_cloud_const_minus_F0"]
        lo, hi = r0["ci95_day_bootstrap"]
        if not (lo <= pt <= hi):
            trig.append("pooled F2-F0 point outside the registered 717 interval")
        if accepted and accepted.get("pooledF2F0"):
            alo, ahi = accepted["pooledF2F0"]["ci95"]
            if not (alo <= pt <= ahi):
                trig.append("pooled F2-F0 point outside the last accepted interval")
        if (t3["contrasts"]["F2_cloud_const_minus_F0"]["verdict"] != r0["verdict"]):
            trig.append("pooled verdict word changed against the registered 717 result")
    except Exception as ex:
        trig.append("registered comparison unavailable: %s" % ex)
    t2flag = bool(res.get("T2_Q1_Q2", {}).get("primary_180s", {}).get("escalate_to_Director"))
    if accepted is None:
        if t2flag:
            trig.append("T2 primary: ambient effect interval excludes zero or screened estimate outside the matched-control interval (as registered)")
    elif t2flag != bool(accepted.get("T2escalateFlag")):
        trig.append("T2 primary escalation flag changed against the accepted state")
    return {"triggers": trig, "escalate_to_Director": bool(trig), "keyedTo": "accepted state" if accepted else "absolute rule (no accepted state)"}


def stratum_of(x):
    """M842 strata (half-open [lo, hi)); None for a missing value."""
    if x is None or not np.isfinite(x):
        return None
    for nm, lo, hi in STRATA:
        if lo <= x < hi:
            return nm
    return None


def support_status(n_units, n_days, ess_days):
    """M842 spec 3a ladder: not estimable / exploratory / supported (ess_days may be None when fewer than the floors)."""
    if n_units < MIN_DRIVES or n_days < MIN_DAYS:
        return "not estimable"
    return "exploratory" if (ess_days is None or ess_days < 10.0) else "supported"


def missing_to_support(n_units, n_days, ess_days):
    """what is still missing to reach 'supported' (script-written, no typed figures)."""
    return {"units": int(max(0, MIN_DRIVES - n_units)), "days": int(max(0, MIN_DAYS - n_days)),
            "essDays": None if ess_days is None else float(round(max(0.0, 10.0 - ess_days), 2))}


def cell_support(dates):
    """n units, n days, essDays (day-clustered effective days) and status for one stratum cell."""
    import n02_seasonal_fits as n02
    dates = list(dates)
    nu, nd = len(dates), len(set(dates))
    ess = None
    if nu >= 2:
        ess = float(n02.support(dates, np.ones(nu))[1])
    st = support_status(nu, nd, ess)
    return {"n": int(nu), "nDays": int(nd), "essDays": None if ess is None else round(ess, 2), "status": st, "missingToSupported": missing_to_support(nu, nd, ess)}


def compare_leaves(a, b, path="", tol=1e-9, skip=(), extra_ok=False, loose=("F4_cloud_diurnal",), loose_tol=1e-6):
    """paths of leaves that differ between two JSON trees (numeric tolerance tol); keys in skip are ignored at any depth."""
    out = []
    if any(("/" + l_) in path.split("[")[0] + "/" or path.endswith(l_) or ("/" + l_ + "_") in path for l_ in loose):
        tol = max(tol, loose_tol)
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k in skip:
                continue
            if k not in b or (k not in a and not extra_ok):
                out.append(path + "/" + k + " (missing)")
            elif k in a:
                out += compare_leaves(a[k], b[k], path + "/" + k, tol, skip, extra_ok, loose, loose_tol)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append(path + " (length %d vs %d)" % (len(a), len(b)))
        else:
            for i, (x, y) in enumerate(zip(a, b)):
                out += compare_leaves(x, y, "%s[%d]" % (path, i), tol, skip, extra_ok, loose, loose_tol)
    elif isinstance(a, bool) or isinstance(b, bool) or a is None or b is None:
        if a != b:
            out.append(path)
    elif isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if not (a == b or abs(a - b) <= tol * max(1.0, abs(a), abs(b))):
            out.append(path)
    elif a != b:
        out.append(path)
    return out


def git_master_717_rows(files717):
    """R8(a): the 717-drive master d514d600 from git history; returns {file: row dict as strings} or raises."""
    import subprocess
    txt = subprocess.run(["git", "show", "2ff7f4a9^:drive_master.csv"], cwd=ROOT, capture_output=True, check=True).stdout
    if hashlib.md5(txt).hexdigest() != REGISTERED_717_MD5:
        raise RuntimeError("git copy of the 717-drive master has a different MD5")
    import io
    rd = csv.DictReader(io.StringIO(txt.decode("utf-8"), newline=""))
    return {r["file"]: r for r in rd if r["file"] in files717}


def compare_csv(reg_path, new_path, tol=1e-9):
    """differences between two CSVs on the REGISTERED columns and rows (new columns are additions)."""
    A, B = pd.read_csv(reg_path), pd.read_csv(new_path)
    if len(A) != len(B):
        return ["row count %d vs %d" % (len(A), len(B))]
    diffs = []
    for c in A.columns:
        if c not in B.columns:
            diffs.append("column %s missing" % c); continue
        x, y = A[c], B[c]
        if pd.api.types.is_numeric_dtype(x) and pd.api.types.is_numeric_dtype(y):
            xv, yv = x.astype(float).values, y.astype(float).values
            bad = ~((np.isnan(xv) & np.isnan(yv)) | (np.abs(xv - yv) <= tol * np.maximum(1.0, np.abs(xv))))
        else:
            bad = (x.fillna("").astype(str).values != y.fillna("").astype(str).values)
        if bad.any():
            diffs.append("%s: %d rows differ (first row %d)" % (c, int(bad.sum()), int(np.argmax(bad))))
    return diffs


def stratum_report(G, var, err, sgn, hit80, hit90, sc, fold_id, nb, T0, T1v, g):
    """M842 spec 3c/3d, R2-R6: per-stratum hold-out report of the primary folds. G = gap frame (date = ARRIVAL day), var = column that assigns the stratum,
    err/sgn/hit80/hit90 = dicts model -> array over G (nan outside the scored gaps), sc = scored mask. Strata carry no verdict wording of their own."""
    import n02_seasonal_fits as n02
    strat = G[var].map(stratum_of).values
    out = {"assignedBy": var, "strata": {}}
    for nm, lo, hi in STRATA:
        m = (strat == nm) & sc
        nm_c = (strat != nm) & sc
        cs = cell_support(G.date.values[m])
        cell = dict(cs)
        cell["displayFloor_n_ge_200_gaps"] = bool(cs["n"] >= 200 and cs["status"] != "not estimable")
        cell["foldsContaining"] = sorted({int(x) for x in fold_id[m]}) if m.any() else []
        cell["note"] = "tau and conformal quantiles of the held-out folds come from the other days; a stratum concentrated in the last folds is a transfer check"
        if m.any():
            cell["gapsAtExactly0C"] = int((G[var].values[m] == 0.0).sum())
            cell["gapsWithEndpointBelow0"] = int(((G.A0c.values[m] < 0) | (G.A1c.values[m] < 0)).sum())
            cell["gapsWhoseCloudEndpointsCross0"] = int(((np.minimum(G.A0c.values[m], G.A1c.values[m]) < 0) & (np.maximum(G.A0c.values[m], G.A1c.values[m]) >= 0)).sum())
            cell["gapsWhosePackEndpointsCross0"] = int(((np.minimum(T0[m], T1v[m]) < 0) & (np.maximum(T0[m], T1v[m]) >= 0)).sum())
        if cs["status"] != "not estimable":
            gg, _ = n02.day_index(G.date.values[m])
            gc, _ = n02.day_index(G.date.values[nm_c]) if nm_c.any() else (None, None)
            models = {}
            for k in ("F0_manual_const", "F2_cloud_const", "persistence", "full_relaxation"):
                e = err[k][m]
                models[k] = {"median_abs_error": float(np.median(e)), "p90_abs_error": float(np.percentile(e, 90)), "mae": float(e.mean()), "mean_signed_error_pred_minus_obs": float(sgn[k][m].mean())}
            cell["models"] = models
            diff = err["F2_cloud_const"][m] - err["F0_manual_const"][m]
            rr = np.random.default_rng(SEED)
            bs = [diff[n02.boot_idx(gg, rr)].mean() for _ in range(nb)]
            c_f2 = {"mean_abs_error_difference": float(diff.mean()), "ci95_day_bootstrap": ci(bs)}
            if nm_c.any():
                dc = err["F2_cloud_const"][nm_c] - err["F0_manual_const"][nm_c]
                c_f2["complement_point"] = float(dc.mean())
                c_f2["oppositeSignFlag"] = bool(np.sign(diff.mean()) != 0 and np.sign(dc.mean()) != 0 and np.sign(diff.mean()) != np.sign(dc.mean()))
                ciz = c_f2["ci95_day_bootstrap"]
                c_f2["signDisagreement"] = bool(cs["status"] == "supported" and ciz is not None and ((ciz[0] > 0 and dc.mean() < 0) or (ciz[1] < 0 and dc.mean() > 0)))
            cell["F2_minus_F0"] = c_f2
            rs = np.random.default_rng(SEED)
            b80 = [hit80["F2_cloud_const"][m][n02.boot_idx(gg, rs)].mean() for _ in range(nb)]
            rs = np.random.default_rng(SEED)
            b90 = [hit90["F2_cloud_const"][m][n02.boot_idx(gg, rs)].mean() for _ in range(nb)]
            cell["F2_coverage"] = {"coverage80": float(hit80["F2_cloud_const"][m].mean()), "ci80": ci(b80), "coverage90": float(hit90["F2_cloud_const"][m].mean()), "ci90": ci(b90)}
            tau0 = fit_tau(lambda tt: f_const_pred(T0[m][:, None], G.Am.values[m][:, None], g[m][:, None], tt[None, :]), T1v[m])
            tau2 = fit_tau(lambda tt: f_const_pred(T0[m][:, None], G.Ac.values[m][:, None], g[m][:, None], tt[None, :]), T1v[m])
            cell["descriptive_in_sample_tau_h"] = {"F0": float(tau0), "F2": float(tau2), "note": "in-sample cell fit, not used for any prediction or verdict"}
            cell["reading"] = "supported cell: verdict wording of the registered contrast allowed only for the pooled primary; no stratum verdict" if cs["status"] == "supported" else "exploratory: not established either way, no verdict wording"
        else:
            cell["reading"] = "not estimable: counts only; not 'holds', not 'no difference'"
        out["strata"][nm] = cell
    out["anySignDisagreement"] = any(c.get("F2_minus_F0", {}).get("signDisagreement") for c in out["strata"].values())
    out["oppositeSignFlags"] = [nm for nm, c in out["strata"].items() if c.get("F2_minus_F0", {}).get("oppositeSignFlag")]
    out["allSupported"] = all(c["status"] == "supported" for c in out["strata"].values())
    return out


# ------------------------------------------------------------------ helpers
def band_of(x):
    import n02_seasonal_fits as n02
    for nm, lo, hi in n02.BANDS:
        if lo <= x < hi:
            return nm
    return None


def ci(a):
    a = np.asarray([x for x in a if np.isfinite(x)], float)
    return None if len(a) == 0 else [float(np.percentile(a, 2.5)), float(np.percentile(a, 97.5))]


def kyiv_hour(epoch):
    d = datetime.fromtimestamp(epoch, mc.KYIV)
    return d.hour + d.minute / 60.0 + d.second / 3600.0


def raw_index(raw_dir):
    return {re.sub(r"\D", "", os.path.basename(q)): q for q in glob.glob(os.path.join(raw_dir, "*.csv"))}


def obd_coolant(path, t0_epoch):
    """OBD engine-coolant samples (epoch, value): clock time-of-day anchored to the master start time; midnight rollover handled."""
    try:
        df = pd.read_csv(path, usecols=lambda c: c == "time" or COOL_COL in c, low_memory=False)
    except Exception:
        return []
    cc = [c for c in df.columns if COOL_COL in c and "HV" not in c]
    if not cc:
        return []
    ts = pd.to_datetime(df["time"].astype(str), format="mixed", errors="coerce")
    sec = (ts.dt.hour * 3600 + ts.dt.minute * 60 + ts.dt.second + ts.dt.microsecond / 1e6).values
    if len(sec) == 0 or np.isnan(sec[0]):
        return []
    v = pd.to_numeric(df[cc[0]], errors="coerce").values
    out = []
    for s, x in zip(sec, v):
        if np.isfinite(x) and np.isfinite(s):
            out.append((t0_epoch + ((s - sec[0]) % 86400.0), float(x)))
    return out


def probe_boundary(path):
    """first/last valid reading of each pack probe T1..T4 (first/last value, and lag in s of the first reading from the first timestamp)."""
    import compute_summary_arrays as C
    import compute_drive_summary_v6 as v6
    df_raw = pd.read_csv(path, low_memory=False)
    df = df_raw.rename(columns={k: v for k, v in v6.COL_MAP.items() if k in df_raw.columns})
    tt = pd.Series(C._ft(df["time"], mixed=True)).reset_index(drop=True)
    ok = tt.notna()
    if not ok.any():
        return None
    t0 = tt[ok].min()
    firsts, lasts, lag = [], [], []
    for c in ("T1", "T2", "T3", "T4"):
        if c not in df.columns:
            continue
        x = pd.to_numeric(df[c], errors="coerce").reset_index(drop=True)
        m = x.notna() & (x >= -40) & (x <= 90) & ok
        if not m.any():
            continue
        tm = tt[m]
        firsts.append(float(x[tm.idxmin()])); lasts.append(float(x[tm.idxmax()])); lag.append((tm.min() - t0).total_seconds())
    return {"first": firsts, "last": lasts, "lag": max(lag) if lag else None}


# ------------------------------------------------------------------ T2 helpers
def make_c(d):
    """the Q1/Q2 analysis frame exactly as n02_seasonal_fits.q1_q2 builds it."""
    c = d[d.clean & (d.distance_km > 0.5) & d.ah_throughput.notna() & (d.ah_throughput > 0) & d.ambient_time_mean_c.notna() & d.pack_temp_time_mean_c.notna()].copy()
    c["cold"] = np.clip(15.0 - c.ambient_time_mean_c, 0, None)
    c["lahkm"] = np.log(c.ah_throughput / c.distance_km)
    c["ld"] = np.log(c.distance_km)
    c["ldur"] = np.log(c.duration_s / 60.0)
    return c.reset_index(drop=True)


def xy(c, kind):
    import n02_seasonal_fits as n02
    if kind == "Q1":
        return n02.design(c, ["class", "ld"], "cold"), c["lahkm"].astype(float).values
    return n02.design(c, ["class", "ldur"], "ambient_time_mean_c"), c["pack_temp_time_mean_c"].astype(float).values


def paired(cs, kind, nb):
    """arms in cs share rows (same files, same order); one set of day draws for all arms."""
    import n02_seasonal_fits as n02
    XY = [xy(c, kind) for c in cs]
    groups, _ = n02.day_index(cs[0]["date"].values)
    est = [n02.ols_slope(X, y) for X, y in XY]
    rng = np.random.default_rng(SEED)
    draws = []
    for _ in range(nb):
        ix = n02.boot_idx(groups, rng)
        try:
            draws.append([n02.ols_slope(X[ix], y[ix]) for X, y in XY])
        except Exception:
            draws.append([np.nan] * len(XY))
    D = np.array(draws)
    return est, D


def t2_variant(d, scr, nb, label):
    """arms: published (all drives, manual); matched control (screened subset, manual); screened (same drives, screened ambient)."""
    c_all = make_c(d)
    has = d.file.map(lambda f: f in scr)
    d_ctrl = d[has].copy()
    d_scr = d_ctrl.copy()
    d_scr["ambient_time_mean_c"] = d_scr.file.map(scr)
    c_ctrl, c_scr = make_c(d_ctrl), make_c(d_scr)
    keep = set(c_ctrl.file) & set(c_scr.file)
    c_ctrl = c_ctrl[c_ctrl.file.isin(keep)].reset_index(drop=True)
    c_scr = c_scr[c_scr.file.isin(keep)].reset_index(drop=True)
    assert list(c_ctrl.file) == list(c_scr.file)
    import n02_seasonal_fits as n02
    out = {"label": label, "published": {"nDrives": int(len(c_all)), "nDays": int(c_all.date.nunique())}, "subset": n02.support_block(c_ctrl) if len(c_ctrl) else None}
    if len(c_ctrl):
        out["subset_band_support"] = {nm: (n02.support_block(g) if len(g) else {"nDrives": 0, "status": "not shown"})
                                      for nm, lo, hi in n02.BANDS for g in [c_ctrl[(c_ctrl.ambient_time_mean_c >= lo) & (c_ctrl.ambient_time_mean_c < hi)]]}
    if len(c_ctrl) < MIN_DRIVES or c_ctrl.date.nunique() < MIN_DAYS:
        out["status"] = "not evaluable"; return out, c_all, c_ctrl
    for kind in ("Q1", "Q2"):
        est_all = n02.ols_slope(*xy(c_all, kind))
        est, D = paired([c_ctrl, c_scr], kind, nb)
        diff = D[:, 1] - D[:, 0]
        ctrl_ci, scr_ci, diff_ci = ci(D[:, 0]), ci(D[:, 1]), ci(diff)
        out[kind] = {"published_all_drives_estimate": round(float(est_all), 5), "matched_control": {"estimate": round(float(est[0]), 5), "ci95": ctrl_ci},
                     "screened": {"estimate": round(float(est[1]), 5), "ci95": scr_ci},
                     "ambient_effect_screened_minus_control": {"estimate": round(float(est[1] - est[0]), 5), "ci95_paired": diff_ci},
                     "subset_effect_control_minus_published": round(float(est[0] - est_all), 5),
                     "ambient_effect_interval_excludes_zero": bool(diff_ci is not None and (diff_ci[0] > 0 or diff_ci[1] < 0)),
                     "screened_outside_control_interval": bool(ctrl_ci is not None and not (ctrl_ci[0] <= est[1] <= ctrl_ci[1]))}
    out["status"] = "evaluated"
    return out, c_all, c_ctrl


# ------------------------------------------------------------------ main
def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--store", default=mi.default_store()); ap.add_argument("--out-dir", default=os.path.join(ROOT, "analyses"))
    ap.add_argument("--master", default=os.path.join(ROOT, "drive_master.csv"))
    ap.add_argument("--raw-dir", default=os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw"))
    ap.add_argument("--cache-dir", default=os.path.join(ROOT, "seasonal_fits_cache"))
    ap.add_argument("--gaps", default=None, help="gap-class table; default M837_cloud_gaps_796.csv, in --control the registered M729_cloud_gaps.csv")
    ap.add_argument("--nb", type=int, default=NB_DEFAULT)
    ap.add_argument("--stage", action="store_true", help="ingestion stage (M842 Rev 3): skip when store, master, tool and spec are unchanged since the last result; run the permanent 717 control first, then the live-master run")
    ap.add_argument("--control", action="store_true", help="reproduction control R0'' on the 717 registered files (M842 spec section 5)")
    ap.add_argument("--registered-dir", default=os.path.join(ROOT, "analyses"), help="where the registered 717 result files are read for the control")
    ap.add_argument("--registered-suffix", default="_717", help="suffix of the reference files in --registered-dir (M734_thermal_forcing<sfx>.json, M734_ambient_drives<sfx>.csv, M734_park_gaps<sfx>.csv)")
    a = ap.parse_args(argv)
    if a.gaps is None:
        a.gaps = os.path.join(ROOT, "analyses", "M729_cloud_gaps.csv" if a.control else "M837_cloud_gaps_796.csv")
    if not os.path.exists(os.path.join(a.store, "manifest.json")):
        print("mynissan_thermal: no cloud store, skipped (optional)"); return 0
    sys.stdout.reconfigure(encoding="utf-8")
    import n02_seasonal_fits as n02
    n02.CACHE_DIR = a.cache_dir
    master_md5 = mc.md5(a.master)
    frozen = [os.path.join(ROOT, "analyses", "M717_winter_predictions.json")]
    frozen_before = {p: mc.md5(p) for p in frozen if os.path.exists(p)}
    global CLIP_WINDOW
    CLIP_WINDOW = not a.control   # M930a item 3: the live run intersects the coverage window with the analysis window; the permanent 717 control keeps the registered rule so it still reproduces
    use_f = bool(a.control)    # Rev 2 group rule (primary = before F) only in the control; the 796 run has one primary basis
    n_master_rows = int(len(pd.read_csv(a.master, usecols=["file"])))
    tool_sha, spec_sha = _sha256(os.path.abspath(__file__)), _sha256(os.path.join(ROOT, "analyses", "M842_spec.md"))
    store_sha = _sha256(os.path.join(a.store, "manifest.json"))
    fingerprint = _sha256_text("|".join([master_md5, store_sha, tool_sha, spec_sha, _sha256(BASIS717_FILE)]))
    out_json = os.path.join(a.out_dir, "M734_thermal_forcing.json")
    if a.stage and not a.control and os.path.exists(out_json):
        try:
            last = json.load(open(out_json, encoding="utf-8")).get("stage", {}).get("inputFingerprint")
        except Exception:
            last = None
        if last == fingerprint:
            print("mynissan_thermal: skipped_up_to_date (master, cloud store, tool and spec unchanged since the last result)"); return 0
    if a.stage and not a.control:
        import subprocess, tempfile
        ctl_dir = tempfile.mkdtemp(prefix="m842_ctl_")
        cmd = [sys.executable, os.path.abspath(__file__), "--control", "--store", a.store, "--out-dir", ctl_dir, "--master", a.master, "--raw-dir", a.raw_dir, "--cache-dir", a.cache_dir, "--nb", str(a.nb),
               "--registered-dir", a.registered_dir, "--registered-suffix", a.registered_suffix]
        rc = subprocess.run(cmd, cwd=ROOT).returncode
        if rc != 0:
            print("mynissan_thermal: STOP, the permanent 717 control failed (exit %d); no result replaced" % rc); return 3
    res = {"milestone": "M734", "spec": "analyses/M734_spec.md Rev 2 + analyses/M842_spec.md Rev 3", "role": "auxiliary", "masterMd5": master_md5, "masterRows": n_master_rows, "registeredMasterMd5": REGISTERED_717_MD5,
           "mode": "control_R0pp_717_files" if a.control else "primary_live_master", "gates": {},
           "stage": {"inputFingerprint": fingerprint, "toolSha256": tool_sha, "specSha256": spec_sha, "storeManifestSha256": store_sha, "permanentControlPassed": bool(a.stage and not a.control)}}
    res["gates"]["R3_master_recorded"] = True
    try:
        log = json.load(open(os.path.join(ROOT, "analyses", "M717_winter_exposure_log.json"), encoding="utf-8"))["records"][-1]
        h0 = sum((log.get(k) or {}).get("hours", {}).get("below0", 0.0) for k in ("frozenBasis", "postBasisPreFreeze", "scoringSet"))
    except Exception:
        h0 = None    # information only: an absent or unreadable log never stops the tool
    res["E1_info"] = {"hours_below_0C_in_exposure_log": h0, "stop": False, "role": "information only (read-only look at the winter exposure log); stop rule E1 is replaced by the per-stratum support rule of analyses/M842_spec.md 3a; nothing is scored or written in the winter files"}
    b717 = json.load(open(BASIS717_FILE, encoding="utf-8"))
    files717 = set(b717["files"])
    if len(files717) != int(b717["nDrives"]) or b717["driveMasterMd5"] != REGISTERED_717_MD5:
        print("mynissan_thermal: basis-717 file list does not match its provenance"); return 1
    try:
        ref_rows = git_master_717_rows(files717)
        cur = {}
        with open(a.master, encoding="utf-8", newline="") as fh:
            for r_ in csv.DictReader(fh):
                if r_["file"] in files717:
                    cur[r_["file"]] = r_
        row_diff = [f for f in files717 if any(ref_rows.get(f, {}).get(c_) != cur.get(f, {}).get(c_) for c_ in READ_COLS)]
        other = {}
        for f in files717:
            for c_ in (ref_rows.get(f) or {}):
                if c_ not in READ_COLS and ref_rows[f].get(c_) != (cur.get(f) or {}).get(c_):
                    other[c_] = other.get(c_, 0) + 1
        res["R8a_other_columns_differing_rows"] = {"note": "information only; none is read by this tool (M842 spec Rev 2.1)", "columns": dict(sorted(other.items()))}
        res["gates"]["R8a_717_rows_identical_on_read_columns"] = bool(not row_diff)
        if row_diff:
            print("mynissan_thermal: STOP, rows of the 717 files differ from the 717-drive master:", row_diff[:10]); return 3
    except Exception as ex:
        res["gates"]["R8a_717_rows_identical_on_read_columns"] = "not checked: %s" % ex
        if a.control:
            print("mynissan_thermal: STOP, row identity check unavailable:", ex); return 3
    master = mc.load_master(a.master)
    if a.control:
        master = [m for m in master if m["file"] in files717]
    win = {m["file"]: m for m in master}
    veh = mi.load_stream(a.store, "Vehicle_Information")
    trip = mi.load_stream(a.store, "Trip_Information")
    amb = [(t, mc.fnum(x["ExternalTempDisplayValue"])) for t, x in veh if x["ExternalTempDisplayValue"] != ""]
    amb = [(t, v) for t, v in amb if v is not None]
    cool = [(t, mc.fnum(x["EngineCoolantTemp"])) for t, x in veh if x["EngineCoolantTemp"] != ""]
    spd = [(t, mc.speed_kmh(x["SpeedDisplayedValueinkmh"])) for t, x in trip if mc.speed_kmh(x["SpeedDisplayedValueinkmh"]) is not None]
    spd = [(t, v) for t, v in spd if v is not None]
    at, st = [t for t, _ in amb], [t for t, _ in spd]
    vals = sorted({v for _, v in amb})
    quantum = min([b - a_ for a_, b in zip(vals, vals[1:])] or [1.0])
    res["resolution"] = {"ambient_quantum_C": quantum, "ambient_samples": len(amb), "ambient_min_max": [min(vals), max(vals)], "median_ambient_interval_s": float(np.median(np.diff(at))),
                         "median_speed_interval_s": float(np.median(np.diff(st))), "speed_samples": len(spd)}

    def win_of(series_t, series, lo, hi):
        i, j = bisect.bisect_left(series_t, lo), bisect.bisect_right(series_t, hi)
        return series[i:j]

    # ---- per-drive cloud ambient (T1)
    all_files = sorted(pd.read_csv(a.master, usecols=["file"])["file"])
    if a.control:
        all_files = [f for f in all_files if f in files717]
    d = n02.load_drives(n02.corpus_endpoints(a.raw_dir, all_files))
    if a.control:
        d = d[d.file.isin(files717)].reset_index(drop=True)    # M842 Rev 2.2: the control frame holds only the 717 files (gap construction included)
    byf = d.set_index("file")
    rows, scr = [], {c: {} for c in ("cut120", "cut180", "cut300", "cut180_speed5", "cut180_driftfree")}
    legacy180 = {}
    m0s = {}
    for f, m in win.items():
        lo, hi = m["t0"] - PAD, m["t1"] + PAD
        sa, aa = win_of(st, spd, lo, hi), win_of(at, amb, lo, hi)
        m0, m0_5 = movement_start(sa, 0.0), movement_start(sa, 5.0)
        m0s[f] = m0
        manual = float(byf.loc[f, "ambient_time_mean_c"]) if f in byf.index and pd.notna(byf.loc[f, "ambient_time_mean_c"]) else None
        base = baseline_mean(aa, lo, hi)
        grp2 = "post_F" if m["t0"] > F_EPOCH + 3600 else ("excluded_near_F" if abs(m["t0"] - F_EPOCH) <= 3600 else "primary")
        r = {"file": f, "date": m["date"], "group": grp2 if use_f else "primary", "manual_c": manual, "baseline_c": None if base is None else round(base["mean"], 3), "m0_found": m0 is not None}
        for cut in CUTOFFS:
            s = screened_mean(aa, m0, m["t1"], cut, quantum)
            if cut == 180.0 and not a.control:   # M930a item 3: the registered rule beside the window-intersected rule (report only)
                sl = screened_mean(aa, m0, m["t1"], cut, quantum, clip=False)
                legacy180[f] = None if sl is None else sl["represented"]
            r["screened%d_c" % cut] = None if s is None else round(s["mean"], 3)
            if cut == 180.0:
                r["drift_flag"] = None if s is None else int(s["drift"]); r["represented_180"] = None if s is None else round(s["represented"], 3)
                if s is not None and r["group"] == "primary":
                    scr["cut180"][f] = s["mean"]
                    if not s["drift"]:
                        scr["cut180_driftfree"][f] = s["mean"]
            elif s is not None and r["group"] == "primary":
                scr["cut%d" % cut][f] = s["mean"]
        s5 = screened_mean(aa, m0_5, m["t1"], 180.0, quantum)
        r["screened180_speed5_c"] = None if s5 is None else round(s5["mean"], 3)
        if s5 is not None and r["group"] == "primary":
            scr["cut180_speed5"][f] = s5["mean"]
        rows.append(r)
    R = pd.DataFrame(rows)
    R["basis"] = R.file.map(lambda f: "registered717" if f in files717 else "post717")
    clock = {}
    for sh in (16.0, -16.0):
        at2 = [t + sh for t in at]; st2 = [t + sh for t in st]
        amb2 = [(t + sh, v) for t, v in amb]; spd2 = [(t + sh, v) for t, v in spd]
        dif = []
        for f, m in win.items():
            if use_f and m["t0"] > F_EPOCH - 3600:
                continue
            lo, hi = m["t0"] - PAD, m["t1"] + PAD
            m0b = movement_start(win_of(st2, spd2, lo, hi), 0.0)
            sb = screened_mean(win_of(at2, amb2, lo, hi), m0b, m["t1"], 180.0, quantum)
            base_v = R.loc[R.file == f, "screened180_c"].iloc[0]
            if sb is not None and pd.notna(base_v):
                dif.append(sb["mean"] - base_v)
        dif = np.array(dif)
        clock["%+.0f s" % sh] = {"n_drives": int(len(dif)), "median_diff_C": float(np.median(dif)) if len(dif) else None, "p90_abs_diff_C": float(np.percentile(np.abs(dif), 90)) if len(dif) else None,
                                 "max_abs_diff_C": float(np.abs(dif).max()) if len(dif) else None}
    pr = R[R.group == "primary"]
    t1 = {"definition": "screened (180 s after sustained movement) minus manual ambient", "n_primary_drives": int(len(pr)), "n_post_F_drives": int((R.group == "post_F").sum()),
          "coverage": {"with_m0": int(pr.m0_found.sum()), **{"screened%d" % c: int(pr["screened%d_c" % c].notna().sum()) for c in CUTOFFS}, "screened180_speed5": int(pr.screened180_speed5_c.notna().sum()),
                       "drift_flagged": int((pr.drift_flag == 1).sum()), "with_manual": int(pr.manual_c.notna().sum())}}
    both = pr.dropna(subset=["manual_c", "screened180_c"]).copy() if "screened180_c" in pr else pr.iloc[0:0]
    both["diff"] = both.screened180_c - both.manual_c
    if len(both) >= MIN_DRIVES:
        groups, _ = n02.day_index(both["date"].values)
        rng = np.random.default_rng(SEED)
        meds = [np.median(both["diff"].values[n02.boot_idx(groups, rng)]) for _ in range(a.nb)]
        t1["screened_minus_manual"] = {"n_drives": int(len(both)), "n_days": int(both.date.nunique()), "median": float(both["diff"].median()), "ci95_day_bootstrap": ci(meds),
                                       "median_abs": float(both["diff"].abs().median()), "p90_abs": float(both["diff"].abs().quantile(0.9)), "share_abs_gt_3C": float((both["diff"].abs() > 3).mean())}
        both["band"] = both.manual_c.map(band_of); both["band_scr"] = both.screened180_c.map(band_of)
        t1["cohort_switches"] = {"n": int((both.band != both.band_scr).sum()), "files": both[both.band != both.band_scr].file.tolist()}
        def sup(n_, dates):
            if n_ < MIN_DRIVES or len(set(dates)) < MIN_DAYS:
                return "not evaluable", None
            ess = n02.support(list(dates), np.ones(len(dates)))[1]
            return ("exploratory (essDays < 10, no verdict wording)" if ess < 10 else "supported"), round(float(ess), 2)
        t1["by_band"] = {nm: ({"n_drives": int(len(g)), "n_days": int(g.date.nunique()), "median_diff": float(g["diff"].median()),
                               "status": sup(len(g), g.date.values)[0], "essDays": sup(len(g), g.date.values)[1]}) for nm, g in both.groupby("band")}
        both["stratum"] = both.manual_c.map(stratum_of)
        t1["strata"] = {}
        for nm, lo, hi in STRATA:
            g_ = both[both.stratum == nm]
            cs = cell_support(g_.date.values)
            cell = dict(cs)
            if cs["status"] != "not estimable":
                gg_, _ = n02.day_index(g_["date"].values)
                rg_ = np.random.default_rng(SEED)
                cell.update({"median_diff": float(g_["diff"].median()), "ci95_day_bootstrap": ci([np.median(g_["diff"].values[n02.boot_idx(gg_, rg_)]) for _ in range(a.nb)]),
                             "median_abs": float(g_["diff"].abs().median()), "p90_abs": float(g_["diff"].abs().quantile(0.9)), "reading": "exploratory: no verdict wording" if cs["status"] == "exploratory" else "supported"})
            t1["strata"][nm] = cell
        t1["strata_note"] = "M842 strata by the manual drive-mean ambient; by_band (legacy three bands) is kept for the control and its below-5 band contains the sub-zero drives"
        t1["by_month"] = {m_: {"n_drives": int(len(g)), "median_diff": float(g["diff"].median())} for m_, g in both.groupby(both.date.str[:7])}
    bb = pr.dropna(subset=["manual_c", "baseline_c"])
    if len(bb):
        e = (bb.baseline_c - bb.manual_c)
        t1["baseline_vs_manual"] = {"n_drives": int(len(bb)), "median_abs": float(e.abs().median()), "p90_abs": float(e.abs().quantile(0.9)), "n_abs_gt_3C": int((e.abs() > 3).sum()),
                                    "R1_note": "handoff targets (565 logs, median 0.28 C, P90 2.23 C) are unverified known-answer targets; the 565-log subset cannot be identified here, so R1 for T1 is not testable; live-set values are shown for comparison only"}
    t1["clock_offset_sensitivity"] = {"note": "cloud timestamps shifted by +-16 s (M730 estimate, not applied in the primary); screened mean minus the unshifted screened mean on the same drives", **clock}
    res["T1_ambient"] = t1
    res["gates"]["R1_T1"] = "not testable (565-log subset not identifiable); live values reported"

    # ---- T2
    t2 = {}
    pri_files = set(pr.file)
    dP = d[d.file.isin(pri_files)].copy()
    import json as _j
    pub = _j.load(open(os.path.join(ROOT, "summary_arrays.json"), encoding="utf-8"))["seasonalFits"]
    c_pub = make_c(dP)
    r2 = {k: round(float(n02.ols_slope(*xy(c_pub, k))), 5) for k in ("Q1", "Q2")}
    res["gates"]["R2_reproduce_published"] = {"Q1_replicated_primary_drives": r2["Q1"], "Q2_replicated_primary_drives": r2["Q2"], "Q1_published": pub["Q1"]["primary"]["estimate"], "Q2_published": pub["Q2"]["primary"]["estimate"]}
    c_full = make_c(d)
    ok2 = abs(round(float(n02.ols_slope(*xy(c_full, "Q1"))), 5) - pub["Q1"]["primary"]["estimate"]) <= 1e-5 and abs(round(float(n02.ols_slope(*xy(c_full, "Q2"))), 5) - pub["Q2"]["primary"]["estimate"]) <= 1e-5
    res["gates"]["R2_all_717_match_1e-5"] = bool(ok2)
    for lab, key in (("primary_180s", "cut180"), ("cutoff_120s", "cut120"), ("cutoff_300s", "cut300"), ("speed_gt_5_start", "cut180_speed5"), ("drift_free_only", "cut180_driftfree")):
        out, c_all, c_ctrl = t2_variant(dP, scr[key], a.nb, lab)
        if lab == "primary_180s" and len(c_ctrl):
            out["screened_subset_vs_published_set"] = {"median_distance_km": [float(c_ctrl.distance_km.median()), float(c_all.distance_km.median())], "median_duration_min": [float(c_ctrl.duration_s.median() / 60), float(c_all.duration_s.median() / 60)],
                                                       "class_share": {k: [float((c_ctrl.dclass == k).mean()), float((c_all.dclass == k).mean())] for k in sorted(c_all.dclass.unique())},
                                                       "note": "pairs are [screened subset, published set]"}
            out["escalate_to_Director"] = bool(out.get("status") == "evaluated" and any(out[k]["ambient_effect_interval_excludes_zero"] or out[k]["screened_outside_control_interval"] for k in ("Q1", "Q2")))
        t2[lab] = out
        if lab == "primary_180s":
            t2["strata_support"] = {"definition": "drives of the Q1/Q2 analysis frame by manual drive-mean ambient (all drives = published set; screened subset = matched-control drives)",
                                    "all_drives": {nm: cell_support(c_all[c_all.ambient_time_mean_c.map(stratum_of) == nm].date.values) for nm, _, _ in STRATA},
                                    "screened_subset": {nm: cell_support(c_ctrl[c_ctrl.ambient_time_mean_c.map(stratum_of) == nm].date.values) for nm, _, _ in STRATA}}
    # descriptive variant (M842 spec 3c): drives with manual ambient below 0 C removed from both arms; no verdict, no per-stratum refit
    nz_files = set(dP[dP.ambient_time_mean_c.map(lambda x: stratum_of(x) not in (None, STRATA[0][0]))].file)
    out_nz, _, _ = t2_variant(dP[dP.file.isin(nz_files)].copy(), {f: v for f, v in scr["cut180"].items() if f in nz_files}, a.nb, "below0_manual_excluded")
    out_nz["reading"] = "descriptive only: published estimator on the drives with manual ambient at or above 0 C; the linear cold term max(15 - ambient, 0) extends below 0 by construction (untested linearity)"
    t2["below0_manual_excluded"] = out_nz
    t2["kept_unchanged"] = "ambient_start_c and ambient_end_c (Q2 start-on-start, Q3) keep their published values in T2; the cloud endpoint ambient enters only in T3"
    t2["reading"] = "associations by thermal class; a Q2 slope change is an errors-in-variables sensitivity, never a correction; verdict only on primary_180s"
    res["T2_Q1_Q2"] = t2

    # ---- T3
    gcls = {(r["prev"], r["next"]): r["class"] for r in csv.DictReader(open(a.gaps, encoding="utf-8"))} if os.path.exists(a.gaps) else {}
    dd = d.reset_index(drop=True)
    prev = dd.shift(1)
    ok = dd.clean & prev.clean.fillna(False).astype(bool) & (dd.gap_h >= n02.GAP_LO_H) & (dd.gap_h <= n02.GAP_HI_H)
    P = pd.DataFrame({"prev": prev.file, "next": dd.file, "date": dd["date"], "gap_h": dd.gap_h, "T0": prev.tLast, "T1": dd.tFirst, "ambPrevEnd": prev.ambient_end_c, "ambNextStart": dd.ambient_start_c,
                      "prevT0": prev.t0, "prevDur": prev.duration_s})[ok].reset_index(drop=True)
    P["A_man"] = (P.ambPrevEnd + P.ambNextStart) / 2.0
    P["cls"] = [gcls.get((a_, b_), "") for a_, b_ in zip(P.prev, P.next)]
    # cloud endpoint ambient
    def endpoints(f):
        m = win[f]; m0 = m0s.get(f)
        if m0 is None:
            return None, None
        aa = win_of(at, amb, m["t0"] - PAD, m["t1"] + PAD)
        s = endpoint_mean(aa, max(m0 + 180.0, m["t1"] + PAD - 600.0), m["t1"] + PAD)
        e = endpoint_mean(aa, m0 + 180.0, min(m0 + 180.0 + 600.0, m["t1"] + PAD))
        return (None if s is None else s["mean"]), (None if e is None else e["mean"])
    cache = {}
    for f in set(P.prev) | set(P.next):
        cache[f] = endpoints(f) if f in win else (None, None)
    P["A0c"] = P.prev.map(lambda f: cache[f][0]); P["A1c"] = P.next.map(lambda f: cache[f][1])
    primary_set = set(pr.file)
    P["primary"] = P.prev.isin(primary_set) & P.next.isin(primary_set)
    base = P.dropna(subset=["T0", "T1", "A_man"])
    base = base[base.primary]
    G = base.dropna(subset=["A0c", "A1c"])
    G = G[G.cls == "stationary_consistent"].reset_index(drop=True)
    t3 = {"n_pairs_eligible": int(len(P)), "n_primary_with_probe_endpoints_and_manual_ambient": int(len(base)), "n_cloud_stationary_subset": int(len(G)), "n_days": int(G.date.nunique()) if len(G) else 0,
          "note": "next-start ambient is observed together with the pack outcome: a consistency comparison, not a forecast; screened endpoints use samples after M0+180 s only"}
    if len(G) >= 20 and G.date.nunique() >= MIN_DAYS:
        G["Ac"] = (G.A0c + G.A1c) / 2.0
        G["Am"] = G.A_man
        G["basis"] = np.where(G.prev.isin(files717) & G.next.isin(files717), "registered717", "post717")
        # diurnal parameters for F4 from the screened cloud endpoints (no outcome used)
        drv = []
        for f, (s0, e0) in cache.items():
            if f in win and s0 is not None and e0 is not None and f in byf.index:
                dt0 = win[f]["t0"]
                drv.append({"day": win[f]["date"], "month": int(win[f]["date"][5:7]), "h0": kyiv_hour(dt0), "h1": kyiv_hour(dt0) + (win[f]["t1"] - dt0) / 3600.0, "A0": e0, "A1": s0})
        drv = pd.DataFrame(drv)
        import park_model as PM
        par = {}
        for seas, g in drv.groupby(np.where(drv.month <= 8, "summer", "autumn")):
            par[seas] = PM._fit_diurnal(g)
        W = PM.W
        G["month"] = G.date.str[5:7].astype(int)
        G["season"] = np.where(G.month <= 8, "summer", "autumn")
        G["amp"] = G.season.map(lambda s: par.get(s, par.get("autumn", (0, 0)))[0]); G["hpk"] = G.season.map(lambda s: par.get(s, par.get("autumn", (0, 0)))[1])
        G["clock0"] = [((pd.Timestamp(pt).hour + pd.Timestamp(pt).minute / 60 + pd.Timestamp(pt).second / 3600) + du / 3600.0) % 24 for pt, du in zip(G.prevT0, G.prevDur)]
        G["Abar_e"] = G.A0c - G.amp * np.cos(W * (G.clock0 - G.hpk))
        G["Abar_s"] = G.A1c - G.amp * np.cos(W * ((G.clock0 + G.gap_h) % 24 - G.hpk))
        G["slope"] = (G.Abar_s - G.Abar_e) / G.gap_h.clip(lower=1e-3)
        T0, T1v, g = G.T0.values, G.T1.values, G.gap_h.values
        days = np.array(sorted(G.date.unique()))
        blocks = np.array_split(days, min(n02.FOLDS, len(days)))
        names = ["F0_manual_const", "F2_cloud_const", "F3_cloud_linear", "F4_cloud_diurnal", "persistence", "full_relaxation"]
        err = {k: np.full(len(G), np.nan) for k in names}
        sgn = {k: np.full(len(G), np.nan) for k in names}
        fold_id = np.full(len(G), -1)
        q80, q90 = {k: np.full(len(G), np.nan) for k in names}, {k: np.full(len(G), np.nan) for k in names}
        taus = {k: [] for k in names[:4]}
        from scipy.optimize import least_squares
        for bi, blk in enumerate(blocks):
            te = G.date.isin(blk).values; tr = ~te
            if tr.sum() < 20 or te.sum() == 0:
                continue
            fold_id[te] = bi
            fits = {}
            fits["F0_manual_const"] = fit_tau(lambda tt, ix=tr: f_const_pred(T0[ix][:, None], G.Am.values[ix][:, None], g[ix][:, None], tt[None, :]), T1v[tr])
            fits["F2_cloud_const"] = fit_tau(lambda tt, ix=tr: f_const_pred(T0[ix][:, None], G.Ac.values[ix][:, None], g[ix][:, None], tt[None, :]), T1v[tr])
            fits["F3_cloud_linear"] = fit_tau(lambda tt, ix=tr: f3_pred(T0[ix][:, None], G.A0c.values[ix][:, None], G.A1c.values[ix][:, None], g[ix][:, None], tt[None, :]), T1v[tr])
            f4 = lambda th, ix: PM.park_T(T0[ix], g[ix], G.clock0.values[ix], G.Abar_e.values[ix], G.slope.values[ix], G.amp.values[ix], G.hpk.values[ix], th[0], th[1])
            th = least_squares(lambda t_: f4(t_, tr) - T1v[tr], PM.X0, bounds=(PM.LO, PM.HI)).x
            fits["F4_cloud_diurnal"] = (th[0], th[1])
            def predict(k, ix):
                if k == "F0_manual_const": return f_const_pred(T0[ix], G.Am.values[ix], g[ix], fits[k])
                if k == "F2_cloud_const": return f_const_pred(T0[ix], G.Ac.values[ix], g[ix], fits[k])
                if k == "F3_cloud_linear": return f3_pred(T0[ix], G.A0c.values[ix], G.A1c.values[ix], g[ix], fits[k])
                if k == "F4_cloud_diurnal": return f4(fits[k], ix)
                if k == "persistence": return T0[ix]
                return G.Ac.values[ix]
            for k in names:
                if k in taus: taus[k].append(float(fits[k] if k != "F4_cloud_diurnal" else fits[k][0]))
                e_te = np.abs(predict(k, te) - T1v[te]); e_tr = np.abs(predict(k, tr) - T1v[tr])
                err[k][te] = e_te
                sgn[k][te] = predict(k, te) - T1v[te]
                q80[k][te] = conformal_q(e_tr, 0.2); q90[k][te] = conformal_q(e_tr, 0.1)
        sc = ~np.isnan(err["F0_manual_const"])
        groups, _ = n02.day_index(G.date.values[sc])
        rng = np.random.default_rng(SEED)
        draws = [n02.boot_idx(groups, rng) for _ in range(a.nb)]
        summ = {}
        for k in names:
            e = err[k][sc]
            summ[k] = {"mae": float(e.mean()), "median_abs_error": float(np.median(e)), "p90_abs_error": float(np.percentile(e, 90)), "n_gaps": int(sc.sum()), "n_days": int(len(groups)),
                       "tau_per_fold_h": [round(x, 3) for x in taus.get(k, [])]}
        contrasts = {}
        for k in ("F2_cloud_const", "F3_cloud_linear", "F4_cloud_diurnal", "persistence", "full_relaxation"):
            diff = err[k][sc] - err["F0_manual_const"][sc]
            bs = [diff[ix].mean() for ix in draws]
            contrasts[k + "_minus_F0"] = {"mean_abs_error_difference": float(diff.mean()), "ci95_day_bootstrap": ci(bs), "interval_excludes_zero": bool(ci(bs)[0] > 0 or ci(bs)[1] < 0),
                                          "verdict": ("difference supported" if (ci(bs)[0] > 0 or ci(bs)[1] < 0) else "not established") if k == "F2_cloud_const" else "descriptive"}
        comp_txt = "; ".join("%s: n=%d gaps, %d days" % (nm, c["n"], c["nDays"]) for nm, c in ((nm, cell_support(G.date.values[(G.Ac.map(stratum_of).values == nm) & sc])) for nm, _, _ in STRATA))
        contrasts["F2_cloud_const_minus_F0"]["composition_by_stratum_Ac"] = comp_txt
        cal = {}
        bands = G.Ac.map(band_of).values
        terc = pd.qcut(G.gap_h, 3, labels=["short", "mid", "long"]).values
        for k in ("F0_manual_const", "F2_cloud_const"):
            cal[k] = {}
            for nm, mask in [("all", np.ones(len(G), bool))] + [(b, bands == b) for b in sorted(set(bands))] + [("gap_" + t, terc == t) for t in ("short", "mid", "long")]:
                m = mask & sc
                nd = G.date.values[m]
                if m.sum() < MIN_DRIVES or len(set(nd)) < MIN_DAYS:
                    cal[k][nm] = {"n_gaps": int(m.sum()), "status": "not evaluable"}; continue
                gg, _ = n02.day_index(nd)
                hit80, hit90 = (err[k][m] <= q80[k][m]).astype(float), (err[k][m] <= q90[k][m]).astype(float)
                rr = np.random.default_rng(SEED)
                b80 = [hit80[n02.boot_idx(gg, rr)].mean() for _ in range(a.nb)]
                rr = np.random.default_rng(SEED)
                b90 = [hit90[n02.boot_idx(gg, rr)].mean() for _ in range(a.nb)]
                eff = n02.support(nd, np.ones(len(nd)))[1]
                cal[k][nm] = {"n_gaps": int(m.sum()), "n_days": int(len(set(nd))), "coverage80": float(hit80.mean()), "ci80": ci(b80), "coverage90": float(hit90.mean()), "ci90": ci(b90),
                              "status": "exploratory (essDays < 10)" if eff < 10 else "supported"}
        hit80d = {k: (err[k] <= q80[k]).astype(float) for k in names}
        hit90d = {k: (err[k] <= q90[k]).astype(float) for k in names}
        t3["strata_Ac_primary"] = stratum_report(G, "Ac", err, sgn, hit80d, hit90d, sc, fold_id, a.nb, T0, T1v, g)
        t3["strata_Am_manual"] = stratum_report(G, "Am", err, sgn, hit80d, hit90d, sc, fold_id, a.nb, T0, T1v, g)
        t3["pooled_composition"] = {nm: {"n": c["n"], "nDays": c["nDays"], "status": c["status"]} for nm, c in t3["strata_Ac_primary"]["strata"].items()}
        mb = {}
        tr = (G.month <= 8).values; te = (G.month >= 9).values
        if tr.sum() >= 20 and te.sum() >= MIN_DRIVES:
            tF0 = fit_tau(lambda tt: f_const_pred(T0[tr][:, None], G.Am.values[tr][:, None], g[tr][:, None], tt[None, :]), T1v[tr])
            tF2 = fit_tau(lambda tt: f_const_pred(T0[tr][:, None], G.Ac.values[tr][:, None], g[tr][:, None], tt[None, :]), T1v[tr])
            mb = {"train_gaps": int(tr.sum()), "test_gaps": int(te.sum()), "test_days": int(G.date[te].nunique()),
                  "mae_F0": float(np.abs(f_const_pred(T0[te], G.Am.values[te], g[te], tF0) - T1v[te]).mean()), "mae_F2": float(np.abs(f_const_pred(T0[te], G.Ac.values[te], g[te], tF2) - T1v[te]).mean()),
                  "tau_F0_h": tF0, "tau_F2_h": tF2, "note": "transfer check that mixes season with the hold-out; not a clean hold-out"}
        t3.update({"folds": len(blocks), "models": summ, "contrasts": contrasts, "split_conformal_coverage": cal, "month_blocked_secondary": mb,
                   "published_tau_in_sample_h": pub["Q3"]["primary"]["tauH"], "diurnal_params_cloud": {k: {"amp": v[0], "hpk": v[1]} for k, v in par.items()},
                   "F3_closed_form": "T(g) = A0 + b g - b/k + (T0 - A0 + b/k) exp(-k g), b = (A1 - A0)/g, k = 1/tau"})
        e0m, e1m = (G.T0 - G.Am).values, (G.T1 - G.Am).values
        predm = np.full(len(G), np.nan)
        for blk in blocks:
            te_ = G.date.isin(blk).values
            if (~te_).sum() < 20 or te_.sum() == 0:
                continue
            tk = n02.l1_tau(e0m[~te_], e1m[~te_], g[~te_]); predm[te_] = G.Am.values[te_] + e0m[te_] * np.exp(-g[te_] / tk)
        e_f1 = np.abs(predm - T1v)
        t3["F1_manual_control"] = {"definition": "published n02 construction (temperature scale, n02.l1_tau, same folds) on the same gaps", "mae": float(np.nanmean(e_f1)),
                                   "max_abs_difference_in_prediction_error_vs_F0": float(np.nanmax(np.abs(e_f1 - err["F0_manual_const"]))),
                                   "reading": "identical to F0 by construction; the check compares two independent tau optimisers"}
        G["fold_err_F0"] = err["F0_manual_const"]; G["fold_err_F2"] = err["F2_cloud_const"]; G["fold_err_F3"] = err["F3_cloud_linear"]; G["fold_err_F4"] = err["F4_cloud_diurnal"]
        os.makedirs(a.out_dir, exist_ok=True)
        G[["prev", "next", "date", "gap_h", "T0", "T1", "Am", "A0c", "A1c", "Ac", "cls", "fold_err_F0", "fold_err_F2", "fold_err_F3", "fold_err_F4", "basis"]].round(4).to_csv(os.path.join(a.out_dir, "M734_park_gaps.csv"), index=False, lineterminator="\n")
    else:
        t3["status"] = "not evaluable"
    # F1 control on the full base with the published fold construction (reference)
    if len(base) >= 20:
        bs_ = base.copy(); bs_["amb"] = bs_.A_man
        e0, e1, gp = (bs_.T0 - bs_.amb).values, (bs_.T1 - bs_.amb).values, bs_.gap_h.values
        dys = np.array(sorted(bs_.date.unique())); bl = np.array_split(dys, min(n02.FOLDS, len(dys)))
        pred = np.full(len(bs_), np.nan)
        for blk in bl:
            te = bs_.date.isin(blk).values
            if (~te).sum() < 20 or te.sum() == 0: continue
            tk = n02.l1_tau(e0[~te], e1[~te], gp[~te]); pred[te] = e0[te] * np.exp(-gp[te] / tk)
        s_ = ~np.isnan(pred)
        t3["F0_manual_full_primary_base"] = {"n_gaps": int(s_.sum()), "median_abs_error_C": float(np.median(np.abs(pred - e1)[s_])), "mae_C": float(np.abs(pred - e1)[s_].mean()),
                                              "R1_note": "handoff 223-gap rule (stationary-consistent, 0.5-36 h, four probes, both ambients) is not identifiable from the live data, so R1 for T3 is not testable; this is the live primary-base reference"}
    res["gates"]["R1_T3"] = "not testable (223-gap subset not identifiable); live reference reported"
    # warm-rise audit
    idx = raw_index(a.raw_dir)
    cand = P[(P.primary) & P.T0.notna() & P.T1.notna() & (P.gap_h >= 2 / 60.0) & (P.gap_h <= 6.0) & (P.cls == "stationary_consistent") & ((P.T1 - P.T0) > 1.0)]
    audit = []
    for _, r in cand.iterrows():
        c = {"dA": None if (r.A0c is None or r.A1c is None or pd.isna(r.A0c) or pd.isna(r.A1c)) else float(r.A1c - r.A0c)}
        for tag, f in (("prev", r.prev), ("next", r.next)):
            p_ = idx.get(re.sub(r"\D", "", f))
            b = probe_boundary(p_) if p_ else None
            if b:
                if tag == "prev": c["spread"] = (max(b["last"]) - min(b["last"])) if b["last"] else None
                else:
                    c["first_probe_lag_s"] = b["lag"]
                    c["spread"] = max(c.get("spread") or 0.0, (max(b["first"]) - min(b["first"])) if b["first"] else 0.0)
        ge = win_of(st, spd, win[r.prev]["t1"], win[r.next]["t0"]) if r.prev in win and r.next in win else []
        c["gap_speed_max"] = max([v for _, v in ge], default=None) if ge is not None and len(ge) else None
        audit.append({"prev": r.prev, "next": r.next, "date": r.date, "gap_h": round(float(r.gap_h), 3), "rise_C": round(float(r.T1 - r.T0), 2), **audit_case(c), "inputs": {k: (None if v is None else round(float(v), 2)) for k, v in c.items()}})
    nun = [x for x in audit if x["unexplained"]]
    t3["warm_rise_audit"] = {"n_cases": len(audit), "cases": audit, "n_unexplained": len(nun), "n_unexplained_days": len({x["date"] for x in nun}),
                             "second_state_milestone_triggered": bool(len(nun) >= 5 and len({x["date"] for x in nun}) >= 3),
                             "regenerated": "the spec text names eight cases (handoff, 665-drive basis); the list is regenerated on the live corpus", "note": "A2 is false by construction when the endpoint extractor accepted the first reading (within 60 s); A4 is None when no cloud speed sample lies in the gap; None counts as not-explained-by that criterion"}
    res["T3_parked_forcing"] = t3

    # ---- T4 coolant
    cl_t = [t for t, _ in cool]
    idxr = raw_index(a.raw_dir)
    pairs = []
    for f, m in win.items():
        snaps = [(t, v) for t, v in win_of(cl_t, cool, m["t1"] - 30.0, m["t1"] + 60.0) if v is not None]
        if not snaps:
            continue
        tc, vc = snaps[-1]
        pth = idxr.get(re.sub(r"\D", "", f))
        obd = obd_coolant(pth, m["t0"]) if pth else []
        ot = [t for t, _ in obd]
        j = bisect.bisect_left(ot, tc)
        cand_ = [k for k in (j - 1, j) if 0 <= k < len(obd) and abs(ot[k] - tc) <= 15.0]
        if cand_:
            k = min(cand_, key=lambda k: abs(ot[k] - tc))
            pairs.append({"file": f, "date": m["date"], "age_s": tc - m["t1"], "res": vc - obd[k][1], "phase": "inside_log" if tc <= m["t1"] else "after_log_end"})
    PD = pd.DataFrame(pairs)
    t4 = {"drives_with_end_snapshot": int(sum(1 for f, m in win.items() if win_of(cl_t, cool, m["t1"] - 30.0, m["t1"] + 60.0))), "paired_within_15s": int(len(PD)),
          "note": "residual = cloud minus OBD engine coolant; no coolant model fitted"}
    for ph, g_ in (PD.groupby("phase") if len(PD) else []):
        t4[ph] = {"n": int(len(g_)), "n_days": int(g_.date.nunique()), "median": float(g_.res.median()), "p90_abs": float(g_.res.abs().quantile(0.9)), "median_age_s": float(g_.age_s.median())}
    res["T4_coolant"] = t4

    # ---- full-range claim (M842 spec 3b, R3, R4); script-written, nothing typed
    t3s = t3.get("strata_Ac_primary")
    fr = {"T1": {"allSupported": bool(t1.get("strata") and all(c["status"] == "supported" for c in t1["strata"].values())), "statuses": {nm: c["status"] for nm, c in t1.get("strata", {}).items()},
                 "observedManualAmbientMinMax": [float(R.manual_c.min()), float(R.manual_c.max())]}}
    if t3s:
        fr["T3"] = {"allSupported": bool(t3s["allSupported"]), "anySignDisagreement": bool(t3s["anySignDisagreement"]), "oppositeSignFlags": t3s["oppositeSignFlags"], "statuses": {nm: c["status"] for nm, c in t3s["strata"].items()},
                    "observedGapAmbientMinMax": [float(G.Ac.min()), float(G.Ac.max())],
                    "missingToSupported": {nm: c["missingToSupported"] for nm, c in t3s["strata"].items() if c["status"] != "supported"}}
        t3m = t3.get("strata_Am_manual") or {}
        fr["T3"]["allSupportedAm"] = bool(t3m.get("allSupported"))
        s0 = t3s["strata"][STRATA[0][0]]
        last_folds = set(range(max(0, len(blocks) - 2), len(blocks)))
        fr["T3"]["s0InLastFoldsOnly"] = bool(s0["foldsContaining"] and set(s0["foldsContaining"]) <= last_folds)
        fr["T3"]["qualifier"] = "transfer check: the sub-zero gaps lie in the last folds, so tau and the interval quantiles come from other days" if fr["T3"]["s0InLastFoldsOnly"] else None
        fr["T3"]["fullRangeClaim"] = bool(fr["T3"]["allSupported"] and fr["T3"]["allSupportedAm"] and not fr["T3"]["anySignDisagreement"])
        lowest = t3s["strata"][STRATA[0][0]]
        fr["T3"]["wording"] = ("evaluated over the full observed temperature range" if fr["T3"]["fullRangeClaim"] else
                               "evaluated above 0 C; below 0 C: %s (%d gaps, %d days)" % (lowest["status"], lowest["n"], lowest["nDays"]))
        if "F2_cloud_const_minus_F0" in t3.get("contrasts", {}):
            c_ = t3["contrasts"]["F2_cloud_const_minus_F0"]
            c_["verdictWording"] = (c_["verdict"] + "; " + fr["T3"]["wording"] + "; composition by stratum of the mean gap ambient: " + c_["composition_by_stratum_Ac"] +
                                    ("; points of opposite sign to the other strata (R2 flag, conservative: also set on supported strata): " + ", ".join(t3s["oppositeSignFlags"]) if t3s["oppositeSignFlags"] else ""))
    fr["T1"]["fullRangeClaim"] = bool(fr["T1"]["allSupported"])
    lowest1 = t1.get("strata", {}).get(STRATA[0][0])
    fr["T1"]["wording"] = "evaluated over the full observed temperature range" if fr["T1"]["fullRangeClaim"] else ("evaluated above 0 C; below 0 C: %s (%d drives, %d days)" % (lowest1["status"], lowest1["n"], lowest1["nDays"]) if lowest1 else "strata not available")
    res["fullRangeClaim"] = fr
    if not a.control:
        try:
            reg_ = json.load(open(os.path.join(a.registered_dir, "M734_thermal_forcing%s.json" % a.registered_suffix), encoding="utf-8"))
        except Exception:
            reg_ = {}
        try:
            acc_ = json.load(open(ACCEPTED_STATE, encoding="utf-8")) if os.path.exists(ACCEPTED_STATE) else None
        except Exception:
            acc_ = None
        res["escalation"] = escalation(res, reg_, acc_)
    if not a.control:
        elig_new = int(R["screened180_c"].notna().sum()) if "screened180_c" in R else None
        res["ambientWindowRule"] = {"rule": "M930a item 3: coverage integrated over [m0 + cutoff, drive end] only; primary cutoff 180 s, sensitivity 300 s (cut300 columns)", "clipToWindow": True,
                                    "legacyRule": "registered M734 rule (samples to drive end + 60 s, trapezoid not clipped); still used by the permanent 717 control",
                                    "eligibleDrives180": elig_new, "eligibleDrives180Legacy": int(sum(1 for v in legacy180.values() if v is not None)),
                                    "legacyRepresentedAbove1": int(sum(1 for v in legacy180.values() if v is not None and v > 1.0)),
                                    "legacyRepresentedMax": None if not [v for v in legacy180.values() if v is not None] else round(max(v for v in legacy180.values() if v is not None), 3)}
    res["basis"] = {"drives_registered717": int((R.basis == "registered717").sum()), "drives_post717": int((R.basis == "post717").sum()), "rev2_group_rule_used": bool(use_f),
                    "note": "796 primary: one basis, every drive labelled; excluded_near_F drives enter the primary set; folds are rebuilt on the enlarged gap set"}
    # ---- gates and outputs
    frozen_after = {p: mc.md5(p) for p in frozen if os.path.exists(p)}
    res["gates"]["R3_frozen_unchanged"] = bool(frozen_before == frozen_after)
    res["gates"]["R3_master_unchanged"] = bool(mc.md5(a.master) == master_md5)
    os.makedirs(a.out_dir, exist_ok=True)
    R.to_csv(os.path.join(a.out_dir, "M734_ambient_drives.csv"), index=False, lineterminator="\n")
    json.dump(res, open(os.path.join(a.out_dir, "M734_thermal_forcing.json"), "w", encoding="utf-8"), indent=1, default=float)
    if a.control:
        reg_json = json.load(open(os.path.join(a.registered_dir, "M734_thermal_forcing%s.json" % a.registered_suffix), encoding="utf-8"))
        new_json = json.loads(json.dumps(res, default=float))
        skip = ("masterMd5", "pinnedMd5", "registeredMasterMd5", "spec", "gates", "E1_stop_check", "E1_info", "resolution", "milestone", "mode", "fullRangeClaim", "basis", "published_tau_in_sample_h")
        dj = compare_leaves(reg_json, new_json, skip=skip, extra_ok=True)
        dc = compare_csv(os.path.join(a.registered_dir, "M734_ambient_drives%s.csv" % a.registered_suffix), os.path.join(a.out_dir, "M734_ambient_drives.csv"))
        dc += compare_csv(os.path.join(a.registered_dir, "M734_park_gaps%s.csv" % a.registered_suffix), os.path.join(a.out_dir, "M734_park_gaps.csv"))
        res["gates"]["R0pp_control_leaves_differing"] = len(dj) + len(dc)
        json.dump({"json_leaf_differences": dj, "csv_differences": dc}, open(os.path.join(a.out_dir, "M842_control_diff.json"), "w", encoding="utf-8"), indent=1)
        json.dump(res, open(os.path.join(a.out_dir, "M734_thermal_forcing.json"), "w", encoding="utf-8"), indent=1, default=float)
        print("control R0'': %d json leaves and %d csv columns differ" % (len(dj), len(dc)))
        if dj or dc:
            print("mynissan_thermal: STOP (exit 3), control differences:", (dj + dc)[:20]); return 3
    print(json.dumps({k: res[k] for k in ("gates", "resolution", "E1_info")}, indent=1, default=float))
    return 0


if __name__ == "__main__":
    sys.exit(main())
