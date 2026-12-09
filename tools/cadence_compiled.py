#!/usr/bin/env python3
"""M856 (spec analyses/M856_spec.md Rev 3, sections 6, 7, 9, 10, 11): the compiled (both-cadence) views of the energy-packet and window-use blocks, payload keys `energyPacketsCompiled` and `windowUseCompiled`.
Population = exactly the union of the fast and slow eligible drives of the two published blocks (unknown regime excluded and counted). Estimators are the existing ones applied to the concatenated records
(energy_packets.stratum_block, window_use.stratum_block); calendar day is the resampling cluster, so a day with both regimes is one cluster. Reproduction gate: the published group blocks are reproduced exactly with the same code path
BEFORE the compiled blocks are written. The window-use verdict is computed and kept PAYLOAD-ONLY. Refuses to run unless CHANGELOG.md carries 'M856 spec sha256 <hash>'.
Usage: python tools/cadence_compiled.py --out analyses/M856_result_cadence.json  |  --splice
Language: a mixture of two logger cadences, not a correction; never 'pooled'. Every file access passes encoding utf-8."""
import copy, hashlib, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np

SPEC = "analyses/M856_spec.md"
F7_PP = 40.0


# ------------------------------------------------------------------------------------------------ pure helpers (unit-tested)
def spec_sha():
    return hashlib.sha256(open(SPEC, "rb").read()).hexdigest()


def frozen_ok():
    return ("M856 spec sha256 " + spec_sha()) in open("CHANGELOG.md", encoding="utf-8").read()


def jnorm(x):
    return json.loads(json.dumps(x, default=float))


def share_pct(a, b):
    return None if a + b <= 0 else round(100.0 * a / (a + b), 2)


def f7_spread(shares, thr=F7_PP):
    s = [x for x in shares if x is not None]
    if len(s) < 2:
        return {"flag": None, "status": "notApplicable", "spreadPp": None}
    sp = max(s) - min(s)
    return {"flag": bool(sp > thr), "status": "evaluated", "spreadPp": round(sp, 2), "thresholdPp": thr, "nSubsets": len(s)}


def wquantile(vals, w, q):
    """weighted quantile, lower convention: the first sorted value whose cumulative weight reaches q * total"""
    v = np.asarray(vals, float); w = np.asarray(w, float)
    o = np.argsort(v, kind="stable"); v, w = v[o], w[o]
    c = np.cumsum(w)
    return float(v[min(int(np.searchsorted(c, q * c[-1] - 1e-12)), len(v) - 1)])


def pooled_pct_in_gap(vals_pooled, compiled_value, lo, hi):
    """Mixture identity for sample percentiles: the compiled percentile lies in [lo, hi] of the two group percentiles up to the gap between the two order statistics that bracket it in the pooled sample."""
    v = np.sort(np.asarray(vals_pooled, float))
    k = np.searchsorted(v, compiled_value)
    a, b = v[max(k - 1, 0)], v[min(k, len(v) - 1)]
    gap = float(abs(b - a))
    return bool(min(lo, hi) - gap - 1e-9 <= compiled_value <= max(lo, hi) + gap + 1e-9)


def hist_in_bins(x, a, b, bin_dec=0.02):
    """Histogram-quantile identity: compiled value within [min, max] of the two group values up to one bin (0.02 decade)."""
    f = 10 ** bin_dec
    return bool(min(a, b) / f - 1e-9 <= x <= max(a, b) * f + 1e-9)


# ------------------------------------------------------------------------------------------------ packets
def packets_runs(recs):
    out = []
    for r in recs:
        b = r["base"]
        for i in range(len(b["wh"])):
            out.append((r["day"], b["sign"][i], b["wh"][i], b["dur_s"][i], bool(b["cens_start"][i] or b["cens_end"][i])))
    return out


def weighted_packet_sensitivity(EP, fast, slow):
    """Drive-share-weighted mixture (spec section 6): each group's per-day histograms are rescaled so that the group's run mass equals its drive share; complete-only median / p90 / p99 of energy and duration
    for overall / discharge / charge with the day-clustered percentile bootstrap (seed 42, 4000 draws, same day-support rules as the primary)."""
    import pandas as pd
    nd_f, nd_s = len(fast), len(slow)
    sh = {"fast": nd_f / (nd_f + nd_s), "slow": nd_s / (nd_f + nd_s)}
    cols = ["day", "sign", "wh", "dur", "cens"]
    A = {g: pd.DataFrame(packets_runs(rs), columns=cols) for g, rs in (("fast", fast), ("slow", slow))}
    out = {}
    for side, sel in (("overall", lambda d: d), ("discharge", lambda d: d[d.sign > 0]), ("charge", lambda d: d[d.sign < 0])):
        comp = {g: sel(A[g])[lambda d: ~d.cens] for g in A}
        n_g = {g: len(comp[g]) for g in comp}
        if min(n_g.values()) == 0:
            out[side] = None
            continue
        days = sorted(set(comp["fast"].day) | set(comp["slow"].day))
        row = {}
        for col, nm in (("wh", "energyWh"), ("dur", "durationS")):
            H = np.zeros((len(days), len(EP.EDGES) - 1))
            for g in comp:
                scale = sh[g] / n_g[g]
                for d, grp in comp[g].groupby("day"):
                    H[days.index(d)] += EP._hist(grp[col].values) * scale
            row[nm] = {}
            for qn, q, md in (("median", 0.5, EP.MIN_DAYS_INTERVAL), ("p90", 0.9, EP.MIN_DAYS_INTERVAL), ("p99", 0.99, EP.MIN_DAYS_P99)):
                pt = EP._q_from_hist(H.sum(0), q)
                ci = None
                if len(days) >= md and pt is not None:
                    rng = np.random.default_rng(EP.SEED); idx = rng.integers(0, len(days), size=(EP.DRAWS, len(days)))
                    bs = [EP._q_from_hist(H[r].sum(0), q) for r in idx]
                    ci = [round(float(x), 4) for x in np.quantile([b for b in bs if b is not None], [0.025, 0.975])]
                row[nm][qn] = {"value": None if pt is None else round(pt, 4), "ci95": ci, "nDays": len(days)}
        out[side] = row
    return {"definition": "drive-share-weighted mixture: each group's per-day histograms rescaled so that its run mass equals its share of drives; complete-only runs", "driveShare": {k: round(v, 4) for k, v in sh.items()}, "rows": out}


def build_packets(EP, dm, recs, stats, A_pub, gates):
    el = [r for r in recs.values() if r.get("ok") and not r["excluded"] and r["canonClean"]]
    fast = [r for r in el if r["cadence"] == "fast"]; slow = [r for r in el if r["cadence"] == "slow"]
    unk = [r for r in el if r["cadence"] not in ("fast", "slow")]
    pub = A_pub["energyPackets"]["strata"]
    # gate 1: reproduction of the published group blocks with the same code path
    rf, rs_ = jnorm(EP.stratum_block(fast)), jnorm(EP.stratum_block(slow))
    g1 = {"fast": rf == jnorm(pub["fast"]), "slow": rs_ == jnorm(pub["slow"])}
    gates["packets"] = {"reproduction": g1}
    comp = jnorm(EP.stratum_block(fast + slow))
    # gate 2: reconciliation (drives, runs) and day union (one cluster per distinct day)
    dfs, dss = {r["day"] for r in fast}, {r["day"] for r in slow}
    rec = {"nDrives": comp["nDrives"] == rf["nDrives"] + rs_["nDrives"], "nRunsAll": comp["nRunsAll"] == rf["nRunsAll"] + rs_["nRunsAll"], "nRunsComplete": comp["nRunsComplete"] == rf["nRunsComplete"] + rs_["nRunsComplete"],
           "nDaysIsUnion": comp["nDays"] == len(dfs | dss)}
    gates["packets"]["reconciliation"] = rec
    # gate 3: mixture identity of the histogram quantiles (one bin) and of the share ratios (ratio of sums within the envelope)
    breaches, checked = [], 0
    for side in ("overall", "discharge", "charge"):
        for nm in ("energyWh", "durationS"):
            for kind in ("completeOnly", "allRunsCensoredAsLowerBounds"):
                for q in ("median", "p90", "p99"):
                    try:
                        c_, a_, b_ = comp[side][nm][kind][q], rf[side][nm][kind][q], rs_[side][nm][kind][q]
                    except KeyError:
                        continue
                    if not (c_ and a_ and b_):
                        continue
                    checked += 1
                    if not hist_in_bins(c_["value"], a_["value"], b_["value"]):
                        breaches.append([side, nm, kind, q])
        for th in EP.THRESH_WH:
            for sh_ in ("countSharePct", "energySharePct"):
                try:
                    c_, a_, b_ = (x[side][f"below{th:g}Wh"][sh_]["pct"] for x in (comp, rf, rs_))
                except KeyError:
                    continue
                if None in (c_, a_, b_):
                    continue
                checked += 1
                if not (min(a_, b_) - 1e-3 <= c_ <= max(a_, b_) + 1e-3):
                    breaches.append([side, th, sh_])
    gates["packets"]["mixtureIdentity"] = {"checked": checked, "breaches": breaches, "pass": not breaches}
    gates["packets"]["oneClusterRule"] = {"unionDays": len(dfs | dss), "daysWithBothGroups": len(dfs & dss), "pass": bool(rec["nDaysIsUnion"])}
    # mix (run share and drive share both printed; they differ by construction)
    runs_f = sum(len(r["base"]["wh"]) for r in fast); runs_s = sum(len(r["base"]["wh"]) for r in slow)
    wh_f = sum(sum(r["base"]["wh"]) for r in fast); wh_s = sum(sum(r["base"]["wh"]) for r in slow)
    mix = {"fastRunSharePct": share_pct(runs_f, runs_s), "fastDriveSharePct": share_pct(len(fast), len(slow)), "fastRunEnergySharePct": share_pct(wh_f, wh_s), "fastDaySharePct": share_pct(len(dfs), len(dss)),
           "runsFast": runs_f, "runsSlow": runs_s, "drivesFast": len(fast), "drivesSlow": len(slow)}
    # F7 across the drawn subsets (overall / discharge / charge): drive share (label rule) and run share (report-only)
    def side_share(side_sign):
        nf = sum(1 for r in fast if any((s > 0 if side_sign > 0 else s < 0) for s in r["base"]["sign"]))
        ns = sum(1 for r in slow if any((s > 0 if side_sign > 0 else s < 0) for s in r["base"]["sign"]))
        rf_ = sum(sum(1 for s in r["base"]["sign"] if (s > 0 if side_sign > 0 else s < 0)) for r in fast)
        rs2 = sum(sum(1 for s in r["base"]["sign"] if (s > 0 if side_sign > 0 else s < 0)) for r in slow)
        return share_pct(nf, ns), share_pct(rf_, rs2)
    sd, sc = side_share(1), side_share(-1)
    drive_sh = [mix["fastDriveSharePct"], sd[0], sc[0]]; run_sh = [mix["fastRunSharePct"], sd[1], sc[1]]
    f7 = {"driveShare": f7_spread(drive_sh), "runShareReportOnly": f7_spread(run_sh), "subsets": ["overall", "discharge", "charge"], "driveSharePctBySubset": drive_sh, "runSharePctBySubset": run_sh}
    sens = weighted_packet_sensitivity(EP, fast, slow)
    # F5 on the headline discharge complete-only energy quantiles
    f5 = {}
    for q in ("median", "p90", "p99"):
        try:
            p = comp["discharge"]["energyWh"]["completeOnly"][q]; s_ = sens["rows"]["discharge"]["energyWh"][q]
            hw = None if not p or not p.get("ci95") else (p["ci95"][1] - p["ci95"][0]) / 2.0
            f5[q] = None if hw is None or s_["value"] is None else bool(abs(s_["value"] - p["value"]) > hw)
        except (KeyError, TypeError):
            f5[q] = None
    head = lambda b: {"dischargeEnergyWhCompleteOnly": (b.get("discharge") or {}).get("energyWh", {}).get("completeOnly"), "below1WhEnergyShare": ((b.get("overall") or {}).get("below1Wh") or {}).get("energySharePct")}
    return {"block": comp, "groups": {"fast": {"nDrives": rf["nDrives"], "nDays": rf["nDays"], "nRunsAll": rf["nRunsAll"], "headline": head(rf)}, "slow": {"nDrives": rs_["nDrives"], "nDays": rs_["nDays"], "nRunsAll": rs_["nRunsAll"], "headline": head(rs_)}},
            "population": {"groups": ["fast", "slow"], "excludedNeitherGroup": {"drives": len(unk), "reason": "regime unknown (spec 4.1)"}, "daysWithBothGroups": len(dfs & dss), "unionDays": len(dfs | dss)},
            "mix": mix, "flags": {"F5": f5, "F7": f7, "F2": "notApplicable", "F1": "notApplicable"}, "sensitivities": {"driveShareWeighted": sens}}


# ------------------------------------------------------------------------------------------------ window
def weighted_window_sensitivity(WU, fast, slow, soc_cap=2.1):
    """Equal-group-weight mixture (spec section 7): weighted median of R and weighted share of drives with share >= 1.0 at 2.1 kWh, each group 50 %; day-clustered bootstrap with the group weights re-normalised in each draw."""
    def vals(rs):
        ku = np.array([r["rec"]["kwh"]["upper"] for r in rs]); gr = np.array([r["gross"] for r in rs]); ok = ku > 0
        return ku, gr, ok
    parts = {}
    for g, rs in (("fast", fast), ("slow", slow)):
        ku, gr, ok = vals(rs)
        parts[g] = {"days": [r["day"] for r in rs], "R": np.where(ok, gr / np.where(ok, ku, 1.0), np.nan), "f": (ku / soc_cap >= 1.0).astype(float)}
    days = sorted(set(parts["fast"]["days"]) | set(parts["slow"]["days"]))
    byd = {g: {d: (parts[g]["R"][[i for i, x in enumerate(parts[g]["days"]) if x == d]], parts[g]["f"][[i for i, x in enumerate(parts[g]["days"]) if x == d]]) for d in days} for g in parts}
    def stat(cnt):
        Rv, Wv, Fv = [], [], []
        for g in ("fast", "slow"):
            r = np.concatenate([np.tile(byd[g][d][0], int(c)) for d, c in zip(days, cnt) if c > 0]) if cnt.sum() else np.array([])
            f = np.concatenate([np.tile(byd[g][d][1], int(c)) for d, c in zip(days, cnt) if c > 0]) if cnt.sum() else np.array([])
            if not len(f):
                return None
            ok = np.isfinite(r)
            Rv.append(r[ok]); Fv.append(f)
        medR = None
        if len(Rv[0]) and len(Rv[1]):
            vv = np.concatenate(Rv); ww = np.concatenate([np.full(len(Rv[0]), 0.5 / len(Rv[0])), np.full(len(Rv[1]), 0.5 / len(Rv[1]))])
            medR = wquantile(vv, ww, 0.5)
        sh = 0.5 * Fv[0].mean() + 0.5 * Fv[1].mean()
        return medR, float(sh)
    pt = stat(np.ones(len(days)))
    rng = np.random.default_rng(42); idx = rng.integers(0, len(days), size=(4000, len(days)))
    bs = [stat(np.bincount(r, minlength=len(days))) for r in idx]
    medb = [b[0] for b in bs if b and b[0] is not None]; shb = [b[1] for b in bs if b]
    ci = lambda x: None if len(days) < 5 or not x else [round(float(np.quantile(x, 0.025)), 4), round(float(np.quantile(x, 0.975)), 4)]
    return {"definition": "equal-group-weight mixture: weighted percentiles with each cadence regime weighted 50 %; group weights re-normalised within each bootstrap draw", "medianR": {"value": None if pt is None or pt[0] is None else round(pt[0], 4), "ci95": ci(medb)},
            "shareDrivesAtLeast1At2p1": {"value": None if pt is None else round(pt[1], 4), "ci95": ci(shb)}}


def build_window(WU, EP, dm, recs, stats, A_pub, gates):
    import numpy as _n
    base = [r for r in recs.values() if r.get("ok") and not r["excluded"] and r["canonClean"]]
    el = [r for r in base if r["socMin"] is not None and r["socMax"] is not None and r["gross"] is not None]
    soc_range = {"widthPoints": round(float(_n.percentile([r["socMax"] for r in el], 99.5) - _n.percentile([r["socMin"] for r in el], 0.5)), 3),
                 "lowP0_5": round(float(_n.percentile([r["socMin"] for r in el], 0.5)), 3), "highP99_5": round(float(_n.percentile([r["socMax"] for r in el], 99.5)), 3), "label": "observed range, not a BMS limit"}
    fast = [r for r in el if r["cadence"] == "fast"]; slow = [r for r in el if r["cadence"] == "slow"]
    unk = [r for r in el if r["cadence"] not in ("fast", "slow")]
    pub = A_pub["windowUse"]["strata"]
    rf, rs_ = jnorm(WU.stratum_block(fast, soc_range)), jnorm(WU.stratum_block(slow, soc_range))
    gates["window"] = {"reproduction": {"fast": rf == jnorm(pub["fast"]), "slow": rs_ == jnorm(pub["slow"])}}
    comp = jnorm(WU.stratum_block(fast + slow, soc_range))
    dfs, dss = {r["day"] for r in fast}, {r["day"] for r in slow}
    rec = {"nDrives": comp["nDrives"] == rf["nDrives"] + rs_["nDrives"], "nDaysIsUnion": comp["nDays"] == len(dfs | dss)}
    gates["window"]["reconciliation"] = rec
    # mixture identity: sample percentiles of the per-drive values within the gap between the bracketing order statistics
    up = lambda rs: np.array([r["rec"]["ah"]["upper"] for r in rs]); pts = lambda rs: np.array([r["socMax"] - r["socMin"] for r in rs])
    breaches, checked = [], 0
    for nm, fn, key in (("netChargeExcursionAhUpper", up, "referenceFree"), ("reportedSocExcursionPoints", pts, "referenceFree")):
        for q in (50, 90, 95):
            c_ = comp[key][nm][f"p{q}"]["value"]; a_ = rf[key][nm][f"p{q}"]["value"]; b_ = rs_[key][nm][f"p{q}"]["value"]
            checked += 1
            if not pooled_pct_in_gap(fn(fast + slow), c_, a_, b_):
                breaches.append([nm, q])
    for th in ("0.25", "0.5", "1.0"):
        a_, b_, c_ = (x["assumedWindow"]["2.1"][f"drivesWithShareAtLeast{th}"]["share"] for x in (rf, rs_, comp))
        checked += 1
        if not (min(a_, b_) - 1e-3 <= c_ <= max(a_, b_) + 1e-3):
            breaches.append(["share", th])
    gates["window"]["mixtureIdentity"] = {"checked": checked, "breaches": breaches, "pass": not breaches}
    gates["window"]["oneClusterRule"] = {"unionDays": len(dfs | dss), "daysWithBothGroups": len(dfs & dss), "pass": bool(rec["nDaysIsUnion"])}
    mix = {"fastDriveSharePct": share_pct(len(fast), len(slow)), "fastDaySharePct": share_pct(len(dfs), len(dss)), "drivesFast": len(fast), "drivesSlow": len(slow)}
    subsets = {"all": share_pct(len(fast), len(slow))}
    for m in WU.MIN_ELIG_S:
        subsets["atLeast%ds" % int(m)] = share_pct(sum(1 for r in fast if r["durationS"] >= m), sum(1 for r in slow if r["durationS"] >= m))
    f7 = dict(f7_spread(list(subsets.values())), driveSharePctBySubset=subsets, subsets=list(subsets))
    sens = weighted_window_sensitivity(WU, fast, slow)
    t = comp["throughputOverExcursion"]
    hw = None if not t.get("ci95") else (t["ci95"][1] - t["ci95"][0]) / 2.0
    f5 = {"medianR": None if hw is None or sens["medianR"]["value"] is None else bool(abs(sens["medianR"]["value"] - t["median"]) > hw)}
    s21 = comp["assumedWindow"]["2.1"]["drivesWithShareAtLeast1.0"]
    hw2 = None if not s21.get("ci95") else (s21["ci95"][1] - s21["ci95"][0]) / 2.0
    f5["shareAtLeast1At2p1"] = None if hw2 is None or sens["shareDrivesAtLeast1At2p1"]["value"] is None else bool(abs(sens["shareDrivesAtLeast1At2p1"]["value"] - s21["share"]) > hw2)
    f3 = {cap: {"compiled": t["verdictAtCap" + cap], "fast": rf["throughputOverExcursion"]["verdictAtCap" + cap], "slow": rs_["throughputOverExcursion"]["verdictAtCap" + cap]} for cap in ("1.5", "2.1")}
    for cap, d in f3.items():
        d["differsFromStratum"] = bool(d["compiled"] != d["fast"] or d["compiled"] != d["slow"])
    comp_out = {k: v for k, v in comp.items() if k != "perDrive"}
    comp_out["socVersusCharge"] = dict(comp.get("socVersusCharge", {}), mixtureSensitive=True, payloadOnly=True)
    return {"block": comp_out, "groups": {"fast": {"nDrives": rf["nDrives"], "nDays": rf["nDays"], "medianR": rf["throughputOverExcursion"]["median"], "ci95": rf["throughputOverExcursion"]["ci95"]},
                                          "slow": {"nDrives": rs_["nDrives"], "nDays": rs_["nDays"], "medianR": rs_["throughputOverExcursion"]["median"], "ci95": rs_["throughputOverExcursion"]["ci95"]}},
            "population": {"groups": ["fast", "slow"], "excludedNeitherGroup": {"drives": len(unk), "reason": "regime unknown (spec 4.1)"}, "daysWithBothGroups": len(dfs & dss), "unionDays": len(dfs | dss)},
            "mix": mix, "flags": {"F3": {"verdictDiffersFromStratum": f3, "payloadOnly": True}, "F5": f5, "F7": f7, "F2": "notApplicable", "F1": "notApplicable"},
            "sensitivities": {"equalGroupWeight": sens}, "verdict": {"payloadOnly": True, "displayText": "Window-use verdict given per cadence stratum only."}}


# ------------------------------------------------------------------------------------------------ build
def build(A=None):
    import energy_packets as EP
    import window_use as WU
    A = A if A is not None else json.load(open("summary_arrays.json", encoding="utf-8"))
    md5 = hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest()
    gates = {"tolerance": "exact reproduction (json equality); reconciliation exact; histogram quantiles within one 0.02-decade bin; sample percentiles within the bracketing order-statistic gap"}
    dm, recs_p, stats_p = EP.load_records()
    P = build_packets(EP, dm, recs_p, stats_p, A, gates)
    dm2, recs_w, stats_w = WU.load_records()
    W = build_window(WU, EP, dm2, recs_w, stats_w, A, gates)
    ok = lambda g: all(bool(v) if not isinstance(v, dict) else bool(v.get("pass", all(v.values()))) for v in g.values() if not isinstance(v, str))
    for k in ("packets", "window"):
        g = gates[k]
        g["reproduction"]["pass"] = all(g["reproduction"].values()) if all(isinstance(x, bool) for x in g["reproduction"].values()) else g["reproduction"].get("pass", False)
        g["reconciliation"]["pass"] = all(x for x in g["reconciliation"].values() if isinstance(x, bool))
        g["pass"] = bool(g["reproduction"]["pass"] and g["reconciliation"]["pass"] and g["mixtureIdentity"]["pass"] and g["oneClusterRule"]["pass"])
    gates["pass"] = bool(gates["packets"]["pass"] and gates["window"]["pass"])
    common = {"milestone": "M856", "spec": SPEC, "specSha256": spec_sha(), "masterMd5": md5, "heldCells": [],
              "disclosures": ["a mixture of two logger cadences; descriptive and unadjusted for confounding (temperature, season, SOC, speed, route, date and the cadence move together)",
                              "not a correction and not comparable with a single-cadence value; no fast-versus-slow difference is drawn or worded"]}
    labP = "Both cadences (compiled): fast and slow logger cadence regimes combined; fast share X % of runs, Y % of drives. A mixture of two logger cadences, not a correction and not comparable with a single-cadence value."
    labW = labP + " Window-use verdict given per cadence stratum only."
    pk = dict(common, groupDefinition="cadence_regime.csv regime (fast / slow); compiled = union of the two eligible populations (unknown regime excluded)", label=labP, gates=gates["packets"],
              disclosures=common["disclosures"] + ["the run count depends on the logger cadence (more samples, more and shorter runs): the run share and the drive share of the fast regime differ by construction and both are printed", "censoring is length-biased; complete-only quantiles are biased low"],
              refresh="recomputed at every ingestion by the stage cadence_compiled (needs energy_packets, window_use)", **P)
    wn = dict(common, groupDefinition="cadence_regime.csv regime (fast / slow); compiled = union of the two eligible populations (unknown regime excluded)", label=labW, gates=gates["window"],
              disclosures=common["disclosures"] + ["CAP_KWH = 2.1 is verified:false and unchanged", "the compiled window-use verdict is computed and kept payload-only; the display says the verdict is given per cadence stratum only"],
              refresh="recomputed at every ingestion by the stage cadence_compiled (needs energy_packets, window_use)", **W)
    return {"energyPacketsCompiled": pk, "windowUseCompiled": wn, "gates": gates}


def main(argv):
    if not frozen_ok():
        raise SystemExit("refusing to run: CHANGELOG.md does not carry 'M856 spec sha256 %s' (spec section 6)" % spec_sha())
    res = build()
    if "--out" in argv:
        with open(argv[argv.index("--out") + 1], "w", encoding="utf-8", newline="\n") as f:
            json.dump(res, f, indent=1, ensure_ascii=False, default=float)
    print(json.dumps({"gates": res["gates"]}, default=float)[:1500])
    if not res["gates"]["pass"]:
        print("STOP: a hard gate failed; the compiled output must not be read or spliced")
        return 2
    if "--splice" in argv:
        import m856_splice as SC
        SC.splice_keys({"energyPacketsCompiled": (res["energyPacketsCompiled"], "M856: derived by tools/cadence_compiled.py from the raw bytes through the packet cache; additive compiled (both-cadence) view; descriptive mixture, not a correction"),
                        "windowUseCompiled": (res["windowUseCompiled"], "M856: derived by tools/cadence_compiled.py from the raw bytes through the window cache; additive compiled (both-cadence) view; verdict payload-only; descriptive mixture, not a correction")})
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
