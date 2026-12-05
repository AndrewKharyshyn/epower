#!/usr/bin/env python3
"""M832 (spec analyses/M832_spec.md Rev 0, frozen before any outcome): day-clustered intervals, parameter fragility and credit indicators for the scenario gates G-S2 (in-sample) and G-S2b (May-August fit, September-November score).
The script writes INDICATORS only; any credit wording is the research-director's decision (spec s6). Nothing here changes a pass field or the accepted-failure file.
Usage: python tools/scenario_gate_intervals.py [--dir analyses/M713] [--out analyses/M832/gate_intervals.json] [--nparam 400] [--nboot 4000]"""
import argparse, hashlib, json, os, subprocess, sys
import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import scenario_engine as SE
import scenario_frame as SF
import exposure_state as ES
import park_model as PM
import restart_census as RC

SEED, NBOOT, NPARAM = 42, 4000, 400
TOL_START, TOL_HOT_PTS, TOL_AF = 0.15, 8.0, 0.05
HOT0 = 8                                  # first pack-temperature bin at or above 35 C (engine: ahT[:, 8:])
ST_MIN_N, ST_MIN_DAYS = 100, 20


def replay_days(M, par, day_mask):
    """Replay the eligible days selected by day_mask in calendar order (as scenario_validation._replay) with the engine trace; returns per-day simulated increments and the replayed day labels."""
    seq = np.flatnonzero(M.ok & day_mask)[None, :]
    pad = np.zeros((1, 365), int)
    n_ = min(seq.shape[1], 365)
    pad[0, :n_] = seq[0, :n_]
    empty = np.flatnonzero((M.P["valid"].sum(axis=1) == 0) & M.ok)
    pad[0, n_:] = empty[0] if len(empty) else seq[0, 0]
    tr = []
    SE.simulate(M, pad, 0.0, dict(par, f_s=1.0, f_a=1.0), M.SRC_SUMMER[pad], use_transform=False, trace=tr)
    days = M.cal.loc[M.ok & day_mask, "day"].values[:n_]
    return day_tallies_from_trace(tr, n_), days


def day_tallies_from_trace(tr, n):
    """Per-day increments (row i = replayed day i) of the cumulative accumulators of the trace; the sum over the first n rows equals the totals of the first n days."""
    cum = {k: np.array([t[k][0] for t in tr[:n]], float) for k in ("ahT", "ws15", "arr_cyc", "ah")}
    return {k: np.diff(v, axis=0, prepend=np.zeros((1,) + v.shape[1:])) for k, v in cum.items()}


def observed_days(M, days):
    """Observed per-day tallies of the same quantities from the exposure frame rows of the replayed days (zero rows for days without drives)."""
    D = M.D
    bins = pd.DataFrame({l: D["ahc_T_%s" % l] + D["ahd_T_%s" % l] for l in SF.TLAB})
    bins["day"] = D["day"].values
    bins["starts"] = (D["T_start"] < 15).astype(float).values
    bins["af"] = D["afah_50"].values
    bins["ahT"] = (D["ah"] - D["ah_noT"]).values
    g = bins.groupby("day").sum().reindex(list(days)).fillna(0.0)
    return {"bins": g[list(SF.TLAB)].values, "starts": g["starts"].values, "af": g["af"].values, "ahT": g["ahT"].values}


def scores(sim, obs, w=None):
    """Gate quantities from per-day tallies; w = per-day multiplicities (bootstrap) or None. Returns D1 (starts relative error), D2 (hot share difference, points), D3 (cycle Arrhenius factor relative error)."""
    w = np.ones(len(obs["starts"])) if w is None else w
    s = lambda x: (w * x).sum() if x.ndim == 1 else (w[:, None] * x).sum(axis=0)
    st_s, st_o = s(sim["ws15"]), s(obs["starts"])
    hs, ho = s(sim["ahT"]), s(obs["bins"])
    ah_s, ah_o = hs.sum(), ho.sum()
    d1 = st_s / st_o - 1 if st_o > 0 else np.nan
    d2 = 100 * (hs[HOT0:].sum() / ah_s - ho[HOT0:].sum() / ah_o) if ah_s > 0 and ah_o > 0 else np.nan
    af_s = s(sim["arr_cyc"][:, 1]) / s(sim["ah"])
    af_o = s(obs["af"]) / s(obs["ahT"])
    d2h = (hs[HOT0:].sum() / ah_s) / (ho[HOT0:].sum() / ah_o) - 1 if ah_s > 0 and ah_o > 0 and ho[HOT0:].sum() > 0 else np.nan
    return {"D2h": float(d2h), "D1": float(d1), "D2": float(d2), "D3": float(af_s / af_o - 1), "starts_sim": float(st_s), "starts_obs": float(st_o)}


def day_bootstrap(sim, obs, nboot=NBOOT, seed=SEED):
    """Paired day-clustered percentile bootstrap (calendar day = cluster; draws with zero observed starts are dropped and counted)."""
    n = len(obs["starts"])
    rng = np.random.default_rng(seed)
    ix = rng.integers(0, n, size=(nboot, n))
    W = np.apply_along_axis(lambda r: np.bincount(r, minlength=n), 1, ix).astype(float)
    out = {"D1": [], "D2": [], "D3": []}
    drop = 0
    for w in W:
        sc = scores(sim, obs, w)
        if not np.isfinite(sc["D1"]):
            drop += 1
            continue
        for k in out:
            out[k].append(sc[k])
    ci = lambda v: [round(float(np.nanpercentile(v, 2.5)), 4), round(float(np.nanpercentile(v, 97.5)), 4)]
    return {k: ci(v) for k, v in out.items()} | {"nDraws": int(nboot), "droppedZeroObservedStarts": int(drop), "seed": SEED}


def block_bootstrap(sim, obs, block=7, nboot=NBOOT, seed=SEED):
    """Non-gating sensitivity (R2): moving blocks of `block` consecutive replayed days."""
    n = len(obs["starts"])
    nb = int(np.ceil(n / block))
    rng = np.random.default_rng(seed)
    d1, d2 = [], []
    for _ in range(nboot):
        st = rng.integers(0, max(n - block + 1, 1), nb)
        ix = np.concatenate([np.arange(s, min(s + block, n)) for s in st])[:n]
        sc = scores(sim, obs, np.bincount(ix, minlength=n).astype(float))
        if np.isfinite(sc["D1"]):
            d1.append(sc["D1"]); d2.append(sc["D2"])
    q = lambda v: [round(float(np.percentile(v, p)), 4) for p in (2.5, 97.5)]
    return {"block": block, "D1": q(d1), "D2": q(d2), "nDraws": len(d1), "seed": SEED, "gating": False}


def score_gate(M, par, mask, nboot, seed=SEED):
    sim, days = replay_days(M, par, mask)
    obs = observed_days(M, days)
    pt = scores(sim, obs)
    bt = day_bootstrap(sim, obs, nboot, seed)
    dd = M.D.loc[M.D["day"].isin(set(days)), "day"].nunique()
    return {"nCalendarDays": int(len(days)), "nDriveDays": int(dd), "startsBelow15C": {"sim": round(pt["starts_sim"], 1), "obs": int(pt["starts_obs"]), "relError": round(pt["D1"], 4), "ci95": bt["D1"]},
            "hotShareDiffPoints": {"est": round(pt["D2"], 2), "ci95": [round(x, 2) for x in bt["D2"]]}, "hotShareRelError": round(pt["D2h"], 4), "intervalKind": "day-composition interval (conditional on the replayed trajectory, parameters, ambient and EaR; no coverage claim)", "weeklyBlockSensitivity": block_bootstrap(sim, obs, 7, nboot), "arrCycleAF_Ea50": {"relError": round(pt["D3"], 4), "ci95": bt["D3"]},
            "bootstrap": {k: bt[k] for k in ("nDraws", "droppedZeroObservedStarts", "seed")}}, sim, obs, days


def fragility_indicators(draw_d1, draw_d2, sweep_pass):
    """Spec s5.4 rule: fragile if the share of parameter draws meeting BOTH tolerances is below 0.90 or a sweep point of {fitted, 0.0, 0.469} misses a tolerance."""
    d1, d2 = np.asarray(draw_d1, float), np.asarray(draw_d2, float)
    ok1, ok2 = np.abs(d1) <= TOL_START, np.abs(d2) <= TOL_HOT_PTS
    share = float((ok1 & ok2).mean()) if len(d1) else float("nan")
    return {"shareBoth": round(share, 4), "shareStarts": round(float(ok1.mean()), 4), "shareHot": round(float(ok2.mean()), 4),
            "mcSE": round(float(np.sqrt(share * (1 - share) / len(d1))), 4) if len(d1) else None,
            "fragile": bool(not (share >= 0.90 + 2 * np.sqrt(share * (1 - share) / max(len(d1), 1))) or not all(sweep_pass))}


def credit_indicators(point, ci, fragile, n_starts, n_days_starts):
    """Spec s6 indicators C1-C4 (no wording, no decision)."""
    c1 = abs(point["D1"]) <= TOL_START and abs(point["D2"]) <= TOL_HOT_PTS
    c2 = ci["D1"][0] >= -TOL_START and ci["D1"][1] <= TOL_START and ci["D2"][0] >= -TOL_HOT_PTS and ci["D2"][1] <= TOL_HOT_PTS
    return {"C1_pointWithinTolerances": bool(c1), "C2_intervalsInsideToleranceBands": bool(c2), "C3_notParameterFragile": bool(not fragile),
            "C4_support": bool(n_starts >= ST_MIN_N and n_days_starts >= ST_MIN_DAYS), "allHold": bool(c1 and c2 and (not fragile) and n_starts >= ST_MIN_N and n_days_starts >= ST_MIN_DAYS),
            "note": "indicators only; the credit decision and any wording belong to the research-director (spec s6)"}


def park_train_frame():
    """May-August non-flagged restart pairs (the M709 fit set), rebuilt from the stored endpoints."""
    E = pd.read_csv(os.path.join(ROOT, "analyses", "M709", "restart_endpoints.csv"), dtype={"key": str}, low_memory=False)
    E["local0"] = pd.to_datetime(E["local0"], format="ISO8601")
    P = RC.build_pairs(E, RC.ambient_start_map())
    D, _ = PM.model_frame(E, P)
    F = D[D["use"]].copy()
    return F, F[F["month"] <= 8].copy()


def holdout_params(M, tr):
    month = M.cal["month"].values
    inp = ES.drive_inputs(M.D, M.Z, M.D[["key", "A0", "A1"]])
    summer_days = set(M.cal.loc[month <= 8, "day"])
    ix = np.flatnonzero(inp["ok"] & M.D["day"].isin(summer_days).values)
    args = (inp["T0"], inp["i2"], inp["dt_h"], inp["A_dr"], inp["Tobs"], inp["T_end"], M.params["EaR"])
    xs = ES.fit_drive(ix, *args)
    th = PM.fit(tr)
    return inp, ix, args, xs, th


def par_of(M, xs, th, off=None):
    o = float(th[1]) if off is None else off
    return dict(M.params, alpha=float(xs[0]), tau_d=float(xs[1]), c0=float(xs[2]), c1=float(xs[3]), tau_p=float(th[0]), off_s=o, off_a=o, off_w=o)


def param_bootstrap(M, tr, inp, ix, args, xs, th, mask, obs, days, nparam, seed=SEED):
    """Spec s5.1: resample the May-August calendar days (drives and park pairs of a day together), refit both parts, replay the score window."""
    dd = M.D["day"].values[ix]
    ud = np.unique(np.r_[dd, tr["day"].values])
    gi = {d: ix[dd == d] for d in ud}
    pair_day = pd.Series(np.arange(len(ud)), index=ud).reindex(tr["day"].values).values
    rng = np.random.default_rng(seed)
    d1, d2, fails, bound_hits = [], [], 0, 0
    for _ in range(nparam):
        pick = rng.integers(0, len(ud), len(ud))
        sel = np.concatenate([gi[ud[j]] for j in pick])
        w = np.bincount(pick, minlength=len(ud)).astype(float)[pair_day]
        try:
            xb = ES.fit_drive(sel, *args, x0=xs)
            bound_hits += int(bool(np.any(np.isclose(xb, [0, 0.05, -20, -1])) or np.any(np.isclose(xb, [0.1, 20, 60, 2]))))
            tb = PM.fit(tr[w > 0], w[w > 0])
            sim, _ = replay_days(M, par_of(M, xb, tb), mask)
            sc = scores(sim, obs)
        except Exception:
            fails += 1
            continue
        if np.isfinite(sc["D1"]):
            d1.append(sc["D1"]); d2.append(sc["D2"])
    q = lambda v: [round(float(np.percentile(v, p)), 4) for p in (2.5, 50, 97.5)]
    return {"nRequested": int(nparam), "nUsed": int(len(d1)), "failedFits": int(fails), "fitsAtParameterBound": int(bound_hits), "D1_p2.5_50_97.5": q(d1), "D2_p2.5_50_97.5": q(d2), "seed": SEED, "resampledDays": int(len(ud))}, d1, d2


def swept(M, base, mask, obs_days_cache, override):
    sim, days = replay_days(M, dict(base, **override), mask)
    sc = scores(sim, observed_days(M, days))
    return {"startsSim": round(sc["starts_sim"], 1), "D1": round(sc["D1"], 4), "D2": round(sc["D2"], 2), "withinBoth": bool(abs(sc["D1"]) <= TOL_START and abs(sc["D2"]) <= TOL_HOT_PTS)}


def extras(M, par, mask):
    """Spec s9.5 (non-gating): monthly D1 / D2 of the score window and a run with 2026-09-06 forced eligible."""
    sim, days = replay_days(M, par, mask)
    obs = observed_days(M, days)
    mon = {}
    for m in (9, 10, 11):
        w = np.array([int(d[5:7]) == m for d in days], float)
        if w.sum() > 0:
            sc = scores(sim, obs, w)
            mon[str(m)] = {"nDays": int(w.sum()), "startsSim": round(sc["starts_sim"], 1), "startsObs": int(sc["starts_obs"]), "D1": round(sc["D1"], 4), "D2": round(sc["D2"], 2), "D2h": round(sc["D2h"], 4)}
    out = {"monthly": mon}
    i6 = int(np.flatnonzero(M.cal["day"].values == "2026-09-06")[0])
    was = bool(M.ok[i6])
    ok0 = M.ok
    M.ok = ok0.copy()
    M.ok[i6] = True
    try:
        sim6, d6 = replay_days(M, par, mask)
        if not np.isfinite(sim6["ws15"]).all():
            raise ValueError("non-finite")
        sc = scores(sim6, observed_days(M, d6))
        out["sep06Included"] = {"wasEligible": was, "nDays": int(len(d6)), "startsSim": round(sc["starts_sim"], 1), "startsObs": int(sc["starts_obs"]), "D1": round(sc["D1"], 4), "D2": round(sc["D2"], 2)}
    except Exception as e:
        out["sep06Included"] = {"wasEligible": was, "note": "not evaluable: %s" % e}
    finally:
        M.ok = ok0
    return out


def dump_daily(M, par, mask, path):
    """Per replayed day: simulated and observed tallies (for an independent reproduction of the intervals)."""
    sim, days = replay_days(M, par, mask)
    obs = observed_days(M, days)
    cols = {"day": days, "sim_starts_lt15": sim["ws15"], "obs_starts_lt15": obs["starts"], "sim_ah": sim["ah"], "sim_arr_cyc_Ea50": sim["arr_cyc"][:, 1], "obs_ah_T": obs["ahT"], "obs_afah_50": obs["af"]}
    for i, l in enumerate(SF.TLAB):
        cols["sim_ah_T_%s" % l] = sim["ahT"][:, i]
        cols["obs_ah_T_%s" % l] = obs["bins"][:, i]
    pd.DataFrame(cols).to_csv(path, index=False, encoding="utf-8")


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=os.path.join(ROOT, "analyses", "M713"))
    ap.add_argument("--out", default=os.path.join(ROOT, "analyses", "M832", "gate_intervals.json"))
    ap.add_argument("--nparam", type=int, default=NPARAM)
    ap.add_argument("--daily-only", action="store_true")
    ap.add_argument("--nboot", type=int, default=NBOOT)
    a = ap.parse_args(argv)
    M = SE.load_model(a.dir, "production")
    month = M.cal["month"].values
    allm, autumn = np.ones(M.nd, bool), (month >= 9) & (month <= 11)
    R = {"milestone": "M832", "spec": "analyses/M832_spec.md", "specCommit": subprocess.run(["git", "log", "-1", "--format=%H", "--", "analyses/M832_spec.md"], capture_output=True, text=True, cwd=ROOT).stdout.strip(),
         "masterMd5": hashlib.md5(open(os.path.join(ROOT, "drive_master.csv"), "rb").read()).hexdigest(), "scriptSha256": sha(os.path.abspath(__file__)),
         "engineSha256": sha(os.path.join(ROOT, "tools", "scenario_engine.py")), "freeze": "analyses/M832/freeze.json"}
    if a.daily_only:
        F, tr = park_train_frame()
        inp, ix, args, xs, th = holdout_params(M, tr)
        st = json.load(open(os.path.join(ROOT, "analyses", "M709", "park_model.json"), encoding="utf-8"))["validation_fitMayAug_testSepNov"]
        json.dump(extras(M, par_of(M, xs, np.array([st["tau_h"], st["offset_C"]])), autumn), open(os.path.join(os.path.dirname(a.out), "gate_extras.json"), "w", encoding="utf-8"), indent=1)
        dump_daily(M, par_of(M, xs, np.array([st["tau_h"], st["offset_C"]])), autumn, os.path.join(os.path.dirname(a.out), "gs2b_daily_tallies.csv"))
        dump_daily(M, M.params, allm, os.path.join(os.path.dirname(a.out), "gs2_daily_tallies.csv"))
        return 0
    g2, _, _, _ = score_gate(M, M.params, allm, a.nboot)
    g2["gate"] = "G-S2 in-sample consistency check (full-sample parameters)"
    g2["tolerance"] = {"D3": TOL_AF, "D1": TOL_START}
    F, tr = park_train_frame()
    inp, ix, args, xs, th = holdout_params(M, tr)
    stored = json.load(open(os.path.join(ROOT, "analyses", "M709", "park_model.json"), encoding="utf-8"))["validation_fitMayAug_testSepNov"]
    th_ref = np.array([float(th[0]), float(th[1])])
    th = np.array([stored["tau_h"], stored["offset_C"]])                       # PRIMARY: stored M709 values (spec s2.4 R4)
    refit_differs = bool(abs(th_ref[0] - th[0]) > 0.1 or abs(th_ref[1] - th[1]) > 0.05)
    par = par_of(M, xs, th)
    g2b, sim, obs, days = score_gate(M, par, autumn, a.nboot)
    g2b["gate"] = "G-S2b May-August fit, September-November score (not a clean hold-out)"
    g2b["tolerance"] = {"D1": TOL_START, "D2_points": TOL_HOT_PTS}
    g2b["fit"] = {"drive_MayAug": {"alpha": float(xs[0]), "tau_d": float(xs[1]), "c0": float(xs[2]), "c1": float(xs[3]), "nDrives": int(len(ix))},
                  "park_MayAug_refit": {"tau_h": round(float(th_ref[0]), 4), "offset_C": round(float(th_ref[1]), 4), "differsBeyondSpecTolerance": refit_differs, "nPairs": int(len(tr)), "nDays": int(tr["day"].nunique())},
                  "park_M709_stored": json.load(open(os.path.join(ROOT, "analyses", "M709", "park_model.json"), encoding="utf-8"))["validation_fitMayAug_testSepNov"] | {"MAE_M2": None, "MAE_persistence": None, "M2_minus_persistence_lt1h": None}}
    g2b["parkPrimary"] = {"tau_h": float(th[0]), "offset_C": float(th[1]), "source": "stored M709 validation_fitMayAug_testSepNov"}
    g2b["offsetOutsideSpecBracket"] = bool(not (0.0 <= th[1] <= 2.7))
    ablate = {}
    for lab, ov in (("fullSample", {}), ("driveMayAugOnly", {k: par[k] for k in ("alpha", "tau_d", "c0", "c1")}), ("parkMayAugOnly", {k: par[k] for k in ("tau_p", "off_s", "off_a", "off_w")}), ("allMayAug", par)):
        ablate[lab] = swept(M, M.params, autumn, None, ov)
    g2b["ablation"] = ablate
    sweep = {}
    for lab, off in (("fitted", float(th[1])), ("refit", float(th_ref[1])), ("0.0", 0.0), ("0.469", 0.469), ("1.0", 1.0), ("2.7", 2.7)):
        sweep[lab] = swept(M, par, autumn, None, {"off_s": off, "off_a": off, "off_w": off})
    for lab, f in (("autumnAmp_x0.7", 0.7), ("autumnAmp_x1.3", 1.3)):
        sweep[lab] = swept(M, par, autumn, None, {"amp_a": par["amp_a"] * f})
    g2b["offsetAndAmplitudeSweep"] = sweep
    pb, d1, d2 = param_bootstrap(M, tr, inp, ix, args, xs, th, autumn, obs, days, a.nparam)
    g2b["parameterBootstrap"] = pb
    fr = fragility_indicators(d1, d2, [sweep[k]["withinBoth"] for k in ("fitted", "0.0", "0.469")])
    g2b["fragility"] = fr
    pt = {"D1": g2b["startsBelow15C"]["relError"], "D2": g2b["hotShareDiffPoints"]["est"]}
    ci = {"D1": g2b["startsBelow15C"]["ci95"], "D2": g2b["hotShareDiffPoints"]["ci95"]}
    nd = int((obs["starts"] > 0).sum())
    g2b["creditIndicators"] = credit_indicators(pt, ci, fr["fragile"], int(g2b["startsBelow15C"]["obs"]), nd)
    g2b["observedStartsDays"] = nd
    R["G-S2"], R["G-S2b"] = g2, g2b
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump(R, open(a.out, "w", encoding="utf-8"), indent=1)
    print(json.dumps({"G-S2b": {k: g2b[k] for k in ("startsBelow15C", "hotShareDiffPoints", "fragility", "creditIndicators")}}, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
