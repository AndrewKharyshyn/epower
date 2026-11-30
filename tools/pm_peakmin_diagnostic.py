"""M815 (analyses/M815_spec.md Rev 2): report-only diagnostic of the pack-mean quantities pm_start, pm_end, pm_peak, pm_min under three convention variants.

R   registered rule (reimplemented; identity to compute_summary_arrays._battery_temp_traj is a STOP rule, V0b)
A   all-four-sensor seconds only (peak, minimum, first and last of that series)
H   half-up rounding floor(x + 0.5) of the registered mean (ties toward +infinity)
P0  bin phase: resample('1s', origin='start') (bins start at the first sample's sub-second phase, the M797 round-3 axis)
P5  bin phase: resample('1s', offset='500ms')
Nothing is propagated; no payload or dashboard change. Writes analyses/M815_pm_peakmin_diagnostic.json (no runtime in the record).
Usage: XT_RAW_DIR=$PWD/raw python tools/pm_peakmin_diagnostic.py [--out PATH] [--limit N]"""
import argparse, hashlib, io, json, math, os, re, sys
import numpy as np, pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
REGISTERED_MASTER = "d514d6009d6d9a0a168ad4fb09b9bb98"
QS = ("pm_start", "pm_end", "pm_peak", "pm_min")
VARIANTS = ("A", "H", "P0", "P5")


class Stop(Exception):
    pass


def round_even(x):
    return int(round(float(x)))


def round_half_up(x):
    return int(math.floor(float(x) + 0.5))


def series(g, use, variant="R"):
    """Pack-mean 1 s series of the gated sensor frame g (datetime index, columns = sensors present). Returns a float Series (index = grid seconds)."""
    if variant == "P0":
        al = g[use].resample("1s", origin="start").mean().ffill(limit=3)
    elif variant == "P5":
        al = g[use].resample("1s", offset="500ms").mean().ffill(limit=3)
    else:
        al = g[use].resample("1s").mean().ffill(limit=3)
    if variant == "A":
        return al.dropna(how="any").mean(axis=1) if len(use) == 4 else pd.Series(dtype=float)
    return al.mean(axis=1).dropna()


def quantities(pm, rounding="even"):
    if not len(pm):
        return None
    r = round_half_up if rounding == "half_up" else round_even
    return {"pm_start": r(pm.iloc[0]), "pm_end": r(pm.iloc[-1]), "pm_peak": r(pm.max()), "pm_min": r(pm.min())}


def tie_census(pm):
    """Number of the four quantities whose unrounded value is an exact tie (x.5) and how many have an even floor (half-up differs from ties-to-even by +1 there)."""
    if not len(pm):
        return 0, 0
    ties = even = 0
    for x in (pm.iloc[0], pm.iloc[-1], pm.max(), pm.min()):
        x = float(x)
        if x - math.floor(x) == 0.5:
            ties += 1
            even += int(math.floor(x) % 2 == 0)
    return ties, even


def grid_complete(g, use):
    """True if every registered grid second that has at least one sensor has all four (then the all-four series equals the registered series)."""
    if len(use) != 4:
        return False
    al = g[use].resample("1s").mean().ffill(limit=3).dropna(how="all")
    return bool(len(al)) and bool(al.notna().all().all())


def variants_of(g, use):
    """All variant values of one drive: dict variant -> quantities (or None), plus the tie census of R."""
    out = {"R": quantities(series(g, use, "R"))}
    out["A"] = quantities(series(g, use, "A")) if len(use) == 4 else None
    out["H"] = quantities(series(g, use, "R"), "half_up")
    out["P0"] = quantities(series(g, use, "P0"))
    out["P5"] = quantities(series(g, use, "P5"))
    return out, tie_census(series(g, use, "R"))


def summarise(rows, variant):
    """rows: list of (id, regQuantities, variantQuantities). Per quantity: counts, absolute-difference buckets, signed counts, largest, the >=2 C list and the cold subset (pm_start < 10 C)."""
    out = {}
    regd = {i: r for i, r, _ in rows}
    for q in QS:
        pairs = [(i, r[q], v[q]) for i, r, v in rows if v is not None]
        d = [(i, b - a, a) for i, a, b in pairs]
        ch = [x for x in d if x[1] != 0]
        cold = [x for x in d if regd[x[0]]["pm_start"] < 10]
        n_cold = sum(1 for i, r, v in rows if v is not None and r["pm_start"] < 10)
        big = [x for x in ch if abs(x[1]) >= 2]
        out[q] = {"nCompared": len(pairs), "nChanged": len(ch), "byAbsDiff": {"1": sum(1 for x in ch if abs(x[1]) == 1), "2": sum(1 for x in ch if abs(x[1]) == 2), "3+": sum(1 for x in ch if abs(x[1]) >= 3)},
                  "nPositive": sum(1 for x in ch if x[1] > 0), "nNegative": sum(1 for x in ch if x[1] < 0), "largestAbs": max([abs(x[1]) for x in ch], default=0),
                  "share2COrMore": round(len(big) / len(pairs), 5) if pairs else None,
                  "coldSubset_pmStartBelow10C": {"nCompared": n_cold, "nChanged": sum(1 for x in cold if x[1] != 0)},
                  "changes2COrMore": [{"id": x[0], "diff": x[1]} for x in sorted(big)]}
    return out


def consumer_census(path):
    """Static census: for each use of pm_start / pm_end / pm_peak / pm_min in compute_summary_arrays.py the enclosing top-level function and the line (no recomputation)."""
    src = open(path, encoding="utf-8").read().split("\n")
    func, rows = None, []
    for i, l in enumerate(src, 1):
        m = re.match(r"def (\w+)\(", l)
        if m:
            func = m.group(1)
        if re.search(r"['\"]pm_(start|end|peak|min)['\"]", l):
            rows.append({"function": func, "line": i, "uses": sorted(set("pm_" + x for x in re.findall(r"['\"]pm_(start|end|peak|min)['\"]", l)))})
    by = {}
    for r in rows:
        by.setdefault(r["function"], {"lines": [], "uses": set()}); by[r["function"]]["lines"].append(r["line"]); by[r["function"]]["uses"].update(r["uses"])
    return [{"function": k, "uses": sorted(v["uses"]), "lines": v["lines"][:6]} for k, v in by.items()]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(ROOT, "analyses", "M815_pm_peakmin_diagnostic.json"))
    ap.add_argument("--limit", type=int, default=0)
    a = ap.parse_args(argv)
    os.chdir(ROOT); sys.path.insert(0, ROOT)
    import compute_summary_arrays as C
    import drive_raw_cache as drc
    import regen_seasonal_raw as R
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    md5 = hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest()
    if md5 != REGISTERED_MASTER:
        raise Stop("master MD5 %s differs from the registered master" % md5)
    if a.limit:
        dm = dm.head(a.limit)
    fl = drc.make_frame_loader()
    traj = C._battery_temp_traj(dm, R.raw_loader, frame_loader=fl)
    cols = list(C._T_SENS_RAW)
    reg_rows, per_variant = [], {v: [] for v in VARIANTS}
    excl = {"noRawOrNoSensors": 0, "fewerThanFourSensors": 0, "noAllFourSecond": 0}
    ties_total = ties_even = n_ids = 0
    v0b, v0a, v0a_n = [], [], 0
    for fn in dm["file"]:
        try:
            fr = fl(fn)
        except Exception:
            fr = None
        if fr is None or "time" not in fr.columns:
            excl["noRawOrNoSensors"] += 1; continue
        use = [c for c in cols if c in fr.columns]
        if not use:
            excl["noRawOrNoSensors"] += 1; continue
        g = pd.DataFrame({"t": C._ft(fr["time"], mixed=True)})
        for c in use:
            v = pd.to_numeric(fr[c], errors="coerce"); v[(v < -40) | (v > 80)] = np.nan; g[c] = v
        g = g.dropna(subset=["t"]).set_index("t")
        vs, (tc, te) = variants_of(g, use)
        reg = vs["R"]
        if reg is None:
            excl["noRawOrNoSensors"] += 1; continue
        t = traj.get(fn, {})
        if any(t.get(q) != reg[q] for q in QS):                       # V0b: reimplementation identity with the pipeline function
            v0b.append((fn, {q: (t.get(q), reg[q]) for q in QS if t.get(q) != reg[q]}))
        reg_rows.append((fn, reg)); n_ids += 1; ties_total += tc; ties_even += te
        if len(use) < 4:
            excl["fewerThanFourSensors"] += 1
        for v in VARIANTS:
            if vs[v] is None:
                if v == "A" and len(use) == 4:
                    excl["noAllFourSecond"] += 1
                continue
            per_variant[v].append((fn, reg, vs[v]))
        if len(use) == 4 and vs["A"] is not None and grid_complete(g, use):    # V0a: complete grid, so A must equal R
            v0a_n += 1
            if vs["A"] != reg:
                v0a.append((fn, {q: (reg[q], vs["A"][q]) for q in QS if vs["A"][q] != reg[q]}))
    if v0b:
        raise Stop("V0b failed: the reimplementation differs from _battery_temp_traj on %d drives, first: %s" % (len(v0b), v0b[:2]))
    if v0a:
        raise Stop("V0a failed: %d drives with a complete all-four grid differ between A and R, first: %s" % (len(v0a), v0a[:2]))
    rec = {"_provenance": "GENERATED by tools/pm_peakmin_diagnostic.py (M815, analyses/M815_spec.md Rev 2); report only, nothing propagated",
           "inputs": {"driveMasterMd5": md5, "script_sha256": hashlib.sha256(open(os.path.abspath(__file__), "rb").read()).hexdigest(),
                      "spec_sha256": hashlib.sha256(open(os.path.join(ROOT, "analyses", "M815_spec.md"), "rb").read()).hexdigest()},
           "population": {"masterRows": int(len(dm)), "withRegisteredPackMean": n_ids, "exclusionsByReason": excl},
           "variants": {"A": "all-four-sensor seconds only", "H": "half-up rounding floor(x+0.5)", "P0": "resample('1s', origin='start')", "P5": "resample('1s', offset='500ms')"},
           "exactTies": {"nQuantityValuesAtExactHalf": ties_total, "nWithEvenFloor": ties_even, "note": "half-up differs from ties-to-even by +1 C exactly at the even-floor ties"},
           "results": {v: summarise([(i, r, x) for i, r, x in per_variant[v]], v) for v in VARIANTS}}
    # V1: the all-four variant reproduces the M799 counts on the same drives
    A = json.load(open("summary_arrays.json", encoding="utf-8"))
    m = A["heatSoakCarryover"]["startConventionSensitivity"]
    got = (rec["results"]["A"]["pm_start"]["nChanged"], rec["results"]["A"]["pm_end"]["nChanged"], rec["results"]["A"]["pm_start"]["nCompared"])
    exp = (m["pmStartChangedDrives"], m["pmEndChangedDrives"], m["basis"]["nDrivesWithAlternative"])
    rec["controls"] = {"V0b_reimplementationIdentity": "0 mismatches on %d drives (4 quantities each)" % n_ids,
                       "V0a_completeGrid": "0 mismatches between A and R on %d drives whose registered grid has all four sensors at every second" % v0a_n,
                       "V1_M799Counts": {"expected(pm_start changed, pm_end changed, n compared)": list(exp), "got": list(got), "match": got == exp}}
    # materiality (spec section 3): at least 5 % of compared drives change pm_peak or pm_min by 2 C or more under one variant
    rec["materiality"] = {v: {q: (rec["results"][v][q]["share2COrMore"] or 0) >= 0.05 for q in ("pm_peak", "pm_min")} for v in VARIANTS}
    rec["materialForPropagation"] = [v for v in VARIANTS if any(rec["materiality"][v].values())]
    rec["consumerCensus"] = {"source": "static scan of compute_summary_arrays.py", "uses": consumer_census(os.path.join(ROOT, "compute_summary_arrays.py")),
                             "notes": ["prevPeakBatteryC and deltaPeak shift by exactly the pm_peak change; deltaStart and deltaPeak re-round (int minus float ambient, ties to even)",
                                       "the record 'Battery temp (pack mean)' reads the master T_pack_mean_max, not pm_peak (non-consumer)", "pm_min has no consumer"]}
    if got != exp:
        rec["controls"]["V1_M799Counts"]["status"] = "MISMATCH: reported, not tuned"
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(rec, f, indent=1, ensure_ascii=False, sort_keys=True)
    print(json.dumps({"controls": rec["controls"], "materialForPropagation": rec["materialForPropagation"],
                      "changed": {v: {q: rec["results"][v][q]["nChanged"] for q in QS} for v in VARIANTS}}, indent=1))


if __name__ == "__main__":
    try:
        main()
    except Stop as e:
        print("STOP:", e); sys.exit(3)
