#!/usr/bin/env python3
"""M846 Rev 2.1 (analyses/M846_spec.md sections 7 to 14, frozen): rule R-LOW, an inferred reverse-consistent low-speed episode rule, UNVALIDATED (no ground truth).
Direction is never observed: no gear / direction PID exists and the logged speed is unsigned. An episode is a maximal run of moving samples (0 < speed <= cap) bounded on both sides
by a standstill (speed 0 for >= stand_s) or by a drive edge whose first / last speed is <= 1 km/h. Launch phase = the moving samples from the start to the first local speed maximum;
R-LOW iff the launch phase has >= 3 rising samples with target torque < -tau0 in at least share_thr of them and more negative than positive; the placebo is the sign-flipped rule.
Reuses tools/reverse_mask.py (aligned arrays, tau0 file, REGEN_TO_STOP labels) unchanged. Per-drive results cached by raw sha256 (reverse_rlow_cache/, git-ignored).
Usage: python tools/reverse_rlow.py --run OUT.json [--workers 10] [--limit N]"""
import concurrent.futures as cf, hashlib, itertools, json, os, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import reverse_mask as RM
from engine_on_rule import ONSET_RPM

SPEC = os.path.join(ROOT, "analyses", "M846_spec.md")
CACHE = os.path.join(ROOT, "reverse_rlow_cache")
PRIMARY = {"cap": 15.0, "stand": 1.0, "E": 120.0, "share": 0.5, "tauScale": 1.0, "durCap": 120.0, "first3": False}
GRID = [("primary", {}), ("cap10", {"cap": 10.0}), ("cap20", {"cap": 20.0}), ("stand0.5", {"stand": 0.5}), ("stand2", {"stand": 2.0}), ("E60", {"E": 60.0}), ("E240", {"E": 240.0}),
        ("share0.4", {"share": 0.4}), ("share0.6", {"share": 0.6}), ("tau0x0.5", {"tauScale": 0.5}), ("tau0x2", {"tauScale": 2.0}), ("dur30", {"durCap": 30.0}), ("first3", {"first3": True})]
MIN_UP, MIN_VMAX, MIN_MOVING = 3, 2.0, 2
NB, SEED = 4000, 42
MIN_DRIVES, MIN_DAYS = 10, 5
GAP_FACTOR = RM.GAP_FACTOR


def episodes(a, tau0, params=None):
    """All low-speed episodes of one drive under one parameter set, each with its launch-phase statistics. `a` = aligned arrays (reverse_mask.aligned)."""
    p = {**PRIMARY, **(params or {})}
    tau = tau0 * p["tauScale"]
    ts, T, v, rpm, I = a["ts"], a["T"], a["v"], a["rpm"], a["I"]
    n = len(ts)
    out = []
    if n < 4:
        return out
    ok = np.isfinite(v) & np.isfinite(T)
    med_dt = float(np.median(np.diff(ts)))
    gap = np.concatenate([np.diff(ts) > GAP_FACTOR * med_dt, [False]])
    dur_drive = float(a.get("duration", ts[-1]))
    off = np.isfinite(rpm) & (rpm <= float(ONSET_RPM))
    Id = -I                                                                  # discharge positive (as the extractor of M550)
    base = np.nan
    sb = ok & (v == 0) & off & np.isfinite(Id)
    if sb.sum() >= 3:
        base = float(np.median(Id[sb]))
    i = 0
    while i < n:
        if not (ok[i] and v[i] > 0):
            i += 1
            continue
        j1 = i
        e = j1
        while e < n and ok[e] and v[e] > 0:
            e += 1
        i = e
        # start boundary
        if j1 == 0:
            start = "edge" if v[0] <= 1.0 else "truncated"
            s = 0
        elif ok[j1 - 1] and v[j1 - 1] == 0:
            s = j1 - 1
            while s - 1 >= 0 and ok[s - 1] and v[s - 1] == 0:
                s -= 1
            start = "edge" if s == 0 else "standstill"
            if ts[j1] - ts[s] < p["stand"] and s != 0:
                continue
            if s == 0 and v[0] > 1.0:
                start = "truncated"
        else:
            continue                                                         # preceded by an unaligned sample: not bounded
        # end boundary
        if e >= n:
            end = "edge" if v[n - 1] <= 1.0 else "truncated"
        elif ok[e] and v[e] == 0:
            z = e
            while z + 1 < n and ok[z + 1] and v[z + 1] == 0:
                z += 1
            end = "standstill" if (z + 1 < n and ts[z] - ts[e] >= p["stand"] - 1e-9) or z + 1 >= n else None
            if end is None:
                # a short stop below the standstill duration does not bound an episode
                continue
            if z + 1 >= n:
                end = "edge"
        else:
            continue
        seg = slice(j1, e)
        vmax = float(np.nanmax(v[seg]))
        dur = float(ts[e - 1] - ts[j1])
        if vmax > p["cap"] or vmax < MIN_VMAX or (e - j1) < MIN_MOVING or dur > p["durCap"] or bool(gap[max(j1 - 1, 0):max(e - 1, j1)].any()):
            continue
        # launch phase: up to the first local maximum
        pk = j1
        while pk + 1 < e and v[pk + 1] > v[pk]:
            pk += 1
        up = [q for q in range(j1, pk + 1) if v[q] > (v[q - 1] if q > j1 else 0.0)]
        if p["first3"]:
            up = up[:3]
        nup = len(up)
        if nup:
            tq = T[up]
            sneg, spos = float(np.mean(tq < -tau)), float(np.mean(tq > tau))
        else:
            sneg = spos = 0.0
        kind = "rlow" if (nup >= MIN_UP and sneg >= p["share"] and sneg > spos) else ("placebo" if (nup >= MIN_UP and spos >= p["share"] and spos > sneg) else "other")
        cur = [q for q in up if off[q] and np.isfinite(Id[q])]
        c1 = float(np.median(Id[cur]) - base) if (len(cur) >= 2 and np.isfinite(base)) else None
        truncated = (start == "truncated") or (end == "truncated")
        edge = bool(ts[j1] <= p["E"] or (dur_drive - ts[e - 1]) <= p["E"])
        neg = int(((T[seg] < 0) & ok[seg]).sum())
        out.append({"j1": int(j1), "e": int(e), "tStart": float(ts[j1]), "dur": dur, "vmax": vmax, "nUp": nup, "shareNeg": sneg, "sharePos": spos, "kind": kind, "truncated": bool(truncated),
                    "edge": edge, "start": start, "end": end, "c1": c1, "nNegSamples": neg, "nMoving": int(e - j1)})
    return out


def regen_c1(a, tau0):
    """positive control: engine-off samples labelled REGEN_TO_STOP by the M698 rule; median discharge-positive current minus the standstill baseline."""
    r = RM.analyse(a, tau0, detail=True)
    lab = r.get("labels")
    if lab is None:
        return None
    Id = -a["I"]
    off = np.isfinite(a["rpm"]) & (a["rpm"] <= float(ONSET_RPM))
    sb = np.isfinite(a["v"]) & (a["v"] == 0) & off & np.isfinite(Id) & np.isfinite(a["T"])
    if sb.sum() < 3:
        return None
    base = float(np.median(Id[sb]))
    m = (lab == 5) & off & np.isfinite(Id)
    return float(np.median(Id[m]) - base) if m.sum() >= 2 else None


def drive_record(csv_bytes, tau0):
    a = RM.aligned(csv_bytes)
    if a is None:
        return {"reason": "no_torque_or_speed"}
    rec = {"reason": None, "speedSource": a["speedSource"], "nSamples": int(len(a["ts"])), "duration": float(a["duration"]),
           "nNegSamplesAll": int(((a["T"] < 0) & np.isfinite(a["T"]) & np.isfinite(a["v"])).sum()), "variants": {}}
    for name, par in GRID:
        rec["variants"][name] = episodes(a, tau0, par)
    rec["regenC1"] = regen_c1(a, tau0)
    return rec


_TAU0 = None


def _work(args):
    fn, sha, b_key = args
    import ah_throughput as AH
    global _TAU0, _LOADER
    if _TAU0 is None:
        _TAU0 = RM.load_tau0()
        _LOADER = AH.raw_loader(os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw"))
    code = hashlib.sha256(open(__file__, "rb").read()).hexdigest()[:8]
    cp = os.path.join(CACHE, "%s_%s_%g.json" % (sha, code, _TAU0))
    if os.path.isfile(cp):
        return json.load(open(cp, encoding="utf-8"))
    b = _LOADER(fn)
    if b is None:
        return {"file": fn, "reason": "no raw"}
    rec = {"file": fn, **drive_record(b, _TAU0)}
    json.dump(rec, open(cp, "w", encoding="utf-8"), separators=(",", ":"))
    return rec


def day_ratio_boot(num_by_day, den_by_day, nb=NB, seed=SEED):
    days = sorted(set(num_by_day) | set(den_by_day))
    num = np.array([num_by_day.get(d, 0.0) for d in days], float)
    den = np.array([den_by_day.get(d, 0.0) for d in days], float)
    if den.sum() <= 0 or len(days) < 2:
        return None
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(days), (nb, len(days)))
    s, d = num[idx].sum(1), den[idx].sum(1)
    ok = d > 0
    return [float(np.percentile(s[ok] / d[ok], 2.5)), float(np.percentile(s[ok] / d[ok], 97.5))]


def day_mean_boot(vals_by_day, nb=NB, seed=SEED):
    days = sorted(vals_by_day)
    if len(days) < 2:
        return None
    means = np.array([np.mean(vals_by_day[d]) for d in days]); w = np.array([len(vals_by_day[d]) for d in days], float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(days), (nb, len(days)))
    r = (means[idx] * w[idx]).sum(1) / w[idx].sum(1)
    return [float(np.percentile(r, 2.5)), float(np.percentile(r, 97.5))]


def stratum(rows, variant="primary"):
    """one speed-source x cadence stratum, one grid cell: counts, masked share with interval, edge share, C1."""
    eps, ndr, days_all = [], set(), set()
    num, den = {}, {}
    for r in rows:
        d = r["date"]
        den[d] = den.get(d, 0.0) + r["nNegSamplesAll"]
        for e in r["variants"][variant]:
            if e["kind"] == "rlow" and not e["truncated"]:
                eps.append((r, e)); ndr.add(r["file"]); days_all.add(d)
                num[d] = num.get(d, 0.0) + e["nNegSamples"]
    sup = len(ndr) >= MIN_DRIVES and len(days_all) >= MIN_DAYS
    total_neg = sum(den.values())
    out = {"nEpisodes": len(eps), "nDrivesWithEpisode": len(ndr), "nDays": len(days_all), "supported": bool(sup), "nDrives": len(rows),
           "maskedNegSamples": int(sum(num.values())), "nNegSamplesAll": int(total_neg),
           "maskedShare": (sum(num.values()) / total_neg if total_neg else None), "maskedShareCi95": (day_ratio_boot(num, den) if sup else None)}
    edge = {}
    for r, e in eps:
        edge.setdefault(r["date"], []).append(1.0 if e["edge"] else 0.0)
    out["edgeShare"] = (float(np.mean([x for v in edge.values() for x in v])) if eps else None)
    out["edgeShareCi95"] = day_mean_boot(edge) if sup else None
    out["truncatedExcluded"] = int(sum(1 for r in rows for e in r["variants"][variant] if e["kind"] == "rlow" and e["truncated"]))
    return out


def c1_block(rows):
    rl, days = [], set()
    drives = set()
    for r in rows:
        for e in r["variants"]["primary"]:
            if e["kind"] == "rlow" and not e["truncated"] and e["c1"] is not None:
                rl.append(e["c1"]); drives.add(r["file"]); days.add(r["date"])
    rg = [r["regenC1"] for r in rows if r.get("regenC1") is not None]
    sup = len(drives) >= MIN_DRIVES and len(days) >= MIN_DAYS
    return {"nSupportedEpisodes": len(rl), "nDrives": len(drives), "nDays": len(days), "supported": bool(sup),
            "rlowMedianExcessDischargeA": (float(np.median(rl)) if rl else None), "rlowShareCharging": (float(np.mean(np.array(rl) <= 0)) if rl else None),
            "positiveControlRegenToStop": {"nDrives": len(rg), "medianExcessDischargeA": (float(np.median(rg)) if rg else None), "shareCharging": (float(np.mean(np.array(rg) <= 0)) if rg else None)},
            "convention": "discharge-positive current Id = -I minus the drive's engine-off standstill median; R-LOW rising samples engine-off (rpm <= the engine-on constant); a charging median on the positive control is the expected sign"}


def c3_block(rows):
    """edge share of R-LOW minus matched forward-launch placebo episodes (matched on 2 km/h vmax bin and 10 s duration bin; greedy chronological; same day first), paired, day-clustered."""
    R, P = [], []
    for r in rows:
        for e in r["variants"]["primary"]:
            if e["truncated"]:
                continue
            item = {"date": r["date"], "file": r["file"], "t": e["tStart"], "vb": int(e["vmax"] // 2), "db": int(e["dur"] // 10), "edge": 1.0 if e["edge"] else 0.0}
            if e["kind"] == "rlow":
                R.append(item)
            elif e["kind"] == "placebo":
                P.append(item)
    R.sort(key=lambda x: (x["date"], x["file"], x["t"]))
    used, pairs = set(), []
    for x in R:
        cand = [k for k, y in enumerate(P) if k not in used and y["vb"] == x["vb"] and y["db"] == x["db"]]
        if not cand:
            continue
        same = [k for k in cand if P[k]["date"] == x["date"]]
        pool = same or cand
        k = min(pool, key=lambda q: (abs(pd.Timestamp(P[q]["date"]).value - pd.Timestamp(x["date"]).value) / 1e9 + abs(P[q]["t"] - x["t"]), P[q]["file"], P[q]["t"]))
        used.add(k); pairs.append((x, P[k]))
    by = {}
    for x, y in pairs:
        by.setdefault(x["date"], []).append(x["edge"] - y["edge"])
    nd = len(by); ndr = len({x["file"] for x, _ in pairs})
    ci = day_mean_boot(by) if (ndr >= MIN_DRIVES and nd >= MIN_DAYS) else None
    return {"nRlow": len(R), "nPlacebo": len(P), "nPairs": len(pairs), "unmatchedRlow": len(R) - len(pairs), "nDays": nd, "nDrives": ndr,
            "meanEdgeDifference": (float(np.mean([x["edge"] - y["edge"] for x, y in pairs])) if pairs else None), "ci95": ci,
            "rlowEdgeShare": (float(np.mean([x["edge"] for x, _ in pairs])) if pairs else None), "placeboEdgeShare": (float(np.mean([y["edge"] for _, y in pairs])) if pairs else None)}


def ladder(c1, c3, c4stable):
    if not c1["supported"]:
        return "not evaluable (C1 support floor unmet)"
    if c1["rlowShareCharging"] is not None and c1["rlowShareCharging"] > 0.10:
        return "not supported (C1: charging on more than 10 % of supported R-LOW episodes)"
    if c3["ci95"] is None:
        return "not evaluable (C3 support floor unmet)"
    if c3["ci95"][1] < 0:
        return "not supported (C3: R-LOW is less edge-concentrated than matched forward launches)"
    if c3["ci95"][0] > 0 and c4stable is True:
        return "consistent with the owner indicators (unvalidated)"
    if c4stable is not True:
        return "not evaluable (C4: threshold-sensitive or not evaluable)"
    return "not evaluable (C3 interval includes zero)"


def run(out, workers=10, limit=None):
    import ah_throughput as AH
    t0 = time.time()
    m = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), usecols=["file", "date", "ens_outlier_v2", "ens_invalid"], low_memory=False)
    clean = ~(m["ens_outlier_v2"].map(lambda x: x is True or x == "True") | m["ens_invalid"].map(lambda x: x is True or x == "True"))
    m = m[clean].reset_index(drop=True)
    cad = pd.read_csv(os.path.join(ROOT, "cadence_regime.csv"))
    reg = {r.file: (r.regime if isinstance(r.regime, str) else "unknown") for r in cad.itertuples()}
    sha_by = AH.manifest_sha_lookup()
    os.makedirs(CACHE, exist_ok=True)
    jobs = [(r["file"], sha_by(r["file"]) or "nosha_" + r["file"], None) for _, r in m.iterrows()]
    if limit:
        jobs = jobs[:limit]
    recs = []
    with cf.ProcessPoolExecutor(max_workers=workers) as ex:
        for n, rec in enumerate(ex.map(_work, jobs, chunksize=4), 1):
            recs.append(rec)
            if n % 100 == 0:
                print(n, "of", len(jobs), round(time.time() - t0), "s", flush=True)
    dmap = dict(zip(m["file"], m["date"].astype(str).str[:10]))
    rows = []
    for r in recs:
        if r.get("reason"):
            continue
        r = dict(r); r["date"] = dmap[r["file"]]; r["regime"] = reg.get(r["file"], "unknown"); rows.append(r)
    res = {"milestone": "M846", "specSha256": hashlib.sha256(open(SPEC, "rb").read()).hexdigest(), "masterMd5": hashlib.md5(open(os.path.join(ROOT, "drive_master.csv"), "rb").read()).hexdigest(),
           "scriptSha256": hashlib.sha256(open(__file__, "rb").read()).hexdigest(), "tau0Nm": RM.load_tau0(), "nCleanDrives": int(len(m)), "nWithRecord": len(rows),
           "label": "inferred reverse-consistent low-speed episodes, unvalidated (no ground truth)", "strata": {}}
    for src, cadn in itertools.product(("VCM", "OBD"), ("fast", "slow")):
        sub = [r for r in rows if r["speedSource"] == src and r["regime"] == cadn]
        if not sub:
            continue
        grid = {name: stratum(sub, name) for name, _ in GRID}
        pr = grid["primary"]
        ev = [g for g in grid.values() if g["supported"]]
        stable = None
        if pr["supported"] and pr["maskedShare"]:
            ok_all = all(0.5 <= (g["maskedShare"] or 0) / pr["maskedShare"] <= 2.0 for g in ev)
            ov = all((g["maskedShareCi95"] is None) or (pr["maskedShareCi95"] is None) or not (g["maskedShareCi95"][1] < pr["maskedShareCi95"][0] or g["maskedShareCi95"][0] > pr["maskedShareCi95"][1]) for g in ev)
            stable = bool(ok_all and ov)
        c1, c3 = c1_block(sub), c3_block(sub)
        nupc = [e["nUp"] for r in sub for e in r["variants"]["primary"]]
        res["strata"][f"{src}_{cadn}"] = {"nDrives": len(sub), "nDays": len({r["date"] for r in sub}), "primary": pr, "grid": grid, "C4stable": stable, "C1": c1, "C3": c3,
                                          "share_nUpAtLeast3": (float(np.mean(np.array(nupc) >= MIN_UP)) if nupc else None), "nEpisodesAllKinds": len(nupc),
                                          "ladder": ladder(c1, c3, stable), "primaryStratum": bool(src == "VCM" and cadn == "fast")}
    res["notRun"] = ["C5 overlap with the regenDisplayV2 / regenCapture events: the regen builders do not export an event list for this run (declared deviation; reported as not run, not assumed)"]
    res["timing"] = {"seconds": round(time.time() - t0)}
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(res, f, indent=1, default=float)
    print("wrote", out, {k: v["ladder"] for k, v in res["strata"].items()})
    return 0


def main(argv):
    if "--run" in argv:
        lim = int(argv[argv.index("--limit") + 1]) if "--limit" in argv else None
        wk = int(argv[argv.index("--workers") + 1]) if "--workers" in argv else 10
        return run(argv[argv.index("--run") + 1], workers=wk, limit=lim)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
