#!/usr/bin/env python3
"""M833 (spec analyses/M833_spec.md): script-written window sensitivities of the powerFade cadence-covariate readings.
Sensitivity W: pack-temperature subset (T_pack_mean_avg >= 18 C). Sensitivity L: leave-last-N-days. Estimator = M723 (tools/powerfade_covariates.fit_spec, three_state).
Writes the additive payload block powerFadeWindowSensitivity + stamp into summary_arrays.json (ingestion stage powerfade_window_sensitivity).
Usage: python tools/powerfade_window_sens.py [--nb 4000] [--dry-run] [--out PATH]"""
import copy, datetime, hashlib, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np
import pandas as pd
import powerfade_covariates as PC

SPEC = "analyses/M833_spec.md"
SPECS = ["E0", "A0", "A1", "A3", "A4", "A5"]
T_MIN_C = 18.0
LEAVE_N = [0, 1, 2, 3, 4, 5, 7, 9, 10, 12, 15, 20]
HEADLINE_N = [10, 12, 15, 20]
MIN_N, MIN_DAYS = 100, 30
W_DESCRIPTIVE = [12.0, 15.0, 20.0]
SEEDS = [PC.SEED_READING] + PC.SEEDS_EXTRA
TREF = "T_pack_mean_avg"
BLOCK = "powerFadeWindowSensitivity"


def common_set(dm, prod, alt):
    """The M723 common set (same construction as powerfade_covariates.compute_block), with the registered month scale."""
    import powerfade_equivalence as PE
    import compute_drive_summary_v6 as D
    dens = {r["file"]: (float(r["eff_dt_s"]) if pd.notna(r["eff_dt_s"]) else np.nan, float(r["coverage_frac"]) if pd.notna(r["coverage_frac"]) else np.nan) for r in prod.to_dict("records")}
    cc, _ = PE.s1_rows(dm, dens)
    a = {r["file"]: r for r in alt.to_dict("records")}
    for col, key in (("_nI", "n_I"), ("_dur", "duration_s")):
        cc[col] = cc["file"].map(lambda f, k=key: float(a[f][k]) if f in a and pd.notna(a[f][k]) else np.nan).astype(float)
    per = cc["I_sample_period_s"] if "I_sample_period_s" in cc.columns else pd.Series(np.nan, index=cc.index)
    cc["_fast"] = np.where(per.notna(), (per < D.POWERFADE_FAST_S).astype(float), np.nan)
    dt0 = pd.to_datetime(cc["date"]).min()
    cc = cc.assign(_t=((pd.to_datetime(cc["date"]) - dt0).dt.days / PC.MONTH_DAYS).values)
    fin = lambda c: np.isfinite(cc[c].values.astype(float))
    ok = fin("_de") & fin("_dc") & fin("_nI") & fin("_dur") & (cc["_dur"].values > 0) & fin("_fast")
    return cc[ok].reset_index(drop=True)


def excl(c):
    """Registered three-state reading: only excludesZero excludes zero (M833 spec section 5)."""
    return bool(c.get("estimable") and c["reading"] == "excludesZero")


def cell(sid, df, nb, keep_seeds=False):
    """One specification on one subset; notEstimable below the support floor."""
    nd = int(df["date"].nunique())
    if len(df) < MIN_N or nd < MIN_DAYS:
        return {"estimable": False, "n": int(len(df)), "nDays": nd}
    r = PC.fit_spec(sid, df, df["_t"].values, SEEDS, nb)
    lo, hi = r["ci95"]
    st, band = PC.three_state(lo, hi, r["lowerEndpointRange"], r["upperEndpointRange"])
    t = df["_t"].values.astype(float)
    out = {"estimable": True, "n": r["nDrives"], "nDays": r["nDays"], "slope": round(r["slope"], 4), "ci95": [round(lo, 4), round(hi, 4)],
           "plainReading": "excludesZero" if (lo > 0.0 or hi < 0.0) else "includesZero", "reading": st, "seedNoiseBand": band,
           "monthsSpan": round(float(t.max() - t.min()), 3), "corrMonthsT": round(float(np.corrcoef(t, df[TREF].values.astype(float))[0, 1]), 3),
           "vifMonths": r["collinearity"]["vif"].get("months")}
    if keep_seeds:
        out["lowerEndpointBySeed"], out["upperEndpointBySeed"] = r["lowerEndpointBySeed"], r["upperEndpointBySeed"]
    return out


def cells(df, nb, keep_seeds=False):
    return {s: cell(s, df, nb, keep_seeds) for s in SPECS}


def n_excl(c):
    return int(sum(excl(v) for v in c.values()))


def leave_last(com, n):
    days = sorted(com["date"].unique())
    if n == 0:
        return com
    if n >= len(days):
        return com.iloc[0:0]
    keep = set(days[:len(days) - n])
    return com[com["date"].isin(keep)]


TAIL = " Estimated resistance-proxy trend, model-derived; an interval that includes zero means the trend is not established, not that there is no degradation; not a fade or degradation rate."


def w_sentence(kF, kW, nW):
    """Complete W ladder (spec section 5): exactly one id per input."""
    base = "In the pack-temperature subset (T_pack_mean_avg at or above %g C)" % T_MIN_C
    if nW == 0:
        return "Wn", base + " no specification is estimable at the support floor." + TAIL
    if nW < len(SPECS):
        return "Wp", base + " only %d of %d specifications are estimable at the support floor; %d of them exclude zero; no verdict." % (nW, len(SPECS), kW) + TAIL
    if kF == 0:
        return "WF0", "The full-window readings do not exclude zero; " + base.replace("In the", "in the") + " %d of %d specifications exclude zero (descriptive)." % (kW, len(SPECS)) + TAIL
    if kW == 0:
        return "W0", base + " the interval of every specification includes zero or lies within seed noise of zero; the exclusion of zero of the full window is not reproduced there (fewer days, wider interval; trend not established)." + TAIL
    if kW < len(SPECS):
        return "W1", base + " %d of %d specifications exclude zero." % (kW, len(SPECS)) + TAIL
    return "W2", base + " every specification excludes zero; the full-window reading is reproduced in the pack-temperature subset." + TAIL


def l_sentence(kF, n_differ, n_cells, n_not_est, k_head_excl):
    """Complete L ladder (spec section 5): exactly one id per input."""
    shifts = "%s and %s" % (", ".join(str(n) for n in HEADLINE_N[:-1]), HEADLINE_N[-1])
    if kF == 0:
        return "LF0", "The full-window readings do not exclude zero; shifts of %s days are descriptive (%d of %d cells exclude zero)." % (shifts, k_head_excl, n_cells) + TAIL
    if n_not_est:
        return "Ln", "At the tested shifts of %s days %d of %d cells are not estimable at the support floor; no verdict." % (shifts, n_not_est, n_cells) + TAIL
    if n_differ == 0:
        return "L0", "At the tested shifts of %s days the reading of no specification changes." % shifts + TAIL
    return "L1", "At the tested shifts of %s days the reading changes in %d of %d cells; removing days also lowers power." % (shifts, n_differ, n_cells) + TAIL


def check_fidelity(full, published):
    """N = 0 must be the published M723 common-set reading: slope, interval, nine-seed endpoints and reading of each specification."""
    for sid in SPECS:
        p, f = published["specs"][sid], full[sid]
        ok = (abs(f["slope"] - p["slope"]) <= 1e-4 and f["ci95"] == [round(x, 4) for x in p["ci95"]] and f["reading"] == p["reading"]
              and f["lowerEndpointBySeed"] == p["lowerEndpointBySeed"] and f["upperEndpointBySeed"] == p["upperEndpointBySeed"])
        if not ok:
            raise SystemExit("STOP: fidelity, N = 0 of %s differs from the published M723 common-set reading" % sid)


def compute_block(dm, prod, alt, nb, published=None):
    com = common_set(dm, prod, alt)
    spec_sha = hashlib.sha256(open(os.path.join(ROOT, SPEC), "rb").read()).hexdigest()
    full = cells(com, nb, keep_seeds=True)
    if published is not None:
        check_fidelity(full, published)
    kF = n_excl(full)
    T = com[TREF].values.astype(float)
    W = cells(com[T >= T_MIN_C], nb)
    warm = com[T >= T_MIN_C]
    desc = {}
    for thr in W_DESCRIPTIVE:
        sub = com[T >= thr]
        c = cells(sub, nb)
        desc[str(thr)] = {"n": int(len(sub)), "nDays": int(sub["date"].nunique()), "nExcludeZero": n_excl(c), "specs": c}
    L = {}
    for n in LEAVE_N:
        sub = leave_last(com, n)
        c = full if n == 0 else cells(sub, nb)
        L[str(n)] = {"lastDay": str(sub["date"].max()) if len(sub) else None, "n": int(len(sub)), "nDays": int(sub["date"].nunique()), "nExcludeZero": n_excl(c),
                     "specs": {k: {kk: vv for kk, vv in v.items() if not kk.endswith("BySeed")} for k, v in c.items()}}
    nW = sum(v["estimable"] for v in W.values())
    wid, wsent = w_sentence(kF, n_excl(W), nW)
    head = [(str(n), s) for n in HEADLINE_N for s in SPECS]
    n_not_est = sum(not L[n]["specs"][s]["estimable"] for n, s in head)
    differ = [(n, s) for n, s in head if L[n]["specs"][s]["estimable"] and excl(L[n]["specs"][s]) != excl(full[s])]
    k_head = sum(excl(L[n]["specs"][s]) for n, s in head)
    lid, lsent = l_sentence(kF, len(differ), len(head), n_not_est, k_head)
    ratio = {s: (round(W[s]["slope"] / full[s]["slope"], 3) if W[s]["estimable"] and abs(full[s]["slope"]) > full[s]["seedNoiseBand"] else None) for s in SPECS}
    fullpub = {k: {kk: vv for kk, vv in v.items()} for k, v in full.items()}
    return {"method": "M833", "spec": SPEC, "specSha256": spec_sha, "scriptSha256": hashlib.sha256(open(__file__, "rb").read()).hexdigest(),
            "masterMd5": hashlib.md5(open(os.path.join(ROOT, "drive_master.csv"), "rb").read()).hexdigest(),
            "label": "window sensitivities of the six cadence-covariate readings of the resistance-proxy months coefficient (powerFade S1 design); estimated proxy trend, model-derived, a sensitivity beside the published reading, not a fade or degradation rate",
            "seedForReading": PC.SEED_READING, "seeds": SEEDS, "drawsPerSeed": int(nb), "monthDays": PC.MONTH_DAYS, "supportFloor": {"nDrives": MIN_N, "nDays": MIN_DAYS},
            "readingRule": "an interval excludes zero iff its three-state reading is excludesZero; the plain percentile reading is descriptive",
            "commonSet": {"nDrives": int(len(com)), "nDays": int(com["date"].nunique()), "firstDate": str(com["date"].min()), "lastDate": str(com["date"].max())},
            "fullWindow": {"nExcludeZero": kF, "specs": fullpub},
            "packTemperatureSubset": {"minPackTempC": T_MIN_C, "n": int(len(warm)), "nDays": int(warm["date"].nunique()), "specs": W, "nExcludeZero": n_excl(W), "slopeRatioToFullWindow": ratio,
                                      "ladderId": wid, "sentence": wsent, "descriptiveThresholdsC": desc},
            "leaveLastDays": {"grid": LEAVE_N, "headline": HEADLINE_N, "cells": L, "nHeadlineCellsDiffering": len(differ), "nHeadlineCellsNotEstimable": int(n_not_est), "nHeadlineCells": len(head),
                              "ladderId": lid, "sentence": lsent},
            "escalation": {"packTemperatureSubsetReproducesFullWindow": wid == "W2", "rule": "M833 spec section 6: W2, a change of ladder id between ingestions (delta_report flag) or a failed N = 0 fidelity check"},
            "limits": "pack temperature and calendar time are correlated, so the subset and the leave-last cells cannot separate cold drives from late drives; removing days also lowers power; nested correlated descriptive intervals, no multiplicity adjustment"}


ACK = "analyses/M833_ladder_ack.json"


def apply_ack(blk, old):
    """Spec section 6(b): a ladder id that differs from the Director-acknowledged one is not displayed; the last acknowledged sentence stays (pending) until the ack file records the new id."""
    comp = {"W": {"id": blk["packTemperatureSubset"]["ladderId"], "sentence": blk["packTemperatureSubset"]["sentence"]},
            "L": {"id": blk["leaveLastDays"]["ladderId"], "sentence": blk["leaveLastDays"]["sentence"]}}
    ack = json.load(open(os.path.join(ROOT, ACK), encoding="utf-8")) if os.path.exists(os.path.join(ROOT, ACK)) else None
    prev = (old or {}).get("displayed", {}) if isinstance(old, dict) else {}
    disp, pending = {}, []
    for k in ("W", "L"):
        if ack is None or ack.get(k) == comp[k]["id"]:
            disp[k] = dict(comp[k], pending=False)
        elif prev.get(k, {}).get("id") == ack.get(k):
            disp[k] = dict(prev[k], pending=True)
            pending.append(k)
        else:
            disp[k] = {"id": ack.get(k), "sentence": None, "pending": True}
            pending.append(k)
    blk["computed"] = comp
    blk["displayed"] = disp
    blk["ladderAck"] = {"file": ACK, "present": ack is not None, "pending": pending}
    return blk


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    os.chdir(ROOT)
    nb = int(argv[argv.index("--nb") + 1]) if "--nb" in argv else PC.N_BOOT
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    raw = open("summary_arrays.json", "r", encoding="utf-8", newline="").read()
    A = json.loads(raw)
    prod, alt = PC._read(PC.SIDECAR_PROD), PC._read(PC.SIDECAR_ALT)
    published = A["powerFade"]["cadenceCovariates"]["specificationSensitivity"]
    blk = PC._clean(compute_block(dm, prod, alt, nb, published if nb == PC.N_BOOT else None))
    if "--out" in argv:
        with open(argv[argv.index("--out") + 1], "w", encoding="utf-8", newline="\n") as f:
            json.dump(blk, f, indent=1)
    blk = PC._clean(apply_ack(blk, A.get(BLOCK)))
    old = (A.get("_artifactStamps") or {}).get(BLOCK)
    md5 = blk["masterMd5"]
    coherent = old and old.get("includedInReleaseAt") == old.get("computedAt") == old.get("generatedAt")
    print(json.dumps({"pending": blk["ladderAck"]["pending"], "W": blk["packTemperatureSubset"]["ladderId"], "L": blk["leaveLastDays"]["ladderId"], "nExclFull": blk["fullWindow"]["nExcludeZero"], "nExclW": blk["packTemperatureSubset"]["nExcludeZero"]}))
    if "--dry-run" in argv:
        return 0
    if A.get(BLOCK) == blk and coherent and old.get("corpusHash") == md5:
        print(json.dumps({"changed": False}))
        return 0
    A[BLOCK] = blk
    import stamp_common as _sc
    st = copy.deepcopy(A["_artifactStamps"]["powerFadeEquivalence"])
    st.update(corpusHash=md5, generatedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(), computationStatus="computed",
              computationStatusNote="M833: derived by tools/powerfade_window_sens.py from drive_master.csv and the tracked powerfade density sidecars (spec analyses/M833_spec.md)",
              upstreamHashes={"driveMasterMd5": md5, "powerfadeDensityCsvSha256": hashlib.sha256(open(PC.SIDECAR_PROD, "rb").read()).hexdigest(), "powerfadeDensityAltCsvSha256": hashlib.sha256(open(PC.SIDECAR_ALT, "rb").read()).hexdigest()})
    st.pop("carriedForward", None)
    st["includedInReleaseAt"] = st["computedAt"] = st["generatedAt"]
    A.setdefault("_artifactStamps", {})[BLOCK] = _sc.carry_declared(old, st)
    with open("summary_arrays.json", "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(A, ensure_ascii=False, indent=1) + ("\n" if raw.endswith("\n") else ""))
    print(json.dumps({"changed": True}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
