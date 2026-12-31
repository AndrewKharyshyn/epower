#!/usr/bin/env python3
"""M993 (analyses/M993_spec.md Rev 2): use of the assumed battery window across linked episodes (chains of >= 2 drives joined by the M850 rule).
Basis of the rule = the sum of segment excursions (the M553 convention; grows with chain length, so it is not a bound on window use: Director ruling after the audit); the concatenated trace is the displayed estimate.
Additive payload key `windowUseEpisodes`; no existing value changes. Needs raw/ and the M850 boundary tallies (tools/m850_soc_episodes.py --extract).
Usage: python tools/window_use_episodes.py --check|--splice"""
import copy, datetime, hashlib, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import window_use as WU
import power_duration as PD
import m850_soc_episodes as M850

ARR = os.path.join(ROOT, "summary_arrays.json")
OUT = os.path.join(ROOT, "analyses", "M993_check.json")
KEY = "windowUseEpisodes"
CAPS, CAP_MAIN = WU.CAPS, WU.CAP_MAIN
GAP_S, SEED, DRAWS = WU.GAP_S, 42, 4000
LIMITS = (M850.L_PRIMARY,) + tuple(M850.L_GRID)


def _rule_frame(dm):
    """M999 (M951 S2): gross energy on the active throughput integration rule (tools/exposure_frame.py, loaded by path); under r0 the same object."""
    import importlib.util, os
    here = os.path.dirname(os.path.abspath(__file__))
    p = os.path.join(here, "exposure_frame.py") if os.path.basename(here) == "tools" else os.path.join(here, "tools", "exposure_frame.py")
    spec = importlib.util.spec_from_file_location("exposure_frame", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.TF.throughput_frame(dm)


def seg_stats(ts, y):
    """per supported segment (min, max, net) of the integral of y dt / 3600, relative to the segment start (the M553 kernel)."""
    ts = np.asarray(ts, float); y = np.asarray(y, float)
    brk = np.flatnonzero(np.diff(ts) > GAP_S)
    edges = [0] + [int(b) + 1 for b in brk] + [len(ts)]
    out = []
    for a, b in zip(edges[:-1], edges[1:]):
        if b - a < 2:
            continue
        e = WU.excursion(ts[a:b], y[a:b])          # one segment: range; the signed limits follow from the trace below
        t, v = ts[a:b], y[a:b]
        d = np.diff(t)
        q = np.concatenate([[0.0], np.cumsum((v[:-1] + v[1:]) / 2.0 * d / 3600.0)])
        cand = [q]
        cross = np.flatnonzero((d > 0) & (v[:-1] * v[1:] < 0))
        if len(cross):
            tau = d[cross] * v[cross] / (v[cross] - v[cross + 1])
            cand.append(q[cross] + (v[cross] * tau + (v[cross + 1] - v[cross]) * tau * tau / (2.0 * d[cross])) / 3600.0)
        allq = np.concatenate(cand)
        assert abs(float(allq.max() - allq.min()) - e["upper"]) < 1e-9
        out.append((float(allq.min()), float(allq.max()), float(q[-1])))
    return out


def chain(seglists, offsets=None):
    """concatenate drives: every segment starts where the previous one ended; offsets[k] is added before drive k (parked step)."""
    cum, lo, hi, upper, lower = 0.0, 0.0, 0.0, 0.0, 0.0
    first = True
    for k, segs in enumerate(seglists):
        if offsets is not None and k:
            cum += offsets[k - 1]
            lo, hi = min(lo, cum), max(hi, cum)
        for mn, mx, net in segs:
            if first:
                lo, hi, first = cum + mn, cum + mx, False
            lo, hi = min(lo, cum + mn), max(hi, cum + mx)
            upper += mx - mn; lower = max(lower, mx - mn); cum += net
    return {"trace": hi - lo, "upper": upper, "lower": lower, "net": cum}


def drive_streams(files, dm):
    import ah_throughput as AH
    import compute_drive_summary_v6 as D
    loader = AH.raw_loader()
    rows = dm.set_index("file")
    out = {}
    for fn in files:
        b = loader(fn)
        ps = None
        if b is not None:
            df, t = D._prep_bytes(b)
            ps = WU.pairs(df, t)
        if ps is None:
            continue
        ts, Id, V = ps
        r = rows.loc[fn]
        off = float(r["I_offset_A_applied"]) if pd.notna(r.get("I_offset_A_applied")) else 0.0
        off2 = float(r["I_offset_2p_A_applied"]) if pd.notna(r.get("I_offset_2p_A_applied")) else 0.0
        span = float(ts[-1] - ts[0])
        d = np.diff(ts)
        out[fn] = {"ah": seg_stats(ts, Id), "kwh": seg_stats(ts, Id * V / 1000.0), "kwhOff": seg_stats(ts, (Id - off) * V / 1000.0), "kwhOff2": seg_stats(ts, (Id - off2) * V / 1000.0),
                   "vMed": float(np.median(V)), "gapS": float(d[d > GAP_S].sum()), "spanS": span, "rawSha256": hashlib.sha256(b).hexdigest()}
    return out


def episodes_for(L, informative_only, A):
    d, P, E = A["d"], A["P"], A["E"]
    exp = A["exp"]
    step = E["step"].to_numpy(float); resid = step - exp
    linked = np.zeros(len(P), bool); linked[E.index.to_numpy()] = M850.link_mask(step, resid, L)
    if informative_only:
        tab = A["M850"]["configs"]["outOfDay_L%.1f" % L]["nullTable"]
        inf = {s for s, lab in enumerate(M850.GAP_LABELS) if tab.get(lab, {}).get("status") == "informative"}
        for k in E.index:
            if int(P["str"][k]) not in inf:
                linked[k] = False
    steps = {int(P["i"][k]): float(P["step"][k]) for k in np.flatnonzero(linked)}
    return M850.episodes(d, P, linked), steps


def rows_for(chains, steps, A):
    d, S, cad, gross = A["d"], A["streams"], A["cad"], A["gross"]
    rows, drops = [], {}
    for ch in chains:
        if len(ch) < 2:
            continue
        files = [d["file"].iat[c] for c in ch]
        why = "no pair stream" if any(f not in S for f in files) else "no gross throughput" if any(gross.get(f) is None for f in files) else None
        if why:
            drops.setdefault(why, []).append(len(ch)); continue
        st = [steps[ch[k]] for k in range(len(ch) - 1)]
        V = float(np.median([S[f]["vMed"] for f in files]))
        r = {"day": d["day"].iat[ch[0]], "k": len(ch), "files": files, "gross": float(sum(gross[f] for f in files)),
             "socSwing": float(d["soc_max"].iloc[ch].max() - d["soc_min"].iloc[ch].min()),
             "gapShare": float(sum(S[f]["gapS"] for f in files) / max(sum(S[f]["spanS"] for f in files), 1e-9))}
        cads = {cad.get(f, "unknown") for f in files}
        r["cadence"] = "fast" if cads == {"fast"} else "slow" if cads == {"slow"} else "mixed"
        ah, kw = chain([S[f]["ah"] for f in files]), chain([S[f]["kwh"] for f in files])
        r.update(ahTrace=ah["trace"], ahUpper=ah["upper"], ahLower=ah["lower"], kTrace=kw["trace"], kUpper=kw["upper"], kLower=kw["lower"], kNet=kw["net"])
        r["kUpperOff"] = chain([S[f]["kwhOff"] for f in files])["upper"]
        r["kUpperOff2"] = chain([S[f]["kwhOff2"] for f in files])["upper"]
        r["kTraceOff"] = chain([S[f]["kwhOff"] for f in files])["trace"]
        r["kTraceOff2"] = chain([S[f]["kwhOff2"] for f in files])["trace"]
        for cap in CAPS:
            off = [-s / 100.0 * cap for s in st]
            r["kParked%s" % cap] = chain([S[f]["kwh"] for f in files], off)["trace"]
            r["kUpperSteps%s" % cap] = kw["upper"] + float(sum(abs(o) for o in off))
        r["ahParked"] = chain([S[f]["ah"] for f in files], [-s / 100.0 * CAP_MAIN * 1000.0 / V for s in st])["trace"]
        r["maxDriveTrace"] = max(chain([S[f]["kwh"]])["trace"] for f in files)
        r["driveR"] = [gross[f] / chain([S[f]["kwh"]])["upper"] for f in files if chain([S[f]["kwh"]])["upper"] > 0]
        rows.append(r)
    return rows, {k: {"n": len(v), "chainLengths": sorted(v)} for k, v in drops.items()}


def share_block(x, days, cap):
    f = (np.asarray(x) / cap >= 1.0).astype(float)
    nd = len(set(days))
    up = None
    if nd >= 5:
        ud = sorted(set(days)); by = {u: f[[i for i, dd in enumerate(days) if dd == u]] for u in ud}
        idx = np.random.default_rng(SEED).integers(0, nd, size=(DRAWS, nd))
        up = float(np.quantile([np.concatenate([by[ud[j]] for j in row]).mean() for row in idx], 0.95))
    if f.sum() == 0 and nd:
        up = max(up or 0.0, 1.0 - 0.05 ** (1.0 / nd))          # zero count: the bootstrap bound is 0, use the day-level binomial bound
    return {"count": int(f.sum()), "n": int(len(f)), "share": round(float(f.mean()), 4), "upper95": None if up is None else round(up, 4)}


def r_block(rows, key, days):
    R = np.array([r["gross"] / r[key] for r in rows if r[key] > 0]); rd = [r["day"] for r in rows if r[key] > 0]
    ci = WU._boot(R, rd, np.median) if len(set(rd)) >= 5 else None
    return {"median": round(float(np.median(R)), 3), "ci95": None if ci is None else [round(c, 3) for c in ci], "n": int(len(R)), "nDays": len(set(rd))}


def verdict_of(V):
    """spec Rev 2 change 1: a different verdict under any assumption is assumption-dependent, whichever way the basis (V["upper"]) came out."""
    return V["upper"]["verdict"] if all(v["verdict"] == V["upper"]["verdict"] for v in V.values()) else "assumption-dependent"


def judge(rb, sb):
    return "consistent with buffer use" if (rb["ci95"] and rb["ci95"][0] > WU.R_THRESHOLD and sb["share"] <= WU.WINDOW_USED_MAX) else "not supported"


def block(rows):
    if not rows:
        return {"nEpisodes": 0, "nDays": 0}
    days = [r["day"] for r in rows]
    pc = lambda key, scale=1.0: {f"p{q}": PD._pct_boot([r[key] * scale for r in rows], days, q) for q in (50, 90, 95)} | {"max": round(float(max(r[key] * scale for r in rows)), 4)}
    b = {"nEpisodes": len(rows), "nDays": len(set(days)), "nDrives": int(sum(r["k"] for r in rows)), "drivesPerEpisode": {"median": float(np.median([r["k"] for r in rows])), "max": int(max(r["k"] for r in rows))},
         "exploratory": bool(len(rows) < 10 or len(set(days)) < 5),
         "ahTrace": pc("ahTrace"), "ahUpper": pc("ahUpper"), "ahLower": pc("ahLower"), "ahParkedStep": pc("ahParked"), "kwhTrace": pc("kTrace"), "kwhUpper": pc("kUpper"), "socSwingPoints": pc("socSwing"),
         "gapShare": {"p50": round(float(np.percentile([r["gapShare"] for r in rows], 50)), 4), "p95": round(float(np.percentile([r["gapShare"] for r in rows], 95)), 4)}}
    b["assumedWindow"] = {str(c): {"capKwh": c, "verified": False, "shareUpperP": {f"p{q}": round(float(np.percentile([r["kUpper"] / c for r in rows], q)), 4) for q in (50, 95)},
                                   "shareTraceP": {f"p{q}": round(float(np.percentile([r["kTrace"] / c for r in rows], q)), 4) for q in (50, 95)},
                                   "atLeastWindowUpper": share_block([r["kUpper"] for r in rows], days, c), "atLeastWindowTrace": share_block([r["kTrace"] for r in rows], days, c)} for c in CAPS}
    variants = {"upper": ("kUpper", CAP_MAIN), "trace": ("kTrace", CAP_MAIN), "upperAt1p5": ("kUpper", CAPS[0]), "parkedStep": ("kParked%s" % CAP_MAIN, CAP_MAIN),
                "upperPlusSteps": ("kUpperSteps%s" % CAP_MAIN, CAP_MAIN), "currentOffset": ("kUpperOff", CAP_MAIN), "currentOffset2p": ("kUpperOff2", CAP_MAIN), "traceCurrentOffset": ("kTraceOff", CAP_MAIN), "traceCurrentOffset2p": ("kTraceOff2", CAP_MAIN)}
    V = {}
    for name, (key, cap) in variants.items():
        rb = r_block(rows, key, days); sb = share_block([r[key] for r in rows], days, cap)
        V[name] = {"capKwh": cap, "R": rb, "atLeastWindow": sb, "verdict": judge(rb, sb)}
    b["variants"] = V
    base = V["upper"]["verdict"]
    b["verdict"] = verdict_of(V)
    b["shareBoundAboveLimit"] = bool((V["upper"]["atLeastWindow"]["upper95"] or 1.0) > WU.WINDOW_USED_MAX)
    b["rByDrivesPerEpisode"] = {lab: (r_block(sub, "kUpper", [r["day"] for r in sub]) if sub else None) for lab, sub in (("2", [r for r in rows if r["k"] == 2]), ("3-4", [r for r in rows if 3 <= r["k"] <= 4]), ("5+", [r for r in rows if r["k"] >= 5]))}
    dr = [x for r in rows for x in r["driveR"]]
    b["singleDriveR"] = {"median": round(float(np.median(dr)), 3), "n": len(dr)}
    b["episodeOverLargestDrive"] = {"median": round(float(np.median([r["kTrace"] / r["maxDriveTrace"] for r in rows if r["maxDriveTrace"] > 0])), 3), "note": "at least 1 by construction; not a finding"}
    return b


def compute():
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    dm = _rule_frame(dm)
    d = M850.load_drives(); P = M850.pairs(d); E = P[P["outcome"] == "eligible"].copy()
    exp, _ = M850.expectations(E, "outOfDay")
    A = {"d": d, "P": P, "E": E, "exp": exp, "M850": json.load(open(os.path.join(ROOT, "analyses", "M850_soc_episodes.json"), encoding="utf-8"))}
    assert A["M850"]["masterMd5"] == M850.md5("drive_master.csv"), "M850 result is for another corpus: rebuild it first"
    cr = pd.read_csv("cadence_regime.csv"); A["cad"] = dict(zip(cr.file, cr.regime))
    A["gross"] = {f: (float(g) if pd.notna(g) else None) for f, g in zip(dm["file"], dm["gross_throughput_kwh"])}
    A["streams"] = drive_streams(list(d.loc[d["incl"], "file"]), dm)
    # K1: a one-drive chain reproduces the M553 kernel
    for f in list(A["streams"])[:25]:
        one = chain([A["streams"][f]["kwh"]])
        assert abs(one["upper"] - sum(x[1] - x[0] for x in A["streams"][f]["kwh"])) < 1e-12 and one["lower"] <= one["upper"] + 1e-12
    res = {"configs": {}}
    for L in LIMITS:
        for inf in (True, False):
            chains, steps = episodes_for(L, inf, A)
            # K5 before any drop: the chain count equals M850
            want = A["M850"]["configs"]["outOfDay_L%.1f" % L]["episodesInformativeStrataOnly" if inf else "episodesAllStrata"]
            assert sum(1 for c in chains if len(c) >= 2) == want["all linked (2+)"]["nEpisodes"], (L, inf, want["all linked (2+)"]["nEpisodes"])
            rows, drops = rows_for(chains, steps, A)
            for r in rows:                                   # K3 / K4
                assert r["kLower"] <= r["kTrace"] + 1e-9 and r["kTrace"] <= r["kUpper"] + 1e-9, (r["files"][0], r["kLower"], r["kTrace"], r["kUpper"])
                assert abs(r["kNet"]) <= r["kTrace"] + 1e-9 and r["kUpper"] <= r["gross"] + WU.TOL_GROSS_KWH * r["k"]
            name = "L%.1f_%s" % (L, "informative" if inf else "allStrata")
            res["configs"][name] = {"nChains": len(chains), "nChainsOfTwoOrMore": int(sum(1 for c in chains if len(c) >= 2)), "m850EpisodeCount": want["all linked (2+)"]["nEpisodes"],
                                    "drops": drops, "all": block(rows), **{c: block([r for r in rows if r["cadence"] == c]) for c in ("fast", "slow", "mixed")}}
    head = res["configs"]["L%.1f_informative" % M850.L_PRIMARY]
    verdicts = {}
    for g in ("fast", "slow", "mixed", "all"):
        base = head[g].get("verdict")
        others = [res["configs"]["L%.1f_informative" % L][g].get("verdict") for L in M850.L_GRID]
        verdicts[g] = base if base is None or all(o == base for o in others) else "limit-dependent"
    res["verdicts"] = verdicts
    res["rawListSha256"] = hashlib.sha256(json.dumps(sorted((f, s["rawSha256"]) for f, s in A["streams"].items())).encode()).hexdigest()
    return res


def main():
    res = compute()
    out = {"_provenance": "GENERATED by tools/window_use_episodes.py (M993). Do not hand-edit.", "schemaVersion": 1,
           "basis": "M553 pair stream per drive, segments split at raw steps > 5 s, concatenated in time order along the M850 linked chains; no charge is assumed to move in any gap except in the parked-step case; terminal energy, not stored energy",
           "inputs": {"driveMasterMd5": M850.md5("drive_master.csv"), "rawListSha256": res["rawListSha256"]},
           "rule": f"consistent with buffer use iff lower 95 % bound of median R > {WU.R_THRESHOLD} AND share of episodes at or above the window <= {WU.WINDOW_USED_MAX}, on the sum of segment excursions (pre-registered rule basis); a different verdict under another assumption: assumption-dependent; under another link limit: limit-dependent",
           "headline": "L%.1f_informative" % M850.L_PRIMARY, "verdicts": res["verdicts"], "configs": res["configs"],
           "limits": ["no parked current is logged", "terminal energy includes resistive losses", "CAP_KWH is unverified", "R rises mechanically with chain length, so R above 2 alone is weak evidence", "one vehicle, one driver", "the summed quantity grows with the number of segments (post-result audit finding); it is not a bound on window use for chains", "the trace assumes no energy moves in gaps and accumulates any current offset; it is not a bound either"]}
    out = json.loads(json.dumps(out, default=float))
    json.dump(out, open(OUT, "w", encoding="utf-8"), indent=1)
    h = out["configs"][out["headline"]]
    print(json.dumps({"verdicts": out["verdicts"], "nEpisodes": {g: h[g]["nEpisodes"] for g in ("all", "fast", "slow", "mixed")}, "drops": h["drops"]}))
    if "--splice" in sys.argv:
        A2 = json.load(open(ARR, encoding="utf-8"))
        skip = (KEY, "_artifactStamps")
        before = {k: json.dumps(v, sort_keys=True) for k, v in A2.items() if k not in skip}
        A2[KEY] = out
        st = copy.deepcopy(A2["_artifactStamps"]["fuelContract"])
        st.update(corpusHash=out["inputs"]["driveMasterMd5"], generatedAt=datetime.datetime.now(datetime.timezone.utc).isoformat(), computationStatus="computed",
                  computationStatusNote="M993: computed by tools/window_use_episodes.py from the raw bytes; additive, no published value recomputed; not M299-reproducible.", upstreamHashes=dict(out["inputs"]))
        st.pop("carriedForward", None)
        st["includedInReleaseAt"] = st["computedAt"] = st["generatedAt"]
        A2["_artifactStamps"][KEY] = st
        assert before == {k: json.dumps(v, sort_keys=True) for k, v in A2.items() if k not in skip}
        with open(ARR, "w", encoding="utf-8", newline="\n") as f:
            json.dump(A2, f, ensure_ascii=False, indent=1)
        print("spliced")


if __name__ == "__main__":
    main()
