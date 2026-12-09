#!/usr/bin/env python3
"""M858 (analyses/M858_spec.md Rev 3): arrays-only refresh of the Engine RPM Distribution on the one engine On/Off rule (rpm > 400): `rpmDistribution` (primary, rule400), additive `rpmDistributionSensitivity300` (former basis),
`seasonalCharts.charts.RpmDistribution.data.*`, `engineRpmUnification.rpmDistributionNote`, `rpmOptBand.formerBasisNote`, and (only if gate A6 exceeds its pre-registered tolerance) the `engineStateMachine.methodology` clause.

Pattern (CLAUDE.md additive splice): NO run_pipeline(), NO compute_drive_summary_v6 CLI. drive_master.csv is read-only (MD5 asserted before and after). One streaming pass over the cached frames feeds ONE released _RawAccum for all drives and ONE per
thermal cohort; each accumulator carries BOTH histogram conventions (former300 and rule400, compute_summary_arrays.rpm_hist_bins). Order is binding:
  1. the integer-second TARGET vector (spec section 2.2) is computed from the stored former histogram columns of engine_on_rule_sidecar.csv, dated and hashed into analyses/M858_target.json BEFORE the builder runs;
  2. gate A1: the former300 output must reproduce the stored payload byte for byte (canonical JSON; only the additive outOfRange* leaves are ignored). If A1 fails the tool stops, writes the A1 difference ONLY and never opens the rule400 output;
  3. A2-A6, the isolation diff (every changed leaf is listed; any leaf outside the pre-registered set fails the milestone), then --splice.
Modes: --check (writes analyses/M858_result.json, no payload write) | --splice (check + splice; refuses on any failed gate).
Usage: PYTHONUTF8=1 XT_RAW_DIR=$PWD/raw python tools/m858_rpm_dist_refresh.py --check|--splice"""
import copy, datetime, hashlib, json, os, re, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import compute_summary_arrays as C
import drive_raw_cache as drc
import engine_on_rule as ER

ARR = os.path.join(ROOT, "summary_arrays.json")
OUT = os.path.join(ROOT, "analyses", "M858_result.json")
TARGET = os.path.join(ROOT, "analyses", "M858_target.json")
SPEC = "analyses/M858_spec.md"
CLASSES = ("urban", "mixed", "mixed_highway", "highway")
NB = len(C.RPM_HIST_EDGES) - 1
ADDITIVE_COV = ("outOfRangeSeconds", "outOfRangeBelow0Seconds", "outOfRangeAbove6000Seconds")
# pre-registered set of leaves allowed to change inside a rpmDistribution-shaped block (spec section 4)
ALLOWED = re.compile(r"^/(bins\[[01]\]|pooledHours\[[01]\]|pooledPct\[[01]\]|byClass/[a-z_]+/(hours|pct)\[[01]\]|params/(engineOnThresholdRpm|basis|engineOffRule|binBoundary|formerBasisKey)|coverage/outOfRange\w+)$")
PROV_OLD = (
    "Bins: a dedicated <300 rpm bucket (bin 0 of the stored histogram; since "
    "M845 the engine-on blocks use the project rule rpm > 400), 300-800 idle/crank, then "
    "400 rpm-wide bins to 4500+. Pooled + per-CLASS_ORDER-class + a ")
PROV_NEW = (
    "Bins (M858, owner 2026-12-08: the one engine On/Off rule): bin 0 = engine-off proxy "
    "(rpm <= 400, closed, tools/engine_on_rule.py), bin 1 = transient above the rule up to "
    "1400 rpm, then the M83/M205/M218 edges from 1400 rpm upward (13 bins); the former basis "
    "(bin 0 below the 300 rpm edge) is the labelled sensitivity rpmDistributionSensitivity300. Pooled + per-CLASS_ORDER-class + a ")
NOTE_OLD = (
    "the stored occupancy histogram keeps its bin edges (bin 0 = below 300 rpm); only the engine-on blocks moved to rpm > 400")


def md5(p):
    return hashlib.md5(open(p, "rb").read()).hexdigest()


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def canon(o):
    return json.dumps(json.loads(json.dumps(o, default=float)), sort_keys=True, ensure_ascii=False)


def strip_additive(b):
    b = copy.deepcopy(b)
    for k in ADDITIVE_COV:
        (b.get("coverage") or {}).pop(k, None)
    return b


def leaves(a, b, path=""):
    """list of leaf paths where a and b differ (dicts by key, lists by index)"""
    out = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k not in a or k not in b:
                out.append(f"{path}/{k}")
            else:
                out += leaves(a[k], b[k], f"{path}/{k}")
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            out += leaves(x, y, f"{path}[{i}]")
    elif canon(a) != canon(b):
        out.append(path)
    return out


def hrs(v):
    return [round(float(x) / 3600, 3) for x in v]


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def load_cohort_labels():
    reg = pd.read_csv("seasonal_drive_master.csv", low_memory=False)[["file", "thermal_regime"]]
    return dict(zip(reg.file, reg.thermal_regime))


def build_target(dm, S):
    """spec 2.2: integer-second target vectors from the stored FORMER histogram columns of the sidecar (script-written, same corpus); written and hashed BEFORE any builder run"""
    sc = pd.read_csv("engine_on_rule_sidecar.csv", dtype={"sha256": str})
    meta = json.load(open("engine_on_rule_sidecar.meta.json", encoding="utf-8"))
    import engine_on_rule_block as EOR
    assert meta["rowFnSha256"] == EOR._src_hash(), "sidecar is stale against its row function"
    assert sorted(sc.file) == sorted(dm.file), "sidecar files differ from the master"
    sc = sc.set_index("file").loc[list(dm.file)].reset_index()
    H = sc[["h%d" % k for k in range(NB)]].values.astype(np.int64)
    band = (sc["ge300"].values - sc["gt400"].values).astype(np.int64)
    T = H.copy(); T[:, 0] += band; T[:, 1] -= band
    n_above = sc["gt6000"].values.astype(np.int64)
    n_below = (sc["n_valid"].values - H.sum(1) - n_above).astype(np.int64)
    assert (T >= 0).all() and (n_below >= 0).all()
    cls = dm["drive_type"].fillna("unknown").values
    lab = sc["file"].map(load_cohort_labels()).fillna("unclassified").values
    grp = {"pooled": np.ones(len(sc), bool)}
    grp.update({"class:" + k: cls == k for k in CLASSES})
    grp.update({"cohort:" + k: lab == k for k in sorted(set(lab))})
    tg = {g: {"rule400": T[m].sum(0).tolist(), "former300": H[m].sum(0).tolist(), "bandSeconds": int(band[m].sum()), "nAbove6000": int(n_above[m].sum()), "nBelow0": int(n_below[m].sum()),
              "validSeconds": int(sc["n_valid"].values[m].sum()), "engineOnSeconds": int(sc["gt400"].values[m].sum()), "nDrives": int(m.sum())} for g, m in grp.items()}
    body = {"perDriveRule400": {f: t for f, t in zip(sc.file, T.tolist())}, "groups": tg}
    h = hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()
    rec = {"milestone": "M858", "spec": SPEC, "specSha256": sha(SPEC), "generatedAt": now(), "masterMd5": md5("drive_master.csv"), "sidecarSha256": sha("engine_on_rule_sidecar.csv"),
           "method": "target rule400 = former h0 + band, h1 - band, h2..h12 unchanged; band = ge300 - gt400 per drive (engine_on_rule_sidecar.csv, script-written); summed over drives per group; computed before the builder ran",
           "targetSha256": h, "groups": tg, "perDriveRule400Sha256": hashlib.sha256(json.dumps(body["perDriveRule400"], sort_keys=True).encode()).hexdigest()}
    json.dump(rec, open(TARGET, "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
    return rec, body["perDriveRule400"], sc


def run_builders(dm, fl, labels):
    """one pass: frames -> acc_top (all drives) and acc_c[cohort]; per-drive deltas of both conventions are recorded from the accumulators themselves"""
    dist = dict(zip(dm["file"], dm["distance_km"])); cond = dict(zip(dm["file"], dm["drive_type"]))
    lab = {fn: C._day_label(dm, dm.index[dm["file"] == fn][0]) for fn in dm["file"]}
    top = C._RawAccum()
    coh = {}
    per = {}
    for fn in dm["file"]:
        df = fl(fn)
        if df is None:
            continue
        r0, f0 = top.rpm_hist_total_rule.copy(), top.rpm_hist_total.copy()
        b0, a0 = top.rpm_oor_below, top.rpm_oor_above
        top.add(df.copy(), dist.get(fn), cond.get(fn), lab.get(fn), fn)
        per[fn] = {"rule400": (top.rpm_hist_total_rule - r0).astype(np.int64).tolist(), "former300": (top.rpm_hist_total - f0).astype(np.int64).tolist(), "below": top.rpm_oor_below - b0, "above": top.rpm_oor_above - a0}
        c = labels.get(fn)
        if c is not None:
            if c not in coh:
                coh[c] = C._RawAccum()
            coh[c].add(df.copy(), dist.get(fn), cond.get(fn), lab.get(fn), fn)
    return top, coh, per


def main():
    mode = "--splice" if "--splice" in sys.argv else "--check"
    t0 = time.time()
    md5_before = md5("drive_master.csv")
    S = json.load(open(ARR, encoding="utf-8"))
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    res = {"milestone": "M858", "mode": mode, "spec": SPEC, "specSha256": sha(SPEC), "masterMd5": md5_before, "nDrives": int(len(dm)), "scriptSha256": sha("tools/m858_rpm_dist_refresh.py"),
           "builderSha256": sha("compute_summary_arrays.py"), "generatedAt": now()}
    tgt, per_target, sc = build_target(dm, S)
    res["target"] = {"file": "analyses/M858_target.json", "sha256": sha("analyses/M858_target.json"), "targetSha256": tgt["targetSha256"], "generatedAt": tgt["generatedAt"]}
    fl = drc.make_frame_loader()
    labels = load_cohort_labels()
    top, coh, per = run_builders(dm, fl, labels)
    T_top = top.finalize()
    T_coh = {c: a.finalize() for c, a in coh.items()}
    res["seconds"] = {"builder": round(time.time() - t0, 1)}
    SC = S["seasonalCharts"]["charts"]["RpmDistribution"]["data"]
    # ---- A1: former300 reproduces the stored payload byte for byte (canonical JSON), BEFORE the rule400 output is read ----
    def former_full(T):
        sens = {k: v for k, v in T["rpmDistributionSensitivity300"].items() if k not in ("label", "splitsNote")}
        for k in ("fuelled", "motored", "fuelledLoadProxy"):
            sens[k] = T["rpmDistribution"][k]
        return strip_additive(sens)
    a1 = {"pooled": leaves(former_full(T_top), S["rpmDistribution"])}
    T_coh_all = dict(T_coh); T_coh_all["all"] = T_top       # the 'all' cohort of the seasonal chart is the all-rows build (parity allMatchesPrimary), here the same accumulator
    for c, T in T_coh_all.items():
        a1["cohort:" + c] = leaves(former_full(T), SC[c]) if SC.get(c) else ["stored cohort missing"]
    a1_pass = all(not v for v in a1.values())
    res["A1"] = {"gate": "former300 build reproduces the stored rpmDistribution and seasonalCharts RpmDistribution.data (all cohorts), canonical JSON, additive outOfRange leaves ignored", "passed": bool(a1_pass),
                 "differingLeaves": {k: v[:40] for k, v in a1.items() if v}, "nDifferingLeaves": {k: len(v) for k, v in a1.items()}}
    if not a1_pass:
        res["STOP"] = "A1 failed: rule400 output NOT opened; report as provenance sensitivity (M366 wording) and escalate to the Director"
        json.dump(res, open(OUT, "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False, default=float)
        print(json.dumps(res["A1"], indent=1)[:3000]); sys.exit(3)
    # ---- rule400 output opened only now ----
    P = T_top["rpmDistribution"]
    Sens = T_top["rpmDistributionSensitivity300"]
    # A2: bins >= 1400, splits, existing coverage leaves
    def a2_diff(Pn, Sn):
        d = []
        d += leaves(Pn["bins"][2:], Sn["bins"][2:], "bins")
        for k in ("pooledHours", "pooledPct"):
            d += leaves(Pn[k][2:], Sn[k][2:], k)
        for c in Sn["byClass"]:
            for k in ("hours", "pct"):
                d += leaves(Pn["byClass"][c][k][2:], Sn["byClass"][c][k][2:], f"byClass/{c}/{k}")
        assert set(Pn["byClass"]) == set(Sn["byClass"])
        for k in ("fuelled", "motored", "fuelledLoadProxy"):
            d += leaves(Pn[k], Sn[k], k)
        cov = {k: v for k, v in Pn["coverage"].items() if k not in ADDITIVE_COV}
        d += leaves(cov, Sn["coverage"], "coverage")
        return d
    storedB = S["rpmDistribution"]
    a2 = {"pooled": a2_diff(P, storedB)}
    NEWC = {c: T_coh_all[c]["rpmDistribution"] for c in T_coh_all}
    for c, Pc in NEWC.items():
        a2["cohort:" + c] = a2_diff(Pc, SC[c])
    res["A2"] = {"gate": "bins 2..12, fuelled / motored / fuelledLoadProxy, existing coverage leaves identical to the stored block (pooled, byClass, every cohort)", "passed": bool(all(not v for v in a2.values())),
                 "differingLeaves": {k: v for k, v in a2.items() if v}}
    # A3: known answer in integer seconds
    groups = {"pooled": (top.rpm_hist_total_rule, top.rpm_hist_total, top.rpm_oor_below, top.rpm_oor_above)}
    for c, a in coh.items():
        groups["cohort:" + c] = (a.rpm_hist_total_rule, a.rpm_hist_total, a.rpm_oor_below, a.rpm_oor_above)
    for k in CLASSES:
        groups["class:" + k] = (top.rpm_hist_by_class_rule[k], top.rpm_hist_by_class[k], None, None)
    a3 = {"perGroup": {}, "perDrive": {}}
    for g, (r, f, nb, na) in groups.items():
        t = tgt["groups"].get(g)
        if t is None:
            a3["perGroup"][g] = "no target group"; continue
        ok = bool(r.astype(np.int64).tolist() == t["rule400"] and f.astype(np.int64).tolist() == t["former300"] and (nb is None or (int(nb) == t["nBelow0"] and int(na) == t["nAbove6000"])))
        a3["perGroup"][g] = {"secondsEqualTarget": ok, "ruleBinsSeconds": r.astype(np.int64).tolist(), "bandSeconds": t["bandSeconds"]}
    bad = [fn for fn, v in per.items() if v["rule400"] != per_target.get(fn)]
    a3["perDrive"] = {"nDrives": len(per), "nTargetDrives": len(per_target), "nDifferent": len(bad), "different": bad[:10]}
    ph, sh = np.array(P["pooledHours"]), np.array(storedB["pooledHours"])
    band_h = tgt["groups"]["pooled"]["bandSeconds"] / 3600
    a3["roundingVsStored"] = {"bin0": abs(ph[0] - (sh[0] + band_h)), "bin1": abs(ph[1] - (sh[1] - band_h)), "tol": 0.001}
    a3["hoursEqualRoundedSeconds"] = bool(P["pooledHours"] == hrs(tgt["groups"]["pooled"]["rule400"]))
    a3["pairedFormerSeconds"] = bool(Sens["pooledHours"] == storedB["pooledHours"])
    res["A3"] = {"gate": "rule400 integer seconds equal the pre-registered target per drive, per class, per cohort, pooled; hours = round(seconds/3600, 3)", **a3,
                 "passed": bool(all(isinstance(v, dict) and v["secondsEqualTarget"] for v in a3["perGroup"].values()) and not bad and len(per) == len(per_target) and a3["hoursEqualRoundedSeconds"]
                                and a3["roundingVsStored"]["bin0"] <= 0.001 + 1e-9 and a3["roundingVsStored"]["bin1"] <= 0.001 + 1e-9 and a3["pairedFormerSeconds"])}
    # A4: identity with engineOnRule and share consistency
    EOR_ = S["engineOnRule"]
    a4 = {}
    def eor_group(g):
        if g == "pooled": return EOR_["pooled"]
        kind, k = g.split(":")
        return (EOR_["byClass"] if kind == "class" else EOR_["byCohort"]).get(k)
    for g, (r, f, nb, na) in groups.items():
        e = eor_group(g); t = tgt["groups"].get(g)
        if e is None:
            a4[g] = "no engineOnRule group"; continue
        r = r.astype(np.int64)
        N_above, N_below = t["nAbove6000"], t["nBelow0"]
        id1 = int(r[1:].sum()) == e["engineOnSeconds"] - N_above
        id2 = int(r[0]) == e["validSeconds"] - e["engineOnSeconds"] - N_below
        blk = P if g == "pooled" else (P["byClass"][g.split(":")[1]] if g.startswith("class") else NEWC[g.split(":")[1]])
        pct0 = blk["pooledPct"][0] if "pooledPct" in blk else blk["pct"][0]
        comp = 100 - e["engineOnPctOfValid"]["pct"]
        a4[g] = {"sumBins1to12Eq": bool(id1), "bin0Eq": bool(id2), "nAbove6000": N_above, "nBelow0": N_below, "bin0PctVsComplementPp": round(abs(pct0 - comp), 4), "within0p05": bool(abs(pct0 - comp) <= 0.05)}
    res["A4"] = {"gate": "section 2.2 identity vs S.engineOnRule (engineOnSeconds, validSeconds, N_above, N_below) and bin-0 share vs 100 - engineOnPctOfValid within 0.05 pp", "perGroup": a4,
                 "passed": bool(all(isinstance(v, dict) and v["sumBins1to12Eq"] and v["bin0Eq"] and v["within0p05"] for v in a4.values())),
                 "outOfRange": {"below0": int(top.rpm_oor_below), "above6000": int(top.rpm_oor_above)}}
    # A6: engineStateMachine claim, tolerance 0.1 pp
    esm = 100 * S["engineStateMachine"]["occupancy"]["off"]["pooled"]
    gap = abs(esm - P["pooledPct"][0])
    res["A6"] = {"tolerancePp": 0.1, "engineStateMachineOffPooledPct": round(esm, 4), "newPooledPct0": P["pooledPct"][0], "gapPp": round(gap, 4), "withinTolerance": bool(gap <= 0.1),
                 "branch": "string unchanged" if gap <= 0.1 else "clause rewritten (listed in the isolation diff)",
                 "engineStateMachineRule": "no occupancy.off leaf in engineStateMachineRule (report only)" if "occupancy" not in S.get("engineStateMachineRule", {}) else "see payload"}
    # ---- build the spliced payload and the isolation diff ----
    new = copy.deepcopy(S)
    new["rpmDistribution"] = P
    new["rpmDistributionSensitivity300"] = Sens
    for c, Pc in NEWC.items():
        new["seasonalCharts"]["charts"]["RpmDistribution"]["data"][c] = Pc
    EU = new["engineRpmUnification"]
    assert EU["rpmDistributionNote"] == NOTE_OLD
    EU["rpmDistributionNote"] = ("M858 (owner 2026-12-08): the occupancy histogram is on the one engine On/Off rule too: bin 0 = engine-off proxy (rpm <= %d, closed, tools/engine_on_rule.py), bin 1 = transient above the rule; "
                                 "the former basis (bin 0 = rpm < 300) is kept as the labelled sensitivity rpmDistributionSensitivity300" % int(ER.THRESHOLD_RPM))
    import rpm_opt_band as _OB
    new["rpmOptBand"]["formerBasisNote"] = _OB.FORMER_BASIS_NOTE
    if gap > 0.1:
        m = new["engineStateMachine"]["methodology"]
        assert m.count(C._ESM_OFF_CLAUSE_FORMER) == 1
        new["engineStateMachine"]["methodology"] = m.replace(C._ESM_OFF_CLAUSE_FORMER, C._ESM_OFF_CLAUSE)       # same text the builder now writes (code and payload agree); the gap itself is script-written in the result JSON
    pv = new["_provenance"]["current_basis_recompute"]["rpmDistribution"]        # the builder text (compute_summary_arrays.py provenance dict) now states the one-rule bins; same wording spliced
    assert pv.count(PROV_OLD) == 1
    new["_provenance"]["current_basis_recompute"]["rpmDistribution"] = pv.replace(PROV_OLD, PROV_NEW)
    stamps = new["_artifactStamps"]
    stamps["rpmDistributionSensitivity300"] = copy.deepcopy(stamps["rpmDistribution"])
    for k in ("rpmDistribution", "rpmDistributionSensitivity300"):
        _t = now()
        stamps[k].update(generatedAt=_t, computedAt=_t, includedInReleaseAt=_t, computationStatus="computed",
                         computationStatusNote=(
                             "M858: rpmDistribution on the one engine On/Off rule (rule400) and the former rpm >= 300 basis as rpmDistributionSensitivity300, one pass of the released _RawAccum (tools/m858_rpm_dist_refresh.py); splice, no run_pipeline()"))
    changed_top = [k for k in new if canon(new[k]) != canon(S.get(k))] + [k for k in S if k not in new]
    iso = {"changedTopLevelKeys": sorted(changed_top)}
    leaf = {"/rpmDistribution": leaves(S["rpmDistribution"], new["rpmDistribution"])}
    for c in NEWC:
        leaf["/seasonalCharts/charts/RpmDistribution/data/" + c] = leaves(SC[c], new["seasonalCharts"]["charts"]["RpmDistribution"]["data"][c])
    allowed_top = {"rpmDistribution", "rpmDistributionSensitivity300", "seasonalCharts", "engineRpmUnification", "rpmOptBand", "_artifactStamps", "_provenance"} | ({"engineStateMachine"} if gap > 0.1 else set())
    viol = []
    for pth, ls in leaf.items():
        viol += [pth + x for x in ls if not ALLOWED.match(x)]
    # inside seasonalCharts / engineRpmUnification / rpmOptBand / engineStateMachine / stamps: only the intended leaves
    for k, allowed in (("seasonalCharts", lambda x: x.startswith("/charts/RpmDistribution/data/")), ("engineRpmUnification", lambda x: x == "/rpmDistributionNote"), ("rpmOptBand", lambda x: x == "/formerBasisNote"),
                       ("engineStateMachine", lambda x: x == "/methodology"), ("_artifactStamps", lambda x: x.startswith("/rpmDistribution")), ("_provenance", lambda x: x == "/current_basis_recompute/rpmDistribution")):
        if k in changed_top:
            for x in leaves(S[k], new[k]):
                if not allowed(x):
                    viol.append(k + x)
    iso["allChangedLeaves"] = {pth: ls for pth, ls in leaf.items()}
    iso["otherChangedLeaves"] = {k: leaves(S[k], new[k]) for k in ("engineRpmUnification", "rpmOptBand", "engineStateMachine", "_artifactStamps", "_provenance") if k in changed_top}
    iso["unexpectedTopLevel"] = sorted(set(changed_top) - allowed_top)
    iso["violations"] = viol
    iso["passed"] = bool(not viol and not iso["unexpectedTopLevel"])
    res["isolation"] = iso
    res["driveMasterMd5After"] = md5("drive_master.csv")
    assert res["driveMasterMd5After"] == md5_before, "drive_master.csv changed"
    res["nDays"] = int(EOR_["pooled"]["nDays"])
    res["pooledAfter"] = {"bins": P["bins"][:2], "pooledHours": P["pooledHours"][:2], "pooledPct": P["pooledPct"][:2]}
    res["gatesPassed"] = bool(res["A1"]["passed"] and res["A2"]["passed"] and res["A3"]["passed"] and res["A4"]["passed"] and iso["passed"])
    json.dump(res, open(OUT, "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False, default=float)
    print(json.dumps({k: (res[k]["passed"] if isinstance(res[k], dict) and "passed" in res[k] else None) for k in ("A1", "A2", "A3", "A4", "isolation")}), "A6", res["A6"]["gapPp"], res["A6"]["branch"], "seconds", round(time.time() - t0, 1))
    if mode == "--check":
        return
    if not res["gatesPassed"]:
        print("STOP: a gate failed; nothing spliced"); sys.exit(2)
    with open(ARR, "w", encoding="utf-8", newline="\n") as f:
        json.dump(new, f, ensure_ascii=False, indent=1)
    print("spliced rpmDistribution + rpmDistributionSensitivity300 + cohorts", sorted(NEWC))


if __name__ == "__main__":
    main()
