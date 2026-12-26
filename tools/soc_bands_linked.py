#!/usr/bin/env python3
"""M857 (analyses/M857_spec.md Rev 3, frozen): additive payload key `socBandsLinked` = SoC continuity applied to the Battery Operating Map
(first-trigger SoC by link status, cross-boundary discharge half-cycles by carrying -> receiving class, pair transition table, oscillation attribution).

The link decision is the M850 Rev 3 rule, imported unchanged from tools/m850_soc_episodes.py (load_drives, pairs, expectations, link_mask, episodes); only a population
restriction (gap <= 24 h) is applied after it. The engine-on segment detector replicates the S.socBands detector of compute_summary_arrays.py (_RawAccum.add) and is gated
against the stored S.socBands (gate A); the pair outcomes are gated against S.socEpisodes (gate B).

Modes (PYTHONUTF8=1 XT_RAW_DIR=$PWD/raw):
  --target   write analyses/M857_target.json (known-answer targets from the stored S.socBands / S.socEpisodes; no M857 estimate is read)
  --extract  per-drive engine-on events from the cached 1 s frames -> $TEMP/m857_events.pkl (cache keyed by raw manifest sha256 and code hash)
  --build    gates + estimates -> analyses/M857_result.json (stops, writes no estimate, if a gate fails)
  --splice   writes ONLY /socBandsLinked and its stamp into summary_arrays.json (deep-diff asserted)
  --all      extract + build + splice (ingestion stage `soc_bands_linked`)"""
import copy, datetime, hashlib, json, os, pickle, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np
import pandas as pd
import m850_soc_episodes as M

TMP = os.environ.get("TEMP") or "/tmp"
EVPKL = os.path.join(TMP, "m857_events.pkl")
CACHE_DIR = os.path.join(ROOT, "soc_events_cache")
OUT = os.path.join(ROOT, "analyses", "M857_result.json")
TARGET = os.path.join(ROOT, "analyses", "M857_target.json")
SPEC = os.path.join(ROOT, "analyses", "M857_spec.md")
ARR = os.path.join(ROOT, "summary_arrays.json")
KEY = "socBandsLinked"
CLASS_ORDER = ["urban", "mixed", "mixed_highway", "highway"]

# fixed in the frozen spec before any result
MIN_SEG_S = 2                  # = compute_summary_arrays.MIN_ENGINE_START_S
GAP_CAP_H = 24.0
MECH_PP, MECH_PP_SENS = 0.5, 1.0
MATERIAL_PP = 1.0
NB, SEED = 4000, 42
FLOOR_EV = (200, 10, 5)        # events, drives, days (event cells)
FLOOR_U = (10, 5)              # units, days (one value per drive / pair)
EXPL_U = (5, 3)
ALPHA_FAM_E1 = 0.05 / 4        # 4 classes -> 98.75 %
PERM_P = 0.0125
NULL_DAYS, NULL_MIN = 30, 20
PRIMARY = ("outOfDay", 2.0)


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def canon_sha(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False, default=float).encode("utf-8")).hexdigest()


# ----------------------------------------------------------------------------------------------------------------------------------
# detector (replicates S.socBands: compute_summary_arrays._RawAccum.add, engine-on segment = rpm > ENGINE_ONSET_RPM run >= MIN_ENGINE_START_S)
# ----------------------------------------------------------------------------------------------------------------------------------
def detect_events(rpm, soc, onset, min_len=MIN_SEG_S):
    """rpm, soc: 1 s grid arrays. Returns a list of (start_idx, stop_idx, trigger_soc, stop_soc, censHead, censTail), one per segment of length >= min_len (NaN rpm = engine off)."""
    rpm = np.asarray(rpm, float); soc = np.asarray(soc, float)
    if rpm.size == 0:
        return []
    on = np.nan_to_num(rpm, nan=0.0) > onset
    edges = np.diff(np.concatenate([[0], on.astype(int), [0]]))
    st = np.where(edges == 1)[0]
    sp = np.where(edges == -1)[0] - 1
    ln = np.where(edges == -1)[0] - np.where(edges == 1)[0]
    out = []
    for a, b, n in zip(st, sp, ln):
        if n >= min_len:
            out.append((int(a), int(b), float(soc[a]), float(soc[b]), bool(a == 0), bool(b == rpm.size - 1)))
    return out


def hz_frame(df):
    """1 s frame with the S.socBands read path (per-column ffill limit 15 on the native rows, 1 s mean, ffill limit 15)."""
    import compute_summary_arrays as C
    df = df.rename(columns={k: v for k, v in C.RAW_MAP.items() if k in df.columns})
    if "time" not in df:
        return None
    t = C._ft(df["time"], mixed=True)

    def col(name, lo=None, hi=None):
        if name not in df:
            return None
        s = pd.to_numeric(df[name], errors="coerce").ffill(limit=15)
        if lo is not None:
            s = s.where(s >= lo)
        if hi is not None:
            s = s.where(s <= hi)
        return s
    g1 = pd.DataFrame({"t": t})
    for cN, cS in [("eng_rpm", col("eng_rpm", 0)), ("soc", col("soc", 0, 100))]:
        g1[cN] = cS.values if cS is not None else np.nan
    g1 = g1.dropna(subset=["t"]).set_index("t")
    return g1.resample("1s").mean().ffill(limit=15)


def _code_hash():
    return hashlib.sha256((sha(__file__) + "|" + sha(os.path.join(ROOT, "compute_summary_arrays.py"))).encode()).hexdigest()


def extract(use_cache=True):
    import compute_summary_arrays as C
    import drive_raw_cache as drc
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    key = hashlib.sha256((sha("raw_manifest.json") + "|" + _code_hash() + "|" + str(C.ENGINE_ONSET_RPM) + "|" + drc.quarantine_key()).encode()).hexdigest()  # M979: the frame loader quarantines out-of-range samples; its key is part of the cache key
    os.makedirs(CACHE_DIR, exist_ok=True)
    cp = os.path.join(CACHE_DIR, "events_%s.pkl" % key[:16])
    if use_cache and os.path.exists(cp):
        rows = pickle.load(open(cp, "rb")); print("events cache hit", cp)
    else:
        fl = drc.make_frame_loader()
        dist = dict(zip(dm["file"], dm["distance_km"])); cond = dict(zip(dm["file"], dm["drive_type"]))
        rows = {}
        for fn in dm["file"]:
            try:
                fr = fl(fn)
                if fr is None:
                    continue
                hz = hz_frame(fr)
                if hz is None or not len(hz):
                    continue
                soc = hz["soc"].to_numpy(float); ok = ~np.isnan(soc)
                rec = {"hzStart": float(soc[ok][0]) if ok.any() else None, "hzEnd": float(soc[ok][-1]) if ok.any() else None, "nHz": int(len(hz)), "events": []}
                cls = cond.get(fn) if cond.get(fn) in CLASS_ORDER else None
                dk = dist.get(fn)
                if dk and dk > 0 and cls:
                    rec["events"] = detect_events(hz["eng_rpm"].to_numpy(float), soc, C.ENGINE_ONSET_RPM)
                rows[fn] = rec
            except Exception as e:
                rows[fn] = {"error": repr(e)[:120], "events": []}
        pickle.dump(rows, open(cp, "wb"))
    pickle.dump({"key": key, "rows": rows}, open(EVPKL, "wb"))
    print("extracted", sum(1 for v in rows.values() if "nHz" in v), "files;", sum(len(v["events"]) for v in rows.values()), "events;", sum(1 for v in rows.values() if "error" in v), "errors")


# ----------------------------------------------------------------------------------------------------------------------------------
# gates
# ----------------------------------------------------------------------------------------------------------------------------------
def _soc_band(lst):
    a = np.array([x for x in lst if x is not None and not np.isnan(x)])
    if len(a) < 3:
        return None
    lo, hi = np.percentile(a, [25, 75])
    return (int(round(lo)), int(round(hi)), round(float(np.median(a)), 1), int(len(a)))


def bands_from_events(rows, cls_by_file):
    """socBands rows rebuilt from the per-drive events of ALL drives fed to category_B (before any restriction)."""
    trig = {k: [] for k in CLASS_ORDER}; stop = {k: [] for k in CLASS_ORDER}
    for fn, r in rows.items():
        c = cls_by_file.get(fn)
        if c not in CLASS_ORDER:
            continue
        for (_, _, tr, sp, _, _) in r["events"]:
            if not np.isnan(tr):
                trig[c].append(tr)
            if not np.isnan(sp):
                stop[c].append(sp)
    out = {}
    for k in CLASS_ORDER:
        for ph, src in (("trigger", trig), ("stop", stop)):
            v = _soc_band(src[k])
            if v is not None:
                out["%s|%s" % (k, ph)] = {"lo": v[0], "hi": v[1], "med": v[2], "n": v[3]}
    return out


def gate_a(rebuilt, socbands):
    ref = {"%s|%s" % (b["cls"], b["phase"]): {"lo": b["lo"], "hi": b["hi"], "med": b["med"], "n": b["n"]} for b in socbands}
    bad = {k: {"tool": rebuilt.get(k), "payload": ref.get(k)} for k in sorted(set(ref) | set(rebuilt)) if rebuilt.get(k) != ref.get(k)}
    return {"pass": not bad, "nCells": len(ref), "mismatches": bad}


def gate_b(P, cfgs, soc_ep):
    """Pair outcomes and linked counts per configuration equal those of the freshly computed S.socEpisodes (same master MD5)."""
    bad = {}
    po = {k: int(v) for k, v in P["outcome"].value_counts().items()}
    if po != {k: int(v) for k, v in soc_ep["pairOutcomes"].items()}:
        bad["pairOutcomes"] = {"tool": po, "payload": soc_ep["pairOutcomes"]}
    for name, c in cfgs.items():
        ref = soc_ep["configs"][name]["outcomes"]
        mine = {"linked": int(c["linkedE"].sum()), "brokenRise": c["brokenRise"], "brokenDrop": c["brokenDrop"], "nEligible": int(len(c["E"]))}
        if mine != ref:
            bad[name] = {"tool": mine, "payload": ref}
    return {"pass": not bad, "configs": sorted(cfgs), "mismatches": bad}


# ----------------------------------------------------------------------------------------------------------------------------------
# links
# ----------------------------------------------------------------------------------------------------------------------------------
def link_config(d, P, E, mode, L, expect_override=None):
    exp, fit = M.expectations(E, mode)
    if expect_override is not None:
        exp = np.asarray(expect_override, float)
    step = E["step"].to_numpy(float); resid = step - exp
    linkedE = M.link_mask(step, resid, L)
    n = len(P)
    linked = np.zeros(n, bool); linked[E.index.to_numpy()] = linkedE
    expect_full = np.full(n, np.nan); expect_full[E.index.to_numpy()] = exp
    reason = P["outcome"].to_numpy(dtype=object).copy()
    for kk, (idx, s, r) in enumerate(zip(E.index.to_numpy(), step, resid)):
        reason[idx] = "linked" if linkedE[kk] else ("brokenRise" if s > M.RISE_PP else "brokenDrop")
    return {"mode": mode, "L": L, "E": E, "fit": fit, "linkedE": linkedE, "linked": linked, "expect": expect_full, "reason": reason,
            "brokenRise": int((step > M.RISE_PP).sum()), "brokenDrop": int(((step <= M.RISE_PP) & (resid < -L)).sum())}


def drive_status(d, P, cfg, gap_cap):
    """Per drive j: 'continuing' (linked pair into j, gap within the cap), 'new' (reason from the M850 outcome), 'over24' (linked, gap over the cap; dropped from the primary)."""
    n = len(d)
    st = np.array(["new"] * n, dtype=object); rs = np.array(["firstDrive"] * n, dtype=object)
    gap = np.full(n, np.nan)
    for k in range(len(P)):
        j = int(P["j"][k]); rs[j] = cfg["reason"][k]; gap[j] = P["gap_h"][k]
        if cfg["linked"][k]:
            if gap_cap is None or P["gap_h"][k] <= gap_cap:
                st[j] = "continuing"
            else:
                st[j] = "over24"
    return st, rs, gap


def primary_links(P, cfg, gap_cap):
    lk = cfg["linked"].copy()
    if gap_cap is not None:
        lk &= (P["gap_h"].to_numpy(float) <= gap_cap)
    return lk


# ----------------------------------------------------------------------------------------------------------------------------------
# bootstrap helpers (calendar day = resampling unit, percentile, seed 42, 4000 draws)
# ----------------------------------------------------------------------------------------------------------------------------------
class Univ:
    def __init__(self, label_lists, nb=NB, seed=SEED):
        allv = np.unique(np.concatenate([np.asarray(l).astype(str) for l in label_lists if len(l)])) if any(len(l) for l in label_lists) else np.array([])
        self.pos = {u: i for i, u in enumerate(allv)}; self.nd = len(allv); self.nb = nb
        if self.nd:
            idx = np.random.default_rng(seed).integers(0, self.nd, size=(nb, self.nd))
            self.W = np.stack([np.bincount(r, minlength=self.nd) for r in idx])
        else:
            self.W = np.zeros((nb, 0), int)

    def counts(self, labels):
        return self.W[:, [self.pos[str(x)] for x in labels]] if len(labels) else np.zeros((self.nb, 0), int)


def wmed(v, C):
    v = np.asarray(v, float)
    if len(v) == 0:
        return np.full(C.shape[0], np.nan)
    o = np.argsort(v, kind="stable"); vs = v[o]; cum = np.cumsum(C[:, o], axis=1); N = cum[:, -1]
    lo = np.ceil(N / 2); hi = np.floor(N / 2) + 1
    i1 = (cum >= lo[:, None]).argmax(1); i2 = (cum >= hi[:, None]).argmax(1)
    out = (vs[i1] + vs[i2]) / 2.0
    out[N == 0] = np.nan
    return out


def pct(x, level):
    x = np.asarray(x, float); x = x[np.isfinite(x)]
    if len(x) < 10:
        return [None, None]
    a = round((1 - level) / 2 * 100, 9)
    return [float(np.percentile(x, a)), float(np.percentile(x, 100 - a))]


def cis(x, fam_alpha=None):
    o = {"ci95": pct(x, 0.95)}
    if fam_alpha is not None:
        o["ciFam"] = pct(x, 1 - fam_alpha); o["famLevel"] = 1 - fam_alpha
    return o


def excl0(ci):
    return ci[0] is not None and (ci[0] > 0 or ci[1] < 0)


def support_u(n, days):
    if n >= FLOOR_U[0] and days >= FLOOR_U[1]:
        return "shown"
    if n >= EXPL_U[0] and days >= EXPL_U[1]:
        return "exploratory"
    return "not testable"


def support_ev(n, drives, days):
    if n >= FLOOR_EV[0] and drives >= FLOOR_EV[1] and days >= FLOOR_EV[2]:
        return "shown"
    if drives >= FLOOR_EV[1] and days >= FLOOR_EV[2]:
        return "exploratory"
    return "not testable"


def quart(v):
    v = np.asarray(v, float)
    if not len(v):
        return None
    q = np.percentile(v, [25, 50, 75]); return {"q25": float(q[0]), "median": float(q[1]), "q75": float(q[2])}


# ----------------------------------------------------------------------------------------------------------------------------------
# tables
# ----------------------------------------------------------------------------------------------------------------------------------
def events_frame(d, rows):
    recs = []
    pos = {f: i for i, f in enumerate(d["file"])}
    for fn, r in rows.items():
        i = pos.get(fn)
        if i is None:
            continue
        for k, (si, ei, tr, sp, ch, ct) in enumerate(r["events"], start=1):
            recs.append((i, k, tr, sp, ch, ct))
    EV = pd.DataFrame(recs, columns=["row", "k", "trig", "stop", "cHead", "cTail"])
    return EV.sort_values(["row", "k"]).reset_index(drop=True)


def analysis_drive_mask(d):
    return (d["incl"].astype(bool) & d["drive_type"].isin(CLASS_ORDER)).to_numpy()


def drive_table(d, EV, st, rs, gap_h, pstr, cens_incl, mech_pp):
    """One row per receiving drive with a valid first event: trigger SoC of the drive's FIRST event (k = 1), start SoC from the same 1 s frame."""
    am = analysis_drive_mask(d)
    f = EV[EV["k"] == 1]
    rows = []
    for r in f.itertuples(index=False):
        i = r.row
        if not am[i] or not np.isfinite(r.trig):
            continue
        if not cens_incl and r.cHead:
            continue
        s = d["hzStart"].iat[i]
        if s is None or not np.isfinite(s):
            continue
        rows.append((i, d["file"].iat[i], d["drive_type"].iat[i], st[i], rs[i], r.trig, float(s), d["day"].iat[i], str(d["tclass"].iat[i]), gap_h[i], pstr[i], bool(r.cHead)))
    T = pd.DataFrame(rows, columns=["row", "file", "cls", "status", "reason", "trig", "start", "day", "tclass", "gap", "gstr", "cHead"])
    T["mech"] = T["trig"] >= T["start"] - mech_pp
    return T


def tertile_edges(T):
    v = T.loc[(~T["mech"]) & (T["status"].isin(["continuing", "new"])), "start"].to_numpy(float)
    return [float(np.quantile(v, 1 / 3)), float(np.quantile(v, 2 / 3))] if len(v) >= 3 else [None, None]


def assign_tert(T, edges):
    if edges[0] is None:
        return np.full(len(T), -1)
    s = T["start"].to_numpy(float)
    t = np.where(s <= edges[0], 0, np.where(s <= edges[1], 1, 2))
    return np.where(T["mech"].to_numpy(), -1, t)


# ----------------------------------------------------------------------------------------------------------------------------------
# E1
# ----------------------------------------------------------------------------------------------------------------------------------
def _cell(T, m):
    s = T[m]
    return {"nDrives": int(len(s)), "nDays": int(s["day"].nunique())}


def e1_stats(C, tr, cont, new, broken, tert, enter):
    mc, mn = wmed(tr[cont], C[:, cont]), wmed(tr[new], C[:, new])
    mb = wmed(tr[broken], C[:, broken])
    num = np.zeros(C.shape[0]); den = np.zeros(C.shape[0])
    for t in enter:
        mt = tert == t
        dif = wmed(tr[cont & mt], C[:, cont & mt]) - wmed(tr[new & mt], C[:, new & mt])
        w = C[:, mt].sum(1).astype(float); ok = np.isfinite(dif)
        num += np.where(ok, w * dif, 0.0); den += np.where(ok, w, 0.0)
    with np.errstate(invalid="ignore", divide="ignore"):
        dcond = np.where(den > 0, num / den, np.nan) if len(enter) else np.full(C.shape[0], np.nan)
    return {"medCont": mc, "medNew": mn, "delta1": mc - mn, "deltaBroken": mc - mb, "deltaCond": dcond}


def e1_class(T, cls, edges, nb=NB, drop_eob=False):
    S = T[T["cls"] == cls]
    if drop_eob:
        S = S[~((S["status"] == "new") & (S["reason"] == "engineOnBoundary"))]
    S = S[S["status"].isin(["continuing", "new"])].reset_index(drop=True)
    tr = S["trig"].to_numpy(float)
    cont = (S["status"] == "continuing").to_numpy(); new = (S["status"] == "new").to_numpy()
    broken = new & S["reason"].isin(["brokenDrop", "brokenRise"]).to_numpy()
    tert = assign_tert(S, edges)
    mech = S["mech"].to_numpy()
    out = {"cls": cls, "cells": {}}
    for nm, m in (("continuing", cont), ("new", new), ("newEligibleBroken", broken)):
        c = _cell(S, m)
        c.update({"support": support_u(c["nDrives"], c["nDays"]), "quartiles": quart(tr[m])}); out["cells"][nm] = c
    # tertile entry: both statuses meet the E1 exploratory floor; counts per tertile written
    enter, tcounts = [], {}
    for t in (0, 1, 2):
        mt = tert == t
        a, b = _cell(S, mt & cont), _cell(S, mt & new)
        tcounts[str(t)] = {"continuing": a, "new": b}
        if support_u(a["nDrives"], a["nDays"]) != "not testable" and support_u(b["nDrives"], b["nDays"]) != "not testable":
            enter.append(t)
    out["tertiles"] = {"edges": edges, "counts": tcounts, "entering": enter}
    out["mechanical"] = {"cutoffPp": MECH_PP, "continuing": int((mech & cont).sum()), "new": int((mech & new).sum()),
                         "shareContinuing": float((mech & cont).sum() / cont.sum()) if cont.sum() else None, "shareNew": float((mech & new).sum() / new.sum()) if new.sum() else None}
    if len(S) == 0 or cont.sum() == 0 or new.sum() == 0:
        out["delta1"] = None; out["status"] = "not testable"; return out, S
    pt = e1_stats(np.ones((1, len(S)), int), tr, cont, new, broken, tert, enter)
    U = Univ([S["day"].to_numpy()], nb=nb)
    bt = e1_stats(U.counts(S["day"].to_numpy()), tr, cont, new, broken, tert, enter)
    for k in ("medCont", "medNew", "delta1", "deltaBroken", "deltaCond"):
        est = float(pt[k][0]) if np.isfinite(pt[k][0]) else None
        out[k] = {"est": est, **cis(bt[k], ALPHA_FAM_E1)}
    mm = mech & (cont | new)
    if (mm & cont).any() and (mm & new).any():
        out["mechanicalDelta1"] = float(np.median(tr[mm & cont]) - np.median(tr[mm & new]))
    out["nDrives"] = int(len(S)); out["nDays"] = int(S["day"].nunique())
    cs, ns = out["cells"]["continuing"]["support"], out["cells"]["new"]["support"]
    out["status"] = "shown" if (cs == "shown" and ns == "shown") else ("exploratory" if "not testable" not in (cs, ns) else "not testable")
    return out, S


def perm_null(T, nperm=NB, seed=SEED):
    """Status labels permuted among receiving drives within day x thermal-class cells; Delta1 per class."""
    P_ = T[T["status"].isin(["continuing", "new"])].reset_index(drop=True)
    n = len(P_)
    cell = pd.factorize(P_["day"].astype(str) + "|" + P_["tclass"].astype(str))[0]
    base = np.lexsort((np.arange(n), cell))
    lab0 = (P_["status"] == "continuing").to_numpy()
    tr = P_["trig"].to_numpy(float); cl = P_["cls"].to_numpy()
    rng = np.random.default_rng(seed)
    obs, null = {}, {c: [] for c in CLASS_ORDER}
    for c in CLASS_ORDER:
        m = cl == c
        obs[c] = float(np.median(tr[m & lab0]) - np.median(tr[m & ~lab0])) if (m & lab0).any() and (m & ~lab0).any() else None
    for _ in range(nperm):
        order = np.lexsort((rng.random(n), cell))
        lab = np.empty(n, bool); lab[order] = lab0[base]
        for c in CLASS_ORDER:
            m = cl == c
            a, b = m & lab, m & ~lab
            if a.any() and b.any():
                null[c].append(np.median(tr[a]) - np.median(tr[b]))
    res = {}
    for c in CLASS_ORDER:
        v = np.array(null[c])
        if obs[c] is None or len(v) == 0:
            res[c] = None; continue
        p = (1 + int((np.abs(v) >= abs(obs[c]) - 1e-12).sum())) / (1 + len(v))
        res[c] = {"observed": obs[c], "nullQuantiles": {q: float(np.percentile(v, q)) for q in (2.5, 25, 50, 75, 97.5)}, "pValue": float(p), "nPerm": int(len(v)), "nCells": int(len(np.unique(cell)))}
    return res


# ----------------------------------------------------------------------------------------------------------------------------------
# E1b (all events by link status and position)
# ----------------------------------------------------------------------------------------------------------------------------------
def event_table(d, EV, st, cens_incl):
    am = analysis_drive_mask(d)
    X = EV[am[EV["row"].to_numpy()]].copy()
    X = X[np.isfinite(X["trig"]) & np.isfinite(X["stop"])]
    if not cens_incl:
        X = X[~(X["cHead"] | X["cTail"])]
    X["status"] = st[X["row"].to_numpy()]
    X["cls"] = d["drive_type"].to_numpy()[X["row"].to_numpy()]
    X["day"] = d["day"].to_numpy()[X["row"].to_numpy()]
    X["pos"] = np.where(X["k"] == 1, "first", "later")
    return X[X["status"].isin(["continuing", "new"])].reset_index(drop=True)


def e1b(X):
    out = {}
    for c in CLASS_ORDER:
        o = {}
        for pos in ("first", "later"):
            for s in ("continuing", "new"):
                m = (X["cls"] == c) & (X["pos"] == pos) & (X["status"] == s)
                x = X[m]
                o["%s|%s" % (pos, s)] = {"nEvents": int(len(x)), "nDrives": int(x["row"].nunique()), "nDays": int(x["day"].nunique()),
                                         "support": support_ev(len(x), x["row"].nunique(), x["day"].nunique()), "trigger": quart(x["trig"]), "stop": quart(x["stop"])}
        out[c] = o
    return out


def negative_control(X):
    """Later-event cells: continuing minus new median trigger SoC (events; clustered on the day of the drive)."""
    out = {}
    for c in CLASS_ORDER:
        x = X[(X["cls"] == c) & (X["pos"] == "later")]
        a, b = x[x["status"] == "continuing"], x[x["status"] == "new"]
        sa, sb = support_ev(len(a), a["row"].nunique(), a["day"].nunique()), support_ev(len(b), b["row"].nunique(), b["day"].nunique())
        if len(a) == 0 or len(b) == 0:
            out[c] = {"status": "not testable"}; continue
        U = Univ([x["day"].to_numpy()])
        C = U.counts(x["day"].to_numpy()); ca = (x["status"] == "continuing").to_numpy()
        tr = x["trig"].to_numpy(float)
        bt = wmed(tr[ca], C[:, ca]) - wmed(tr[~ca], C[:, ~ca])
        est = float(np.median(a["trig"]) - np.median(b["trig"]))
        ci = pct(bt, 0.95)
        out[c] = {"shift": est, "ci95": ci, "nEventsContinuing": int(len(a)), "nEventsNew": int(len(b)), "support": [sa, sb],
                  "status": "shown" if (sa == "shown" and sb == "shown") else ("exploratory" if "not testable" not in (sa, sb) else "not testable"),
                  "material": bool(abs(est) >= MATERIAL_PP and excl0(ci))}
    return out


# ----------------------------------------------------------------------------------------------------------------------------------
# XB / WD half-cycles
# ----------------------------------------------------------------------------------------------------------------------------------
def build_half_cycles(d, P, EV, eps, cfg, cens_incl):
    """Within-drive (WD) and cross-boundary (XB) discharge half-cycles inside the episodes `eps` (chains of drive rows)."""
    am = analysis_drive_mask(d)
    by = {r: g for r, g in EV.groupby("row")}
    cls = d["drive_type"].to_numpy(); day = d["day"].to_numpy(); dist = d["distance_km"].to_numpy(float)
    hzS = d["hzStart"].to_numpy(dtype=object); hzE = d["hzEnd"].to_numpy(dtype=object)
    exp = cfg["expect"]
    wd, xb, nxb_cens = [], [], 0
    for e_i, ch in enumerate(eps):
        seq = []
        for pos, r in enumerate(ch):
            if r in by and am[r]:
                for ev in by[r].itertuples(index=False):
                    seq.append((pos, r, ev))
        for (pa, ra, a), (pb, rb, b) in zip(seq[:-1], seq[1:]):
            if not (np.isfinite(a.stop) and np.isfinite(b.trig)):
                continue
            Draw = float(a.stop - b.trig)
            if pa == pb:
                wd.append((rb, cls[rb], day[rb], Draw, e_i))
                continue
            cens = bool(a.cTail or b.cHead)
            if cens and not cens_incl:
                nxb_cens += 1; continue
            bidx = [ch[x] for x in range(pa, pb)]
            se = float(np.nansum(exp[bidx])); gaps = [float(P["gap_h"][x]) for x in bidx]
            inter = ch[pa + 1:pb]
            days = [day[ch[x]] for x in range(pa, pb + 1)]
            fall_c = float(a.stop - hzE[ra]) if hzE[ra] is not None else np.nan
            fall_r = float(hzS[rb] - b.trig) if hzS[rb] is not None else np.nan
            obs_fall = float(hzE[ra] - hzS[rb]) if (hzE[ra] is not None and hzS[rb] is not None) else np.nan
            xb.append({"carry": int(ra), "recv": int(rb), "cc": cls[ra], "cr": cls[rb], "day": day[rb], "Draw": Draw, "Dadj": Draw + se, "sumExpect": se,
                       "nInter": len(inter), "interClasses": [str(cls[x]) for x in inter], "interDistKm": float(np.nansum(dist[inter])) if len(inter) else 0.0,
                       "maxGapH": max(gaps), "multiDay": len(set(days)) > 1, "cens": cens, "ep": e_i,
                       "fallCarry": fall_c, "fallRecv": fall_r, "obsParkedFall": obs_fall, "expParkedFall": -se, "resParked": obs_fall + se,
                       "stopCarry": float(a.stop)})
    WD = pd.DataFrame(wd, columns=["row", "cls", "day", "D", "ep"])
    XB = pd.DataFrame(xb)
    return WD, XB, nxb_cens


def carrier_null(d, EV, XB, nb=NB, seed=SEED):
    """M850 R5 construction: the carrying drive is replaced by a drive of another calendar day, same thermal class, within +-30 days; original gaps kept; D_adj recomputed."""
    am = analysis_drive_mask(d)
    last = {}
    for r, g in EV.groupby("row"):
        e = g.iloc[-1]
        if am[r] and np.isfinite(e["stop"]) and not e["cTail"]:
            last[r] = float(e["stop"])
    ok = np.array([(r in last) and (d["eonTail"].iat[r] is not None) and (d["eonTail"].iat[r] == False) for r in range(len(d))])      # noqa: E712
    tcl = d["tclass"].to_numpy(); day = d["day"].to_numpy(); ts = d["ts_full"].to_numpy()
    rng = np.random.default_rng(seed)
    nullD = np.full((len(XB), nb), np.nan); use = np.zeros(len(XB), bool)
    for n, x in enumerate(XB.itertuples(index=False)):
        c = x.carry
        m = ok & (tcl == tcl[c]) & (day != day[c]) & (np.abs((ts - ts[c]) / np.timedelta64(1, "D")) <= NULL_DAYS)
        m[[c, x.recv]] = False
        cand = np.flatnonzero(m)
        if len(cand) < NULL_MIN:
            continue
        use[n] = True
        r = cand[rng.integers(0, len(cand), size=nb)]
        stops = np.array([last[i] for i in r])
        nullD[n] = stops - (x.stopCarry - x.Draw) + x.sumExpect          # trigger of the receiving drive = stopCarry - Draw
    return nullD, use


def e2_cells(WD, XB, nullD=None, use=None, cluster=None, nb=NB, field="Dadj", with_null=True):
    if len(XB) == 0:
        return {"cells": {}, "family": {"m": 0}}
    cl = (lambda days: [cluster.get(x, x) for x in days]) if cluster else (lambda days: list(days))
    cells = {}
    for cc in CLASS_ORDER:
        for cr in CLASS_ORDER:
            m = ((XB["cc"] == cc) & (XB["cr"] == cr)).to_numpy()
            x = XB[m]
            n, nd = len(x), x["day"].nunique()
            o = {"nXB": int(n), "nDays": int(nd), "support": support_u(n, nd), "onDiagonal": cc == cr}
            if n == 0:
                cells["%s->%s" % (cc, cr)] = o; continue
            w = WD[WD["cls"] == cr]
            o["medianDadj"] = float(np.median(x["Dadj"])); o["medianDraw"] = float(np.median(x["Draw"])); o["quartilesDadj"] = quart(x["Dadj"])
            o["medianWD"] = float(np.median(w["D"])) if len(w) else None; o["nWD"] = int(len(w))
            o["decomposition"] = {k: float(np.nanmedian(x[k])) for k in ("fallCarry", "obsParkedFall", "expParkedFall", "resParked", "fallRecv")}
            o["interveningDrives"] = {"nXBWithIntermediate": int((x["nInter"] > 0).sum()), "maxIntermediate": int(x["nInter"].max()), "multiDay": int(x["multiDay"].sum())}
            if len(w) and o["support"] != "not testable":
                lab_all = cl(list(x["day"]) + list(w["day"]))
                U = Univ([lab_all], nb=nb)
                Cx, Cw = U.counts(cl(x["day"])), U.counts(cl(w["day"]))
                dif = wmed(x[field].to_numpy(float), Cx) - wmed(w["D"].to_numpy(float), Cw)
                o["diffToWD"] = {"est": float(np.median(x[field]) - np.median(w["D"])), "boot": dif}
                if with_null and nullD is not None:
                    ii = np.flatnonzero(m & use)
                    if len(ii) >= 1:
                        real = XB[field].to_numpy(float)[ii]
                        Cn = U.counts(cl(XB["day"].to_numpy()[ii]))
                        nul = np.empty(Cn.shape[0])
                        for b in range(Cn.shape[0]):
                            nul[b] = wmed(nullD[ii, b], Cn[b:b + 1])[0]
                        dn = wmed(real, Cn) - nul
                        o["realMinusNull"] = {"est": float(np.median(real) - np.median(nullD[ii].mean(1))), "boot": dn, "nUsed": int(len(ii)), "nSkippedFewCandidates": int((m & ~use).sum())}
            cells["%s->%s" % (cc, cr)] = o
    return cells


def e2_family(cells):
    shown = [k for k, c in cells.items() if c.get("support") == "shown" and "diffToWD" in c]
    m = len(shown)
    fam = {"m": m, "cellsInFamily": shown, "expectedPassesUnderNull": 0.05 * m}
    npass, nadj, nboth = 0, 0, 0
    for k, c in cells.items():
        if "diffToWD" not in c:
            c["reading"] = "not testable" if c.get("support") == "not testable" else "no comparator"
            continue
        bt = c["diffToWD"].pop("boot")
        alpha = 0.05 / max(m, 1)
        c["diffToWD"]["ci95"] = pct(bt, 0.95); c["diffToWD"]["ciFam"] = pct(bt, 1 - alpha); c["diffToWD"]["famLevel"] = 1 - alpha
        rn = c.get("realMinusNull")
        if rn:
            nb_ = rn.pop("boot"); rn["ci95"] = pct(nb_, 0.95); rn["ciFam"] = pct(nb_, 1 - alpha)
        est = c["diffToWD"]["est"]
        if c["support"] == "shown":
            if excl0(c["diffToWD"]["ci95"]):
                npass += 1
            if excl0(c["diffToWD"]["ciFam"]):
                nadj += 1
                if rn and rn.get("ciFam") and excl0(rn["ciFam"]) and (rn["est"] > 0) == (est > 0):
                    nboth += 1
        c["reading"] = "exploratory" if c["support"] != "shown" else "not resolved"
        if c["support"] == "shown" and abs(est) >= MATERIAL_PP and excl0(c["diffToWD"]["ciFam"]):
            sgn = 1 if est > 0 else -1
            if rn and rn.get("ciFam") and excl0(rn["ciFam"]) and (rn["est"] > 0) == (sgn > 0):
                c["reading"] = "XB deeper" if sgn > 0 else "XB shallower"
            else:
                c["reading"] = "not distinguishable from random pairing"
    fam["nPass95"] = npass; fam["nPassFamilyAdjusted"] = nadj; fam["nPassBothLegs"] = nboth
    fam["nPassFamilyAdjustedLabel"] = "nPassFamilyAdjusted counts only the leg 'cross-boundary depth versus the within-drive comparator'; nPassBothLegs counts cells that also pass the random-carrier null in the same direction (computed by the tool; a cell needs both legs, and the 1.0 pp materiality, to read XB deeper / shallower)"
    return fam


def e2_margins(XB, WD):
    out = {}
    for by in ("cc", "cr"):
        for c in CLASS_ORDER:
            x = XB[XB[by] == c]
            out["%s=%s" % ("carry" if by == "cc" else "recv", c)] = {"nXB": int(len(x)), "nDays": int(x["day"].nunique()), "support": support_u(len(x), x["day"].nunique()),
                                                                    "medianDadj": float(np.median(x["Dadj"])) if len(x) else None, "medianDraw": float(np.median(x["Draw"])) if len(x) else None}
    return out


# ----------------------------------------------------------------------------------------------------------------------------------
# E3 / E4
# ----------------------------------------------------------------------------------------------------------------------------------
def e3_table(d, P, cfgs):
    cl = d["drive_type"].where(d["drive_type"].isin(CLASS_ORDER), "other").to_numpy()
    E = cfgs[PRIMARY]["E"]
    ci_, cj_ = cl[E["i"].to_numpy()], cl[E["j"].to_numpy()]
    gap = E["gap_h"].to_numpy(float); arr = E["arr"].to_numpy()
    lm = {L: cfgs[("outOfDay", L)]["linkedE"] for L in (2.0, 1.0, 3.0)}
    labels = CLASS_ORDER + ["other"]
    out = {"all": {}, "primary": {}}
    for popn, mask in (("all", np.ones(len(E), bool)), ("primary", gap <= GAP_CAP_H)):
        for a in labels:
            for b in labels:
                m = mask & (ci_ == a) & (cj_ == b)
                if not m.any():
                    continue
                drives = set(E["i"].to_numpy()[m]) | set(E["j"].to_numpy()[m]); nd = len(set(arr[m]))
                o = {"nPairs": int(m.sum()), "nDrives": len(drives), "nDays": nd, "support": support_u(int(m.sum()), nd), "sameClass": a == b}
                for L, v in lm.items():
                    o["linkedShareL%.1f" % L] = float(v[m].mean()); o["nLinkedL%.1f" % L] = int(v[m].sum())
                if m.sum() >= 5:
                    U = Univ([arr[m]]); C = U.counts(arr[m])
                    with np.errstate(invalid="ignore", divide="ignore"):
                        sh = (C * lm[2.0][m][None, :]).sum(1) / C.sum(1)
                    o["linkedShareL2.0Ci95"] = pct(sh, 0.95)
                out[popn]["%s->%s" % (a, b)] = o
        out[popn + "Total"] = int(mask.sum())
        out[popn + "SumOfCells"] = int(sum(c["nPairs"] for c in out[popn].values()))
    nbetween = int(((ci_ != cj_)).sum())
    out["share_differentClass_allGaps"] = float(nbetween / len(E))
    out["share_differentClass_primary"] = float(((ci_ != cj_) & (gap <= GAP_CAP_H)).sum() / max((gap <= GAP_CAP_H).sum(), 1))
    return out


def dominant_class(d, ch):
    best = None
    tot = {c: [0.0, 0.0] for c in CLASS_ORDER}
    for r in ch:
        c = d["drive_type"].iat[r]
        if c in tot:
            tot[c][0] += float(d["distance_km"].iat[r]) if np.isfinite(d["distance_km"].iat[r]) else 0.0
            lg = d["loggedS"].iat[r]; tot[c][1] += float(lg) if lg is not None and np.isfinite(lg) else 0.0
    cand = [c for c in CLASS_ORDER if c in {d["drive_type"].iat[r] for r in ch}]
    if not cand:
        return None
    return sorted(cand, key=lambda c: (-tot[c][0], -tot[c][1], CLASS_ORDER.index(c)))[0]


def e4_attribution(d, EV, eps, X_events, XB, WD):
    """(a) events attributed to the drive in which they occur (a regrouping of the S.socBands events); (b) the whole episode attributed to its dominant class."""
    am = analysis_drive_mask(d)
    ep_of = {}
    rows = []
    for n, ch in enumerate(eps):
        dom = dominant_class(d, ch)
        for r in ch:
            ep_of[r] = n
        swing = float(d["soc_max"].to_numpy(float)[ch].max() - d["soc_min"].to_numpy(float)[ch].min())
        classes = {d["drive_type"].iat[r] for r in ch if d["drive_type"].iat[r] in CLASS_ORDER}
        rows.append({"ep": n, "k": len(ch), "dom": dom, "range": swing, "day": d["day"].iat[ch[0]], "nClasses": len(classes), "classes": sorted(classes)})
    EP = pd.DataFrame(rows)
    X = X_events.copy()
    X["ep"] = [ep_of.get(r, -1) for r in X["row"]]
    X["domCls"] = [EP["dom"].iat[e] if e >= 0 else None for e in X["ep"]]
    EP["turns"] = [int(2 * (X["ep"] == e).sum()) for e in EP["ep"]]
    EP["nXB"] = [int((XB["ep"] == e).sum()) if len(XB) else 0 for e in EP["ep"]]
    out = {"label": "(a) = regrouping of the S.socBands events (restricted to the analysis population) by drive class: it adds no information on the boxes; (b) = class-label sensitivity, the whole episode attributed to its dominant class by distance (tie: logged time, then CLASS_ORDER)",
           "episodes": {"n": int(len(EP)), "nMultiDrive": int((EP["k"] >= 2).sum()), "shareMultiClass": float((EP["nClasses"] > 1).sum() / max((EP["k"] >= 2).sum(), 1)) if (EP["k"] >= 2).any() else None,
                        "shareMultiClassAmongMultiDrive": float(((EP["nClasses"] > 1) & (EP["k"] >= 2)).sum() / max((EP["k"] >= 2).sum(), 1)),
                        "rangeQuartiles": quart(EP["range"]), "turnsQuartiles": quart(EP["turns"]), "nXBQuartiles": quart(EP["nXB"])}, "byClass": {}}
    swing_drive = d["soc_max"].to_numpy(float) - d["soc_min"].to_numpy(float)
    dr = pd.DataFrame({"row": np.flatnonzero(am)}); dr["cls"] = d["drive_type"].to_numpy()[dr["row"]]; dr["swing"] = swing_drive[dr["row"]]; dr["day"] = d["day"].to_numpy()[dr["row"]]
    for c in CLASS_ORDER:
        o = {}
        for q, col in (("trigger", "trig"), ("stop", "stop")):
            a = X[X["cls"] == c]; b = X[X["domCls"] == c]
            ent = {"a": {"n": int(len(a)), "nDrives": int(a["row"].nunique()), "nDays": int(a["day"].nunique()), "support": support_ev(len(a), a["row"].nunique(), a["day"].nunique()), **(quart(a[col]) or {})},
                   "b": {"n": int(len(b)), "nDrives": int(b["row"].nunique()), "nDays": int(b["day"].nunique()), "support": support_ev(len(b), b["row"].nunique(), b["day"].nunique()), **(quart(b[col]) or {})}}
            if len(a) and len(b):
                U = Univ([X["day"].to_numpy()]); C = U.counts(X["day"].to_numpy())
                v = X[col].to_numpy(float)
                sh = wmed(v[(X["domCls"] == c).to_numpy()], C[:, (X["domCls"] == c).to_numpy()]) - wmed(v[(X["cls"] == c).to_numpy()], C[:, (X["cls"] == c).to_numpy()])
                ent["shiftMedian_b_minus_a"] = {"est": float(np.median(b[col]) - np.median(a[col])), "ci95": pct(sh, 0.95)}
            o[q] = ent
        da, ea = dr[dr["cls"] == c], EP[EP["dom"] == c]
        sw = {"a": {"n": int(len(da)), "nDays": int(da["day"].nunique()), **(quart(da["swing"]) or {})}, "b": {"n": int(len(ea)), "nDays": int(ea["day"].nunique()), **(quart(ea["range"]) or {})}}
        if len(da) and len(ea):
            U = Univ([dr["day"].to_numpy(), EP["day"].to_numpy()])
            sh = wmed(ea["range"].to_numpy(float), U.counts(ea["day"].to_numpy())) - wmed(da["swing"].to_numpy(float), U.counts(da["day"].to_numpy()))
            sw["shiftMedian_b_minus_a"] = {"est": float(np.median(ea["range"]) - np.median(da["swing"])), "ci95": pct(sh, 0.95)}
        o["swing"] = sw
        nW = int((WD["cls"] == c).sum()) if len(WD) else 0
        nXr = int((XB["cr"] == c).sum()) if len(XB) else 0; nXc = int((XB["cc"] == c).sum()) if len(XB) else 0
        o["xbShare"] = {"byReceivingClass": float(nXr / (nW + nXr)) if (nW + nXr) else None, "byCarryingClass": float(nXc / (nW + nXc)) if (nW + nXc) else None, "nWD": nW, "nXBReceiving": nXr, "nXBCarrying": nXc}
        out["byClass"][c] = o
    out["onlyReading"] = "the class label of an episode is ambiguous (or not): the share of multi-drive episodes containing more than one class; not a continuity criterion"
    return out, EP


# ----------------------------------------------------------------------------------------------------------------------------------
# day chains
# ----------------------------------------------------------------------------------------------------------------------------------
def day_chain_map(d, P, links, XB):
    parent = {}

    def f(x):
        parent.setdefault(x, x)
        while parent[x] != x:
            parent[x] = parent[parent[x]]; x = parent[x]
        return x
    for k in np.flatnonzero(links):
        a, b = f(P["dep"][k]), f(P["arr"][k]); parent[a] = b
    if len(XB):
        for x in XB.itertuples(index=False):
            if x.multiDay:
                a, b = f(d["day"].iat[x.carry]), f(x.day); parent[a] = b
    for dd in d["day"].unique():
        f(dd)
    return {dd: f(dd) for dd in d["day"].unique()}


# ----------------------------------------------------------------------------------------------------------------------------------
# reading rules
# ----------------------------------------------------------------------------------------------------------------------------------
def sgn(x):
    return None if x is None or not np.isfinite(x) else (1 if x > 0 else (-1 if x < 0 else 0))


def e1_reading(e1, perm, e1_L1, e1_L3, ctl):
    out = {}
    for c in CLASS_ORDER:
        r = e1.get(c)
        if r is None or r.get("delta1") is None:
            out[c] = {"reading": "not testable", "why": "a status cell is empty"}; continue
        d1 = r["delta1"]; est = d1["est"]
        why = []
        if r["status"] != "shown":
            out[c] = {"reading": "not resolved", "why": "support: %s" % r["status"], "delta1": est}; continue
        c1 = abs(est) >= MATERIAL_PP and excl0(d1["ciFam"])
        p = perm.get(c); pok = p is not None and p["pValue"] < PERM_P
        db = r["deltaBroken"]["est"] if r.get("deltaBroken") else None
        dc = r["deltaCond"]["est"] if r.get("deltaCond") else None
        cond_est = dc is not None
        sg = sgn(est)
        broken_conflict = db is not None and sgn(db) not in (None, 0) and sgn(db) != sg
        cond_conflict = cond_est and sgn(dc) not in (None, 0) and sgn(dc) != sg
        cond_same = cond_est and sgn(dc) == sg
        allnew_pass = c1 and pok
        if not allnew_pass:
            out[c] = {"reading": "not resolved", "why": "all-new comparator: |delta1| >= 1.0 pp = %s, 98.75 %% interval excludes 0 = %s, permutation p < 0.0125 = %s" % (abs(est) >= MATERIAL_PP, excl0(d1["ciFam"]), pok), "delta1": est}; continue
        if broken_conflict or cond_conflict or not cond_same:
            out[c] = {"reading": "comparator-dependent", "why": "eligible-broken sign conflict = %s, start-SoC-conditioned sign conflict = %s, conditioned estimable = %s" % (broken_conflict, cond_conflict, cond_est), "delta1": est}; continue
        s1 = sgn(e1_L1.get(c, {}).get("delta1", {}).get("est") if e1_L1.get(c, {}).get("delta1") else None)
        s3 = sgn(e1_L3.get(c, {}).get("delta1", {}).get("est") if e1_L3.get(c, {}).get("delta1") else None)
        if s1 != sg or s3 != sg:
            out[c] = {"reading": "limit-dependent", "why": "direction at L=1.0: %s, L=3.0: %s" % (s1, s3), "delta1": est}; continue
        k = ctl.get(c, {})
        if k.get("material") and sgn(k.get("shift")) == sg:
            out[c] = {"reading": "not attributable to the boundary", "why": "later-event negative control shifts by the same sign (shift %.3f pp)" % k["shift"], "delta1": est, "preControl": "shifted"}; continue
        out[c] = {"reading": "shifted", "direction": "continuing higher" if sg > 0 else "continuing lower", "delta1": est}
    return out


# ----------------------------------------------------------------------------------------------------------------------------------
# main analysis
# ----------------------------------------------------------------------------------------------------------------------------------
def e1_all(T, edges, nb=NB, drop_eob=False):
    return {c: e1_class(T, c, edges, nb=nb, drop_eob=drop_eob)[0] for c in CLASS_ORDER}


def scenario(d, P, EV, cfg, gap_cap, cens_incl, mech_pp=MECH_PP, drop_eob=False, full=False, edges=None, cluster=False, drop_multiday=False, newcap=False):
    st, rs, gap = drive_status(d, P, cfg, gap_cap)
    pstr = np.full(len(d), -1); pstr[P["j"].to_numpy()] = P["str"].to_numpy()
    T = drive_table(d, EV, st, rs, gap, pstr, cens_incl, mech_pp)
    if newcap:
        T = T[~((T["status"] == "new") & (T["gap"] > GAP_CAP_H))]
    if edges is None:
        edges = tertile_edges(T)
    res = {"nDriveRows": int(len(T))}
    e1 = e1_all(T, edges, drop_eob=drop_eob)
    res["e1"] = e1; res["edges"] = edges
    lk = primary_links(P, cfg, gap_cap)
    eps = M.episodes(d, P, lk)
    WD, XB, ncens = build_half_cycles(d, P, EV, eps, cfg, cens_incl)
    if drop_multiday and len(XB):
        XB = XB[~XB["multiDay"]].reset_index(drop=True)
    res["_WD"], res["_XB"], res["_eps"], res["_T"], res["_st"] = WD, XB, eps, T, st
    res["nXBCensoredExcluded"] = ncens
    cmap = day_chain_map(d, P, lk, XB) if cluster else None
    cells = e2_cells(WD, XB, with_null=False, cluster=cmap)
    fam = e2_family(cells) if cells else {}
    res["e2"] = {"cells": cells, "family": fam}
    return res


def compact_e1(e1):
    o = {}
    for c, r in e1.items():
        o[c] = {"status": r.get("status"), "nContinuing": r["cells"]["continuing"]["nDrives"], "nNew": r["cells"]["new"]["nDrives"], "delta1": r.get("delta1"),
                "deltaBroken": r.get("deltaBroken"), "deltaCond": r.get("deltaCond"), "tertilesEntering": r["tertiles"]["entering"]}
    return o


def compact_e2(e2):
    cells = {}
    for k, c in e2["cells"].items():
        if c.get("nXB", 0) == 0:
            continue
        cells[k] = {kk: c.get(kk) for kk in ("nXB", "nDays", "support", "medianDadj", "medianDraw", "medianWD", "diffToWD", "reading")}
    return {"cells": cells, "family": {k: v for k, v in e2["family"].items() if k != "cellsInFamily"}}


def build():
    d = M.load_drives()
    obj = pickle.load(open(EVPKL, "rb")); rows = obj["rows"]
    A = json.load(open(ARR, encoding="utf-8"))
    master = M.md5("drive_master.csv"); spec_sha = sha(SPEC)
    soc_ep = A["socEpisodes"]
    if soc_ep["masterMd5"] != master:
        raise SystemExit("STOP: socEpisodes.masterMd5 %s != master %s (run the M850 stage first)" % (soc_ep["masterMd5"], master))
    cls_by_file = dict(zip(d["file"], d["drive_type"]))
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    ga = gate_a(bands_from_events(rows, dict(zip(dm["file"], dm["drive_type"]))), A["socBands"])
    d["hzStart"] = [rows.get(f, {}).get("hzStart") for f in d["file"]]; d["hzEnd"] = [rows.get(f, {}).get("hzEnd") for f in d["file"]]
    P = M.pairs(d)
    E = P[P["outcome"] == "eligible"].copy()
    cfgs = {}
    for mode, L in [("outOfDay", 2.0), ("outOfDay", 1.0), ("outOfDay", 3.0), ("inSample", 2.0), ("outOfDeparture", 2.0)]:
        cfgs[(mode, L)] = link_config(d, P, E, mode, L)
    gb = gate_b(P, {"%s_L%.1f" % k: v for k, v in cfgs.items()}, soc_ep)
    gates = {"A": ga, "B": gb}
    if not (ga["pass"] and gb["pass"]):
        json.dump({"milestone": "M857", "masterMd5": master, "gates": gates, "verdict": "STOPPED: gate failed, no estimate computed"}, open(OUT, "w", encoding="utf-8", newline="\n"), indent=1, default=float)
        print("GATE FAILED", json.dumps({k: v["pass"] for k, v in gates.items()})); raise SystemExit(2)
    res = analyse(d, P, E, cfgs, rows, A, gates, master, spec_sha)
    json.dump(res, open(OUT, "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False, default=_jd)
    print("verdict:", res["falsification"]["verdict"])


def _jd(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, (np.bool_,)):
        return bool(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    raise TypeError(type(o))


def verdict_from(i_, ii_, dep_e1, dep_e2, any_testable):
    """Spec 8 literal: supported iff (i) or (ii); falsified iff neither. Labelled refinements: comparator-dependent (an E1 class or E2 cell flips under a pre-registered comparator / limit), not testable (nothing meets the floor)."""
    if i_ or ii_:
        return "supported"
    if dep_e1 or dep_e2:
        return "comparator-dependent"
    if not any_testable:
        return "not testable"
    return "falsified"


def analyse(d, P, E, cfgs, rows, A, gates, master, spec_sha):
    EV = events_frame(d, rows)
    prim = cfgs[PRIMARY]
    S0 = scenario(d, P, EV, prim, GAP_CAP_H, False, full=True)
    T, WD, XB, eps, st = S0["_T"], S0["_WD"], S0["_XB"], S0["_eps"], S0["_st"]
    edges = S0["edges"]
    # E1 full (primary)
    e1 = S0["e1"]
    perm = perm_null(T)
    Tmin = None
    S1 = scenario(d, P, EV, cfgs[("outOfDay", 1.0)], GAP_CAP_H, False, edges=None)
    S3 = scenario(d, P, EV, cfgs[("outOfDay", 3.0)], GAP_CAP_H, False, edges=None)
    # E1b + negative control
    Xev = event_table(d, EV, st, False)
    ebp = e1b(Xev); ctl = negative_control(Xev)
    reading = e1_reading(e1, perm, S1["e1"], S3["e1"], ctl)
    # E2 with random-carrier null
    nullD, use = carrier_null(d, EV, XB) if len(XB) else (None, None)
    cells = e2_cells(WD, XB, nullD, use)
    fam = e2_family(cells)
    # L robustness for E2 cells: direction of the difference to WD at L = 1 and 3
    for k, c in cells.items():
        if c.get("reading") in ("XB deeper", "XB shallower"):
            sg_ = sgn(c["diffToWD"]["est"])
            for nm, Sx in (("L1.0", S1), ("L3.0", S3)):
                cx = Sx["e2"]["cells"].get(k, {})
                ex = cx.get("diffToWD", {}).get("est") if cx.get("diffToWD") else None
                c.setdefault("limitCheck", {})[nm] = ex
                if sgn(ex) != sg_:
                    c["reading"] = "limit-dependent (was %s)" % c["reading"]
    margins = e2_margins(XB, WD) if len(XB) else {}
    xb_info = {"nXB": int(len(XB)), "nXBMultiDay": int(XB["multiDay"].sum()) if len(XB) else 0, "nXBWithIntermediate": int((XB["nInter"] > 0).sum()) if len(XB) else 0,
               "nXBCensoredExcluded": S0["nXBCensoredExcluded"], "nWD": int(len(WD)), "nWDDays": int(WD["day"].nunique()) if len(WD) else 0}
    # E3, E4
    e3 = e3_table(d, P, cfgs)
    e4, EP = e4_attribution(d, EV, eps, Xev, XB, WD)
    # sensitivities
    sens = {}
    scen = [("allGaps", dict(cfg=prim, gap_cap=None, cens_incl=False)),
            ("L1.0", dict(cfg=cfgs[("outOfDay", 1.0)], gap_cap=GAP_CAP_H, cens_incl=False)),
            ("L3.0", dict(cfg=cfgs[("outOfDay", 3.0)], gap_cap=GAP_CAP_H, cens_incl=False)),
            ("inSampleExpectation", dict(cfg=cfgs[("inSample", 2.0)], gap_cap=GAP_CAP_H, cens_incl=False)),
            ("departureDayLeaveOut", dict(cfg=cfgs[("outOfDeparture", 2.0)], gap_cap=GAP_CAP_H, cens_incl=False)),
            ("censoredEventsIncluded", dict(cfg=prim, gap_cap=GAP_CAP_H, cens_incl=True)),
            ("engineOnBoundaryDroppedFromNew", dict(cfg=prim, gap_cap=GAP_CAP_H, cens_incl=False, drop_eob=True)),
            ("newRestrictedToGapLE24h", dict(cfg=prim, gap_cap=GAP_CAP_H, cens_incl=False, newcap=True)),
            ("mechanicalCutoff1.0pp", dict(cfg=prim, gap_cap=GAP_CAP_H, cens_incl=False, mech_pp=MECH_PP_SENS, edges=edges)),
            ("dayChainBlocks", dict(cfg=prim, gap_cap=GAP_CAP_H, cens_incl=False, cluster=True)),
            ("multiDayXBDropped", dict(cfg=prim, gap_cap=GAP_CAP_H, cens_incl=False, drop_multiday=True))]
    for name, kw in scen:
        Sx = scenario(d, P, EV, kw.pop("cfg"), **kw)
        sens[name] = {"e1": compact_e1(Sx["e1"]), "e2": compact_e2(Sx["e2"]), "nXB": int(len(Sx["_XB"]))}
    # raw D_XB
    cr_ = e2_cells(WD, XB, with_null=False, field="Draw"); fr_ = e2_family(cr_)
    sens["rawDXB"] = {"e2": compact_e2({"cells": cr_, "family": fr_})}
    # E1 stratified by thermal class and gap stratum (point estimates; support from the E1 exploratory floor)
    strat = {"byThermalClass": {}, "byGapStratum": {}}
    for c in CLASS_ORDER:
        for key, col, tgt in (("byThermalClass", "tclass", strat["byThermalClass"]), ("byGapStratum", "gstr", strat["byGapStratum"])):
            for lv in sorted(T[col].unique(), key=str):
                s = T[(T["cls"] == c) & (T[col] == lv) & T["status"].isin(["continuing", "new"])]
                a, b = s[s["status"] == "continuing"], s[s["status"] == "new"]
                lab = str(lv) if col == "tclass" else (M.GAP_LABELS[int(lv)] if int(lv) >= 0 else "none")
                o = {"nContinuing": int(len(a)), "nNew": int(len(b)), "daysContinuing": int(a["day"].nunique()), "daysNew": int(b["day"].nunique())}
                if support_u(len(a), a["day"].nunique()) != "not testable" and support_u(len(b), b["day"].nunique()) != "not testable":
                    U = Univ([s["day"].to_numpy()]); Cc = U.counts(s["day"].to_numpy()); ca = (s["status"] == "continuing").to_numpy(); tr = s["trig"].to_numpy(float)
                    o["delta1"] = float(np.median(a["trig"]) - np.median(b["trig"])); o["ci95"] = pct(wmed(tr[ca], Cc[:, ca]) - wmed(tr[~ca], Cc[:, ~ca]), 0.95)
                else:
                    o["delta1"] = None; o["status"] = "not testable"
                tgt.setdefault(c, {})[lab] = o
    sens["e1Stratified"] = strat
    # falsification and verdict
    shifted = [c for c, r in reading.items() if r["reading"] == "shifted"]
    e2_hits = [k for k, c in cells.items() if c.get("reading") in ("XB deeper", "XB shallower")]
    e2_adj_pass = fam.get("nPassFamilyAdjusted", 0)
    dep_e1 = [c for c, r in reading.items() if r["reading"] in ("comparator-dependent", "limit-dependent")]
    dep_e2 = [k for k, c in cells.items() if str(c.get("reading", "")).startswith("limit-dependent")]
    any_testable = bool([c for c in CLASS_ORDER if e1[c].get("status") == "shown"]) or fam.get("m", 0) > 0
    i_, ii_ = bool(shifted), bool(e2_hits)
    verdict = verdict_from(i_, ii_, dep_e1, dep_e2, any_testable)
    fals = {"i_atLeastOneClassE1Shifted": i_, "shiftedClasses": shifted, "ii_atLeastOneE2CellFamilyAdjustedPass": ii_, "e2Cells": e2_hits, "verdict": verdict, "comparatorOrLimitDependentE1": dep_e1, "limitDependentE2": dep_e2,
            "e2CellsNotDistinguishableFromRandomPairing": [k for k, c in cells.items() if c.get("reading") == "not distinguishable from random pairing"],
            "verdictRule": "literal spec 8: supported iff (i) or (ii) (each surviving the negative control where it applies; the control is defined on the E1 later-event cells only); falsified iff neither (i) nor (ii). Two labelled refinements of the non-supported outcome: "
                           "comparator-dependent iff an E1 class reads comparator-dependent / limit-dependent or an E2 cell is limit-dependent (a pre-registered comparator or limit flips a passing contrast); not testable iff no class has both statuses shown and no E2 cell meets the floor. "
                           "An E2 cell that fails the random-carrier null reads `not distinguishable from random pairing` and does not make the verdict comparator-dependent; E4 enters neither branch",
            "classReadings": reading, "displayAllowed": verdict == "supported"}
    pop = population(d, P, EV, T, Xev, st, gates)
    res = {"milestone": "M857", "spec": "analyses/M857_spec.md Rev 3 (frozen)", "specSha256": spec_sha, "scriptSha256": sha(__file__), "masterMd5": master, "generatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
           "linkRule": {"source": "M850 Rev 3 (tools/m850_soc_episodes.py: load_drives, pairs, expectations, link_mask, episodes imported unchanged)", "configuration": "outOfDay_L2.0", "gapCapH": GAP_CAP_H, "gapCapRole": "population restriction applied after the link decision"},
           "gates": gates, "population": pop,
           "firstTrigger": {"family": {"size": 4, "famLevel": 1 - ALPHA_FAM_E1, "label": "headline intervals Bonferroni 98.75 % across the 4 classes (95 % also stored)"}, "byClass": e1, "permutationNull": perm, "reading": reading, "tertileEdges": edges,
                            "materialPp": MATERIAL_PP},
           "eventsByPosition": {"cells": ebp, "negativeControl": ctl},
           "crossBoundary": {"cells": cells, "margins": margins, "family": fam, "info": xb_info, "withinDriveComparator": {c: {"n": int((WD["cls"] == c).sum()), "medianD": float(np.median(WD[WD["cls"] == c]["D"])) if (WD["cls"] == c).any() else None} for c in CLASS_ORDER},
                             "label": "D_XB_adj = SoC_stop - SoC_trigger + sum of the M850 out-of-day expected parked change over the crossed boundaries (positive = SoC fell); comparator = within-drive discharge half-cycle of the receiving class"},
           "transitions": e3, "attribution": e4, "sensitivities": sens, "falsification": fals,
           "support": {"eventFloor": FLOOR_EV, "unitFloor": FLOOR_U, "exploratoryUnitFloor": EXPL_U, "note": "event cells: >= 200 events and >= 10 drives on >= 5 days; one value per drive / pair: >= 10 on >= 5 days; exploratory >= 5 on >= 3; below: not testable"},
           "method": "day-clustered percentile bootstrap (seed 42, 4000 draws, calendar day = resampling unit, both groups of every difference recomputed inside each replicate); permutation null within day x thermal class (4000, seed 42); random-carrier null per M850 R5; "
                     "E1 family Bonferroni 98.75 %, E2 family 1 - 0.05/m; materiality 1.0 pp; descriptive, not a causal effect",
           "deviations": DEVIATIONS}
    return res


DEVIATIONS = ["gap cap 24 h on the primary population (recorded in the spec)", "drift-adjusted cross-boundary depth beside the raw depth (recorded in the spec)", "mechanical threshold 0.5 pp and pooled tertile edges fixed in the spec",
              "interpretation (spec silent): E1 uses the drive's FIRST event (k = 1) and requires it to be uncensored; a drive whose first event starts at the first logged second is excluded from the primary E1 (kept in the censored-included sensitivity)",
              "interpretation (spec silent): `new` in the primary keeps every non-continuing receiving drive regardless of its gap (only linked pairs over 24 h are dropped, as the spec states); sensitivity newRestrictedToGapLE24h restricts `new` to pairs within 24 h",
              "interpretation (spec silent): tertile entry set and tertile edges are fixed from the observed data; medians and tertile weights are recomputed inside every bootstrap replicate",
              "interpretation (spec silent): E1 `shifted` needs both status cells at the `shown` floor; an exploratory cell reads `not resolved`",
              "interpretation (spec silent): the negative control is defined on E1 later-event cells and does not void E2 cells; its interval is 95 %",
              "interpretation (spec silent): verdicts `comparator-dependent` / `not testable` are labelled refinements of the non-supported outcome (spec 8 states supported / falsified only); the display is withheld unless `supported`. A first build mapped E2 cells failing the random-carrier null to `comparator-dependent`; that mapping was corrected to the literal rule (`falsified` iff neither (i) nor (ii)) before the result was recorded; the first output is not used",
              "interpretation (spec silent): the E4 episode population is the primary-linked episodes (gap cap applied); (b) shifts are medians of trigger SoC, stop SoC and episode range / drive swing",
              "events whose trigger or stop SoC is NaN are kept in gate A exactly as S.socBands keeps them (per list) and dropped from the analysis"]


def population(d, P, EV, T, X, st, gates):
    am = analysis_drive_mask(d)
    allev = int(len(EV)); ana = EV[am[EV["row"].to_numpy()]]
    cens = ana[ana["cHead"] | ana["cTail"]]
    statuses = pd.Series(st[ana["row"].to_numpy()])
    out = {"eventsAllDrives": allev, "eventsAnalysisDrives": int(len(ana)), "eventsCensored": int(len(cens)), "eventsAfterCanonicalMinusAllDrives": int(len(ana)) - allev,
           "drivesAnalysis": int(am.sum()), "drivesWithEvents": int(ana["row"].nunique()),
           "censoredShareByStatusClass": {}, "driveTable": {}}
    for s in ("continuing", "new", "over24"):
        for c in CLASS_ORDER:
            m = (st[ana["row"].to_numpy()] == s) & (d["drive_type"].to_numpy()[ana["row"].to_numpy()] == c)
            n = int(m.sum()); k = int(((ana["cHead"] | ana["cTail"]).to_numpy() & m).sum())
            out["censoredShareByStatusClass"]["%s|%s" % (s, c)] = {"nEvents": n, "nCensored": k, "share": float(k / n) if n else None}
    for c in CLASS_ORDER:
        s = T[T["cls"] == c]
        out["driveTable"][c] = {"continuing": int((s["status"] == "continuing").sum()), "new": int((s["status"] == "new").sum()), "over24Dropped": int((s["status"] == "over24").sum()),
                                "newReasons": {k: int(v) for k, v in s[s["status"] == "new"]["reason"].value_counts().items()}}
    out["hzStartVsMasterSocStart"] = {"nCompared": int(d["hzStart"].notna().sum()), "nMismatch": int(((d["hzStart"].astype(float) - d["soc_start"].astype(float)).abs() > 1e-9).sum())}
    return out


# ----------------------------------------------------------------------------------------------------------------------------------
# target (pre-registration of the known-answer targets) and splice
# ----------------------------------------------------------------------------------------------------------------------------------
def target():
    A = json.load(open(ARR, encoding="utf-8"))
    bands = {"%s|%s" % (b["cls"], b["phase"]): {"lo": b["lo"], "hi": b["hi"], "med": b["med"], "n": b["n"]} for b in A["socBands"]}
    se = A["socEpisodes"]
    gb = {"pairOutcomes": se["pairOutcomes"], "outcomesByConfig": {k: v["outcomes"] for k, v in se["configs"].items()}, "nEligible": se["configs"]["outOfDay_L2.0"]["outcomes"]["nEligible"]}
    tg = {"gateA_socBands": bands, "gateB_socEpisodes": gb, "control": {"e3AllGapsCellSum": gb["nEligible"], "note": "E3 cells (all gaps) must sum to the M850 eligible count; the gap-capped E3 sum must equal the count of eligible pairs with gap <= 24 h computed by the tool"}}
    out = {"milestone": "M857", "spec": "analyses/M857_spec.md Rev 3", "specSha256": sha(SPEC), "masterMd5": M.md5("drive_master.csv"), "generatedAt": datetime.datetime.now(datetime.timezone.utc).isoformat(),
           "method": "known-answer targets read from the stored S.socBands and S.socEpisodes of summary_arrays.json BEFORE any M857 extraction or estimate; no M857 estimate exists at this point",
           "socEpisodesMasterMd5": se["masterMd5"], "targets": tg, "targetSha256": canon_sha(tg)}
    json.dump(out, open(TARGET, "w", encoding="utf-8", newline="\n"), indent=1, ensure_ascii=False)
    print("target", out["targetSha256"])


def splice_into(A, R, now=None):
    old = copy.deepcopy(A)
    A = copy.deepcopy(A)
    A[KEY] = {"_provenance": "GENERATED by tools/soc_bands_linked.py (M857). Do not hand-edit.", **{k: v for k, v in R.items() if k != "milestone"}}
    st = copy.deepcopy(A["_artifactStamps"]["socEpisodes"])
    now = now or datetime.datetime.now(datetime.timezone.utc).isoformat()
    st.update(corpusHash=R["masterMd5"], generatedAt=now, computationStatus="computed",
              computationStatusNote="M857: computed by tools/soc_bands_linked.py from the master, the cached 1 s frames and the M850 link rule; recomputed at every ingestion by the stage soc_bands_linked")
    st["includedInReleaseAt"] = now; st["computedAt"] = now
    A["_artifactStamps"][KEY] = st
    changed = [k for k in A if json.dumps(A[k], sort_keys=True, default=_jd) != json.dumps(old.get(k), sort_keys=True, default=_jd)]
    assert set(changed) <= {KEY, "_artifactStamps"}, changed
    assert json.dumps(A["socBands"], sort_keys=True) == json.dumps(old["socBands"], sort_keys=True)
    return A, changed


def splice():
    R = json.load(open(OUT, encoding="utf-8"))
    if "gates" not in R or not (R["gates"]["A"]["pass"] and R["gates"]["B"]["pass"]):
        raise SystemExit("STOP: result has no passing gates")
    A = json.load(open(ARR, encoding="utf-8"))
    A2, changed = splice_into(A, R)
    with open(ARR, "w", encoding="utf-8", newline="\n") as f:
        json.dump(A2, f, ensure_ascii=False, indent=1)
    print("spliced", changed)


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        print(__doc__)
    elif a[0] == "--all":
        extract(); build(); splice()
    else:
        {"--target": target, "--extract": extract, "--build": build, "--splice": splice}[a[0]]()
