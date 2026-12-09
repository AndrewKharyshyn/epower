#!/usr/bin/env python3
"""M867 (analyses/M867_spec.md Rev 2, frozen): refresh of the M379b emulated sampling sensitivity of the energy keys on the current fast regime,
stratified by PID set (header rule: the raw header contains '[VCM] Motor Power Consumption (%)' => stratum B, else A). Reuses the M379 emulator
(tools/cadence_emulate.py), key list, margins, bootstrap and classification (tools/cadence_sensitivity.py) unchanged.
Sets: ALL (fast, canonical-clean, energy block), A, B, B_excl (B without I-PID period in [1.0, 1.2) s), CONTROL (the 130 M379 drives, legacy seeds, primary pool).
Pools: primary = the M379 40-drive pool list; sensitivity = 40 old-PID-set (A) slow drives, seed 42. The slow control draws only from A slow drives.
Per-drive emulation seeds are pinned by file key. Cache: audit/m867_runs.jsonl. Output: analyses/M867_cadence_sensitivity.json.
Usage: python tools/cadence_refresh.py [--workers 10] [--seeds 20] [--limit N]"""
import argparse, concurrent.futures as cf, glob, hashlib, json, os, sys, time
import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import cadence_emulate as E
import cadence_sensitivity as CS

SPEC = os.path.join(ROOT, "analyses", "M867_spec.md")
OUT = os.path.join(ROOT, "analyses", "M867_cadence_sensitivity.json")
CACHE = os.path.join(ROOT, "audit", "m867_runs.jsonl")
M379_RUNS = next((p for p in (os.path.join(ROOT, "audit", "m379_runs.jsonl"), os.path.join(ROOT, "..", "xtrail-repo", "audit", "m379_runs.jsonl")) if os.path.exists(p)), "")
POOL_LIST = os.path.join(ROOT, "analyses", "M379_audit_inputs", "m379_pool_drives.txt")
B_COL = "[VCM] Motor Power Consumption (%)"
CUT = "2026-11-03 15-07-48"
dig = CS.dig


def seed_index(key):
    """Per-drive emulation seed index pinned by the file key (not by the master row)."""
    return int(key) % 1000003


def stratum_of(path):
    with open(path, encoding="utf-8", errors="replace") as f:
        head = f.readline()
    return "B" if B_COL in [c.strip().strip(chr(34)) for c in head.strip().split(",")] else "A"


def _init(pools):
    global POOLS
    POOLS = pools


def _task(a):
    kind, key, path, pool, seed, factor, dither, ioff, idx = a
    try:
        import compute_drive_summary_v6 as C
        if kind == "orig":
            return dict(kind=kind, key=key, seed=0, keys=E.keys_of(C.analyze_bytes(open(path, "rb").read(), os.path.basename(path)), ioff), rep={})
        if kind == "identity":
            k, rep = E.run_drive(path, POOLS["primary"], 1, idx, 1.0, ioff, keep_all=True)
            return dict(kind=kind, key=key, seed=1, keys=k, rep=rep)
        k, rep = E.run_drive(path, POOLS[pool], seed, idx, factor, ioff, dither=dither)
        return dict(kind=kind, key=key, seed=seed, keys=k, rep=rep)
    except Exception as e:
        return dict(kind=kind, key=key, seed=seed, keys=None, rep={}, error="%s: %s" % (type(e).__name__, str(e)[:200]))


def interval_match(reps, slow_pm):
    reps = [r for r in reps if r]
    if not reps:
        return None
    w = np.array([x["n"] for x in reps], float)
    em = float(np.average([x["mean"] for x in reps], weights=w))
    return {"nRuns": len(reps), "slowPoolMean": float(np.mean(slow_pm)), "emulatedMeanWeighted": em, "relDiffMean": em / float(np.mean(slow_pm)) - 1.0,
            "withinFivePercent": bool(abs(em / float(np.mean(slow_pm)) - 1.0) <= 0.05), "slowPoolMedian": float(np.median(slow_pm)),
            "emulatedMedianOfMedians": float(np.median([x["median"] for x in reps]))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=10)
    ap.add_argument("--seeds", type=int, default=20)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    t0 = time.time()
    os.chdir(ROOT)
    dm, m, raw, ok = CS.setup()
    spec_sha = hashlib.sha256(open(SPEC, "rb").read()).hexdigest()
    strat = {k: stratum_of(raw[k]) for k in m.index if k in raw}
    per = pd.to_numeric(m["I_sample_period_s"], errors="coerce")
    fast = m[ok & (m["regime"] == "fast")]
    # ---- strata cross-checks (calendar, period); an unexplained discordance stops the run ----
    first = lambda k: os.path.basename(raw[k])[:19]
    discord = [{"key": k, "file": first(k), "header": strat[k], "calendar": "B" if first(k) >= CUT else "A"} for k in fast.index if strat[k] != ("B" if first(k) >= CUT else "A")]
    if discord:
        print("STOP: strata rule discordant with the calendar for", len(discord), "drives", discord[:5])
        json.dump({"stop": True, "discordant": discord}, open(os.path.join(ROOT, "analyses", "M867_strata_stop.json"), "w", encoding="utf-8"), indent=1)
        return 3
    days_split = sorted({first(k)[:10] for k in fast.index if strat[k] == "B"} & {first(k)[:10] for k in fast.index if strat[k] == "A"})
    sets = {"ALL": list(fast.index), "A": [k for k in fast.index if strat[k] == "A"], "B": [k for k in fast.index if strat[k] == "B"]}
    sets["B_excl"] = [k for k in sets["B"] if not (1.0 <= per[k] < 1.2)]
    # ---- pools ----
    pool_primary_keys = [dig(l.strip()) for l in open(POOL_LIST, encoding="utf-8") if l.strip()]
    slowA = m[(m["regime"] == "slow") & m.index.isin(list(raw))]
    slowA = slowA[[strat[k] == "A" for k in slowA.index]]
    rng = np.random.default_rng(42)
    pool_sens_keys = list(rng.choice(slowA.index.values, 40, replace=False))
    pools = {"primary": E.build_pools([raw[k] for k in pool_primary_keys]), "sens": E.build_pools([raw[k] for k in pool_sens_keys])}
    icol = next(c for c in pools["primary"] if "HV Battery Current (A)" in c)
    pool_stats = {n: {"nDrives": len(ks), "meanLt5": float(pools[n][icol][pools[n][icol] < 5.0].mean()), "medianLt5": float(np.median(pools[n][icol][pools[n][icol] < 5.0]))}
                  for n, ks in (("primary", pool_primary_keys), ("sens", pool_sens_keys))}
    slow_pm = {n: pools[n][icol][pools[n][icol] < 5.0] for n in pools}
    # ---- control set: the M379 study drives (legacy seeds) ----
    ctrl_old = sorted({r["key"] for r in (json.loads(l) for l in open(M379_RUNS, encoding="utf-8")) if r["kind"] == "fast_to_slow" and r.get("keys") is not None}) if M379_RUNS else []
    ctrl_old = [k for k in ctrl_old if k in raw and k in m.index]
    slow_ok = m[ok & (m["regime"] == "slow")]
    slow_ok = slow_ok[[strat[k] == "A" for k in slow_ok.index]]
    slow_ctrl = list(rng.choice(slow_ok.index.values, 100, replace=False))
    robust = {s: list(np.random.default_rng(42).choice(sets[s], min(30, len(sets[s])), replace=False)) for s in ("A", "B")}
    study = sets["ALL"]
    if a.limit:
        study, slow_ctrl, ctrl_old = study[:a.limit], slow_ctrl[:a.limit], ctrl_old[:a.limit]
        robust = {s: v[:a.limit] for s, v in robust.items()}
    seeds = list(range(1, a.seeds + 1))
    ioff = m["I_offset_A_applied"].to_dict()
    dates_of = m["date"].astype(str).str[:10].to_dict()
    idx_of = {k: i for i, k in enumerate(m.index)}
    T = []
    allk = sorted(set(study) | set(slow_ctrl) | set(ctrl_old))
    for k in allk:
        T.append(("orig", k, raw[k], "primary", 0, 1.0, True, ioff[k], 0))
    ident = list(study[:5]) + list(slow_ctrl[:5])
    for k in ident:
        T.append(("identity", k, raw[k], "primary", 1, 1.0, True, ioff[k], seed_index(k)))
    for k in study:
        for s in seeds:
            T.append(("fast_to_slow", k, raw[k], "primary", s, 1.0, True, ioff[k], seed_index(k)))
            T.append(("fast_to_slower", k, raw[k], "primary", s, 2.0, True, ioff[k], seed_index(k)))
            T.append(("fast_to_slow_poolA", k, raw[k], "sens", s, 1.0, True, ioff[k], seed_index(k)))
    for k in slow_ctrl:
        for s in seeds:
            T.append(("slow_to_slower", k, raw[k], "primary", s, 2.0, True, ioff[k], seed_index(k)))
    for k in ctrl_old:
        for s in seeds:
            T.append(("control_fast_to_slow", k, raw[k], "primary", s, 1.0, True, ioff[k], idx_of[k]))
    for st, ks in robust.items():
        for k in ks:
            for s in range(1, 6):
                T.append(("nearest_" + st, k, raw[k], "primary", s, 1.0, False, ioff[k], seed_index(k)))
    os.makedirs(os.path.join(ROOT, "audit"), exist_ok=True)
    done = {}
    if os.path.exists(CACHE):
        for line in open(CACHE, encoding="utf-8"):
            r = json.loads(line)
            if r.get("keys") is not None:
                done[(r["kind"], r["key"], r["seed"])] = r
    todo = [t for t in T if (t[0], t[1], t[4]) not in done]
    print("tasks", len(T), "cached", len(T) - len(todo), flush=True)
    with open(CACHE, "a", encoding="utf-8", newline="\n") as fh, cf.ProcessPoolExecutor(max_workers=a.workers, initializer=_init, initargs=(pools,)) as ex:
        for n, r in enumerate(ex.map(_task, todo, chunksize=4), 1):
            fh.write(json.dumps(r, default=float) + "\n")
            if r.get("keys") is not None:
                done[(r["kind"], r["key"], r["seed"])] = r
            if n % 500 == 0:
                print(n, "of", len(todo), round(time.time() - t0), "s", flush=True)
    errors = [r for r in (json.loads(l) for l in open(CACHE, encoding="utf-8")) if r.get("keys") is None and (r["kind"], r["key"], r["seed"]) not in done]
    origs = {k: done[("orig", k, 0)]["keys"] for k in allk if ("orig", k, 0) in done}

    def runs_of(kind, keys):
        return {k: {s: done[(kind, k, s)]["keys"] for s in seeds + [0] if (kind, k, s) in done and s} for k in keys if any((kind, k, s) in done for s in seeds)}

    def agg(kind, keys):
        rr = runs_of(kind, keys)
        ks = [k for k in keys if k in rr and k in origs]
        return {"nDriveSeedRuns": int(sum(len(v) for v in rr.values())), "keys": CS.aggregate(rr, origs, ks, dates_of)}

    res = {"sets": {}}
    for sname, keys in sets.items():
        kk = [k for k in keys if k in set(study)]
        res["sets"][sname] = {"nDrives": len(kk), "nDays": len({dates_of[k] for k in kk}), "fast_to_slow": agg("fast_to_slow", kk), "fast_to_slower": agg("fast_to_slower", kk),
                              "fast_to_slow_poolA": agg("fast_to_slow_poolA", kk),
                              "intervalMatch": interval_match([done[("fast_to_slow", k, s)]["rep"].get("I_interval_lt5") for k in kk for s in seeds if ("fast_to_slow", k, s) in done], slow_pm["primary"]),
                              "intervalMatchPoolA": interval_match([done[("fast_to_slow_poolA", k, s)]["rep"].get("I_interval_lt5") for k in kk for s in seeds if ("fast_to_slow_poolA", k, s) in done], slow_pm["sens"])}
    res["slowControlA"] = agg("slow_to_slower", slow_ctrl)
    res["noNewDataControl"] = {"nDrives": len(ctrl_old), "fast_to_slow": agg("control_fast_to_slow", ctrl_old),
                               "note": "the 130 drives of the M379b study re-run at the current code with the legacy per-drive seeds; compare with analyses/M379_cadence_sensitivity.json"}
    res["nearest"] = {st: agg("nearest_" + st, ks) for st, ks in robust.items()}
    res["classChangesVersusM379"] = {}
    try:
        old = json.load(open(os.path.join(ROOT, "analyses", "M379_cadence_sensitivity.json"), encoding="utf-8"))["emulation"]["fast_to_slow"]["keys"]
        for sname in ("ALL", "A", "B", "B_excl"):
            nw = res["sets"][sname]["fast_to_slow"]["keys"]
            res["classChangesVersusM379"][sname] = {n: {"m379": old[n].get("class"), "m867": nw[n].get("class")} for n in nw if n in old and old[n].get("class") != nw[n].get("class")}
        ctrl = res["noNewDataControl"]["fast_to_slow"]["keys"]
        res["noNewDataControl"]["maxAbsEstimateDiffVsM379"] = max((abs(ctrl[n]["estimate"] - old[n]["estimate"]) for n in ctrl if n in old and "estimate" in ctrl[n] and "estimate" in old[n]), default=None)
        res["noNewDataControl"]["maxSeedSdM379"] = max((old[n].get("seedSd") or 0 for n in old), default=None)
    except Exception as e:
        res["classChangesVersusM379"]["note"] = "not computed: %s" % e
    res["flagsAcrossSets"] = {n: {s: res["sets"][s]["fast_to_slow"]["keys"][n].get("class") for s in ("ALL", "A", "B", "B_excl")} for n in E.KEYS
                              if len({res["sets"][s]["fast_to_slow"]["keys"][n].get("class") for s in ("ALL", "A", "B", "B_excl")}) > 1}
    try:
        A = json.load(open(os.path.join(ROOT, "summary_arrays.json"), encoding="utf-8"))
        kp = next(k for k in json.load(open(os.path.join(ROOT, "tools", "kpi_paths.json"), encoding="utf-8"))["kpis"] if k["name"] == CS.HEADLINE["net_draw_per100km_corr"])
        lo, hi = [__import__("functools").reduce(lambda d, k: d[k], path, A) for path in kp["ci"]]
        hw = (hi - lo) / 2
        q = {"headlineKpi": kp["name"], "ciHalfWidth": hw, "quarter": hw / 4}
        for s in ("ALL", "B"):
            sh = res["sets"][s]["fast_to_slow"]["keys"]["net_draw_per100km_corr"].get("estimate")
            q[s] = {"shift": sh, "shiftBelowQuarter": bool(sh is not None and abs(sh) < hw / 4)}
    except Exception as e:
        q = {"note": "not computed: %s" % e}
    res["headlineQuarterRule"] = q
    res["strata"] = {"rule": "stratum B = the raw header contains '%s', else A" % B_COL, "nA": len(sets["A"]), "nB": len(sets["B"]), "nBExcl": len(sets["B_excl"]),
                     "calendarDiscordantDrives": discord, "daysSplitAcrossStrata": days_split, "periodMedianS": {s: float(per[sets[s]].median()) for s in ("A", "B")},
                     "transitionDrivesWithG01InB": [first(k) for k in sets["B"] if "G01 Cell Voltage" in open(raw[k], encoding="utf-8", errors="replace").readline()]}
    res["pools"] = pool_stats
    res["meta"] = {"milestone": "M867", "specSha256": spec_sha, "masterMd5": hashlib.md5(open(os.path.join(ROOT, "drive_master.csv"), "rb").read()).hexdigest(),
                   "seeds": seeds, "bootstrap": {"draws": CS.NB, "seed": CS.BOOT_SEED, "unit": "calendar day"}, "nStudyDrives": len(study), "nStudyDays": len({dates_of[k] for k in study}),
                   "nControlSlowA": len(slow_ctrl), "scriptSha256": {f: hashlib.sha256(open(os.path.join(ROOT, "tools", f), "rb").read()).hexdigest()[:16] for f in ("cadence_refresh.py", "cadence_sensitivity.py", "cadence_emulate.py")},
                   "runtimeS": round(time.time() - t0), "nTaskErrors": len(errors), "errors": [{"kind": e["kind"], "key": e["key"], "error": e.get("error")} for e in errors[:10]],
                   "limits": ["emulated sampling sensitivity, not a cadence or PID-set effect; fast -> slow direction only",
                              "A and B differ in emulation dose (native about 0.82 s versus 0.95 s, same target) and in conditions (season, drive mix): an A versus B difference is not a PID-set effect",
                              "keys of analyze_bytes only; the generator / traction path and the fuel keys are not covered",
                              "about 20 keys x 4 sets x 2 doses: flags are escalations, not findings"]}
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(res, f, indent=1, default=float)
    print("wrote", a.out, "errors", len(errors), "s", round(time.time() - t0))
    return 0


KEY, LEAF = "loggerCadence", "sensitivityRefresh"
NET_KEYS = ("net_draw_kwh_corr", "energy_residual_kwh", "offset_kwh_removed", "soc_delta_kwh", "net_draw_per100km_corr", "ev_kwh_per100km")


def reclass(key, st):
    """Director wording rule (M867): three-way class from the stored interval and margin; a net key is never called insensitive
    (its margin is below the interval resolution this sample size can reach), so its best class is 'not established as insensitive'."""
    if "margin" not in st or "ci95" not in st:
        return st.get("class", "reported")
    lo, hi = st["margin"]
    c0, c1 = st["ci95"]
    if c0 >= lo and c1 <= hi:
        return "not established as insensitive within the margin (margin below the interval resolution at this n)" if key in NET_KEYS else "insensitive within the pre-registered margin"
    if c1 < lo or c0 > hi:
        return "outside the pre-registered margin (interval excludes the margin)"
    return "not established as insensitive (the interval includes a margin bound)"


def leaf_from(res):
    out = {"_provenance": "GENERATED by tools/cadence_refresh.py (M867, spec analyses/M867_spec.md Rev 2). Do not hand-edit. An emulated sampling sensitivity of the energy keys on the current fast regime; not a cadence or PID-set effect.",
           "basis": "M379b emulation re-run on the current fast regime (%d drives on %d days) under the frozen M379 margins; the earlier block in `sensitivity` keeps its own basis (%d drives)" % (res["meta"]["nStudyDrives"], res["meta"]["nStudyDays"], 130),
           "wording": "emulated sampling sensitivity; A and B differ in emulation dose and conditions, no contrast between them is drawn; a net key is at best 'not established as insensitive'",
           "sets": {}, "classChangesVersusM379": {}, "headlineQuarterRule": res["headlineQuarterRule"], "strata": res["strata"], "pools": res["pools"],
           "noNewDataControl": {k: res["noNewDataControl"][k] for k in ("nDrives", "maxAbsEstimateDiffVsM379", "maxSeedSdM379")},
           "limits": res["meta"]["limits"],
           "provenance": {"masterMd5": res["meta"]["masterMd5"], "specSha256": res["meta"]["specSha256"], "scriptSha256": res["meta"]["scriptSha256"], "runtimeS": res["meta"]["runtimeS"]},
           "auditScope": "blind audit reproduced strata, keep-all identity and the gross ratios on a 40 + 40 drive, 5-seed subsample; the classes of the net keys were not reproduced at that n"}
    for sn, blk in res["sets"].items():
        ks = blk["fast_to_slow"]["keys"]
        pick = lambda n: {"estimate": ks[n].get("estimate"), "ci95": ks[n].get("ci95")}
        out["sets"][sn] = {"nDrives": blk["nDrives"], "nDays": blk["nDays"], "grossThroughputRatio": pick("gross_throughput_kwh"), "distanceRatio": pick("distance_km"),
                           "netPer100kmShift": pick("net_draw_per100km_corr"), "intervalMatchRelDiff": blk["intervalMatch"]["relDiffMean"],
                           "classes": {n: reclass(n, ks[n]) for n in ks}}
    for sn, ch in res["classChangesVersusM379"].items():
        if isinstance(ch, dict) and sn in out["sets"]:
            out["classChangesVersusM379"][sn] = sorted(ch)
    return out


def splice(result_path):
    import copy
    res = json.load(open(result_path, encoding="utf-8"))
    if res["meta"]["nTaskErrors"]:
        raise SystemExit("STOP: the result has task errors")
    if res["meta"]["masterMd5"] != hashlib.md5(open(os.path.join(ROOT, "drive_master.csv"), "rb").read()).hexdigest():
        raise SystemExit("STOP: the result is not keyed to the current master MD5")
    if res["meta"]["specSha256"] != hashlib.sha256(open(SPEC, "rb").read()).hexdigest():
        raise SystemExit("STOP: the result was built under a different spec text")
    A = json.load(open(os.path.join(ROOT, "summary_arrays.json"), encoding="utf-8"))
    old = copy.deepcopy(A)
    A[KEY][LEAF] = leaf_from(res)
    changed = [k for k in A if json.dumps(A[k], sort_keys=True) != json.dumps(old.get(k), sort_keys=True)]
    assert changed == [KEY], changed
    sub = [k for k in A[KEY] if json.dumps(A[KEY][k], sort_keys=True) != json.dumps(old[KEY].get(k), sort_keys=True)]
    assert sub == [LEAF], sub
    with open(os.path.join(ROOT, "summary_arrays.json"), "w", encoding="utf-8", newline=chr(10)) as f:
        json.dump(A, f, ensure_ascii=False, indent=1)
    print("spliced", changed, sub)


if __name__ == "__main__":
    if "--splice" in sys.argv:
        splice(OUT)
        sys.exit(0)
    sys.exit(main())
