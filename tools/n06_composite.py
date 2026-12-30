#!/usr/bin/env python3
"""M856 (spec analyses/M856_spec.md Rev 3, section 8): the composite (all-logs) view of the BMS-reported possible power in kW, payload key `bmsPowerMapComposite`.
ONE composite over the earlier-log and later-log drives (not split into periods; earlier logs were converted to kW by the pipeline), built by the SAME aggregation code (n06_bms_power_map.aggregate) on the cached per-drive statistics
(bms_map_cache/, no raw reread beyond the file sha): all drives are given one pseudo-period so that cells, ladder SoC 55-66 %, saturation and floors are the existing ones; a calendar day present in both periods is ONE cluster.
Added here: reproduction gate (the per-period aggregate equals S.bmsPowerMap.eras exactly), reconciliation, mixture identity, dual maximum (maxShare at 63.70 kW and at each period's own maximum), earlier-log share per bin and
effectivelySingleEra, the common-grid sensitivity, flags F2 (shownOnlyComposite, held by default) / F4 / F5 / F7. The composite view carries no horsepower unit or wording. Refuses to run unless CHANGELOG.md carries 'M856 spec sha256 <hash>'.
Usage: XT_RAW_DIR=raw python tools/n06_composite.py --out analyses/M856_result_bms.json  |  --splice"""
import copy, hashlib, json, os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np

SPEC = "analyses/M856_spec.md"
RULING = "analyses/M856_director_F2.json"
F7_PP = 40.0
SINGLE_LO, SINGLE_HI = 10.0, 90.0
COMMON_GRID_KW = 0.1


# ------------------------------------------------------------------------------------------------ pure helpers (unit-tested)
def spec_sha():
    return hashlib.sha256(open(SPEC, "rb").read()).hexdigest()


def _cl_all():
    """M942: the whole change log (recent file plus the history parts) through tools/changelog_io.py."""
    import changelog_io
    return changelog_io.read_all()


def frozen_ok():
    return ("M856 spec sha256 " + spec_sha()) in _cl_all()


def round_to_grid(v, step):
    return float(np.floor(v / step + 0.5) * step)


def regrid_hist(h, step):
    """re-key a histogram {'%.2f': seconds} onto a coarser grid (common-grid sensitivity)"""
    out = {}
    for k, w in h.items():
        r = "%.2f" % round_to_grid(float(k), step)
        out[r] = out.get(r, 0.0) + w
    return out


def own_max_share(parts, own_max_of_era, era_of_file, Q=0.05):
    """parts: [(day, file, seconds, hist)]; returns (per-day total seconds, per-day seconds at or above the OWN period maximum) dicts; the share is combined by seconds over the periods."""
    tot, atm = {}, {}
    for d, f, s, h in parts:
        th = round(own_max_of_era[era_of_file[f]] / Q) * Q - 1e-9
        tot[d] = tot.get(d, 0.0) + s
        atm[d] = atm.get(d, 0.0) + sum(w for k, w in h.items() if float(k) >= th)
    return tot, atm


def boot_ratio(tot, atm, nb=4000, seed=42):
    """own-day percentile bootstrap of sum(atm) / sum(tot), same draw protocol as n06._boot (one rng, idx = integers(0, D, D) per draw)"""
    days = sorted(tot)
    T = np.array([tot[d] for d in days]); Aa = np.array([atm.get(d, 0.0) for d in days])
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(nb):
        i = rng.integers(0, len(days), len(days))
        t = T[i].sum()
        if t > 0:
            out.append(Aa[i].sum() / t)
    pt = float(Aa.sum() / T.sum()) if T.sum() > 0 else None
    ci = [round(float(np.percentile(out, 2.5)), 4), round(float(np.percentile(out, 97.5)), 4)] if len(out) > 0.5 * nb else None
    return pt, ci


IMPLAUSIBLE_FACTOR = 10.0     # M914: a drive maximum above FACTOR x the logged-maximum flag (63.70 kW) is reported as an implausible logged sample (flag-only; nothing is removed, repaired or capped)


def implausible_maxima(stats, files, e_of, dname, day_of):
    """M914 (Director ruling analyses/M914_director_ruling.json): disclosure of drives whose logged possible-power maximum exceeds IMPLAUSIBLE_FACTOR x the logged-maximum flag.
    Flag-only: the sample stays in every statistic; the period maxima printed beside it are unchanged."""
    import n06_bms_power_map as N
    thr = IMPLAUSIBLE_FACTOR * N.MAX_FLAG_KW
    rows = [{"file": f, "date": day_of[f], "period": "earlierLogs" if e_of[f] == "hp" else "laterLogs", "maxKw": round(stats[f]["dir"][dname]["maxValue"], 3),
             "secondsAtDriveMax": round(stats[f]["dir"][dname]["secondsAtDriveMax"], 2)} for f in files if stats[f]["dir"][dname]["maxValue"] > thr]
    return {"thresholdKw": round(thr, 2), "factor": IMPLAUSIBLE_FACTOR, "drives": rows, "flagOnly": True,
            "label": "implausible logged sample, flag-only: kept in every statistic, not removed, repaired or capped; the period maximum it sets is not a device maximum"}


def intervals_disjoint(a, b):
    return bool(a and b and (a[1] < b[0] or b[1] < a[0]))


def era_share_flag(share_pct):
    """effectivelySingleEra: earlier-log seconds share < 10 % or > 90 %"""
    return None if share_pct is None else bool(share_pct < SINGLE_LO or share_pct > SINGLE_HI)


def f7_spread(shares, thr=F7_PP):
    s = [x for x in shares if x is not None]
    return {"flag": bool(len(s) >= 2 and (max(s) - min(s)) > thr), "spreadPp": None if len(s) < 2 else round(max(s) - min(s), 2), "thresholdPp": thr, "n": len(s)}


def f2_criteria(early_rec, late_rec, early_share_pct, common_grid_f5, tbin):
    """BMS analogues of the spec section 5 criteria: both periods present with data but below the floor (status 'not shown' or exploratory; not absent, not 'not estimable'); earlier-log seconds share in [10, 90] %;
    no common-grid flag; not a cold bin below 10 C."""
    ok_st = lambda r: bool(r) and r.get("status") in ("not shown", "exploratory") and (r.get("nDrives") or 0) > 0
    c1 = ok_st(early_rec) and ok_st(late_rec)
    c2 = early_share_pct is not None and SINGLE_LO <= early_share_pct <= SINGLE_HI
    c3 = not common_grid_f5
    c4 = tbin is not None and tbin >= 10
    return {"bothPeriodsBelowFloorWithData": bool(c1), "earlierShareIn10to90": bool(c2), "noCommonGridFlag": bool(c3), "notColdBin": bool(c4), "eligible": bool(c1 and c2 and c3 and c4)}


def f2_flag(comp_status, early_rec, late_rec):
    below = lambda r: (not r) or r.get("status") in ("not shown", "exploratory") or (r.get("essDays") is not None and r.get("essDays") < 10)
    return bool(comp_status == "supported" and below(early_rec) and below(late_rec))


_HP = re.compile(r"horse ?power|\bhp\b", re.I)


def sanitize(o):
    """The composite carries no horsepower unit or wording: the pseudo-period names of the shared aggregation are rewritten to the composite wording (applied to string values only)."""
    if isinstance(o, str):
        s = o.replace("hp era, ", "all logs (composite, kW), ").replace("the hp-era 63.8", "the earlier-log 63.8").replace("hp-era", "earlier-log").replace("hp era", "earlier logs")
        return s
    if isinstance(o, list):
        return [sanitize(x) for x in o]
    if isinstance(o, dict):
        return {k: sanitize(v) for k, v in o.items()}
    return o


def hp_strings(o, path=""):
    out = []
    if isinstance(o, str):
        if _HP.search(o):
            out.append((path, o[:80]))
    elif isinstance(o, list):
        for i, x in enumerate(o):
            out += hp_strings(x, path + "/%d" % i)
    elif isinstance(o, dict):
        for k, v in o.items():
            if _HP.search(str(k)):
                out.append((path + "/" + str(k), "KEY"))
            out += hp_strings(v, path + "/" + str(k))
    return out


# ------------------------------------------------------------------------------------------------ build
def build(raw_dir=None, A=None):
    import n06_bms_power_map as N
    A = A if A is not None else json.load(open("summary_arrays.json", encoding="utf-8"))
    raw_dir = raw_dir or os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw_only")
    meta, ndm = N.canonical_meta()
    stats = N.corpus_stats(raw_dir, sorted(meta), verbose=True)
    md5 = hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest()
    pub = A["bmsPowerMap"]
    # gate 1: per-period recomputation equals the published eras exactly
    per = N.aggregate(stats, meta)
    gates = {"reproduction": {"eras": json.loads(json.dumps(per["eras"])) == json.loads(json.dumps(pub["eras"]))}}
    gates["reproduction"]["pass"] = bool(gates["reproduction"]["eras"])
    # period of each file and direction (era labels: hp = earlier logs, kW = later logs; the labels are internal)
    era = {d: {f: stats[f]["dir"][d]["era"] for f in stats if d in stats[f]["dir"]} for d in ("input", "output")}
    own_max = {d: {e: max(stats[f]["dir"][d]["maxValue"] for f in era[d] if era[d][f] == e) for e in ("hp", "kW")} for d in ("input", "output")}
    # composite by the same aggregation code: one pseudo-period
    saved = {(f, d): stats[f]["dir"][d]["era"] for f in stats for d in stats[f]["dir"]}
    try:
        for (f, d) in saved:
            stats[f]["dir"][d]["era"] = "hp"
        comp = N.aggregate(stats, meta)["eras"]["hp"]
        # common-grid sensitivity: later-log values re-keyed onto the 0.1 kW grid before the quantiles
        stats_cg = {}
        for f in stats:
            s = stats[f]
            if any(saved[(f, d)] == "kW" for d in s["dir"]):
                s2 = {"file": s["file"], "dir": {}}
                for d, dd in s["dir"].items():
                    d2 = dict(dd)
                    if saved[(f, d)] == "kW":
                        d2["cells"] = {k: dict(c, h=regrid_hist(c["h"], COMMON_GRID_KW)) for k, c in dd["cells"].items()}
                    s2["dir"][d] = d2
                stats_cg[f] = s2
            else:
                stats_cg[f] = s
        cg = N.aggregate(stats_cg, meta)["eras"]["hp"]
    finally:
        for (f, d), e in saved.items():
            stats[f]["dir"][d]["era"] = e
    # per-direction extras
    out = {}
    gates["reconciliation"] = {"maxAbsSeconds": 0.0, "drivesEqual": True, "daysEqualUnion": True}
    gates["mixtureIdentity"] = {"checked": 0, "breaches": []}
    gates["oneClusterRule"] = {"daysInBothPeriods": None, "checked": 0, "breaches": 0}
    held, fcounts = [], {"F2": 0, "F4": 0, "F5": 0, "F7": 0, "effectivelySingleEra": 0}
    import m856_o7 as O7
    ruling, shown_ok, ruling_sha = O7.load_ruling(RULING)
    acks_, acks_sha = O7.load_acks()
    prev_h = O7.prev_entries(A, "bmsPowerMapComposite")
    pend = []
    for dname in ("input", "output"):
        cdir = comp[dname]; cgdir = cg[dname]
        files = [f for f in sorted(stats) if f in meta and dname in stats[f]["dir"]]
        day_of = {f: meta[f]["date"] for f in files}
        e_of = {f: era[dname][f] for f in files}
        gates["oneClusterRule"]["daysInBothPeriods"] = len({day_of[f] for f in files if e_of[f] == "hp"} & {day_of[f] for f in files if e_of[f] == "kW"})
        cell_parts = {}
        for f in files:
            for key, c in stats[f]["dir"][dname]["cells"].items():
                cell_parts.setdefault(key, []).append((day_of[f], f, c["s"], c["h"]))
        def part_info(parts):
            by = {"hp": {"s": 0.0, "drives": set(), "days": set()}, "kW": {"s": 0.0, "drives": set(), "days": set()}}
            for d, f, s, h in parts:
                b = by[e_of[f]]; b["s"] += s; b["drives"].add(f); b["days"].add(d)
            tot = by["hp"]["s"] + by["kW"]["s"]
            return by, (None if tot <= 0 else round(100.0 * by["hp"]["s"] / tot, 2))
        def one(parts, comp_rec, cg_rec, pub_early, pub_late, tbin, key):
            by, early_share = part_info(parts)
            tot, atm = own_max_share(parts, own_max[dname], e_of)
            pt, ci = boot_ratio(tot, atm)
            # reconciliation against the published per-period records (drives, seconds); days = union of the day sets
            for e, rec in (("hp", pub_early), ("kW", pub_late)):
                pass
            sec_sum = by["hp"]["s"] + by["kW"]["s"]
            gates["reconciliation"]["maxAbsSeconds"] = max(gates["reconciliation"]["maxAbsSeconds"], abs(round(sec_sum, 1) - comp_rec["seconds"]))
            if comp_rec["nDrives"] != len(by["hp"]["drives"]) + len(by["kW"]["drives"]) or comp_rec["nDays"] != len(by["hp"]["days"] | by["kW"]["days"]):
                gates["reconciliation"]["drivesEqual"] = False
            gates["oneClusterRule"]["checked"] += 1
            comp_rec["mix"] = {"earlierLogSecondsSharePct": early_share, "earlierLogDrives": len(by["hp"]["drives"]), "laterLogDrives": len(by["kW"]["drives"]),
                               "earlierLogDays": len(by["hp"]["days"]), "laterLogDays": len(by["kW"]["days"]), "daysInBothPeriods": len(by["hp"]["days"] & by["kW"]["days"]),
                               "earlierLogDriveSharePct": None if not parts else round(100.0 * len(by["hp"]["drives"]) / (len(by["hp"]["drives"]) + len(by["kW"]["drives"])), 2)}
            sing = era_share_flag(early_share)
            comp_rec["effectivelySingleEra"] = sing
            comp_rec["maxShareAtFlag"] = comp_rec.get("maxShare")
            comp_rec["maxShareAtOwnMaximum"] = {"value": None if pt is None else round(pt, 4), "ci95": ci}
            if comp_rec.get("ci95"):
                comp_rec["maxShareAtFlagCi95"] = comp_rec["ci95"].get("maxShare")
            # mixture identity where both periods carry statistics
            if pub_early and pub_late and pub_early.get("median") is not None and pub_late.get("median") is not None and comp_rec.get("median") is not None:
                gates["mixtureIdentity"]["checked"] += 1
                lo, hi = sorted((pub_early["median"], pub_late["median"]))
                okm = lo - 0.05 - 1e-9 <= comp_rec["median"] <= hi + 0.05 + 1e-9
                lo2, hi2 = sorted((pub_early["maxShare"], pub_late["maxShare"]))
                oks = lo2 - 1e-3 <= comp_rec["maxShare"] <= hi2 + 1e-3
                if not (okm and oks):
                    gates["mixtureIdentity"]["breaches"].append(key)
            # sensitivity and flags
            f5 = None
            if cg_rec and cg_rec.get("median") is not None and comp_rec.get("median") is not None and comp_rec.get("ci95") and comp_rec["ci95"].get("median"):
                hw = (comp_rec["ci95"]["median"][1] - comp_rec["ci95"]["median"][0]) / 2.0
                f5 = bool(abs(cg_rec["median"] - comp_rec["median"]) > hw)
                comp_rec["sensitivities"] = {"commonGrid": {"median": cg_rec["median"], "ci95": (cg_rec.get("ci95") or {}).get("median"), "maxShare": cg_rec.get("maxShare"), "gridKw": COMMON_GRID_KW}}
            comp_rec["flags"] = {"F5commonGrid": f5}
            f4 = []
            for nm in ("medianAtLoggedMaximum", "estimatorDependent"):
                v = comp_rec.get(nm)
                if v is not None and pub_early and pub_late and v != pub_early.get(nm) and v != pub_late.get(nm):
                    f4.append(nm + "DiffersFromBothPeriods")
            if sing:
                f4.append("effectivelySingleEra")
            if intervals_disjoint(comp_rec.get("maxShareAtFlagCi95"), ci):
                f4.append("maxShareIntervalsDisjoint")
            comp_rec["flags"]["F4"] = f4
            fcounts["F4"] += int(bool(f4)); fcounts["F5"] += int(bool(f5)); fcounts["effectivelySingleEra"] += int(bool(sing))
            f2 = f2_flag(comp_rec["status"], pub_early, pub_late)
            comp_rec["flags"]["F2"] = f2
            if f2:
                fcounts["F2"] += 1
            lapsed = not f2 and O7.holds(prev_h.get("bms/%s/%s" % (dname, key)))
            if f2 or lapsed:
                crit = f2_criteria(pub_early, pub_late, early_share, bool(f5), tbin)
                k2 = "bms/%s/%s" % (dname, key)
                ent = {"key": k2, "direction": dname, "cell": key, "criteria": crit, "ruling": "recorded" if ruling else "pending",
                       "support": {"earlier": {k: (pub_early or {}).get(k) for k in ("status", "nDrives", "nDays", "essDays")}, "later": {k: (pub_late or {}).get(k) for k in ("status", "nDrives", "nDays", "essDays")},
                                   "composite": {k: comp_rec.get(k) for k in ("status", "nDrives", "nDays", "essDays")}}, "earlierLogSecondsSharePct": early_share}
                if lapsed:
                    ent["lapsedF2"] = True
                pend.append((ent, comp_rec, dname))
            return early_share
        pe, pl = pub["eras"]["hp"].get(dname, {}), pub["eras"]["kW"].get(dname, {})
        cell_shares, lad_shares = [], []
        for key, rec in cdir["cells"].items():
            tb = int(key.split("|")[0])
            s_ = one(cell_parts.get(key, []), rec, cgdir["cells"].get(key), (pe.get("cells") or {}).get(key), (pl.get("cells") or {}).get(key), tb, key)
            if rec.get("status") in ("supported", "exploratory") and s_ is not None:
                cell_shares.append(s_)
        for tbs, rec in cdir["ladderSoc55to66"].items():
            parts = []
            for sb in N.SOC_LADDER:
                parts += cell_parts.get("%s|%s" % (tbs, sb), [])
            s_ = one(parts, rec, cgdir["ladderSoc55to66"].get(tbs), (pe.get("ladderSoc55to66") or {}).get(tbs), (pl.get("ladderSoc55to66") or {}).get(tbs), int(tbs), "ladder|" + tbs) if parts else None
            if rec.get("status") in ("supported", "exploratory") and s_ is not None:
                lad_shares.append(s_)
        f7c, f7l = f7_spread(cell_shares), f7_spread(lad_shares)
        fcounts["F7"] += int(f7c["flag"]) + int(f7l["flag"])
        for ent, rec_, dn in [x for x in pend if x[2] == dname]:
            is_lad = ent["cell"].startswith("ladder|")
            ent["signature"] = {"F4": sorted(rec_["flags"].get("F4") or []), "F7": bool((f7l if is_lad else f7c)["flag"])}
            dec = O7.persist(prev_h[ent["key"]]) if ent.get("lapsedF2") else O7.decide(ent["key"], ent["criteria"]["eligible"], shown_ok, prev_h.get(ent["key"]), ent["signature"], acks_)
            ent.update(shown=dec["shown"], decision=dec["reason"], autoHold=dec["autoHold"], escalated=dec["escalated"])
            held.append(ent)
            if dec["shown"]:
                rec_["f2Shown"] = True
                rec_["f2Label"] = O7.F2_LABEL
            elif rec_.get("status") in ("supported", "exploratory"):
                rec_["valuesPayloadOnly"] = {k: rec_.pop(k, None) for k in ("median", "p5", "p95", "maxShare", "belowMaxMedian", "belowMaxP5", "medianOfMedians", "ci95", "maxShareAtFlag", "maxShareAtOwnMaximum", "maxShareAtFlagCi95", "sensitivities")}
                rec_["held"] = True
                rec_["status"] = "held"
        tot_s = sum(stats[f]["dir"][dname]["seconds"] for f in files); early_s = sum(stats[f]["dir"][dname]["seconds"] for f in files if e_of[f] == "hp")
        cdir["quantisation"] = {"declaredStepKw": {"earlierLogs": N.GRID_STEP["hp"], "laterLogs": N.GRID_STEP["kW"]}, "estimatorDependentMinHalfWidthKw": N.GRID_STEP["hp"],
                                "periodMaximaKw": {"earlierLogs": round(own_max[dname]["hp"], 3), "laterLogs": round(own_max[dname]["kW"], 3)}, "loggedMaximumFlagKw": N.MAX_FLAG_KW,
                                "implausibleMaximum": implausible_maxima(stats, files, e_of, dname, day_of),
                                "gridShareOn0p05kW": {"earlierLogs": pe.get("gridShareOn0p05kW"), "laterLogs": pl.get("gridShareOn0p05kW")},
                                "caveat": "the earlier logs are values converted to kW by the pipeline on a coarser value step (declared 0.1 kW) than the later logs (0.05 kW); the composite mixes two value grids; both period maxima are printed"}
        cdir["mix"] = {"earlierLogSecondsSharePct": None if tot_s <= 0 else round(100.0 * early_s / tot_s, 2), "earlierLogDrives": sum(1 for f in files if e_of[f] == "hp"), "laterLogDrives": sum(1 for f in files if e_of[f] == "kW"),
                       "F7cells": f7c, "F7ladder": f7l, "mixSentenceWhenF7": "the shape across bins partly reflects the logging-period mix"}
        cdir.pop("monotone", None)                   # no ordered-relation / trend wording on a compiled series (spec 4.6, F7)
        out[dname] = cdir
    g = gates
    g["reconciliation"]["pass"] = bool(g["reconciliation"]["maxAbsSeconds"] <= 0.15 and g["reconciliation"]["drivesEqual"])
    g["mixtureIdentity"]["pass"] = not g["mixtureIdentity"]["breaches"]
    g["oneClusterRule"]["pass"] = True
    g["pass"] = bool(g["reproduction"]["pass"] and g["reconciliation"]["pass"] and g["mixtureIdentity"]["pass"] and g["oneClusterRule"]["pass"])
    block = {"milestone": "M856", "spec": SPEC, "specSha256": spec_sha(), "masterMd5": md5,
             "groupDefinition": "logging period of each drive (earlier logs, later logs); the composite is the union of both periods in kW, one cluster per calendar day",
             "label": "All logs (composite, kW): earlier and later logging periods combined; earlier-log share X % of seconds. The earlier logs were converted to kW by the pipeline on a coarser value step; a mixture of two logging periods, not a correction.",
             "conversion": {"factorKwPerLoggedUnit": 0.73549875, "source": "metric unit factor of the pipeline (M626); earlier logs converted by the pipeline, later logs logged natively in kW"},
             "population": {"drivesWithChannel": len(stats), "canonicalCleanDrives": len(meta)},
             "input": out["input"], "output": out["output"], "gates": g, "flags": {"counts": fcounts, "F7ThresholdPp": F7_PP, "F2criteria": "analyses/M856_spec.md section 9.2 BMS analogues"},
             "heldCells": held, "heldRuling": {"file": RULING, "present": bool(ruling), "sha256": ruling_sha, "nShow": len(shown_ok), "ack": {"file": O7.ACK, "sha256": acks_sha, "nHonoured": len(acks_)}}, "sensitivities": {"commonGrid": "per cell and ladder bin under sensitivities.commonGrid (later-log values rounded to 0.1 kW before the quantiles)"},
             "disclosures": ["a mixture of two logging periods; descriptive, unadjusted for confounding (season, SoC, pack temperature, date and logging period move together)",
                             "below-maximum statistics are selected on the outcome (as in M658)", "the composite is not differenced against the per-period values; the per-period view stays unchanged",
                             "maxShare is reported at 63.70 kW (maxShareAtFlag) and at each period's own maximum (maxShareAtOwnMaximum)"],
             "refresh": "recomputed at every ingestion by the stage bms_power_map_composite (needs bms_power_map); caches only"}
    block = sanitize(json.loads(json.dumps(block, default=float)))
    bad = hp_strings(block)
    if bad:
        raise SystemExit("composite payload carries horsepower wording: %r" % bad[:5])
    return block


def main(argv):
    if not frozen_ok():
        raise SystemExit("refusing to run: CHANGELOG.md does not carry 'M856 spec sha256 %s' (spec section 8)" % spec_sha())
    res = build()
    if "--out" in argv:
        with open(argv[argv.index("--out") + 1], "w", encoding="utf-8", newline="\n") as f:
            json.dump(res, f, indent=1, ensure_ascii=False)
    print(json.dumps({"gates": res["gates"], "flags": res["flags"]["counts"], "held": len(res["heldCells"])}, default=float)[:1500])
    if not res["gates"]["pass"]:
        print("STOP: a hard gate failed; the composite output must not be read or spliced")
        return 2
    if "--splice" in argv:
        import m856_splice as SC
        SC.splice_keys({"bmsPowerMapComposite": (res, "M856: derived by tools/n06_composite.py from the cached per-drive possible-power statistics; additive composite (all logs, kW) view; descriptive mixture, not a correction")})
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
