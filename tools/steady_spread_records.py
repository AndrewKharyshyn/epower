#!/usr/bin/env python3
"""M969 (spec analyses/M969_spec.md Rev 1, Part C): cell-spread records over steady-current pairs, shown BESIDE the M924 support note. Master columns, the legacy Records rows and cellSpreadSupport are not touched.

Pairs, p95 (np.quantile, linear) and the tight-pair flag are the producer's (tools/cell_spread_support.py, same per-drive cache): a steady-current pair is a loaded pair (|I| > 50 A) with Vmax-Vmin skew <= 100 ms,
current skew <= 500 ms and the two adjacent current samples within 5 A.
C1  loaded pairs: per-drive p95 and single-sample maximum among drives with >= 20 (sensitivity 50) loaded pairs; the p95 record is a reproduction of M924.
C2  steady-current pairs: the same two statistics among drives with >= 20 (sensitivity 50) steady-current pairs.
Same drives: over the drives of C2, the two statistics from all loaded pairs and from one random subset of the loaded pairs of the same size per drive (seed 42 and the drive's own timestamp digits, so a later drive
does not change an earlier draw). A steady maximum cannot exceed the all-pairs maximum of the same drives, so only this comparison carries information.
Sensitivity: the M949 steady rule (tools/m949_spread.py, imported and not changed) with |I| > 50 A; the mask is checked against the sample count of m949_spread.drive_features in every drive.
Sampled extrema: counts and a runner-up on another day, no interval. Modes: --check (computes and compares with the payload, writes nothing) | --splice."""
import copy, datetime, hashlib, inspect, json, os, sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, ROOT]
import cell_spread_support as CS  # noqa: E402

KEY, FLOORS, SEED, RESOLUTION_MV = "steadySpreadRecords", (20, 50), 42, 1.0


def two_stats(s):
    s = np.asarray(s, dtype=float)
    return {"p95": float(np.quantile(s, 0.95)), "max": float(s.max())}


def digits(fn):
    return int("".join(c for c in str(fn) if c.isdigit()))


def random_subset(s, k, fn):
    """k of the drive's loaded pairs without replacement; the stream depends on the seed and the drive only."""
    return np.asarray(s, dtype=float)[np.sort(np.random.default_rng([SEED, digits(fn)]).choice(len(s), size=k, replace=False))]


def drive_sets(r):
    """The three pair sets of one drive (loaded pairs in time order, from the producer's record)."""
    s, m = np.asarray(r["spread"], dtype=float), np.asarray(r["tightMask"], dtype=bool)
    out = {"allLoaded": s, "steady": s[m]}
    if m.any():
        out["randomSubset"] = random_subset(s, int(m.sum()), r["file"])
    return out


def rank(rows, stat):
    """rows = [(statistics, record)]; best first, ties by the earliest file."""
    return sorted(rows, key=lambda x: (-x[0][stat], x[1]["file"]))


def record(ranked, stat):
    st, r = ranked[0]
    ru = next((x for x in ranked[1:] if x[1]["day"] != r["day"]), None)
    margin = None if ru is None else st[stat] - ru[0][stat]
    return {"value": round(st[stat], 3), "drive": r["file"], "day": r["day"], "nLoaded": r["nLoaded"], "nSteady": r["nTight"], "cadence": r["cadence"], "canonicalClean": r["canonClean"],
            "runnerUpOtherDay": None if ru is None else {"value": round(ru[0][stat], 3), "drive": ru[1]["file"], "day": ru[1]["day"], "marginMv": round(margin, 3)},
            "rankingResolved": None if ru is None else bool(margin >= RESOLUTION_MV - 1e-9)}


def support(recs):
    return {"nDrives": len(recs), "nDays": len({r["day"] for r in recs}), "byCadence": {c: sum(1 for r in recs if r["cadence"] == c) for c in sorted({r["cadence"] for r in recs})}}


def build_sets(recs):
    """C1, C2 and the same-drive comparison from the producer's per-drive records."""
    ld = [r for r in recs if not r.get("none") and r["nLoaded"] > 0]
    out = {"loadedPairs": {}, "steadyPairs": {}, "sameDrives": {}}
    for f in FLOORS:
        a = [r for r in ld if r["nLoaded"] >= f]
        t = [r for r in ld if r["nTight"] >= f]
        for name, sub, key in (("loadedPairs", a, "allLoaded"), ("steadyPairs", t, "steady")):
            rows = [(two_stats(drive_sets(r)[key]), r) for r in sub]
            out[name]["floor%d" % f] = {**support(sub), **({k: record(rank(rows, k), k) for k in ("p95", "max")} if rows else {"p95": None, "max": None})}
        cmp_ = {}
        for key in ("allLoaded", "randomSubset", "steady"):
            rows = [(two_stats(drive_sets(r)[key]), r) for r in t]
            cmp_[key] = {k: record(rank(rows, k), k) for k in ("p95", "max")} if rows else None
        out["sameDrives"]["floor%d" % f] = {**support(t), **cmp_, "steadyMaxEqualsAllPairsMax": bool(t and cmp_["steady"]["max"]["value"] == cmp_["allLoaded"]["max"]["value"])}
    return out


# ---------------------------------------------------------------- raw detail of the record drives
def pair_frame(loader, fn):
    """The producer's loaded-pair frame of one drive (same steps as cell_spread_support.load_records)."""
    import compute_summary_arrays as C
    from drive_raw_cache import fast_time
    df, _ = C._apply_speed_priority(loader(fn))
    df = df.rename(columns={k: v for k, v in C.RAW_MAP.items() if k in df.columns})
    p = CS.build_pairs(pd.Series(fast_time(df["time"], mixed=True)).values, df["Vcmax"].values, df["Vcmin"].values, df["I"].values)
    return p[p["I"].abs() > CS.LOADED_A].sort_values("t", kind="stable").reset_index(drop=True)


def tight_mask(p):
    return ((p["vskew_ms"] <= CS.S2_VSKEW_MS) & (p["iskew_ms"] <= CS.S2_ISKEW_MS) & (p["dI_adj"] <= CS.S2_DI_A)).to_numpy()


def detail(p, steady):
    """Clock, load events, skews and inverted pairs of the pairs a record uses."""
    q = p[tight_mask(p)].reset_index(drop=True) if steady else p
    ts = q["t"].to_numpy("datetime64[ns]").astype("int64") / 1e9
    k = int(np.argmax(q["spread_mv"].to_numpy(float)))
    return {"nPairsUsed": int(len(q)), "maxClock": CS._clock(q["t"].iloc[k].value), "maxPairVSkewMs": float(q["vskew_ms"].iloc[k]), "maxPairISkewMs": float(q["iskew_ms"].iloc[k]), "maxPairCurrentA": round(float(q["I"].iloc[k]), 1),
            "nEvents5": CS._events(ts, CS.EVENT_GAP_S), "nEvents10": CS._events(ts, CS.EVENT_GAP2_S), "maxVSkewMs": float(q["vskew_ms"].max()), "maxISkewMs": float(q["iskew_ms"].max()), "nInverted": int((q["spread_mv"] < 0).sum())}


def add_details(sets):
    import drive_raw_cache as drc
    loader, frames = drc.make_frame_loader(), {}
    for name, steady in (("loadedPairs", False), ("steadyPairs", True)):
        for f in sets[name].values():
            for k in ("p95", "max"):
                rec = f[k]
                if rec is None:
                    continue
                if rec["drive"] not in frames:
                    frames[rec["drive"]] = pair_frame(loader, rec["drive"])
                d = detail(frames[rec["drive"]], steady)
                assert d["nPairsUsed"] == rec["nSteady" if steady else "nLoaded"], (rec["drive"], d["nPairsUsed"])
                rec.update(d)


# ---------------------------------------------------------------- M949 steady rule, restricted to |I| > 50 A
def m949_pairs(data):
    """(n steady samples of the unchanged rule, spreads with |I| > 50 A); the mask lines repeat m949_spread.drive_features and are checked against its count."""
    import m949_spread as S9
    M = S9.M
    ch = S9.read(data)
    if any(c not in ch or len(ch[c][0]) < 2 for c in ("I", "Vcell_max", "Vcell_min", "soc", "T1", "T2", "T3", "T4")):
        return 0, []
    t, vmax = ch["Vcell_max"]
    I, _ = M.interp_current(t, ch["I"])
    tmin, vmin_v = ch["Vcell_min"]
    j = np.minimum(np.searchsorted(tmin, t), len(tmin) - 1)
    k = np.where(np.abs(tmin[np.maximum(j - 1, 0)] - t) <= np.abs(tmin[j] - t), np.maximum(j - 1, 0), j)
    vmin = np.where(np.abs(tmin[k] - t) <= S9.VMIN_AWAY_S, vmin_v[k], np.nan)
    Imin, _ = M.interp_current(tmin[k], ch["I"])
    ti, vi = ch["I"]
    b = np.searchsorted(ti, t, side="left")
    step, inside = np.full(len(t), np.nan), (b > 0) & (b < len(ti))
    step[inside] = np.abs(vi[b[inside]] - vi[b[inside] - 1])
    T = np.mean([M.nearest(t, ch[f"T{i}"], M.T_MAX_AWAY_S) for i in (1, 2, 3, 4)], axis=0)
    soc = M.nearest(t, ch["soc"], M.SOC_MAX_AWAY_S)
    with np.errstate(invalid="ignore"):
        steady = np.isfinite(I) & np.isfinite(vmin) & np.isfinite(T) & np.isfinite(soc) & (step < S9.STEADY_A) & (np.abs(Imin - I) < S9.STEADY_A)
        hi = steady & (np.abs(I) > CS.LOADED_A)
    return int(steady.sum()), [round(float(x), 3) for x in 1000.0 * (vmax - vmin)[hi]]


def m949_hash():
    import m949_spread as S9
    h = hashlib.sha256(inspect.getsource(m949_pairs).encode())
    for m in ("tools/m949_spread.py",) + tuple(S9.MODULES):
        with open(os.path.join(ROOT, m), "rb") as f:
            h.update(f.read().replace(b"\r\n", b"\n"))
    return h.hexdigest()[:16]


def m949_sensitivity(recs):
    import m949_spread as S9
    sh, rows, bad = m949_hash(), [], []
    for r in recs:
        if not r.get("rawSha256"):
            continue
        cp = os.path.join(CS.CACHE, f"m969_{r['rawSha256']}_{sh}.json")
        if os.path.exists(cp):
            with open(cp, encoding="utf-8") as f:
                d = json.load(f)
        else:
            with open(S9.M.resolve_raw_any(r["file"]), "rb") as f:
                data = f.read()
            assert hashlib.sha256(data).hexdigest() == r["rawSha256"], r["file"]
            n, sp = m949_pairs(data)
            d = {"nSteady": n, "nSteadyM949": int(S9.drive_features(data)["steady"]["n"]), "spread": sp}
            with open(cp, "w", encoding="utf-8") as f:
                json.dump(d, f)
        if d["nSteady"] != d["nSteadyM949"]:
            bad.append(r["file"])
        if d["spread"]:
            rows.append((two_stats(d["spread"]), dict(r, nTight=len(d["spread"]), nLoaded=r.get("nLoaded", 0))))
    out = {"rule": "tools/m949_spread.py steady rule unchanged (current step < 5 A across the bracket, current at the Vmin time within 5 A, Vmin within 1 s), restricted to |I| > 50 A", "nMaskMismatch": len(bad)}
    for f in FLOORS:
        e = [x for x in rows if x[1]["nTight"] >= f]
        out["floor%d" % f] = {**support([x[1] for x in e]), **({k: record(rank(e, k), k) for k in ("p95", "max")} if e else {"p95": None, "max": None})}
    return out


# ---------------------------------------------------------------- payload
def compute():
    recs, stats = CS.load_records()
    with open(CS.ARR, encoding="utf-8") as f:
        A = json.load(f)
    base = CS.build(recs, A)
    if base["reproductionR1_master"]["stopForDirector"] or base["reproductionR2_pooled"]["stopForDirector"]:
        sys.exit("STOP: reproduction layer R1 or R2 of M924 failed")
    sets = build_sets(recs)
    f20 = base["records"]["floor20"]
    assert (sets["loadedPairs"]["floor20"]["p95"]["drive"], sets["loadedPairs"]["floor20"]["p95"]["value"]) == (f20["drive"], f20["value"]), "C1 p95 does not reproduce M924"
    add_details(sets)
    sens = m949_sensitivity(recs)
    if sens["nMaskMismatch"]:
        sys.exit("STOP: the M949 steady mask is not reproduced in %d drives" % sens["nMaskMismatch"])
    with open(os.path.join(ROOT, "drive_master.csv"), "rb") as f:
        md5 = hashlib.md5(f.read()).hexdigest()
    block = {"_provenance": "GENERATED by tools/steady_spread_records.py (M969, spec analyses/M969_spec.md Rev 1). Do not hand-edit.", "schemaVersion": 1,
             "basis": "app-reported BMS cell-voltage extrema and HV current, paired by the rule of cellSpreadSupport; raw/ = sha256-verified originals (M366); beside the legacy Records rows, master columns unchanged",
             "inputs": {"driveMasterMd5": md5, "rawListSha256": hashlib.sha256(json.dumps(sorted((r["file"], r["rawSha256"]) for r in recs)).encode()).hexdigest()},
             "rule": {"loadedAboveA": CS.LOADED_A, "vSkewMsMax": CS.S2_VSKEW_MS, "iSkewMsMax": CS.S2_ISKEW_MS, "adjacentCurrentWithinA": CS.S2_DI_A, "floors": list(FLOORS), "percentile": "np.quantile, linear", "seed": SEED,
                      "resolutionMv": RESOLUTION_MV, "population": "every logged drive, flagged ones included, as the legacy rows; the winner states its own flag"},
             **sets, "sensitivityM949Rule": sens,
             "limits": ["sampled extrema: counts and a runner-up on another day, no interval",
                        "with 20 pairs the p95 lies between the second-highest and the highest pair, so it is close to the maximum",
                        "the random subset is one seeded draw per drive",
                        "a steady-current pair lowers the timing contribution to the spread, it does not remove it; no cause is identified",
                        "the p95 record over loaded pairs reproduces the M924 record"],
             "extractorSourceHash": CS._src_hash(), "m949SourceHash": m949_hash()}
    return json.loads(json.dumps(block)), A, stats


def splice(block, A):
    old = {k: json.dumps(v, sort_keys=True) for k, v in A.items() if k not in (KEY, "_artifactStamps")}
    old_st = {k: json.dumps(v, sort_keys=True) for k, v in A["_artifactStamps"].items() if k != KEY}
    A[KEY] = block
    st = copy.deepcopy(A["_artifactStamps"]["fuelContract"])
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    st.update(corpusHash=block["inputs"]["driveMasterMd5"], generatedAt=now, computedAt=now, includedInReleaseAt=now, computationStatus="computed", upstreamHashes=dict(block["inputs"]),
              computationStatusNote="M969: computed by tools/steady_spread_records.py from the per-drive pair cache of tools/cell_spread_support.py; additive, no published value recomputed; not M299-reproducible.")
    for k in ("carriedForward", "reissuedFrom", "reissueNote"):
        st.pop(k, None)
    A["_artifactStamps"][KEY] = st
    assert old == {k: json.dumps(v, sort_keys=True) for k, v in A.items() if k not in (KEY, "_artifactStamps")}
    assert old_st == {k: json.dumps(v, sort_keys=True) for k, v in A["_artifactStamps"].items() if k != KEY}
    with open(CS.ARR, "w", encoding="utf-8", newline="\n") as f:
        json.dump(A, f, ensure_ascii=False, indent=1)


def main():
    if not {"--check", "--splice"} & set(sys.argv):
        sys.exit("usage: python tools/steady_spread_records.py --check|--splice")
    block, A, stats = compute()
    same = A.get(KEY) == block
    print(json.dumps({"stats": stats, "equalsPayload": same, **{k: block[k] for k in ("loadedPairs", "steadyPairs", "sameDrives", "sensitivityM949Rule")}}))
    if "--splice" in sys.argv:
        splice(block, A)
        print(json.dumps({KEY: "written"}))
    elif KEY in A and not same:
        sys.exit(1)


if __name__ == "__main__":
    main()
