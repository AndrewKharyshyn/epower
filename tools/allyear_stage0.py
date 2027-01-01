#!/usr/bin/env python3
"""M852 stage 0 (analyses/M852_spec.md sections 14B, 16.7, 22): pre-registered factor selection for the All-year model.

Unit = calendar day of the supported months (day is the resampling cluster). Outcomes: Y1a drive day (logistic, Brier skill),
Y1b km per drive day, Y2 gross throughput per km, Y3 FCE per km (weights = km of drives >= 1 km), Y4 drive hours per drive
day (Gamma-log GLMs, MAE skill against the training-median baseline). Core: Y1a season; Y1b and Y4 thermal class; Y2 and Y3
thermal class x highway share. Folds: 5 outer blocks of whole ISO weeks (seed 42, reports skill only), 4 inner blocks inside
each outer training set choose the factors. A candidate enters a fold's set iff its inner-CV gain over the core is >= 2 % of the
baseline MAE (Brier), it passes Holm (family alpha 0.05, one-sided day bootstrap, seed 42, 4000 draws) and every level meets
the support floor; one factor per collinear block (season block, route and speed block); the era / logger factor is tested
last over the selected set. A factor is in the final set iff chosen in >= 3 of 5 outer folds. Every candidate, accepted or
rejected, is written with its reason. Not available on disk (not tested): cloud factors, tyre pressure, public-holiday table,
soak and warm-up day features (carried as Q2 / Q3 inputs).
Usage: python tools/allyear_stage0.py --build   (writes analyses/M852_stage0.json)"""
import hashlib, json, os, sys, warnings
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import statsmodels.api as sm
import statsmodels.formula.api as smf
import allyear_mix as AM

warnings.filterwarnings("ignore")
SEED, NBOOT = 42, 4000
GAIN_MIN, ALPHA, K_OUT, K_IN, KEEP = 0.02, 0.05, 5, 4, 3
OUT = os.path.join(ROOT, "analyses", "M852_stage0.json")

# name -> (formula term, type, block, composable, outcomes where excluded)
CANDIDATES = {
    "weekend":      ("weekend", "cat", "own", True, ()),
    "month":        ("C(month)", "cat", "season", True, ()),
    "ambient":      ("ambient", "num", "season", True, ("Y1a",)),
    "meanSpeed":    ("meanSpeed", "num", "route", False, ("Y1a", "Y1b", "Y4")),
    "stationaryPct": ("stationaryPct", "num", "route", False, ("Y1a", "Y1b", "Y4")),
    "tripsPerDay":  ("tripsPerDay", "num", "route", False, ("Y1a", "Y1b", "Y4")),
    "socStart":     ("socStart", "num", "own", False, ("Y1a", "Y1b", "Y4")),
    "soakGapH":     ("soakGapH", "num", "soak", False, ("Y1a",)),
    "coldStartShare": ("coldStartShare", "num", "soak", False, ("Y1a",)),
    "shortTripShare": ("shortTripShare", "num", "soak", False, ("Y1a", "Y1b", "Y4")),
    "tyreKpa":      ("tyreKpa", "num", "own", False, ("Y1a", "Y1b", "Y4")),
    "fastShare":    ("fastShare", "num", "era", False, ()),
}
OUTCOMES = {
    "Y1a": {"y": "drive", "kind": "logit", "core": "C(season)", "rows": "all"},
    "Y1b": {"y": "km", "kind": "gamma", "core": "C(thermal)", "rows": "drive"},
    "Y2":  {"y": "y2", "kind": "gamma", "core": "C(thermal) * hwShare", "rows": "rate", "w": "km1"},
    "Y3":  {"y": "y3", "kind": "gamma", "core": "C(thermal) * hwShare", "rows": "rate", "w": "km1"},
    "Y4":  {"y": "driveH", "kind": "gamma", "core": "C(thermal)", "rows": "drive"},
}
ABSENT = ["cloud grade shares and load proxy (carried class-level blocks, no day-level series on disk)", "public-holiday table (dropped from the candidates, spec section 20)"]
COLD_START_GAP_H = 6.0
SHORT_TRIP_KM = 5.0


def add_gap(d):
    """hours parked before each drive (previous drive end to this start, over ALL master rows in time order)."""
    d = d.copy()
    st = pd.to_datetime(d["date"] + " " + d["time_start"], errors="coerce")
    en = pd.to_datetime(d["date"] + " " + d["time_end"], errors="coerce")
    en = en.where(en >= st, en + pd.Timedelta(days=1))
    o = np.argsort(st.values)
    gap = np.full(len(d), np.nan)
    sts, ens = st.values[o], en.values[o]
    g = (sts[1:] - ens[:-1]) / np.timedelta64(1, "h")
    gap[o[1:]] = np.where(g >= 0, g, np.nan)
    d["gap_h"] = gap
    return d


def build_days(master_path=None, sdm_path=None, cad_path=None, tyre_path=None, window=False):
    master_path = master_path or os.path.join(ROOT, "drive_master.csv")
    sdm_path = sdm_path or os.path.join(ROOT, "seasonal_drive_master.csv")
    cad_path = cad_path or os.path.join(ROOT, "cadence_regime.csv")
    d = pd.read_csv(master_path, encoding="utf-8")
    d = add_gap(d)
    d["ens_outlier_v2"] = d["ens_outlier_v2"].map(lambda v: str(v).strip().lower() in ("true", "1", "1.0"))
    d["distance_km"] = pd.to_numeric(d["distance_km"], errors="coerce")
    d = d[(~d["ens_outlier_v2"]) & d["drive_type"].isin(AM.CLASS_OF) & (d["distance_km"] > 0)].copy()
    if window:
        d = AM.in_window(d)                                    # section 28.1 (gaps above are computed on all drives)
    s = pd.read_csv(sdm_path, encoding="utf-8", usecols=["file", "thermal_regime", "ambient_time_mean_c"])
    c = pd.read_csv(cad_path, encoding="utf-8", usecols=["file", "regime"])
    d = d.merge(s, on="file", how="left").merge(c, on="file", how="left")
    d["cls"] = d["drive_type"].map(AM.CLASS_OF)
    ok1 = (d["distance_km"] >= 1.0) & np.isfinite(pd.to_numeric(d["gross_throughput_kwh"], errors="coerce")) & np.isfinite(pd.to_numeric(d["fce"], errors="coerce"))
    d["km1"] = np.where(ok1, d["distance_km"], 0.0)
    d["gross1"] = np.where(ok1, pd.to_numeric(d["gross_throughput_kwh"], errors="coerce").fillna(0), 0.0)
    d["fce1"] = np.where(ok1, pd.to_numeric(d["fce"], errors="coerce").fillna(0), 0.0)
    d["hwkm"] = np.where(d["cls"] == "highway", d["distance_km"], 0.0)
    d["dur_h"] = pd.to_numeric(d["duration_s"], errors="coerce").fillna(0) / 3600.0
    d["fast"] = (d["regime"] == "fast").astype(float)
    d["spd_w"] = pd.to_numeric(d["speed_mean"], errors="coerce").fillna(0) * d["distance_km"]
    d["stat_w"] = pd.to_numeric(d["stationary_pct"], errors="coerce").fillna(0) * d["dur_h"]
    d["soc"] = pd.to_numeric(d["soc_start"], errors="coerce")
    d["cold"] = np.where(d["gap_h"].notna(), (d["gap_h"] >= COLD_START_GAP_H).astype(float), np.nan)
    d["short"] = (d["distance_km"] < SHORT_TRIP_KM).astype(float)
    tp = tyre_path if tyre_path is not None else os.path.join(ROOT, "analyses", "M733_tyre_snapshots.csv")
    if os.path.exists(tp):
        ty = pd.read_csv(tp, encoding="utf-8")
        ty["tyre"] = ty[["fl_kpa", "fr_kpa", "rl_kpa", "rr_kpa"]].mean(axis=1)
        d = d.merge(ty.groupby("file")["tyre"].mean().reset_index(), on="file", how="left")
    else:
        d["tyre"] = np.nan
    g = d.groupby("date")
    day = pd.DataFrame({"km": g["distance_km"].sum(), "km1": g["km1"].sum(), "gross1": g["gross1"].sum(), "fce1": g["fce1"].sum(),
                        "hwkm": g["hwkm"].sum(), "driveH": g["dur_h"].sum(), "spd_w": g["spd_w"].sum(), "stat_w": g["stat_w"].sum(),
                        "tripsPerDay": g.size(), "fastShare": g["fast"].mean(), "socStart": g["soc"].mean(),
                        "ambient": g["ambient_time_mean_c"].mean(), "coldStartShare": g["cold"].mean(), "shortTripShare": g["short"].mean(),
                        "tyreKpa": g["tyre"].mean()})
    first = d.sort_values(["date", "time_start"]).groupby("date")["gap_h"].apply(lambda s: s.iloc[0])   # the first drive of the day, NaN stays NaN
    day["soakGapH"] = first.clip(upper=72.0)
    thermal = d.groupby(["date", "thermal_regime"])["distance_km"].sum().reset_index().sort_values("distance_km", ascending=False).drop_duplicates("date").set_index("date")["thermal_regime"]
    day["thermal"] = thermal
    full = pd.DataFrame(index=pd.date_range(d["date"].min(), d["date"].max(), freq="D").strftime("%Y-%m-%d"))
    day = full.join(day)
    day["drive"] = day["km"].notna().astype(int)
    for c0 in ("km", "km1", "gross1", "fce1", "hwkm", "driveH", "spd_w", "stat_w", "tripsPerDay"):
        day[c0] = day[c0].fillna(0.0)
    dt = pd.to_datetime(day.index)
    day["month"] = dt.month
    day["weekend"] = (dt.dayofweek >= 5).astype(int).astype(str)
    iso = dt.isocalendar()
    day["week"] = (iso["year"].astype(int) * 100 + iso["week"].astype(int)).values
    day["hwShare"] = np.where(day["km"] > 0, day["hwkm"] / day["km"].where(day["km"] > 0, 1), np.nan)
    day["meanSpeed"] = np.where(day["km"] > 0, day["spd_w"] / day["km"].where(day["km"] > 0, 1), np.nan)
    day["stationaryPct"] = np.where(day["driveH"] > 0, day["stat_w"] / day["driveH"].where(day["driveH"] > 0, 1), np.nan)
    day["y2"] = np.where(day["km1"] > 0, 100.0 * day["gross1"] / day["km1"].where(day["km1"] > 0, 1), np.nan)
    day["y3"] = np.where(day["km1"] > 0, day["fce1"] / day["km1"].where(day["km1"] > 0, 1), np.nan)
    day["fastShare"] = day["fastShare"].ffill()                      # past-only carry (no look-ahead); leading days stay missing and fall under the coverage rule
    return day


def add_season(day, seasons):
    day = day.copy()
    day["season"] = day["month"].map(seasons)
    return day


def folds_of(weeks, k, seed):
    u = np.array(sorted(set(weeks)))
    rng = np.random.default_rng(seed)
    perm = rng.permutation(len(u))
    m = {w: int(perm_i % k) for w, perm_i in zip(u[perm], range(len(u)))}
    return np.array([m[w] for w in weeks])


def rows_for(day, spec):
    r = {"all": day, "drive": day[day["drive"] == 1], "rate": day[(day["km1"] > 0)]}[spec["rows"]]
    return r.dropna(subset=["thermal"]) if spec["core"] != "C(season)" else r


def fit_predict(train, test, spec, terms):
    rhs = " + ".join([spec["core"]] + [t for t in terms])
    f = f"{spec['y']} ~ {rhs}"
    try:
        if spec["kind"] == "logit":
            m = smf.glm(f, data=train, family=sm.families.Binomial()).fit()
        else:
            kw = {"var_weights": train[spec["w"]]} if spec.get("w") else {}
            m = smf.glm(f, data=train, family=sm.families.Gamma(sm.families.links.Log()), **kw).fit()
        p = m.predict(test)
        return np.asarray(p, float)
    except Exception:
        return np.full(len(test), np.nan)


def baseline(train, test, spec):
    if spec["kind"] == "logit":
        return np.full(len(test), float(train[spec["y"]].mean()))
    return np.full(len(test), float(train[spec["y"]].median()))


def err(y, p, spec):
    return (y - p) ** 2 if spec["kind"] == "logit" else np.abs(y - p)


def cv_errors(df, spec, terms, k, seed):
    f = folds_of(df["week"].values, k, seed)
    e = np.full(len(df), np.nan)
    for i in range(k):
        tr, te = df[f != i], df[f == i]
        if len(te) == 0:
            continue
        p = fit_predict(tr.drop(columns=[]), te, spec, terms)
        e[f == i] = err(te[spec["y"]].values, p, spec)
    return e


def cv_base_errors(df, spec, k, seed):
    f = folds_of(df["week"].values, k, seed)
    e = np.full(len(df), np.nan)
    for i in range(k):
        tr, te = df[f != i], df[f == i]
        if len(te):
            e[f == i] = err(te[spec["y"]].values, baseline(tr, te, spec), spec)
    return e


def boot_p(diff, seed=SEED, nb=NBOOT):
    """one-sided: P(mean of day-level error reduction <= 0) under the day bootstrap."""
    x = diff[np.isfinite(diff)]
    if len(x) < 5:
        return 1.0
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(x), size=(nb, len(x)))
    return float((x[idx].mean(1) <= 0).mean())


def holm(ps, alpha=ALPHA):
    order = np.argsort(ps)
    n = len(ps)
    rej = [False] * n
    for rank, i in enumerate(order):
        if ps[i] <= alpha / (n - rank):
            rej[i] = True
        else:
            break
    return rej


def level_support(df, term):
    """>= 10 drives on >= 5 days and >= 5 effective days per level of a categorical term (days here; drives per day column)."""
    col = "month" if term == "C(month)" else term
    out = {}
    for lv, g in df[df["drive"] == 1].groupby(col):
        dk = g["km"].values
        p = dk / dk.sum()
        out[str(lv)] = bool(g["tripsPerDay"].sum() >= 10 and len(g) >= 5 and 1.0 / np.sum(p * p) >= 5.0)
    return out


def inner_select(train, oname, spec, cands, seed):
    """returns chosen terms list and the per-candidate table computed on this training set."""
    base_e = cv_base_errors(train, spec, K_IN, seed)
    mae_base = np.nanmean(base_e)
    core_e = cv_errors(train, spec, [], K_IN, seed)
    rows = {}
    for name in cands:
        term, typ, block, comp, excl = CANDIDATES[name]
        if oname in excl or term.replace("C(", "").replace(")", "") not in train.columns:
            continue
        sub = train.dropna(subset=[term.replace("C(", "").replace(")", "")])
        if len(sub) < 0.8 * len(train):
            rows[name] = {"status": "rejected", "reason": "coverage", "coverage": round(len(sub) / len(train), 4), "coverageUnit": "rows of the outcome frame with a value / rows of the frame (days)"}
            continue
        if typ == "cat":
            sup = level_support(sub, term)
            if not all(sup.values()):
                rows[name] = {"status": "rejected", "reason": "support", "levels": sup}
                continue
        e = cv_errors(sub, spec, [term], K_IN, seed)
        ce = cv_errors(sub, spec, [], K_IN, seed)
        nfail = int(np.isnan(e).sum() + np.isnan(ce).sum())
        if nfail:                                               # a failed fit is never averaged away: the candidate is rejected and counted
            rows[name] = {"status": "rejected", "reason": "fitFailure", "nFailedRows": nfail}
            continue
        diff = ce - e
        rows[name] = {"gain": float(np.nanmean(diff) / mae_base), "p": boot_p(diff), "block": block, "term": term,
                      "coverage": round(len(sub) / len(train), 4), "coverageUnit": "rows of the outcome frame with a value / rows of the frame (days)"}
    live = [n for n, r in rows.items() if "gain" in r]
    rej = holm([rows[n]["p"] for n in live]) if live else []
    chosen_by_block = {}
    for n, h in zip(live, rej):
        r = rows[n]
        r["holm"] = bool(h)
        if r["gain"] >= GAIN_MIN and h and r["block"] != "era":
            b = r["block"] if r["block"] != "own" else "own:" + n
            if b not in chosen_by_block or r["gain"] > rows[chosen_by_block[b]]["gain"]:
                chosen_by_block[b] = n
    chosen = list(chosen_by_block.values())
    if "fastShare" in rows and "gain" in rows["fastShare"]:               # era / drift factor last, over the selected set
        sub = train.dropna(subset=["fastShare"])
        terms = [rows[n]["term"] for n in chosen]
        e1 = cv_errors(sub, spec, terms, K_IN, seed)
        e2 = cv_errors(sub, spec, terms + ["fastShare"], K_IN, seed)
        d2 = e1 - e2
        g2, p2 = float(np.nanmean(d2) / mae_base), boot_p(d2)
        rows["fastShare"].update({"gainOverSelected": g2, "pOverSelected": p2})
        if g2 >= GAIN_MIN and p2 <= ALPHA / 2:                     # era tested last at half the family alpha (it joins the family conservatively)
            chosen.append("fastShare")
    return chosen, rows, mae_base


def run_outcome(day, oname, seed=SEED):
    spec = OUTCOMES[oname]
    df = rows_for(day, spec).copy()
    outer = folds_of(df["week"].values, K_OUT, seed)
    incl = {n: 0 for n in CANDIDATES}
    oof_sel = np.full(len(df), np.nan)
    oof_base = np.full(len(df), np.nan)
    nfail_out = 0
    for i in range(K_OUT):
        tr, te = df[outer != i], df[outer == i]
        if len(te) == 0:
            continue
        chosen, _, _ = inner_select(tr, oname, spec, list(CANDIDATES), seed + 1 + i)
        for n in chosen:
            incl[n] += 1
        p = fit_predict(tr, te, spec, [CANDIDATES[n][0] for n in chosen])
        oof_sel[outer == i] = err(te[spec["y"]].values, p, spec)
        if np.isnan(p).any():
            nfail_out += int(np.isnan(p).sum())
        oof_base[outer == i] = err(te[spec["y"]].values, baseline(tr, te, spec), spec)
    final = [n for n, c in incl.items() if c >= KEEP]
    # full-data table (descriptive, same rule, reuses the days: disclosed)
    chosen_full, rows_full, mae_base = inner_select(df, oname, spec, list(CANDIDATES), seed)
    diff = oof_base - oof_sel
    skill = float(np.nanmean(diff) / np.nanmean(oof_base))
    rng = np.random.default_rng(seed)
    ok = np.isfinite(diff)
    idx = rng.integers(0, ok.sum(), size=(NBOOT, ok.sum()))
    d_ok, b_ok = diff[ok], oof_base[ok]
    sk = (d_ok[idx].mean(1)) / (b_ok[idx].mean(1))
    return {"outcome": oname, "n": int(len(df)), "nDays": int(len(df)), "core": spec["core"], "metric": "Brier skill" if spec["kind"] == "logit" else "MAE skill",
            "outerSkillOfNestedProcedure": skill, "outerSkillCI95": [float(np.percentile(sk, 2.5)), float(np.percentile(sk, 97.5))],
            "inclusionFrequencyOutOf5": incl, "finalSet": final, "nOuterFitFailures": int(nfail_out),
            "composableInFinalSet": {n: CANDIDATES[n][3] for n in final},
            "candidates": {n: {k: v for k, v in r.items()} for n, r in rows_full.items()},
            "candidatesNotTestedForOutcome": [n for n, c in CANDIDATES.items() if oname in c[4]]}


def main(argv):
    if "--build" not in argv:
        print(__doc__)
        return 2
    seasons = AM.month_seasons(AM.kyiv_monthly_means())
    day = add_season(build_days(window=True), seasons)
    sc = AM.in_window(pd.read_csv(AM.SIDECAR, encoding="utf-8"))
    sup = AM.support_table(AM.eligible(sc))
    day = day[day["month"].map(lambda m: sup[m]["supported"])].copy()
    res = {"outcomes": {}, "notAvailable": ABSENT}
    for o in OUTCOMES:
        res["outcomes"][o] = run_outcome(day, o)
    res["provenance"] = {"specSha256": hashlib.sha256(open(AM.SPEC, "rb").read()).hexdigest(), "supportedMonths": [m for m in sup if sup[m]["supported"]],
                         "rule": "inner-CV gain >= 2 % of baseline MAE, Holm alpha 0.05 (one-sided day bootstrap, seed 42, 4000), support floors, one per collinear block, era last; final set = chosen in >= 3 of 5 outer folds",
                         "disclosure": "selection and the full-data candidate table reuse the same days; outer-fold skill is of the nested procedure; descriptive, no article figure"}
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(res, f, indent=1)
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
