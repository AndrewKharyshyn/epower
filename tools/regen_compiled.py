#!/usr/bin/env python3
"""M856 (spec analyses/M856_spec.md Rev 3, section 5): the compiled (both-cadence) column of regenDisplayV2, payload block `regenDisplayV2Compiled`.
Per cohort (all, warm, shoulder, cold), view (temperature, speed, zones10) and SOC selection the native v2 apparent battery-side KE recovery of the UNION of the fast-polled and slow-polled populations
(one regen_v2_agg.Cohort over cohort & (fast | slow); calendar day = ONE cluster, seed 42, 4000 draws), the SOC-standardised bar with the one fixed reference mix, mix proportions, the contributing-strata brackets,
flags F1 F2 F5 F6 F7, the cadence-weighted and canonical-clean sensitivities and the hard gates (reproduction of the strata, reconciliation, mixture identity, one-cluster rule, reference mix sha256).
Reads the per-drive cache only (regen_cache/); does not edit tools/regen_display.py. Refuses to run unless CHANGELOG.md carries 'M856 spec sha256 <hash>'.
Usage: python tools/regen_compiled.py --out analyses/M856_result_regen.json   (build only)  |  --splice  (build + additive write of /regenDisplayV2Compiled and its stamp)
Language: apparent KE recovery (assumed mass); a mixture of two logger cadences, not a correction; never 'pooled'."""
import copy, hashlib, json, os, sys

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
for p_ in (ROOT, os.path.join(ROOT, "tools")):
    if p_ not in sys.path:
        sys.path.insert(0, p_)

SPEC = "analyses/M856_spec.md"
F7_PP = 40.0                      # spec 9.2 F7: convention, never tuned
F1_MIN_PP = 1.0                   # spec 9.2 F1
SHARE_LO, SHARE_HI = 10.0, 90.0   # spec 5 F2 criterion (ii), percent
RULING = "analyses/M856_director_F2.json"


# ------------------------------------------------------------------------------------------------ pure helpers (unit-tested)
def eff_of(c, k):
    return None if k <= 0 else 100.0 * c / k


def envelope_position(x, a, b):
    """(compiled - min) / (max - min); None when either group value is missing or max == min. Payload only."""
    if x is None or a is None or b is None or max(a, b) == min(a, b):
        return None
    return round((x - min(a, b)) / (max(a, b) - min(a, b)), 4)


def in_envelope(x, a, b, tol=1e-9):
    """Mixture identity (spec 4.4): a ratio of sums over the union lies in [min, max] of the two group ratios; with one group missing it equals the other."""
    vals = [v for v in (a, b) if v is not None]
    if x is None:
        return not vals
    if not vals:
        return False
    return min(vals) - tol <= x <= max(vals) + tol


def ke_share(fast_ke, slow_ke):
    t = fast_ke + slow_ke
    return None if t <= 0 else 100.0 * fast_ke / t


def f7_flag(shares, threshold=F7_PP):
    """mixVariesAcrossBins: max - min of the fast-polled KE share (percent) over the displayed cells of one view exceeds the threshold (strictly)."""
    s = [x for x in shares if x is not None]
    return bool(len(s) >= 2 and (max(s) - min(s)) > threshold)


def f1_bar(comp, strata_bars):
    """F1 standardizedOutsideEnvelope for one bar. comp = compiled standardized value; strata_bars = [(value, bNat or None)] of the stratum bars that exist.
    Returns None (not evaluable) when fewer than two stratum bars exist, else True / False: outside the envelope of the two by more than max(1.0 pp, bNat_fast + bNat_slow)."""
    ok = [(v, b) for v, b in strata_bars if v is not None]
    if comp is None or len(ok) < 2:
        return None
    lo, hi = min(v for v, _ in ok), max(v for v, _ in ok)
    tol = max(F1_MIN_PP, sum((b or 0.0) for _, b in ok))
    return bool(comp < lo - tol or comp > hi + tol)


def f2_flag(u_status, f_status, s_status):
    """supportedOnlyCompiled: supported in the compiled column while neither stratum alone meets the support floor (status supported)."""
    return bool(u_status == "supported" and f_status != "supported" and s_status != "supported")


def f2_criteria(f_status, s_status, ke_share_pct, f5, f6, cohort):
    """Spec section 5 criteria (i)-(iv); all must hold for a cell to be ELIGIBLE to be shown after the Director ruling."""
    c1 = f_status == "thin" and s_status == "thin"
    c2 = ke_share_pct is not None and SHARE_LO <= ke_share_pct <= SHARE_HI
    c3 = not f5 and not f6
    c4 = cohort != "cold"
    return {"bothThin": bool(c1), "keShareIn10to90": bool(c2), "noF5F6": bool(c3), "notCold": bool(c4), "eligible": bool(c1 and c2 and c3 and c4)}


def cw_point(w, r_fast, r_slow):
    return w * r_fast + (1.0 - w) * r_slow


def pct_interval(draws):
    fin = np.isfinite(draws)
    if not fin.any() or 1.0 - fin.mean() > 0.025:
        return None
    return [round(float(np.percentile(draws[fin], 2.5)), 2), round(float(np.percentile(draws[fin], 97.5)), 2)]


# ------------------------------------------------------------------------------------------------ frozen spec check
def spec_sha():
    return hashlib.sha256(open(SPEC, "rb").read()).hexdigest()


def _cl_all():
    """M942: the whole change log (recent file plus the history parts) through tools/changelog_io.py."""
    import changelog_io
    return changelog_io.read_all()


def frozen_ok():
    return ("M856 spec sha256 " + spec_sha()) in _cl_all()


def sha_file(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


# ------------------------------------------------------------------------------------------------ build
def _slim(c):
    if not c:
        return {"n": 0, "drives": 0, "days": 0, "status": "empty"}
    return {k: c[k] for k in ("n", "drives", "days", "eff", "ci95", "status", "ciSuppressed") if k in c}


def regime_crosstab(dm):
    """Disclosure (audit 1, Director reconcile-first ruling): the two pre-registered cadence-regime definitions side by side. Master: ev_rpm_dt_med_s < 1.0 s fast, >= 1.0 s slow, undefined otherwise (regen, all drives);
    cadence_regime.csv: regime fast / slow / other (packets and window, canonical-clean drives only use it). Drives and distinct calendar days per cell, all drives of the master."""
    import pandas as pd
    cr = pd.read_csv("cadence_regime.csv")[["file", "regime"]]
    m = dict(zip(cr.file, cr.regime))
    ev = dm["ev_rpm_dt_med_s"].values
    master = np.where(np.isfinite(ev), np.where(ev < 1.0, "fast", "slow"), "undefined")
    csvr = np.array([m.get(f) if m.get(f) in ("fast", "slow") else "unknown" for f in dm["file"]])
    day = dm["date"].astype(str).str[:10].values
    cells = {}
    for a in ("fast", "slow", "undefined"):
        for b in ("fast", "slow", "unknown"):
            k = (master == a) & (csvr == b)
            cells["master %s / cadence_regime %s" % (a, b)] = {"drives": int(k.sum()), "days": int(len(set(day[k])))}
    return {"definitions": {"master": "ev_rpm_dt_med_s < 1.0 s fast, >= 1.0 s slow, undefined = neither (regen, all drives, no ens mask)", "cadenceRegime": "cadence_regime.csv regime (packets and window, canonical-clean drives)"},
            "cells": cells, "note": "the two definitions are fixed by the spec per block (section 2) and are not reconciled by moving either; differences in group sizes between the regen and the packets / window compiled blocks follow from them"}


def build(arrays=None, workers=5):
    import regen_v2 as R
    import regen_v2_agg as G
    import regen_v2_cache as K
    import regen_display as RD
    import regen_std as RS
    import eligibility as EL
    dm, reg = G.load_master()
    files = list(dm["file"])
    A = arrays if arrays is not None else json.load(open("summary_arrays.json", encoding="utf-8"))
    P = A["regenDisplayV2"]
    i_off = float(A["offsetUncertainty"]["pointEstimateA"])
    K.ensure(files, i_off, variant="base", workers=workers)
    T, _hdrs = K.load(files, "base")
    hold = G.protocol_hold()
    held = (dm["date"].astype(str).str[:10] >= hold).values if hold else np.zeros(len(dm), bool)
    ev = dm["ev_rpm_dt_med_s"].values
    sm = RD.stratum_masks(ev, held)
    clean = EL.keep_mask(dm).values
    masks = {"all": np.ones(len(dm), bool), "warm": reg.values == "warm", "shoulder": reg.values == "shoulder", "cold": reg.values == "cold"}
    # reference mix (gate 5): same construction as regen_display.build
    co_ref = G.Cohort(T, dm, masks["all"], "all")
    labels_t, Jt = RS.joint(co_ref, "temperature", RS.soc_strata(co_ref))
    w, _ke_ref = RS.reference_weights(Jt, list(range(len(labels_t))))
    wsha = hashlib.sha256(json.dumps({k: round(v, 5) for k, v in w.items()}, sort_keys=True).encode()).hexdigest()
    gates = {"tolerance": 1e-9, "referenceMixSha256Equal": bool(wsha == P["referenceMix"]["sha256"]), "reproduction": {"cellsCompared": 0, "cellMismatches": 0, "standardizedCompared": 0, "standardizedMismatches": 0, "examples": []},
             "reconciliation": {"maxAbsKe": 0.0, "maxAbsCharge": 0.0, "maxAbsStrictN": 0.0}, "mixtureIdentity": {"cellsChecked": 0, "breaches": 0, "examples": []}, "oneClusterRule": {"checked": 0, "breaches": 0}}
    out_c = {}
    held_cells, flag_counts = [], {"F1": 0, "F1NotEvaluable": 0, "F2": 0, "F3": 0, "F5": 0, "F6": 0, "F7": 0}
    import m856_o7 as O7
    ruling, shown_ok, ruling_sha = O7.load_ruling(RULING)
    acks_, acks_sha = O7.load_acks()
    prev_h = O7.prev_entries(A, "regenDisplayV2Compiled")
    SELS, VIEWS = RD.SELS, RD.VIEWS
    for c, cm in masks.items():
        if cm.sum() == 0:
            continue
        mf, ms_ = cm & sm["fast"], cm & sm["slow"]
        mu = mf | ms_
        co_u = G.Cohort(T, dm, mu, c + "-compiled")
        if len(co_u.drive) == 0:
            out_c[c] = {"status": "empty"}
            continue
        co_f = G.Cohort(T, dm, mf, c + "-fast")
        co_s = G.Cohort(T, dm, ms_, c + "-slow")
        co_fu = G.Cohort(T, dm, mf, c + "-fast-u", days=list(co_u.days))
        co_su = G.Cohort(T, dm, ms_, c + "-slow-u", days=list(co_u.days))
        co_ec = G.Cohort(T, dm, mu & clean, c + "-compiled-ensclean")
        days_u = list(co_u.days)
        # gate 4: one cluster per distinct union day; one shared resample matrix for the union and the union-day strata
        d_f = set(co_f.days); d_s = set(co_s.days)
        gates["oneClusterRule"]["checked"] += 1
        if not (co_u.D == len(set(days_u)) and set(days_u) == (d_f | d_s) and (len(co_fu.drive) == 0 or np.array_equal(co_u.counts, co_fu.counts)) and (len(co_su.drive) == 0 or np.array_equal(co_u.counts, co_su.counts))):
            gates["oneClusterRule"]["breaches"] += 1
        counts_w, nweeks = RS.week_counts(co_u, days_u)
        widx, _ = RS.week_index(days_u)
        # fixed cadence weight of the cohort (KE share over All SOC, all cells)
        kf = co_f.cell_block("all", co_f.sel["allSoc"]).get("all", {}).get("_ke", 0.0) if len(co_f.drive) else 0.0
        ks = co_s.cell_block("all", co_s.sel["allSoc"]).get("all", {}).get("_ke", 0.0) if len(co_s.drive) else 0.0
        w_c = None if kf + ks <= 0 else kf / (kf + ks)
        blk = {"population": {"groups": {"fast": {"drives": int(len(co_f.drives_u)), "days": int(co_f.D)}, "slow": {"drives": int(len(co_s.drives_u)), "days": int(co_s.D)}},
                              "union": {"drives": int(len(co_u.drives_u)), "days": int(co_u.D)}, "daysWithBothGroups": int(len(d_f & d_s)),
                              "excludedNeitherGroup": {"drives": int((cm & ~mu).sum()), "reason": "undefined ev_rpm_dt_med_s or PCL-1 held days (spec 4.1)"}, "cadenceWeight": None if w_c is None else round(w_c, 4)},
               "views": {}, "standardized": {}, "flags": {}, "sensitivities": {"cadenceWeighted": {}, "ensClean": {}}}
        # --- cells
        for v in VIEWS:
            mats_u, labels = RD.mats_of(co_u, v)
            order = labels
            vb = {"order": order, "bySoc": {}}
            for s in SELS:
                sel_u = co_u.sel[s]
                cb_u = co_u.cell_block(v, sel_u, mats_u, labels)
                cb_f = co_f.cell_block(v, co_f.sel[s], *RD.mats_of(co_f, v)) if len(co_f.drive) else {}
                cb_s = co_s.cell_block(v, co_s.sel[s], *RD.mats_of(co_s, v)) if len(co_s.drive) else {}
                cb_ec = co_ec.cell_block(v, co_ec.sel[s], *RD.mats_of(co_ec, v)) if len(co_ec.drive) else {}
                # reconciliation (gate 2): ratio-of-sums components of the union = fast + slow
                su = co_u.sums(mats_u, sel_u)
                if len(co_f.drive):
                    sf = co_f.sums(RD.mats_of(co_f, v)[0], co_f.sel[s])
                else:
                    sf = None
                if len(co_s.drive):
                    ss = co_s.sums(RD.mats_of(co_s, v)[0], co_s.sel[s])
                else:
                    ss = None
                zero = np.zeros_like(su[0].sum(0))
                for idx, key in ((0, "maxAbsCharge"), (2, "maxAbsKe"), (4, "maxAbsStrictN")):
                    a = su[idx].sum(0)
                    b = (sf[idx].sum(0) if sf else zero) + (ss[idx].sum(0) if ss else zero)
                    gates["reconciliation"][key] = max(gates["reconciliation"][key], float(np.abs(a - b).max()))
                # cadence-weighted draws (fixed w_c; one resample matrix)
                cw = {}
                if w_c is not None and len(co_fu.drive) and len(co_su.drive):
                    mf_, _ = RD.mats_of(co_fu, v); ms2, _ = RD.mats_of(co_su, v)
                    Cf, _, Kf = co_fu.sums(mf_, co_fu.sel[s])[:3]; Cs, _, Ks = co_su.sums(ms2, co_su.sel[s])[:3]
                    with np.errstate(invalid="ignore", divide="ignore"):
                        nf, ns = co_u.counts @ Kf, co_u.counts @ Ks
                        rf = np.where(nf > 0, 100.0 * (co_u.counts @ Cf) / np.where(nf > 0, nf, 1.0), np.nan)
                        rs = np.where(ns > 0, 100.0 * (co_u.counts @ Cs) / np.where(ns > 0, ns, 1.0), np.nan)
                    dr = w_c * rf + (1.0 - w_c) * rs
                    for j, l in enumerate(labels):
                        cw[l] = pct_interval(dr[:, j])
                rows, shares, pend = {}, [], []
                conv = RD.convention_values(co_u, v, s)
                wk = RD.week_interval(co_u, v, s, counts_w, widx) if s == "allSoc" else {}
                for l in labels:
                    cu, cf, cs_, ce = cb_u.get(l), cb_f.get(l), cb_s.get(l), cb_ec.get(l)
                    r = RD.cell(cu) if cu else {"n": 0, "drives": 0, "days": 0, "status": "empty"}
                    gf, gs = _slim(RD.cell(cf) if cf else None), _slim(RD.cell(cs_) if cs_ else None)
                    # gate 1 part: the strata cell reproduces the published payload cell
                    for p, cc in (("fast", cf), ("slow", cs_)):
                        pub = (P["cohorts"][c]["strata"].get(p, {}).get("views", {}).get(v, {}).get("bySoc", {}).get(s, {}).get("rows", {}) or {}).get(l)
                        if pub is not None:
                            mine = RD.cell(cc) if cc else {"n": 0, "drives": 0, "days": 0, "status": "empty"}
                            gates["reproduction"]["cellsCompared"] += 1
                            if any(mine.get(k) != pub.get(k) for k in ("n", "drives", "days", "eff", "ci95", "status")):
                                gates["reproduction"]["cellMismatches"] += 1
                                if len(gates["reproduction"]["examples"]) < 5:
                                    gates["reproduction"]["examples"].append([c, p, v, s, l])
                    fk, sk = (cf or {}).get("_ke", 0.0), (cs_ or {}).get("_ke", 0.0)
                    ksh = ke_share(fk, sk)
                    nf_, ns_ = (cf or {}).get("n", 0), (cs_ or {}).get("n", 0)
                    r["mix"] = {"fastKeSharePct": None if ksh is None else round(ksh, 2), "fastStrictIntervalSharePct": None if nf_ + ns_ == 0 else round(100.0 * nf_ / (nf_ + ns_), 2),
                                "fastDriveSharePct": None if (gf["drives"] + gs["drives"]) == 0 else round(100.0 * gf["drives"] / (gf["drives"] + gs["drives"]), 2),
                                "fastDaySharePct": None if (gf["days"] + gs["days"]) == 0 else round(100.0 * gf["days"] / (gf["days"] + gs["days"]), 2)}
                    r["groups"] = {"fast": gf, "slow": gs}
                    ef_, es_ = (cf or {}).get("_ch", 0.0), (cs_ or {}).get("_ch", 0.0)
                    rfast, rslow = eff_of(ef_, fk), eff_of(es_, sk)
                    if cu and cu.get("_ke", 0) > 0:
                        gates["mixtureIdentity"]["cellsChecked"] += 1
                        if not in_envelope(100.0 * cu["_ch"] / cu["_ke"], rfast, rslow):
                            gates["mixtureIdentity"]["breaches"] += 1
                            if len(gates["mixtureIdentity"]["examples"]) < 5:
                                gates["mixtureIdentity"]["examples"].append([c, v, s, l])
                    r["envelopePosition"] = envelope_position(r.get("eff"), None if cf is None or cf.get("eff") is None else cf["eff"], None if cs_ is None or cs_.get("eff") is None else cs_["eff"])
                    bn = {}
                    for p in ("fast", "slow"):
                        pr = (P["cohorts"][c]["strata"].get(p, {}).get("views", {}).get(v, {}).get("bySoc", {}).get(s, {}).get("rows", {}) or {}).get(l) or {}
                        bn[p] = pr.get("bNat")
                    r["bNatStrata"] = bn
                    r["adjacentStepLabel"] = "resolution not evaluable"
                    if r.get("eff") is not None:
                        r["conventionRange"] = {"strictOnly": None if conv["strictOnly"][l] is None else round(conv["strictOnly"][l], 2), "keptPlusTrimmed": None if conv["keptPlusTrimmed"][l] is None else round(conv["keptPlusTrimmed"][l], 2)}
                    if s == "allSoc" and l in wk:
                        r["ci95Weeks"] = wk[l]
                    r["statusReason"] = RD.status_reason(r)
                    if v == "speed" and l in RD.PAYLOAD_ONLY_SPEED:
                        r["payloadOnly"] = True
                    # F5 / F6
                    f5 = f6 = None
                    hw = r.get("precisionHalfWidth")
                    both_ok = all((g_.get("status") in ("supported", "thin") and g_.get("eff") is not None) for g_ in (gf, gs))
                    if both_ok and w_c is not None and r.get("eff") is not None:
                        pt = cw_point(w_c, rfast, rslow)
                        r["sensitivities"] = {"cadenceWeighted": {"eff": round(pt, 2), "ci95": cw.get(l)}}
                        f5 = None if hw is None else bool(abs(pt - r["eff"]) > hw)
                    if ce is not None and ce.get("eff") is not None and r.get("eff") is not None:
                        r.setdefault("sensitivities", {})["ensClean"] = {"eff": ce["eff"], "ci95": ce.get("ci95"), "n": ce["n"], "status": ce["status"]}
                        f6 = None if hw is None else bool(abs(ce["eff"] - r["eff"]) > hw)
                    r["flags"] = {"F5": f5, "F6": f6}
                    f2 = f2_flag(r.get("status"), gf.get("status"), gs.get("status"))
                    r["flags"]["F2"] = f2
                    lapsed = not f2 and O7.holds(prev_h.get("/".join([c, v, s, l])))
                    if f2 or lapsed:
                        crit = f2_criteria(gf.get("status"), gs.get("status"), r["mix"]["fastKeSharePct"], bool(f5), bool(f6), c)
                        key = "/".join([c, v, s, l])
                        ent = {"key": key, "cohort": c, "view": v, "soc": s, "label": l, "criteria": crit, "ruling": "recorded" if ruling else "pending",
                               "support": {"fast": {k: gf.get(k) for k in ("n", "drives", "days", "status")}, "slow": {k: gs.get(k) for k in ("n", "drives", "days", "status")},
                                           "compiled": {k: r.get(k) for k in ("n", "drives", "days", "status")}}, "fastKeSharePct": r["mix"]["fastKeSharePct"]}
                        if lapsed:
                            ent["lapsedF2"] = True
                        pend.append((ent, r))
                    for k_ in ("F2", "F5", "F6"):
                        flag_counts[k_] += int(bool(r["flags"].get(k_)))
                    rows[l] = r
                    if r.get("status") in ("supported", "thin") and r["mix"]["fastKeSharePct"] is not None and not (v == "speed" and l in RD.PAYLOAD_ONLY_SPEED):
                        shares.append(r["mix"]["fastKeSharePct"])
                f7 = f7_flag(shares)
                flag_counts["F7"] += int(f7)
                for ent, r in pend:
                    ent["signature"] = {"F7": f7}
                    dec = O7.persist(prev_h[ent["key"]]) if ent.get("lapsedF2") else O7.decide(ent["key"], ent["criteria"]["eligible"], shown_ok, prev_h.get(ent["key"]), ent["signature"], acks_)
                    ent.update(shown=dec["shown"], decision=dec["reason"], autoHold=dec["autoHold"], escalated=dec["escalated"])
                    held_cells.append(ent)
                    if dec["shown"]:
                        r["f2Shown"] = True
                        r["f2Label"] = O7.F2_LABEL
                    elif r.get("status") in ("supported", "thin", "exploratory"):
                        r["valuesPayloadOnly"] = {k: r.pop(k, None) for k in ("eff", "ci95", "precisionHalfWidth", "massRange", "conventionRange", "ci95Weeks", "envelopePosition", "sensitivities", "effOffset")}
                        r["held"] = True
                        r["status"] = "held"
                        r["statusReason"] = "supported only after combining the two cadences; " + O7.HELD_LABEL
                drawn = [l for l in labels if not (v == "speed" and l in RD.PAYLOAD_ONLY_SPEED)]
                vis = {l: ({**rows[l], "status": "held"} if rows[l].get("held") else rows[l]) for l in labels}
                st_ = RD.steps_of(co_u, v, s, labels, vis, {})
                for stp in st_:
                    stp["label"] = "resolution not evaluable"
                vb["bySoc"][s] = {"rows": rows, "steps": st_, "narrative": RD.narrative(vis, drawn), "extent": RD.extent(vis, drawn),
                                  "flags": {"F7": f7, "F7SpreadPp": None if len(shares) < 2 else round(max(shares) - min(shares), 2), "F7ThresholdPp": F7_PP, "nCellsInShareRange": len(shares)}}
                if f7:
                    vb["bySoc"][s]["f7Sentence"] = "the shape across bins partly reflects the cadence mix"
            blk["views"][v] = vb
        # --- SOC-standardised bars (temperature, speed) with the F1 rule
        for v in ("temperature", "speed"):
            res, _ = RS.view_result(co_u, v, w, counts_w, widx, fast_rows=(co_u.cad == "fast"))
            res = RS.strip(res)
            sb = {}
            for p, co_p in (("fast", co_f), ("slow", co_s)):
                pub = P["cohorts"][c]["strata"].get(p, {}).get("standardized", {}).get(v, {})
                if len(co_p.drive):
                    cwp, _ = RS.week_counts(co_p, list(co_p.days)); wip, _ = RS.week_index(list(co_p.days))
                    rp, _ = RS.view_result(co_p, v, w, cwp, wip)
                    rp = RS.strip(rp)
                    for g, bar in (pub.get("bars") or {}).items():
                        gates["reproduction"]["standardizedCompared"] += 1
                        mine = rp.get("bars", {}).get(g)
                        if mine is None or mine["standardized"] != bar["standardized"] or (co_p.D >= 5 and mine.get("ci95Days") != bar.get("ci95Days")):
                            gates["reproduction"]["standardizedMismatches"] += 1
                sb[p] = pub.get("bars") or {}
            f1c = {}
            for g, bar in res.get("bars", {}).items():
                bn_pair = [(sb[p][g]["standardized"], sb[p][g].get("bNat")) for p in ("fast", "slow") if g in sb[p]]
                bar["bNatStrata"] = {p: (sb[p].get(g) or {}).get("bNat") for p in ("fast", "slow")}
                f1 = f1_bar(bar["standardized"], bn_pair)
                bar["flagF1"] = f1
                f1c[g] = f1
                if co_u.D < 5:
                    bar["ci95Days"], bar["ci95Weeks"], bar["ciSuppressed"] = None, None, "days<5"
                flag_counts["F1"] += int(f1 is True); flag_counts["F1NotEvaluable"] += int(f1 is None)
            res["adjacentDifferences"] = [dict(d, label="resolution not evaluable") for d in res.get("adjacentDifferences", [])]
            avail = bool(res["availability"]["available"]) and bool(res.get("bars"))
            res["f1"] = {"outside": [g for g, x in f1c.items() if x is True], "notEvaluable": [g for g, x in f1c.items() if x is None]}
            res["standardizedDisplayed"] = bool(avail and not res["f1"]["outside"] and not res["f1"]["notEvaluable"])
            blk["standardized"][v] = res
        # --- sensitivities summary rows are carried per cell; cohort-level flags
        blk["flags"] = {"F3": "notApplicable (window only)", "F4": "notApplicable (BMS only)", "cold": c == "cold"}
        if c == "cold":
            blk["exploratory"] = "cold cohort: exploratory label (owner 2026-11-10)"
        out_c[c] = blk
    gates["reproduction"]["pass"] = gates["reproduction"]["cellMismatches"] == 0 and gates["reproduction"]["standardizedMismatches"] == 0
    gates["reconciliation"]["pass"] = all(gates["reconciliation"][k] <= 1e-9 for k in ("maxAbsKe", "maxAbsCharge", "maxAbsStrictN"))
    gates["mixtureIdentity"]["pass"] = gates["mixtureIdentity"]["breaches"] == 0
    gates["oneClusterRule"]["pass"] = gates["oneClusterRule"]["breaches"] == 0
    gates["pass"] = bool(gates["referenceMixSha256Equal"] and gates["reproduction"]["pass"] and gates["reconciliation"]["pass"] and gates["mixtureIdentity"]["pass"] and gates["oneClusterRule"]["pass"])
    b6 = copy.deepcopy(P["b6Reference"])
    f2_total = len(held_cells)
    return {
        "milestone": "M856", "spec": SPEC, "specSha256": spec_sha(), "masterMd5": hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest(), "extractorVersion": R.EXTRACTOR_VERSION, "policyHash": R.POLICY_HASH,
        "groupDefinition": "master ev_rpm_dt_med_s < 1.0 s fast-polled, >= 1.0 s slow-polled; the compiled column is the union of the two populations (drives in neither group, and PCL-1 held days, are excluded)",
        "socSelections": SELS, "views": list(VIEWS), "bootstrap": {"B": G.B_DRAWS, "seed": G.SEED, "cluster": "calendar day of the union population (a day with both cadences is one cluster)"},
        "support": {"minStrictIntervals": G.MIN_N, "minDrives": G.MIN_DRIVES, "minDays": G.MIN_DAYS, "unidentifiedDrawMax": G.UNID_MAX},
        "referenceMix": {"sha256": wsha, "equalsRegenDisplayV2": gates["referenceMixSha256Equal"]},
        "b6Reference": dict(b6, doesNotChangeB6Outcome=True),
        "label": "Both (compiled): fast-polled and slow-polled drives (logger RPM sampling interval below / at or above 1 s) combined; fast-polled share X % of the kinetic energy of this bar. A mixture of two logger cadences, not a correction and not comparable with a single-cadence bar.",
        "gates": gates, "flags": {"counts": flag_counts, "F2cells": f2_total, "F2criteria": "analyses/M856_spec.md section 5: (i) both strata thin (ii) fast KE share in [10, 90] % (iii) no F5, no F6 (iv) not cold"},
        "regimeCrossTab": regime_crosstab(dm),
        "heldCells": held_cells, "heldRuling": {"file": RULING, "present": bool(ruling), "sha256": ruling_sha, "nShow": len(shown_ok), "ack": {"file": O7.ACK, "sha256": acks_sha, "nHonoured": len(acks_)}, "note": "a supportedOnlyCompiled cell is shown only if the Director ruling file lists its key, it still meets the criteria (i)-(iv) and the floor, and O7 does not escalate it (tools/m856_o7.py); every other cell is held (rendered 'not displayed pending review')"},
        "cohorts": out_c,
        "disclosures": ["a mixture of two logger cadences; unadjusted for confounding (temperature, season, SOC, speed, route, date and the cadence move together); not a correction and not comparable with a single-cadence bar",
                        "the cadence-invariance check B6 FAILED and stays shown; the compiled column does not change that outcome",
                        "engine off is the RPM <= 400 proxy (M845); assumed class masses; the field name eff is a label for the apparent KE recovery ratio, not an efficiency",
                        "no resolution bracket is computed for the compiled column; the brackets of the two contributing strata are carried beside each cell; adjacent steps: resolution not evaluable",
                        "cold cohort values are exploratory (owner 2026-11-10)", "the primary follows the regen strata (all drives, no ens_outlier_v2 mask); the canonical-clean table is a sensitivity (flag F6)"],
        "refresh": "recomputed at every ingestion by the stage regen_compiled (needs regen_v2); per-drive cache only"}


def main(argv):
    if "--smoke" not in argv and not frozen_ok():
        raise SystemExit("refusing to run: CHANGELOG.md does not carry 'M856 spec sha256 %s' (spec section 5)" % spec_sha())
    import time
    t0 = time.time()
    res = build()
    res["buildSeconds"] = round(time.time() - t0)
    if "--out" in argv:
        with open(argv[argv.index("--out") + 1], "w", encoding="utf-8", newline="\n") as f:
            json.dump(res, f, indent=1, ensure_ascii=False)
    print(json.dumps({"seconds": res["buildSeconds"], "gates": res["gates"], "flags": res["flags"]["counts"], "F2cells": res["flags"]["F2cells"]}))
    if not res["gates"]["pass"]:
        print("STOP: a hard gate failed; the compiled output must not be read or spliced")
        return 2
    if "--splice" in argv:
        import m856_splice as SC
        SC.splice_keys({"regenDisplayV2Compiled": (__import__("regen_display").drop_rule(res), "M856: derived by tools/regen_compiled.py from the per-drive cache; additive compiled (both-cadence) column of the apparent KE recovery; descriptive mixture, not a correction")})
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
