#!/usr/bin/env python3
"""M1005 (spec analyses/M1005_spec.md Rev 2): additive companions S1 (cell spread by current state), S4 (counting methods per 1000 km of their own drive set) and
S5 (net energy with the closure term). Reads the pipeline's staged raw view, the master and the payload; writes analyses/M1005_result.json and, with --splice,
the payload key `additiveCompanions`. No existing figure changes. Usage: python tools/m1005_companions.py [--splice]"""
import copy, datetime, hashlib, io, json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np
import pandas as pd
import compute_drive_summary_v6 as V6
import regime_reader as RR
import capacity_ref as CAP
import exposure_frame as EF

MASTER = os.path.join(ROOT, "drive_master.csv")
ARR = os.path.join(ROOT, "summary_arrays.json")
OUT = os.path.join(ROOT, "analyses", "M1005_result.json")
SEED, DRAWS = 42, 4000
LOAD_A, LOW_A, MIN_SAMPLES = 50.0, 3.0, 20
MIN_DAYS_CI, MIN_DAYS_LOW = 7, 5
GATE_MV = 0.1
STATES = ("discharge", "charge", "lowCurrent")


def drive_states(path):
    """-> (p95 at |I| > 50 A over all loaded pairs, {state: (n, p95 spread mV, median |I|)}, mean V under charge, mean V under discharge)."""
    with open(path, "rb") as f:
        df, t = V6._prep_bytes(f.read())
    I = V6._series(df, t, "I")
    V = V6._series(df, t, "V", lo=200, hi=450)
    vmax = V6._series(df, t, "Vcell_max", lo=2.0, hi=5.0)
    vmin = V6._series(df, t, "Vcell_min", lo=2.0, hi=5.0)
    if I is None or vmax is None or vmin is None:
        return None
    p = pd.merge_asof(vmax.rename(columns={"v": "vmax"}), vmin.rename(columns={"v": "vmin"}), on="t", direction="nearest", tolerance=pd.Timedelta(V6.SPREAD_TOL)).dropna().reset_index(drop=True)
    if not len(p):
        return None
    p["mv"] = (p.vmax - p.vmin) * 1000.0
    p = V6._asof(p, I, "I", V6.V_ALIGN_TOL)
    loaded = p.loc[p.I.abs() > LOAD_A, "mv"]
    masks = {"discharge": p.I < -LOAD_A, "charge": p.I > LOAD_A, "lowCurrent": p.I.abs() <= LOW_A}
    st = {k: (int(m.sum()), float(p.mv[m].quantile(0.95)), float(p.I[m].abs().median())) for k, m in masks.items() if m.sum()}
    vc = vd = None
    if V is not None:
        q = V6._asof(I.rename(columns={"v": "I"}), V, "V", V6.V_ALIGN_TOL)
        vc, vd = q.V[q.I > LOAD_A].mean(), q.V[q.I < -LOAD_A].mean()
    return (round(float(loaded.quantile(0.95)), 1) if len(loaded) else None), st, vc, vd


def slopes(frames, seed=SEED, draws=DRAWS):
    """frames: list of (y, X, day) sharing one day-resample per draw; column 1 of X is elapsed months. -> (point slopes, draws x len(frames))."""
    days = sorted(set().union(*[set(d) for _, _, d in frames]))
    ix = {d: i for i, d in enumerate(days)}
    idx = [[np.flatnonzero(np.asarray([ix[x] for x in d]) == k) for k in range(len(days))] for _, _, d in frames]
    point = [float(np.linalg.lstsq(X, y, rcond=None)[0][1]) for y, X, _ in frames]
    rng = np.random.default_rng(seed)
    out = np.full((draws, len(frames)), np.nan)
    for b in range(draws):
        pick = rng.integers(0, len(days), len(days))
        for j, (y, X, _) in enumerate(frames):
            r = np.concatenate([idx[j][k] for k in pick])
            if len(r) > X.shape[1] and np.ptp(X[r, 1]) > 0:
                out[b, j] = np.linalg.lstsq(X[r], y[r], rcond=None)[0][1]
    return point, out


def interval(x, n_days):
    if n_days < MIN_DAYS_LOW:
        return None
    lo, hi = np.nanpercentile(x, [2.5, 97.5])
    return [round(float(lo), 3), round(float(hi), 3)]


def design(d, state):
    cols = [np.ones(len(d)), d.months.to_numpy(float), d.T_pack_mean_avg.to_numpy(float)]
    if state != "lowCurrent":
        cols.append(d["I_" + state].to_numpy(float))
    return d["p95_" + state].to_numpy(float), np.column_stack(cols), list(d.day)


def fit_state(d, state):
    d = d.dropna(subset=["p95_" + state, "T_pack_mean_avg"])
    nd = int(d.day.nunique())
    base = {"nDrives": int(len(d)), "nDays": nd, "firstDay": d.day.min() if len(d) else None, "lastDay": d.day.max() if len(d) else None}
    if nd < MIN_DAYS_CI:
        return {**base, "slopeMvPerMonth": None, "ci95": None, "status": "not established (fewer than 7 days)"}
    pt, bs = slopes([design(d, state)])
    return {**base, "slopeMvPerMonth": round(pt[0], 3), "ci95": interval(bs[:, 0], nd), "status": "estimated"}


def fit_contrast(d, a, b):
    d = d.dropna(subset=["p95_" + a, "p95_" + b, "T_pack_mean_avg"])
    nd = int(d.day.nunique())
    base = {"a": a, "b": b, "nDrives": int(len(d)), "nDays": nd}
    if nd < MIN_DAYS_CI:
        return {**base, "diffMvPerMonth": None, "ci95": None, "status": "not established (fewer than 7 days)"}
    pt, bs = slopes([design(d, a), design(d, b)])
    return {**base, "diffMvPerMonth": round(pt[0] - pt[1], 3), "ci95": interval(bs[:, 0] - bs[:, 1], nd), "status": "estimated"}


def cell_states(dm, raw_dir):
    pop = dm[~dm.ens_outlier_v2.astype(str).str.lower().eq("true") & dm.cell_spread_loaded_p95_adj_mv.notna() & dm.T_pack_mean_avg.notna()]
    rows, mism, vc, vd = [], [], [], []
    for r in pop.itertuples():
        got = drive_states(os.path.join(raw_dir, r.file))
        if got is None:
            mism.append({"file": r.file, "why": "no paired spread in raw"})
            continue
        p95, st, a, b = got
        if p95 is None or abs(p95 - r.cell_spread_loaded_p95_mv) > GATE_MV + 1e-9:
            mism.append({"file": r.file, "mine": p95, "master": r.cell_spread_loaded_p95_mv})
        if a is not None and b is not None and np.isfinite(a) and np.isfinite(b):
            vc.append(a)
            vd.append(b)
        row = {"file": r.file, "day": str(r.date)[:10], "T_pack_mean_avg": float(r.T_pack_mean_avg), "cadence": RR.regime_of(r.I_sample_period_s) or "unknown"}
        for k, (n, q, i) in st.items():
            if n >= MIN_SAMPLES:
                row["p95_" + k], row["I_" + k] = q, i
        rows.append(row)
    sign_ok = bool(np.mean(vc) > np.mean(vd))
    gate = {"nCompared": int(len(pop)), "nMismatches": len(mism), "examples": mism[:5], "toleranceMv": GATE_MV,
            "signCheck": {"meanPackVUnderCharge": round(float(np.mean(vc)), 1), "meanPackVUnderDischarge": round(float(np.mean(vd)), 1), "ok": sign_ok}}
    if mism or not sign_ok:
        raise SystemExit("STOP S1 gate: " + json.dumps(gate, default=str))
    d = pd.DataFrame(rows)
    for k in STATES:
        for c in ("p95_", "I_"):
            if c + k not in d:
                d[c + k] = np.nan
    d["months"] = (pd.to_datetime(d.day) - pd.to_datetime(d.day).min()).dt.days / 30.4375
    pooled = {k: fit_state(d, k) for k in STATES}
    pairs = (("discharge", "charge"), ("discharge", "lowCurrent"))
    contrasts = [fit_contrast(d, a, b) for a, b in pairs]
    strata = {s: {"states": {k: fit_state(d[d.cadence == s], k) for k in STATES}, "contrasts": [fit_contrast(d[d.cadence == s], a, b) for a, b in pairs]} for s in ("fast", "slow")}
    for i, c in enumerate(contrasts):
        ci, f, s = c["ci95"], strata["fast"]["contrasts"][i]["diffMvPerMonth"], strata["slow"]["contrasts"][i]["diffMvPerMonth"]
        c["differenceEstablished"] = bool(ci and (ci[0] > 0 or ci[1] < 0) and f is not None and s is not None and np.sign(f) == np.sign(s) == np.sign(c["diffMvPerMonth"]))
    return {"gate": gate, "thresholds": {"loadedA": LOAD_A, "lowCurrentA": LOW_A, "minSamplesPerDrive": MIN_SAMPLES},
            "nPopulation": int(len(d)), "states": pooled, "contrasts": contrasts, "byCadence": strata, "anyDifferenceEstablished": any(c["differenceEstablished"] for c in contrasts),
            "note": "exploratory; no multiplicity adjustment; the low-current model has no current term, so its adjustment differs; cadence strata cover different, overlapping date ranges, so month and season are partly confounded with logging cadence"}


def counting(dm, A):
    T = A["throughputRule"]
    km = lambda col: (round(float(dm.loc[dm[col].notna(), "distance_km"].sum()), 1), int(dm[col].notna().sum()))
    kf, nf = km("fce")
    kr, nr = km("rf_efc")
    if nf != T["nDrivesWithPairs"]:
        raise SystemExit("STOP S4: the throughput drive set (%s) is not the master fce set (%d)" % (T["nDrivesWithPairs"], nf))
    # M1011 (audit N02): every row on the headline rule, per-km rates from the unrounded sums over the same drives
    mask = dm.fce.notna()
    frames = {r: EF.exposure_frame(dm, rule=r)[mask] for r in (T["rule"], T["otherRule"])}
    head, other = frames[T["rule"]], frames[T["otherRule"]]
    charge, charge_other = float(head.fce.sum()), float(other.fce.sum())
    energy = float(head.gross_throughput_kwh.sum()) / (2 * CAP.CAP_KWH_LEGACY)
    standard = float(head.gross_discharge_ah.sum()) / CAP.CAP_AH_RATED
    if abs(charge - T[T["rule"]]["fceRated"]) > 0.1 or abs(standard - A["metricConvention"]["efcStandard"]) > 0.1:
        raise SystemExit("STOP S4: the counting sums differ from the payload (%.2f / %.2f)" % (charge, standard))
    mk = lambda key, label, v, k, n, **x: {"key": key, "label": label, "cycles": round(float(v), 1), "km": k, "nDrives": n, "per1000km": round(float(v) / k * 1000.0, 2), **x}
    return {"rows": [mk("charge5Ah", "Charge throughput, FCE (two 5 Ah passes of charge)", charge, kf, nf, otherRuleCycles=round(charge_other, 1), otherRulePer1000km=round(charge_other / kf * 1000.0, 2)),
                     mk("energy2p1", "Energy throughput, FCE (two 2.1 kWh passes; capacity not verified)", energy, kf, nf),
                     mk("rainflow", "SoC rainflow, depth-weighted (rainflow-EFC)", A["meta"]["rfEfcSum"], kr, nr),
                     mk("standardEfc", "Standard EFC (discharge throughput / 5 Ah)", standard, kf, nf)],
            "rule": T["rule"], "otherRule": T["otherRule"], "note": "each count is divided by the km of its own drive set; the conventions are different quantities and are never mixed"}


def monthly_residual(dm, A):
    """M1031 (analyses/M1031_spec.md Rev 1, N08): what each month alone would add to the applied closure term to close its SoC ledger (A). Not a trend test,
    not a re-correction."""
    have = dm.energy_residual_kwh.notna() & dm.duration_s.notna() & dm.V_pack_median.notna()
    out_dom = dm.f_domain_2p.astype(str).str.strip().str.lower().isin(["true", "1", "1.0"])
    a, x = dm[have], dm[have & ~out_dom]
    vw = float((a.V_pack_median * a.integr_time_h).sum() / a.integr_time_h.sum())
    pooled = float(x.energy_residual_kwh.sum() * 1000.0 / (x.integr_time_h.sum() * vw))
    ref = float(A["offsetUncertainty"]["pointEstimateA"])
    if abs(round(pooled, 4) - ref) > 1.5e-4:
        raise SystemExit("STOP M1031 gate: pooled implied term %.4f does not reproduce pointEstimateA %.4f" % (pooled, ref))
    y = x[x.energy_residual_kwh_corr2p.notna()].copy()
    y["hv"] = y.integr_time_h.fillna(y.duration_s / 3600.0) * y.V_pack_median
    y["day"] = y.date.astype(str).str[:10]
    rows = []
    for month, g in y.groupby(y.day.str[:7]):
        d = g.groupby("day")[["energy_residual_kwh_corr2p", "hv"]].sum()
        row = {"month": month, "nDrives": int(len(g)), "nDays": int(len(d)), "residualKWh": round(float(g.energy_residual_kwh_corr2p.sum()), 3),
               "netSocChangePct": round(float((g.soc_end - g.soc_start).sum()), 1), "impliedA": None, "ci95A": None}
        if len(g) >= 10 and len(d) >= 7:
            r, hv = d.energy_residual_kwh_corr2p.to_numpy(float), d.hv.to_numpy(float)
            row["impliedA"] = round(float(1000.0 * r.sum() / hv.sum()), 4)
            idx = np.random.default_rng(SEED).integers(0, len(d), size=(DRAWS, len(d)))
            row["ci95A"] = [round(float(v), 4) for v in np.percentile(1000.0 * r[idx].sum(1) / hv[idx].sum(1), [2.5, 97.5])]
        rows.append(row)
    return {"spec": "analyses/M1031_spec.md", "appliedTermA": ref, "gate": {"pooledImpliedA": round(pooled, 4), "passed": True}, "rows": rows,
            "note": "month-implied residual of the closure term: what one month alone would add to the applied term to close its SoC ledger; it mixes sensor offset, SoC re-estimation, the assumed capacity and temperature"}


def net_energy(dm, A):
    x = dm[dm.offset_2p_kwh_removed.notna()]
    u = A["offsetUncertainty"]
    applied = float(x.I_offset_2p_A_applied.iloc[0])
    vh = float(x.offset_2p_kwh_removed.sum()) / applied                      # kWh of offset energy per ampere (sum of V dt over the paired drives)
    raw = float(x.net_draw_kwh.sum())
    at = lambda i: raw - i * vh
    point, master = at(float(u["pointEstimateA"])), float(x.net_draw_kwh_corr2p.sum())
    tol = 0.01 * float(x.offset_2p_kwh_removed.abs().sum())
    if abs(point - master) > tol:
        raise SystemExit("STOP S5: adjusted net %.3f differs from the master %.3f by more than %.3f" % (point, master, tol))
    cap = [r["offsetA"] for r in u.get("capacitySensitivity", {}).get("rows", [])]
    ledger = float(-CAP.CAP_KWH_LEGACY * (x.soc_end - x.soc_start).sum() / 100.0)
    return {"sign": "discharge minus charge (negative = net into the battery)", "nDrives": int(len(x)), "nDays": int(x.date.astype(str).str[:10].nunique()),
            "rawNetKWh": round(raw, 2), "termA": u["pointEstimateA"], "termCi95A": u["ci95A"], "adjustedNetKWh": round(point, 2),
            "adjustedBandKWh": sorted(round(at(float(i)), 2) for i in u["ci95A"]),
            "capacitySensitivityKWh": sorted([round(at(min(cap)), 2), round(at(max(cap)), 2)]) if cap else None,
            "socLedgerKWh": round(ledger, 2), "acceptTest": {"absDiffKWh": round(abs(point - master), 4), "toleranceKWh": round(tol, 4), "passed": True}, "capKWh": CAP.CAP_KWH_LEGACY, "capVerified": False,
            "monthly": monthly_residual(dm, A),
            "note": "the term is solved to close the SoC ledger, so the adjusted net follows that ledger by construction: not independent evidence and not a round-trip efficiency; the band is sampling uncertainty of the term only"}


def main():
    dm = pd.read_csv(MASTER, low_memory=False)
    A = json.load(open(ARR, encoding="utf-8"))
    md5 = hashlib.md5(open(MASTER, "rb").read()).hexdigest()
    block = {"_provenance": "GENERATED by tools/m1005_companions.py (M1005). Do not hand-edit.", "schemaVersion": 1, "spec": "analyses/M1005_spec.md",
             "method": "OLS slopes and paired contrasts, day-clustered percentile bootstrap (seed 42, 4000 draws); interval only with >= 7 days",
             "inputs": {"driveMasterMd5": md5}, "cellStates": cell_states(dm, os.path.join(ROOT, "raw_only")), "counting": counting(dm, A), "netEnergy": net_energy(dm, A)}
    block = json.loads(json.dumps(block, default=float))
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(block, f, indent=1, ensure_ascii=False)
    print(json.dumps({"states": block["cellStates"]["states"], "contrasts": block["cellStates"]["contrasts"], "counting": block["counting"]["rows"], "netEnergy": block["netEnergy"]}, default=float))
    if "--splice" not in sys.argv:
        return
    A2 = json.load(open(ARR, encoding="utf-8"))
    A2["additiveCompanions"] = block
    st = copy.deepcopy(A2["_artifactStamps"]["fuelContract"])
    st.update(corpusHash=md5, generatedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(), computationStatus="computed",
              computationStatusNote="M1005: computed by tools/m1005_companions.py from the staged raw files and the master; additive, no published value recomputed.", upstreamHashes=dict(block["inputs"]))
    st.pop("carriedForward", None)
    A2["_artifactStamps"]["additiveCompanions"] = st
    with open(ARR, "w", encoding="utf-8", newline="\n") as f:
        json.dump(A2, f, ensure_ascii=False, indent=1)
    print(json.dumps({"additiveCompanions": "written"}))


if __name__ == "__main__":
    main()
