#!/usr/bin/env python3
"""M936 (spec analyses/M936_spec.md Rev 2): the cold-cohort later-versus-earlier comparison of the generator-feasibility shares, separated by fuel-rate channel family.
Exploratory and outcome-informed: the three cells (A earlier files with the primary fuel-rate column, B earlier files with the alias-only column, C the frozen later set) were fixed after the per-cell counts were seen.
Cell share = share of cold PE drives outside the feasible generator-allocation interval beyond the file's rounding (M928 `out_res`), day-clustered percentile bootstrap (seed 42, 4000 draws).
Contrasts K1 = B - A, K2 = C - B (a date contrast within one family), K3 = C - (A and B pooled; reference only, no verdict sentence). One-way post-stratified sensitivities (trip length, start ambient, logger cadence) and the shared-day sensitivity.
Usage: python tools/cold_channel_family.py [--splice]      writes analyses/M936_cold_channel_family.json; --splice adds the additive payload block coldChannelFamily (+ stamp)."""
import hashlib, json, os, re, sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools")); sys.path.insert(0, ROOT)
import generator_feasibility as G

KEY = "coldChannelFamily"
OUT = os.path.join(ROOT, "analyses", "M936_cold_channel_family.json")
ARR = os.path.join(ROOT, "summary_arrays.json")
MAP = os.path.join(ROOT, "analyses", "M908_fuel_channel_map.json")
M928 = os.path.join(ROOT, "analyses", "M928_result.json")
SEED, DRAWS = G.SEED, G.DRAWS
MIN_STRATUM = 5
SHARED_DAY_NOTE = "one calendar day can fall in both B and C"
CELL_LABEL = {"A": "earlier files, primary fuel-rate column", "B": "earlier files, alias-only fuel-rate column", "C": "later set (frozen M927 start key from 20261201195500), alias-only"}
CONTRASTS = {"K1": ("A", "B", "earlier alias-only files minus earlier primary files (a step at the 2026-11-21 family switch, which coincides with the date)"),
             "K2": ("B", "C", "later ingestion batch minus earlier alias-only files (same family, contiguous dates): a date contrast"),
             "K3": ("AB", "C", "later set minus all earlier cold files pooled: reference only, no verdict sentence")}


# ---------------------------------------------------------------- pure kernels (toy-testable)
def day_arrays(df, flag, strat=None):
    """per calendar day: counts of `flag` (K) and drives (N) per stratum, shapes (days, S). `strat` is a column of stratum codes 0..S-1, or None (one stratum)."""
    s = np.zeros(len(df), int) if strat is None else df[strat].to_numpy(int)
    S = int(s.max()) + 1 if strat is not None and len(df) else 1
    days = sorted(df.day.unique())
    di = {d: i for i, d in enumerate(days)}
    K = np.zeros((len(days), S)); N = np.zeros((len(days), S))
    f = df[flag].to_numpy(bool)
    for d, st, fl in zip(df.day.to_numpy(), s, f):
        N[di[d], st] += 1; K[di[d], st] += bool(fl)
    return K, N


def std_share(K, N, w):
    """post-stratified share sum_s w_s * k_s / n_s (nan when a stratum with weight has no drives)."""
    k = K.sum(0); n = N.sum(0)
    if np.any((n == 0) & (w > 0)):
        return float("nan")
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.where(n > 0, k / n, 0.0)
    return float((w * r).sum())


def boot_shares(K, N, w, rng):
    """DRAWS day-resamples of one cell: returns the (draws,) post-stratified shares."""
    m = K.shape[0]
    cnt = np.stack([np.bincount(rng.integers(0, m, m), minlength=m) for _ in range(DRAWS)])
    SK = cnt @ K; SN = cnt @ N
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.where(SN > 0, SK / SN, 0.0)
    bad = np.any((SN == 0) & (w > 0), axis=1)
    out = (r * w).sum(1)
    out[bad] = np.nan
    return out


def contrast(Kx, Nx, Ky, Ny, w):
    """share_y minus share_x, days resampled within each cell separately (x first, then y; one default_rng(SEED) stream)."""
    est = std_share(Ky, Ny, w) - std_share(Kx, Nx, w)
    rng = np.random.default_rng(SEED)
    bx = boot_shares(Kx, Nx, w, rng); by = boot_shares(Ky, Ny, w, rng)
    d = by - bx
    d = d[np.isfinite(d)]
    se = float(np.std(d, ddof=1)) if len(d) > 2 else None
    return {"est": round(est, 5), "ci95": [round(float(np.percentile(d, 2.5)), 5), round(float(np.percentile(d, 97.5)), 5)], "se": None if se is None else round(se, 5),
            "mde": None if se is None else round(2.8 * se, 5), "nDrawsUsed": int(len(d))}


def sign_status(c):
    """'pos' / 'neg' (interval excludes 0), 'incl0', or None when there is no interval."""
    if not c or not c.get("ci95"):
        return None
    lo, hi = c["ci95"]
    return "pos" if lo > 0 else ("neg" if hi < 0 else "incl0")


def verdict(k1, k2, sup_k1, sup_k2):
    """the pre-registered ladder (spec section 4 and Rev 2 R4). k1, k2: contrast dicts or None; sup_*: 'ci' / 'low-cluster' / 'points'. Returns (rule id, sentence parts)."""
    s1 = sign_status(k1) if sup_k1 == "ci" else None
    s2 = sign_status(k2) if sup_k2 == "ci" else None
    sentences = []
    def word(s):
        return "higher" if s == "pos" else "lower"
    if sup_k1 != "ci" and sup_k2 != "ci":
        return "points-only", ["no contrast has interval support in both of its cells (points only or low-cluster); no contrast sentence"]
    if sup_k1 == "ci" and sup_k2 == "ci":
        if s2 in ("pos", "neg") and s1 == "incl0":
            return "1", ["the share outside the feasible allocation interval is %s in the later set than in the earlier alias-only files (a date contrast within one family)" % word(s2), "no difference between the earlier alias-only and primary files is established"]
        if s1 in ("pos", "neg") and s2 == "incl0":
            return "2", ["the share outside the feasible allocation interval is %s in the earlier alias-only files than in the earlier primary files; the difference is a step at the 2026-11-21 family switch, which coincides with the date, so family and date are not separable" % word(s1), "no difference between the later set and the earlier alias-only files is established"]
        if s1 in ("pos", "neg") and s2 in ("pos", "neg"):
            return "3", ["the share outside the feasible allocation interval is %s in the earlier alias-only files than in the earlier primary files (a step that coincides with the date)" % word(s1), "the share outside the feasible allocation interval is %s in the later set than in the earlier alias-only files (a date contrast)" % word(s2), "neither is attributed to the channel family"]
        return "4", ["no contrast is supported at this support; \"not established\" is not \"no difference\""]
    only = (("K1", s1, "the share outside the feasible allocation interval is %s in the earlier alias-only files than in the earlier primary files") if sup_k1 == "ci" else ("K2", s2, "the share outside the feasible allocation interval is %s in the later set than in the earlier alias-only files (a date contrast)"))
    if only[1] in ("pos", "neg"):
        sentences.append(only[2] % word(only[1]))
    else:
        sentences.append("the supported contrast %s does not exclude 0; the other contrast is not supported (points only or low-cluster)" % only[0])
    return "5", sentences


ADJ = {"tripLength": "trip-length", "startAmbient": "start-ambient", "loggerCadence": "logger-cadence"}


def fmt_c(c):
    return "%+.3f [%.3f, %.3f]" % (c["est"], c["ci95"][0], c["ci95"][1])


def compose(rule, contrasts, cells):
    """the payload sentences (Director M936: numbers, the bound nearest 0 and the robustness caveats stand in the sentence itself); numbers are filled from the computed contrasts."""
    def caveats(k):
        out = []
        raw = contrasts[k]["raw"]
        if raw.get("ci95") and min(abs(raw["ci95"][0]), abs(raw["ci95"][1])) < 0.03 and sign_status(raw) in ("pos", "neg"):
            out.append("the interval bound nearest 0 is close to 0")
        for nm, r in contrasts[k]["standardised"].items():
            if not r.get("estimable"):
                out.append("the %s adjustment is not estimable at this support" % ADJ[nm])
            elif sign_status(r) == "incl0" and sign_status(raw) in ("pos", "neg"):
                out.append("not robust to the %s adjustment (its interval includes 0)" % ADJ[nm])
        dsd = contrasts[k].get("dropSharedDay")
        if dsd and dsd["result"].get("estimable") and sign_status(dsd["result"]) == "incl0" and sign_status(raw) in ("pos", "neg"):
            out.append("not robust to dropping the shared day")
        return out
    def one(k, kind):
        raw = contrasts[k]["raw"]
        xn, yn = CONTRASTS[k][0], CONTRASTS[k][1]
        nx = cells[xn]; ny = cells[yn]
        if kind in ("pos", "neg"):
            w = "higher" if kind == "pos" else "lower"
            if k == "K2":
                t = ("Exploratory, outcome-informed: in the cold cohort the share of drives outside the feasible allocation interval (beyond file rounding) is %s in the later set (C: %d drives, %d days) than in the earlier alias-only files (B: %d drives, %d days): %s"
                     % (w, ny["n"], ny["nDays"], nx["n"], nx["nDays"], fmt_c(raw)))
                cv = caveats("K2")
                if cv:
                    t += "; " + "; ".join(cv)
                return t + ". A date contrast within one family: date, temperature and trip length move together; not attributed to the channel family and not labelled a batch effect."
            t = ("Exploratory, outcome-informed: in the cold cohort the share of drives outside the feasible allocation interval (beyond file rounding) is %s in the earlier alias-only files (B: %d drives, %d days) than in the earlier primary files (A: %d drives, %d days): %s"
                 % (w, ny["n"], ny["nDays"], nx["n"], nx["nDays"], fmt_c(raw)))
            cv = caveats("K1")
            if cv:
                t += "; " + "; ".join(cv)
            return t + ". The difference is a step at the 2026-11-21 family switch, which coincides with the date, so family and date are not separable."
        what = "earlier alias-only and earlier primary files" if k == "K1" else "later set and the earlier alias-only files"
        if not raw.get("ci95"):
            return "No difference between the %s is established (no interval at this support); not established is not no difference." % what
        return "No difference between the %s is established (%s; smallest separable difference %.3f); not established is not no difference." % (what, fmt_c(raw), raw["mde"])
    s1 = sign_status(contrasts["K1"]["raw"]) if contrasts["K1"]["support"] == "ci" else None
    s2 = sign_status(contrasts["K2"]["raw"]) if contrasts["K2"]["support"] == "ci" else None
    if rule == "1":
        return [one("K2", s2), one("K1", "incl0")]
    if rule == "2":
        return [one("K1", s1), one("K2", "incl0")]
    if rule == "3":
        return [one("K1", s1), one("K2", s2), "Neither is attributed to the channel family."]
    if rule == "4":
        return [one("K1", "incl0"), one("K2", "incl0")]
    if rule == "5":
        k = "K1" if contrasts["K1"]["support"] == "ci" else "K2"
        sg = s1 if k == "K1" else s2
        return [one(k, sg if sg in ("pos", "neg") else "incl0"), "The other contrast is not supported at this support (points only or low-cluster): no sentence."]
    return ["No contrast has interval support in both of its cells (points only or low-cluster): no contrast sentence."]


# ---------------------------------------------------------------- inputs
def family_map():
    m = json.load(open(MAP, encoding="utf-8"))
    fam = {}
    for r in m["perDrive"]:
        k = re.sub(r"\D", "", r["file"])
        fam[k] = "alias-only" if (r.get("hasAlias") and not r.get("hasPrimary")) else ("primary" if r.get("hasPrimary") else "none")
    return fam


def build():
    c = pd.read_csv(G.CLOSURE)
    master = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), low_memory=False, usecols=["file", "I_sample_period_s"])
    seas = pd.read_csv(os.path.join(ROOT, "seasonal_drive_master.csv"), usecols=["file", "thermal_regime", "ambient_start_c"])
    fam = family_map()
    key = c.file.map(G.start_key)
    c["day"] = c.date.astype(str).str[:10]
    c["cohort"] = key.map(dict(zip(seas.file.map(G.start_key), seas.thermal_regime)))
    c["amb"] = key.map(dict(zip(seas.file.map(G.start_key), seas.ambient_start_c)))
    c["cad"] = key.map(dict(zip(master.file.map(G.start_key), master.I_sample_period_s)))
    c["fam"] = key.map(fam)
    b, feas, r = G.feasibility(c.E_gen, c.g2t, c.eng_only, c.dual)
    c["out"] = ~feas
    c["atRes"] = c.out & (np.abs(r) < G.RES_KWH)
    c["out_res"] = c.out & ~c.atRes
    c["abs_wh"] = np.abs(r) * 1000.0
    c["period"] = np.where(key >= G.LATE_KEY_FROM, "LATE", "EARLY")
    c["cls"] = G.classes(c.E_gen, c.g2t, c.eng_only, c.dual)
    # ---- stops
    if (c.fam == "none").any() or c.fam.isna().any():
        raise SystemExit("STOP: closure drives without a fuel-rate channel family: %d" % int(((c.fam == "none") | c.fam.isna()).sum()))
    m928 = json.load(open(M928, encoding="utf-8"))
    PE = c[c.cls == "PE"]
    if int(len(c)) != int(m928["populations"]["P0"]) or int(len(PE)) != int(m928["populations"]["PE"]):
        raise SystemExit("STOP: closure / PE counts differ from the M928 result (%d / %d vs %s / %s): rerun generator_feasibility.py first" % (len(c), len(PE), m928["populations"]["P0"], m928["populations"]["PE"]))
    cold = PE[PE.cohort == "cold"].copy()
    cold["cell"] = np.where(cold.period == "LATE", "C", np.where(cold.fam == "primary", "A", "B"))
    if not (cold[cold.cell == "C"].fam == "alias-only").all():
        raise SystemExit("STOP: a later-set cold drive does not carry the alias-only column")
    return c, PE, cold


def descriptives(df):
    out = {"n": int(len(df)), "nOutsideBeyondResolution": int(df.out_res.sum()), "nOutsideStrict": int(df.out.sum()), "nDays": int(df.day.nunique()),
           "firstDay": None if df.empty else str(df.day.min()), "lastDay": None if df.empty else str(df.day.max()),
           "medianKm": None if df.empty else round(float(df.km.median()), 3), "shareUnder2Km": None if df.empty else round(float((df.km < 2).mean()), 4),
           "medianAmbientStartC": None if df.amb.notna().sum() == 0 else round(float(df.amb.median()), 2), "nAmbientMissing": int(df.amb.isna().sum()),
           "cadenceSampleS": None if df.cad.notna().sum() == 0 else {q: round(float(df.cad.quantile(p)), 3) for q, p in (("q25", .25), ("q50", .5), ("q75", .75))}, "nCadenceMissing": int(df.cad.isna().sum())}
    o = df[df.out_res]
    out["outsideMedianAbsGapWh"] = None if o.empty else round(float(o.abs_wh.median()), 2)
    out["outsideSumAbsGapKWh"] = round(float(o.abs_wh.sum() / 1000), 4)
    return out


def cell_frame(cold, name):
    return cold[cold.cell.isin(list(name))]


def run_contrast(cold, xn, yn, strat=None, w=None, drop_days=()):
    """returns dict for one contrast on frames of the named cells; strat: stratum code column; w: reference weights (None = raw)."""
    X = cell_frame(cold, xn); Y = cell_frame(cold, yn)
    if drop_days:
        X = X[~X.day.isin(drop_days)]; Y = Y[~Y.day.isin(drop_days)]
    if strat is not None:
        X = X[X[strat] >= 0]; Y = Y[Y[strat] >= 0]
        nx = np.bincount(X[strat].astype(int), minlength=len(w)); ny = np.bincount(Y[strat].astype(int), minlength=len(w))
        if (nx < MIN_STRATUM).any() or (ny < MIN_STRATUM).any():
            return {"estimable": False, "reason": "a stratum holds fewer than %d drives in a cell compared (cell %s per stratum %s, cell %s %s): not estimable at this support" % (MIN_STRATUM, xn, nx.tolist(), yn, ny.tolist())}
    ww = np.ones(1) if w is None else np.asarray(w, float)
    Kx, Nx = day_arrays(X, "out_res", strat); Ky, Ny = day_arrays(Y, "out_res", strat)
    if strat is not None and (Kx.shape[1] != len(ww) or Ky.shape[1] != len(ww)):
        return {"estimable": False, "reason": "a stratum is empty in a cell: not estimable at this support"}
    res = contrast(Kx, Nx, Ky, Ny, ww)
    res.update(estimable=True, nX=int(len(X)), nY=int(len(Y)), daysX=int(X.day.nunique()), daysY=int(Y.day.nunique()),
               shareX=round(std_share(Kx, Nx, ww), 5), shareY=round(std_share(Ky, Ny, ww), 5))
    return res


def analyse(cold):
    cells = {}
    for nm in ("A", "B", "C", "AB"):
        df = cell_frame(cold, nm)
        sh = G.share(df, "out_res")
        sh["descriptives"] = descriptives(df)
        cells[nm] = sh
    # ---- fixed covariate cuts and reference mixes on the pooled cold PE (fixed once)
    strata = {}
    cold = cold.copy()
    cold["s_len"] = np.where(cold.km < 2, 0, 1)
    med_amb = float(cold.amb.median()); med_cad = float(cold.cad.median())
    cold["s_amb"] = np.where(cold.amb.isna(), -1, np.where(cold.amb <= med_amb, 0, 1))
    cold["s_cad"] = np.where(cold.cad.isna(), -1, np.where(cold.cad <= med_cad, 0, 1))
    for nm, col, label in (("tripLength", "s_len", "under 2 km, 2 km and longer"), ("startAmbient", "s_amb", "at or below the pooled cold-PE median start ambient (%.2f C), above" % med_amb), ("loggerCadence", "s_cad", "at or below the pooled cold-PE median I_sample_period_s (%.3f s), above" % med_cad)):
        ok = cold[cold[col] >= 0]
        mix = np.bincount(ok[col].astype(int), minlength=2) / max(len(ok), 1)
        strata[nm] = {"col": col, "label": label, "referenceMix": [round(float(x), 5) for x in mix], "nUsed": int(len(ok)), "nMissingExcluded": int(len(cold) - len(ok))}
    contrasts = {}
    for k, (xn, yn, lab) in CONTRASTS.items():
        item = {"label": lab, "x": xn, "y": yn, "raw": run_contrast(cold, xn, yn)}
        item["standardised"] = {nm: run_contrast(cold, xn, yn, s["col"], np.array(s["referenceMix"])) for nm, s in strata.items()}
        contrasts[k] = item
    shared = sorted(set(cell_frame(cold, "B").day) & set(cell_frame(cold, "C").day))
    contrasts["K2"]["dropSharedDay"] = {"days": shared, "result": run_contrast(cold, "B", "C", drop_days=tuple(shared))}
    # ---- support and verdict
    def sup(nm):
        return {"ci": "ci", "low-cluster CI": "low-cluster"}.get(cells[nm]["support"], "points")
    def csup(k):
        xn, yn = CONTRASTS[k][0], CONTRASTS[k][1]
        a, b = sup(xn), sup(yn)
        return "ci" if a == b == "ci" else ("points" if "points" in (a, b) else "low-cluster")
    for k in contrasts:
        contrasts[k]["support"] = csup(k)
        if contrasts[k]["support"] != "ci" and contrasts[k]["raw"].get("ci95") is not None:
            contrasts[k]["raw"]["intervalNote"] = "the interval is shown for completeness but the support rule is not met: no verdict sentence"
    rule, parts = verdict(contrasts["K1"]["raw"], contrasts["K2"]["raw"], contrasts["K1"]["support"], contrasts["K2"]["support"])
    notes = []
    for k in ("K1", "K2"):
        sg = sign_status(contrasts[k]["raw"]) if contrasts[k]["support"] == "ci" else None
        if sg in ("pos", "neg"):
            for nm, r in contrasts[k]["standardised"].items():
                if r.get("estimable") and sign_status(r) == "incl0":
                    notes.append("%s: not robust to the %s adjustment (the standardised interval includes 0)" % (k, nm))
            dsd = contrasts[k].get("dropSharedDay")
            if k == "K2" and dsd and dsd["result"].get("estimable") and sign_status(dsd["result"]) == "incl0":
                notes.append("K2: not robust to dropping the shared day")
    mde = {k: contrasts[k]["raw"].get("mde") for k in ("K1", "K2")}
    verdict_block = {"rule": rule, "label": "Exploratory and outcome-informed: the cells were fixed after the per-cell outside counts were seen.", "sentences": compose(rule, contrasts, cells), "ladderParts": parts, "robustnessNotes": notes, "minimumDetectableDifference": mde,
                     "mdeDefinition": "2.8 x bootstrap standard error (normal approximation, 80 % power, two-sided 5 %)", "notEstablishedIsNotNoDifference": True}
    return cells, strata, contrasts, verdict_block


def main():
    c, PE, cold = build()
    cells, strata, contrasts, vb = analyse(cold)
    part = {"nColdPE": int(len(cold)), "nA": int((cold.cell == "A").sum()), "nB": int((cold.cell == "B").sum()), "nC": int((cold.cell == "C").sum())}
    if part["nA"] + part["nB"] + part["nC"] != part["nColdPE"]:
        raise SystemExit("STOP: cells A, B and C do not partition the cold PE drives")
    res = {"milestone": "M936", "spec": "analyses/M936_spec.md Rev 2", "masterMd5": hashlib.md5(open(os.path.join(ROOT, "drive_master.csv"), "rb").read()).hexdigest(),
           "closureSha256": hashlib.sha256(open(G.CLOSURE, "rb").read()).hexdigest(), "channelMapSha256": hashlib.sha256(open(MAP, "rb").read()).hexdigest(),
           "m928ResultSha256": hashlib.sha256(open(M928, "rb").read()).hexdigest(), "extractorSourceHash": hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest()[:16],
           "partition": part, "cellLabels": CELL_LABEL, "cells": cells, "strata": {k: {a: b for a, b in v.items() if a != "col"} for k, v in strata.items()}, "contrasts": contrasts, "verdict": vb,
           "method": {"cellShare": "share of cold PE drives outside the feasible interval beyond the file's rounding (M928 out_res); day-clustered percentile bootstrap, seed 42, 4000 draws, support: interval needs at least 7 days and at least 10 drives (low-cluster 5 to 6 days)",
                      "contrast": "share in the later-named cell minus the earlier-named cell; days resampled within each cell separately, one numpy default_rng(42) stream (cell x draws first, then cell y); the percentile interval over the finite draws; smallest difference the design could separate = 2.8 x SE of the draws",
                      "standardised": "one-way post-stratification to the pooled cold-PE stratum mix (fixed once); days resampled within cell and the stratum shares reweighted per draw; estimable only if every stratum holds at least %d drives in both cells; drives with a missing covariate excluded from that sensitivity only" % MIN_STRATUM,
                      "multiplicity": "unadjusted 95 % intervals over three contrasts"},
           "limits": ["the fuel-rate channel family changes with the date (alias-only files run continuously from 2026-11-21), so family and date are not separable by this comparison",
                      "the cells are post hoc and outcome-informed; cold support is %d to %d days per cell" % (min(cells[n]["nDays"] for n in ("A", "B", "C")), max(cells[n]["nDays"] for n in ("A", "B", "C"))),
                      "unadjusted 95 % intervals over three contrasts; the interval bound nearest 0 of a contrast moves with the bootstrap stream (an independent reproduction gave a different value of the same sign)",
                      "E_gen is reconstructed from the app-calculated fuel rate", "descriptive: not a cause, not labelled a batch effect and not an article figure"]}
    json.dump(res, open(OUT, "w", encoding="utf-8"), indent=1, default=float)
    print(json.dumps({"out": os.path.relpath(OUT, ROOT), "partition": part, "cells": {k: {a: v[a] for a in ("n", "nOutside", "nDays", "share", "support", "ci95")} for k, v in cells.items()},
                      "K": {k: {"est": v["raw"].get("est"), "ci95": v["raw"].get("ci95"), "support": v["support"], "mde": v["raw"].get("mde")} for k, v in contrasts.items()}, "verdict": vb["sentences"], "rule": vb["rule"]}, default=float))
    if "--splice" in sys.argv:
        splice(res)


def block_from(res):
    return {"_provenance": "GENERATED by tools/cold_channel_family.py (M936, spec analyses/M936_spec.md Rev 2). Do not hand-edit.", "schemaVersion": 1,
            "basis": "cold-cohort PE drives of the generator-feasibility companion (M928) in three post hoc cells by fuel-rate channel family and period; exploratory and outcome-informed; payload and registered result only (not rendered)",
            "inputs": {"driveMasterMd5": res["masterMd5"], "closureFileSha256": res["closureSha256"], "channelMapSha256": res["channelMapSha256"], "m928ResultSha256": res["m928ResultSha256"]},
            **{k: res[k] for k in ("partition", "cellLabels", "cells", "strata", "contrasts", "verdict", "method", "limits", "extractorSourceHash")},
            "caption": "Cold cohort only; cells are post hoc (earlier files with the primary fuel-rate column, earlier files with the alias-only column, the later set). The fuel-rate channel family is a property of the logger PID set; it moves with the date, so it cannot be separated from the date, temperature and trip length by this comparison. E_gen is reconstructed from the app-calculated fuel rate. Unadjusted 95 % intervals over three contrasts. Descriptive, not a batch effect and not a cause."}


def splice(res):
    import copy, datetime
    block = json.loads(json.dumps(block_from(res), default=float))
    A2 = json.load(open(ARR, encoding="utf-8"))
    before = {k: json.dumps(v, sort_keys=True) for k, v in A2.items() if k not in (KEY, "_artifactStamps")}
    stamps_before = {k: json.dumps(v, sort_keys=True) for k, v in A2["_artifactStamps"].items() if k != KEY}
    A2[KEY] = block
    st = copy.deepcopy(A2["_artifactStamps"]["fuelContract"])
    st.update(corpusHash=block["inputs"]["driveMasterMd5"], generatedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(), computationStatus="computed",
              computationStatusNote="M936: computed by tools/cold_channel_family.py from the M928 closure per-drive file, the M908 fuel channel map and the seasonal master; additive, no published value recomputed; not M299-reproducible.", upstreamHashes=dict(block["inputs"]))
    st.pop("carriedForward", None)
    st["includedInReleaseAt"] = st["computedAt"] = st["generatedAt"]
    A2["_artifactStamps"][KEY] = st
    assert before == {k: json.dumps(v, sort_keys=True) for k, v in A2.items() if k not in (KEY, "_artifactStamps")}
    assert stamps_before == {k: json.dumps(v, sort_keys=True) for k, v in A2["_artifactStamps"].items() if k != KEY}
    with open(ARR, "w", encoding="utf-8", newline="\n") as f:
        json.dump(A2, f, ensure_ascii=False, indent=1)
    print(json.dumps({KEY: "written"}))


if __name__ == "__main__":
    main()
