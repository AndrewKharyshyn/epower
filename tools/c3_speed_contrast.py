#!/usr/bin/env python3
"""M854 (analyses/M854_spec.md Rev 2, N-12 C3): within-vehicle ordering of the engine-start hazard between 20-40 and 40-60 km/h.
A VIEW of the frozen M701 model (tools/start_hazard.py, not edited): the same person-period rows, the same cloglog spline model
(M1 with the pedal term on pedal-eligible drives; M0-all without demand on all clean drives), the same day-cluster inference
(sandwich + Rademacher score bootstrap, seed 42, 4000 draws). E1 = hazard ratio between 50 and 30 km/h at fixed other covariates
(unweighted medians, thermal class warm, as hr_scalar); E2 = band-averaged hazard ratio (40-60 against 20-38 km/h); E3 = descriptive curve.
The M703 pre-label applies: status stays "not established" while the pedal term is epoch-confounded; the descriptive direction is a
separate field. No between-vehicle claim, no OEM figure, no threshold.
A reproduction gate (frozen code, thr=300, first 665 master rows) runs first and must reproduce the carried M701 block before any C3 number is read.
Usage: python tools/c3_speed_contrast.py --run OUT.json | --splice [--dry-run] | --sim OUT.json [--reps R]"""
import copy, functools, hashlib, json, os, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import start_hazard as SH

SEED, NBOOT = 42, 4000
LOW_BAND = tuple(range(20, 40, 2))            # 20 .. 38 km/h
HIGH_BAND = tuple(range(40, 62, 2))           # 40 .. 60 km/h (40 belongs to the upper band)
S_LO, S_HI = 30.0, 50.0                       # band midpoints (E1)
MIN_DRIVES, MIN_DAYS = 10, 5
CARRIED_ROWS = 665                            # the carried M701 basis: the first 665 master rows (651 clean)
CARRIED = {"nDrives": 427, "nDays": 73, "nBlocks": 119663, "nEvents": 2822, "logHR": 0.0032579185168093716, "logHRTol": 0.002}
KEY, LEAF = "engineStartHazard", "speedBandContrast"
SPEC = os.path.join(ROOT, "analyses", "M854_spec.md")
OUT_DEFAULT = os.path.join(ROOT, "analyses", "M854_c3.json")
VARIANTS = {"primary": {}, "lag0": {"lag": 0}, "lag5": {"lag": 5}, "thr300": {"thr": 300}, "cool60": {"excl": "cool60"}, "withStart": {"excl": "none"},
            "revIncluded": {"rev": False}, "age5": {"age_max": 5}, "everySecond": {"width": 1}}
NO_FFILL_LIM = 1                              # the shortest carry the frozen resampling forward-fill accepts (limit 0 is rejected by pandas)


def _base(df):
    return {c: float(np.nanmedian(df[c])) for c in ("soc", "speed", "dur", "ped", "tt")}


def _frame(base, speeds):
    n = len(speeds)
    d = {c: [base[c]] * n for c in ("soc", "dur", "ped", "tt")}
    d["speed"] = [float(s) for s in speeds]
    d["cls"] = ["warm"] * n; d["w"] = [1.0] * n; d["y"] = [0] * n
    return pd.DataFrame(d)


_haz = lambda b, X_: 1.0 - np.exp(-np.exp(X_ @ b.T))          # cloglog inverse link at unit width; rows = grid speeds


def contrast(res, df, draws=NBOOT, seed=SEED):
    """E1, E2, E3 for one fitted (clustered) model with the sandwich and day-cluster score-bootstrap intervals."""
    base = _base(df)
    X = SH.design_row(res, _frame(base, [S_LO, S_HI]))
    d = X[1] - X[0]
    beta = np.asarray(res.params); V = np.asarray(res.cov_params())
    est = float(d @ beta)
    se = float(np.sqrt(d @ V @ d))
    Xl, Xh = SH.design_row(res, _frame(base, LOW_BAND)), SH.design_row(res, _frame(base, HIGH_BAND))
    ratio = lambda b: float(_haz(b[None, :], Xh).mean() / _haz(b[None, :], Xl).mean())
    e2 = ratio(beta)
    grad = np.array([(ratio(beta + h) - ratio(beta - h)) / (2e-5) for h in (np.eye(len(beta)) * 1e-5)])        # delta method
    se2 = float(np.sqrt(grad @ V @ grad))
    grid = np.arange(S_LO - 10.0, S_HI + 11.0, 2.0)
    eta = SH.design_row(res, _frame(base, grid)) @ beta
    inc = np.diff(eta)
    out = {"speedLo": S_LO, "speedHi": S_HI, "logHR": est, "hr": float(np.exp(est)), "sandwichSE": se,
           "sandwichCi95": [float(np.exp(est - 1.96 * se)), float(np.exp(est + 1.96 * se))], "bandAveragedHR": e2,
           "bandAveragedSandwichCi95": [float(e2 - 1.96 * se2), float(e2 + 1.96 * se2)],
           "curve": {"stepKmh": 2.0, "shareIncreasing": float((inc > 0).mean()), "speedAtMaximum": float(grid[int(np.argmax(eta))]), "speedAtMaximumNote": "a point of the fitted curve, not a threshold"}}
    S = res.model.score_obs(beta)
    g = pd.factorize(df["date"])[0]
    Sd = np.zeros((g.max() + 1, S.shape[1])); np.add.at(Sd, g, S)
    Vh = np.linalg.inv(-res.model.hessian(beta))
    rng = np.random.default_rng(seed)
    xi = rng.choice([-1.0, 1.0], size=(draws, Sd.shape[0]))
    bs = beta[None, :] + (xi @ Sd) @ Vh.T
    lh = bs @ d
    e2b = _haz(bs, Xh).mean(0) / _haz(bs, Xl).mean(0)            # columns = bootstrap draws
    out["scoreBootCi95"] = [float(np.exp(np.percentile(lh, 2.5))), float(np.exp(np.percentile(lh, 97.5)))]
    out["bandAveragedScoreBootCi95"] = [float(np.percentile(e2b, 2.5)), float(np.percentile(e2b, 97.5))]
    out["draws"] = draws
    out["bothIntervalsAboveOne"] = bool(out["sandwichCi95"][0] > 1.0 and out["scoreBootCi95"][0] > 1.0)
    out["bandAveragedBothIntervalsAboveOne"] = bool(out["bandAveragedSandwichCi95"][0] > 1.0 and out["bandAveragedScoreBootCi95"][0] > 1.0)
    out["bothIntervalsBelowOne"] = bool(out["sandwichCi95"][1] < 1.0 and out["scoreBootCi95"][1] < 1.0)
    return out


def band_support(df):
    """per speed band: at-risk seconds, onsets, drives, days and the SoC quartiles; the floor is 10 drives on 5 days."""
    out = {}
    for name, lo, hi in (("20-40", 20.0, 40.0), ("40-60", 40.0, 60.0 + 1e-9)):
        b = df[(df["speed"] >= lo) & (df["speed"] < hi)]
        q = [float(x) for x in np.nanpercentile(b["soc"], (25, 50, 75))] if len(b) else None
        out[name] = {"atRiskSeconds": float(b["w"].sum()) if len(b) else 0.0, "onsets": int(b["y"].sum()) if len(b) else 0,
                     "nDrives": int(b["file"].nunique()) if len(b) else 0, "nDays": int(b["date"].nunique()) if len(b) else 0, "socQuartiles": q}
        out[name]["meetsFloor"] = bool(out[name]["nDrives"] >= MIN_DRIVES and out[name]["nDays"] >= MIN_DAYS)
    out["bins"] = {}
    for lo in (20, 30, 40, 50):
        b = df[(df["speed"] >= lo) & (df["speed"] < lo + 10 + (1e-9 if lo == 50 else 0.0))]
        out["bins"][f"{lo}-{lo + 10}"] = {"atRiskSeconds": float(b["w"].sum()) if len(b) else 0.0, "onsets": int(b["y"].sum()) if len(b) else 0,
                                          "nDrives": int(b["file"].nunique()) if len(b) else 0, "nDays": int(b["date"].nunique()) if len(b) else 0}
    return out


def fit_view(df, formula, label):
    """winsorise (covariates only, as in M701), fit the clustered model, return the contrast block or a not-estimable record."""
    df = df.copy()
    cols = ["soc", "speed", "dur"] + (["ped"] if "ped" in formula else [])
    df = df[np.isfinite(df[cols]).all(axis=1)].reset_index(drop=True)
    info = {"label": label, "nDrives": int(df["file"].nunique()) if len(df) else 0, "nDays": int(df["date"].nunique()) if len(df) else 0,
            "nBlocks": int(len(df)), "atRiskSeconds": float(df["w"].sum()) if len(df) else 0.0, "nEvents": int(df["y"].sum()) if len(df) else 0}
    if len(df):
        info["dateRange"] = [str(df["date"].min()), str(df["date"].max())]
    if not len(df) or info["nDrives"] < MIN_DRIVES or info["nDays"] < MIN_DAYS:
        return {**info, "status": "not estimable: fewer than 10 drives on 5 days"}
    bands = band_support(df)
    info["bands"] = bands
    if not all(b["meetsFloor"] for k, b in bands.items() if k != "bins"):
        return {**info, "status": "not estimable: a speed band is below the floor of 10 drives on 5 days"}
    SH.winsor(df, cols)
    for c in ("ped", "tt"):
        if c not in cols:
            df[c] = 0.0
    res = SH.fit(df, formula, cluster=True)
    return {**info, "status": "estimated", **contrast(res, df)}


def soc_tertiles(df, formula, label):
    """refit within the three day-weighted SoC tertiles of the at-risk rows (an additive f(SoC) makes a SoC-held contrast identical by construction)."""
    d = df[np.isfinite(df["soc"])].copy()
    q1, q2 = SH.wq(d, "soc", (1 / 3, 2 / 3))
    parts = {"low": d[d["soc"] <= q1], "mid": d[(d["soc"] > q1) & (d["soc"] <= q2)], "high": d[d["soc"] > q2]}
    out = {k: fit_view(v.reset_index(drop=True), formula, f"{label} SoC {k} tertile") for k, v in parts.items()}
    out["cutPoints"] = [float(q1), float(q2)]
    return out


def direction_ladder(prim, m0, strata, variants, tertiles):
    """spec section 6: direction observed / mixed / ordering not observed."""
    up = lambda b: b.get("status") == "estimated" and b["hr"] > 1.0
    est = lambda b: b.get("status") == "estimated"
    m1_ok = est(prim) and prim["bothIntervalsAboveOne"] and prim["bandAveragedBothIntervalsAboveOne"]
    m0_ok = est(m0) and m0["bothIntervalsAboveOne"]
    s_est = {k: v for k, v in strata.items() if est(v)}
    strata_vacuous = len(s_est) == 0
    strata_up = (not strata_vacuous) and all(up(v) for v in s_est.values())
    others = {k: v for k, v in variants.items() if k != "primary"}
    n_same = sum(1 for v in others.values() if up(v)); n_est = sum(1 for v in others.values() if est(v))
    var_ok = n_est > 0 and n_same >= 6
    t_est = {k: v for k, v in tertiles.items() if k != "cutPoints" and est(v)}
    tert_reversal = any(v["hr"] < 1.0 and v["bothIntervalsBelowOne"] for v in t_est.values())
    none_both = est(prim) and est(m0) and (not m1_ok) and (not m0_ok)
    reversal = (any(est(v) and v["hr"] < 1.0 and v["bothIntervalsBelowOne"] for v in s_est.values()) or tert_reversal)
    if m1_ok and m0_ok and strata_up and var_ok and not tert_reversal:
        d = "observed (descriptive)"
    elif (est(prim) and est(m0) and (m1_ok != m0_ok)) or reversal:
        d = "mixed (disagreement): no direction stated"
    elif none_both:
        d = "ordering not observed"
    else:
        d = "not consistent: no direction stated"
    return {"direction": d, "parts": {"m1BothIntervalsAboveOne": bool(m1_ok), "m0AllBothIntervalsAboveOne": bool(m0_ok), "strataVacuous": bool(strata_vacuous), "strataAllEstimableAbove": bool(strata_up),
                                      "nonPrimaryVariantsSameSign": int(n_same), "nonPrimaryVariantsEstimated": int(n_est), "variantsRule": ">= 6 of 8 non-primary", "tertileReversal": bool(tert_reversal)}}


def reproduction_gate():
    """frozen code, thr=300, first 665 master rows: must reproduce the carried M701 fingerprint and pedal log hazard ratio."""
    files = set(pd.read_csv(os.path.join(ROOT, "drive_master.csv"), usecols=["file"])["file"].iloc[:CARRIED_ROWS])
    tabs, cov = SH.collect(files, {"primary": {"thr": 300}})
    prim = tabs["primary"]
    P = prim[prim["pedEl"] & np.isfinite(prim[["soc", "speed", "dur", "ped"]]).all(axis=1)].reset_index(drop=True)
    SH.winsor(P, ["soc", "speed", "dur", "ped"])
    r1 = SH.fit(P, SH.F1, cluster=True)
    hr = SH.hr_scalar(r1, P, score_boot=False)
    got = {"nDrives": int(P["file"].nunique()), "nDays": int(P["date"].nunique()), "nBlocks": int(len(P)), "nEvents": int(P["y"].sum()), "logHR": float(hr["logHR"])}
    ok = all(got[k] == CARRIED[k] for k in ("nDrives", "nDays", "nBlocks", "nEvents")) and abs(got["logHR"] - CARRIED["logHR"]) <= CARRIED["logHRTol"]
    return {"passed": bool(ok), "reproduced": got, "carried": {k: CARRIED[k] for k in ("nDrives", "nDays", "nBlocks", "nEvents", "logHR")}, "files": len(files)}


def run(out_path):
    t0 = time.time()
    res = {"spec": "analyses/M854_spec.md", "seed": SEED, "scriptSha256": hashlib.sha256(open(__file__, "rb").read()).hexdigest(),
           "startHazardSha256": hashlib.sha256(open(SH.__file__, "rb").read()).hexdigest(), "onsetRpm": SH.ONSET_RPM}
    gate = reproduction_gate()
    res["reproductionGate"] = gate
    if not gate["passed"]:
        res["status"] = "reproduction gate FAILED: no C3 number is read"
        json.dump(res, open(out_path, "w", encoding="utf-8", newline="\n"), indent=1, default=str)
        return res
    tabs, cov = SH.collect(None, VARIANTS)
    prim = tabs["primary"]
    P = prim[prim["pedEl"]].reset_index(drop=True)
    primary = fit_view(P, SH.F1, "M1 primary (pedal-eligible drives)")
    m0all = fit_view(prim, SH.F0, "M0-all (no demand, all clean drives)")
    strata = {}
    for cad in ("fast", "slow"):
        strata["M1_" + cad] = fit_view(P[P["cad"] == cad].reset_index(drop=True), SH.F1, f"M1 {cad}-polled")
        strata["M0_" + cad] = fit_view(prim[prim["cad"] == cad].reset_index(drop=True), SH.F0, f"M0-all {cad}-polled")
    variants = {"primary": primary}
    for name in VARIANTS:
        if name != "primary":
            t = tabs[name]
            variants[name] = fit_view(t[t["pedEl"]].reset_index(drop=True), SH.F1, f"M1 variant {name}")
    tert = {"M1": soc_tertiles(P, SH.F1, "M1"), "M0": soc_tertiles(prim, SH.F0, "M0-all")}
    orig = SH.build_grid
    SH.build_grid = functools.partial(orig, lim=NO_FFILL_LIM)
    try:
        t_nf, _ = SH.collect(None, {"primary": {}})
    finally:
        SH.build_grid = orig
    nf = t_nf["primary"]
    noffill = fit_view(nf[nf["pedEl"]].reset_index(drop=True), SH.F1, f"M1 with a carry-forward limit of {NO_FFILL_LIM} s")
    tert_flat = {f"{m}_{k}": v for m, d in tert.items() for k, v in d.items() if k != "cutPoints"}
    ladder = direction_ladder(primary, m0all, strata, variants, tert_flat)
    res.update({"primary": primary, "m0All": m0all, "strata": strata, "variants": variants, "socTertiles": tert, "noForwardFill": noffill, "ladder": ladder,
                "status": "not established", "statusNote": "pre-label of M703 section 10 item 7: the M701 pedal term is epoch-confounded (pedal logged only from mid-August); the descriptive direction is the separate field",
                "direction": ladder["direction"],
                "provenance": {"masterMd5": hashlib.md5(open(os.path.join(ROOT, "drive_master.csv"), "rb").read()).hexdigest(),
                               "specSha256": hashlib.sha256(open(SPEC, "rb").read()).hexdigest(), "basis": "live corpus",
                               "onsetRule": f"RPM onset (> {int(SH.ONSET_RPM)} rpm, run >= 2 s), estimated from logged channels",
                               "carriedBlockBasis": "665 drives, rpm > 300, masterMd5 77bbe275f8c22eaf62d8636867764af3 (the carried M701 block is unchanged)",
                               "stampNote": "on demand: computed at the live corpus by M854; the restamp carries the leaf and never recomputes it", "runtimeSeconds": round(time.time() - t0)}})
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(res, f, indent=1, default=str)
    return res


def md5(p):
    return hashlib.md5(open(os.path.join(ROOT, p), "rb").read()).hexdigest()


def _side(b):
    """sign and the side of 1 of both intervals, without the magnitude."""
    if b.get("status") != "estimated":
        return {"status": b.get("status"), "nDrives": b.get("nDrives"), "nDays": b.get("nDays")}
    above = b["sandwichCi95"][0] > 1.0 and b["scoreBootCi95"][0] > 1.0
    below = b["sandwichCi95"][1] < 1.0 and b["scoreBootCi95"][1] < 1.0
    return {"label": b["label"], "status": "estimated", "nDrives": b["nDrives"], "nDays": b["nDays"], "atRiskSeconds": b["atRiskSeconds"], "nEvents": b["nEvents"],
            "sign": "higher at 40-60 than at 20-40 km/h" if b["hr"] > 1.0 else "not higher at 40-60 than at 20-40 km/h",
            "intervalSide": "above 1 (both intervals)" if above else ("below 1 (both intervals)" if below else "includes 1 or the intervals disagree"),
            "binSupport": b["bands"]["bins"], "magnitudeSuppressed": True, "hr": None, "sandwichCi95": None, "scoreBootCi95": None,
            "magnitudeNote": "robustness row (spec section 4): sign, interval side and support only; the full values are in analyses/M854_c3.json and never bound to the dashboard"}


def leaf_from(res):
    full = lambda b: {k: b[k] for k in ("label", "status", "nDrives", "nDays", "nBlocks", "atRiskSeconds", "nEvents", "dateRange", "bands", "hr", "sandwichCi95", "scoreBootCi95", "bandAveragedHR",
                                         "bandAveragedSandwichCi95", "bandAveragedScoreBootCi95", "curve") if k in b}
    tert = {m: {k: (_side(v) if isinstance(v, dict) else v) for k, v in d.items()} for m, d in res["socTertiles"].items()}
    for m, d in tert.items():
        for k, v in d.items():
            if k == "low" and isinstance(v, dict) and v.get("status") == "estimated":
                v["magnitudeNote"] = ("magnitude not reported: sparse-support extrapolation (M1 low tertile: 99 at-risk s at 50-60 km/h in the blind audit rebuild); "
                                      "the data support only a steeper rise between the 30s and 40s km/h at low SoC")
    return {"_provenance": "GENERATED by tools/c3_speed_contrast.py (M854, spec analyses/M854_spec.md Rev 2). Do not hand-edit. A separate view of the frozen M701 model on the live corpus; the carried M701 block is unchanged.",
            "status": res["status"], "statusNote": res["statusNote"], "direction": res["direction"],
            "directionCaveat": "the reversal rests on the M1 (pedal-eligible, mid-August to November epoch) high-SoC tertile only; the M0-all high-SoC tertile point is not above 1 and its interval includes 1",
            "ladder": res["ladder"], "reproductionGate": res["reproductionGate"],
            "primary": full(res["primary"]), "m0All": full(res["m0All"]),
            "strata": {k: _side(v) for k, v in res["strata"].items()}, "variants": {k: _side(v) for k, v in res["variants"].items()}, "socTertiles": tert,
            "noForwardFill": _side(res["noForwardFill"]), "bands": {"low": [LOW_BAND[0], LOW_BAND[-1] + 2], "high": [HIGH_BAND[0], HIGH_BAND[-1]], "midpoints": [S_LO, S_HI]},
            "audit": {"verdict": "pass_with_notes", "record": "analyses/M854_audit.json",
                      "unchecked": ["score bootstrap", "cadence strata", "the 8 variants", "carry-forward alternative", "665-drive reproduction gate (author self-check only)"],
                      "discrepancies": "blind rebuild: M1 onsets 3679 against 3553, E1 1.70 against 1.75; M0-all onsets 8916 against 8736, E1 2.08 against 2.20 (likely the reverse mask was not applied in the rebuild); not adjusted"},
            "deviations": ["the display rule for the SoC-tertile, stratum and variant rows (sign, interval side and bin support, no magnitude) was fixed after the results were read (Director decision, M854 section decision), a deviation from the pre-registered spec"],
            "provenance": {**res["provenance"], "scriptSha256": res["scriptSha256"], "startHazardSha256": res["startHazardSha256"], "onsetRpm": res["onsetRpm"]},
            "wording": "within this vehicle, at fixed other covariates, descriptive; SoC-confounded at low speed; no between-vehicle claim; not the OEM statement; not an article figure"}


def splice(out_path=OUT_DEFAULT, dry=False):
    A = json.load(open(os.path.join(ROOT, "summary_arrays.json"), encoding="utf-8"))
    old = copy.deepcopy(A)
    res = json.load(open(out_path, encoding="utf-8"))
    if "reproductionGate" not in res or not res["reproductionGate"]["passed"] or "primary" not in res:
        raise SystemExit("STOP: no C3 result to splice (reproduction gate failed or missing)")
    if res["provenance"]["masterMd5"] != md5("drive_master.csv"):
        raise SystemExit("STOP: the C3 result is not keyed to the current master MD5")
    if res["provenance"]["specSha256"] != hashlib.sha256(open(SPEC, "rb").read()).hexdigest():
        raise SystemExit("STOP: the C3 result was built under a different spec text")
    A[KEY][LEAF] = leaf_from(res)
    changed = [k for k in A if json.dumps(A[k], sort_keys=True) != json.dumps(old.get(k), sort_keys=True)]
    assert changed == [KEY], changed                       # the carried block's stamp is deliberately NOT touched
    sub = [k for k in A[KEY] if json.dumps(A[KEY][k], sort_keys=True) != json.dumps(old[KEY].get(k), sort_keys=True)]
    assert sub == [LEAF], sub
    if not dry:
        with open(os.path.join(ROOT, "summary_arrays.json"), "w", encoding="utf-8", newline="\n") as f:
            json.dump(A, f, ensure_ascii=False, indent=1)
    print("spliced" if not dry else "dry-run", changed, sub)


def synth(slope, n_days=24, per_day=160, seed=1, confound=False):
    rng = np.random.default_rng(seed)
    rows = []
    for d in range(n_days):
        speed = rng.uniform(0, 70, per_day)
        soc = 75.0 - 0.3 * speed + rng.normal(0, 3, per_day) if confound else rng.uniform(50, 75, per_day)
        dur = rng.uniform(0, 200, per_day)
        eta = -3.0 + slope * (speed - 40.0) + rng.normal(0, 0.15)
        y = (rng.random(per_day) < 1 - np.exp(-np.exp(eta))).astype(int)
        rows.append(pd.DataFrame({"y": y, "w": 1, "soc": soc, "speed": speed, "dur": dur, "ped": 0.0, "tt": 0.0, "cls": "warm", "date": f"2026-07-{1 + d:02d}",
                                  "file": [f"f{d}_{i % 3}.csv" for i in range(per_day)]}))
    return pd.concat(rows, ignore_index=True)


def sim(out_path, reps=500):
    """on-demand known-answer simulation: size of the null, coverage and bias of the planted log hazard ratio (log HR 0.4 = slope 0.02 x 20 km/h), with a planted SoC-speed confound."""
    out = {}
    for name, slope, conf in (("null", 0.0, False), ("planted", 0.02, False), ("plantedConfounded", 0.02, True)):
        est, cover, rej = [], [], []
        for r in range(reps):
            df = synth(slope, seed=1000 + r, confound=conf)
            cols = ["soc", "speed", "dur"]
            SH.winsor(df, cols)
            res = SH.fit(df, SH.F0, cluster=True)
            base = _base(df)
            d = SH.design_row(res, _frame(base, [S_LO, S_HI]))
            d = d[1] - d[0]
            beta = np.asarray(res.params); e = float(d @ beta); se = float(np.sqrt(d @ np.asarray(res.cov_params()) @ d))
            est.append(e); true = slope * 20.0
            cover.append(abs(e - true) <= 1.96 * se); rej.append(abs(e) > 1.96 * se)
        out[name] = {"reps": reps, "meanEstimate": float(np.mean(est)), "planted": slope * 20.0, "coverageOfPlanted": float(np.mean(cover)), "rejectionRateAtZeroTruth": float(np.mean(rej)) if slope == 0.0 else None}
    out["criteria"] = {"sizeAtMost": 0.075, "coverageAtLeast": 0.90, "passed": bool(out["null"]["rejectionRateAtZeroTruth"] <= 0.075 and out["planted"]["coverageOfPlanted"] >= 0.90 and out["plantedConfounded"]["coverageOfPlanted"] >= 0.90)}
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1)
    return out


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--run" in a:
        r = run(a[a.index("--run") + 1])
        print("done:", r.get("status"), "| gate", r["reproductionGate"]["passed"])
    elif "--splice" in a:
        splice(dry="--dry-run" in a)
    elif "--sim" in a:
        reps = int(a[a.index("--reps") + 1]) if "--reps" in a else 500
        print(json.dumps(sim(a[a.index("--sim") + 1], reps), indent=1))
    else:
        print(__doc__)
