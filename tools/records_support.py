#!/usr/bin/env python3
"""M976 (spec analyses/M976_spec.md Rev 2, owner decision 2026-12-26): which value each Records row shows. One support rule, set 2026-12-26 AFTER seeing the data (post hoc, labelled so) and applied unchanged by later ingestions.

R1 single-channel peak: a neighbouring reading of the same channel within 3 s and within 5 % (1 unit for temperature and SoC), or another calendar day within that margin.
   Temperature channels (Rev 2, after the first audit): a reading with no other reading of its channel within 3 s is compared with the previous and the next reading of the same channel, at most 30 s away (a choice, not derived from the data), margin 1 C.
R2 two-channel value: power (I x V) needs the nearest voltage reading within 0.25 s of the current reading (holders at 0.10, 0.20, 0.30, 0.35 s reported); an engine / braking state needs both the reading at or before and the
   one at or after the current reading, each within 3 s (1 s sensitivity), on the same side of 400 rpm / -15 Nm. Pack mean: temperatureRecordComplete (all four probes within 3 s). One cell-spread sample: steadySpreadRecords.
R3 acceleration / braking: mean of the logged speed change over 1.0 to 2.5 s; at least 3 speed readings that do not reverse and take at least 3 different values (one speed step after a repeated reading does not qualify).
   The holder with only two readings is stored as a sensitivity; the number of drives with a qualifying window is stored too.
R4 per-drive statistics keep the declared floor; the holders at higher floors are stored.
Winners are picked over ALL drives (no candidate preselection); a canonically invalid drive cannot win (records contract, M295). Ties, the runner-up on another day and the former value are stored. Sampled extrema: no interval.

The per-drive extraction reads the raw bytes with the master's own helpers (_prep_bytes, _series: sample quarantine) and is cached by the raw sha256 and the extractor hash (records_cache/, git-ignored).
Reproduction (STOP on a miss): the unfiltered per-drive extrema equal the master columns. Writes S.recordsSupport (+ stamp), the Records rows and the peak-power leaves of officialDisclosureCorrelation; every other key stays identical.
Modes: --check (computes and compares with the payload, writes nothing) | --splice."""
import copy, datetime, hashlib, inspect, json, math, os, sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [HERE, ROOT]

KEY, ARR, CACHE = "recordsSupport", os.path.join(ROOT, "summary_arrays.json"), os.path.join(ROOT, "records_cache")
NEIGHBOUR_S, REL, UNIT = 3.0, 0.05, 1.0
SLOW_S = 30.0                                    # Rev 2: longest gap to the previous / next reading of a slowly polled temperature channel (a choice)
GAP_S, GAP_SENS = 0.25, (0.10, 0.20, 0.30, 0.35)
V_TOL_S = 1.5                                    # the master's own current-to-voltage pairing tolerance (former value)
STATE_S, STATE_SENS_S, RPM_ON, TORQUE_REGEN = 3.0, 1.0, 400.0, -15.0
ACC_MIN_S, ACC_MAX_S, ACC_MIN_N, G = 1.0, 2.5, 3, 9.80665
EPS = 1e-9
LABEL = "support rule set 2026-12-26 after seeing the data"
# channel -> (sign: +1 maximum, -1 minimum; unit margin instead of 5 %)
SINGLES = {"T1max": ("T1", 1, True), "T2max": ("T2", 1, True), "T3max": ("T3", 1, True), "T4max": ("T4", 1, True),
           "T1min": ("T1", -1, True), "T2min": ("T2", -1, True), "T3min": ("T3", -1, True), "T4min": ("T4", -1, True),
           "engCoolant": ("T_eng_coolant", 1, True), "hvCoolant": ("T_coolant", 1, True), "motor": ("T_motor", 1, True), "oil": ("T_oil", 1, True),
           "intakeMax": ("T_intake", 1, True), "intakeMin": ("T_intake", -1, True), "Idis": ("I", -1, False), "Ichg": ("I", 1, False),
           "torque": ("target_torque", 1, False), "load": ("eng_load_abs", 1, False), "rpm": ("eng_rpm", 1, False), "boost": ("boost", 1, False), "map": ("map_kpa", 1, False),
           "speed": ("speed", 1, False), "socMax": ("soc", 1, True), "socMin": ("soc", -1, True)}


def _rule_frame(dm):
    """M999 (M951 S2): gross energy on the active throughput integration rule (tools/exposure_frame.py, loaded by path); under r0 the same object."""
    import importlib.util, os
    here = os.path.dirname(os.path.abspath(__file__))
    p = os.path.join(here, "exposure_frame.py") if os.path.basename(here) == "tools" else os.path.join(here, "tools", "exposure_frame.py")
    spec = importlib.util.spec_from_file_location("exposure_frame", p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.TF.throughput_frame(dm)


# ---------------------------------------------------------------- pure kernels (seconds as float arrays, sorted)
def margin(v, unit):
    return UNIT if unit else REL * abs(v)


def single_peak(t, v, sign, unit, slow=False):
    """The extreme reading and the most extreme reading that has a neighbour (another reading within 3 s and within the margin). slow (temperature channels): a reading with no other reading within 3 s
    may instead be supported by the previous or the next reading at most SLOW_S away. Values are returned as logged; via = which of the two supported it."""
    t, v = np.asarray(t, float), np.asarray(v, float)
    s = sign * v
    order = np.argsort(-s, kind="stable")
    k0 = int(order[0])

    def has(k):
        a, b = np.searchsorted(t, t[k] - NEIGHBOUR_S - EPS), np.searchsorted(t, t[k] + NEIGHBOUR_S + EPS, "right")
        if b - a > 1 or not slow:
            return "neighbouring reading" if int((np.abs(v[a:b] - v[k]) <= margin(v[k], unit) + EPS).sum()) > 1 else None
        adj = [j for j in (k - 1, k + 1) if 0 <= j < len(t) and abs(t[j] - t[k]) <= SLOW_S + EPS]
        return "previous or next reading within 30 s" if any(abs(v[j] - v[k]) <= margin(v[k], unit) + EPS for j in adj) else None

    ks, via = next(((int(k), w) for k in order for w in [has(int(k))] if w), (None, None))
    return {"peak": float(v[k0]), "tPeak": float(t[k0]), "supported": None if ks is None else float(v[ks]), "tSupported": None if ks is None else float(t[ks]), "via": via, "n": int(len(v))}


def nearest(tb, to):
    """index of the nearest reading of `to` for each `tb` (a tie takes the earlier reading) and the absolute gap"""
    j = np.clip(np.searchsorted(to, tb), 0, len(to) - 1)
    i = np.maximum(j - 1, 0)
    k = np.where(np.abs(to[i] - tb) <= np.abs(to[j] - tb), i, j)
    return k, np.abs(to[k] - tb)


def power_peaks(tI, I, tV, V, limits):
    """per limit: the discharge and the charge power maximum (kW, positive magnitudes; None when the drive has no such sample) of I x V with the nearest voltage within the limit"""
    k, gap = nearest(tI, tV)
    p = -I * V[k] / 1000.0
    out = {}
    for lim in limits:
        ok = np.flatnonzero(gap <= lim + EPS)
        r = {}
        for name, sg in (("discharge", 1), ("charge", -1)):
            if len(ok):
                j = int(ok[np.argmax(sg * p[ok])])
                r[name] = {"kw": float(sg * p[j]), "t": float(tI[j]), "currentA": float(-I[j]), "voltageV": float(V[k[j]]), "gapS": float(gap[j])} if sg * p[j] > 0 else None
            else:
                r[name] = None
        out["%.2f" % lim] = r
    return out


def sides(tb, to, vo, tol):
    """value at the last reading at or before and at the first reading at or after each tb, NaN when farther than tol"""
    a, b = np.searchsorted(to, tb, "right") - 1, np.searchsorted(to, tb, "left")
    va = np.where((a >= 0) & (tb - to[np.maximum(a, 0)] <= tol + EPS), vo[np.maximum(a, 0)], np.nan)
    bb = np.minimum(b, len(to) - 1)
    vb = np.where((b < len(to)) & (to[bb] - tb <= tol + EPS), vo[bb], np.nan)
    return va, vb


def state_peaks(tI, I, rpm, tq, tol):
    """largest charge current (A, positive) per state, the state holding at the readings on both sides within tol"""
    out = {"dual": None, "regen": None, "engOn": None}
    if rpm is None:
        return out
    r0, r1 = sides(tI, rpm[0], rpm[1], tol)
    on, off = (r0 > RPM_ON) & (r1 > RPM_ON), (r0 <= RPM_ON) & (r1 <= RPM_ON)
    masks = {"engOn": on}
    if tq is not None:
        q0, q1 = sides(tI, tq[0], tq[1], tol)
        reg = (q0 < TORQUE_REGEN) & (q1 < TORQUE_REGEN)
        masks.update(dual=on & reg, regen=off & reg)
    for k, m in masks.items():
        m = np.flatnonzero(m & (I > 0))
        if len(m):
            j = int(m[np.argmax(I[m])])
            out[k] = {"a": float(I[j]), "t": float(tI[j])}
    return out


def accel_peaks(t, v, min_n=ACC_MIN_N):
    """strongest mean acceleration (max) and braking (min) in g over 1.0 to 2.5 s with at least `min_n` readings, no reversal and at least `min_n` different speeds; v in km/h"""
    t, v = np.asarray(t, float), np.asarray(v, float)
    d = np.diff(v)
    up, dn = np.concatenate([[0], np.cumsum(d > 0)]), np.concatenate([[0], np.cumsum(d < 0)])
    best = {"max": None, "min": None}
    k = min_n - 1
    while k < len(t):
        dt = t[k:] - t[:-k]
        if not (dt <= ACC_MAX_S + EPS).any():
            break
        U, D = up[k:] - up[:-k], dn[k:] - dn[:-k]
        w = (dt >= ACC_MIN_S - EPS) & (dt <= ACC_MAX_S + EPS)
        with np.errstate(divide="ignore", invalid="ignore"):
            a = (v[k:] - v[:-k]) / 3.6 / G / dt
        for name, sg, ok in (("max", 1, w & (D == 0) & (U >= min_n - 1)), ("min", -1, w & (U == 0) & (D >= min_n - 1))):
            i = np.flatnonzero(ok)
            if len(i):
                j = int(i[np.argmax(sg * a[i])])
                if best[name] is None or sg * a[j] > sg * best[name]["g"] + 1e-12:
                    best[name] = {"g": float(a[j]), "t": float(t[j]), "durS": float(dt[j]), "v0": float(v[j]), "v1": float(v[j + k]), "nReadings": int(k + 1), "nSpeeds": int(max(U[j], D[j]) + 1)}
        k += 1
    return best


def pick(cands, resolution=0.0):
    """cands = [{value (larger wins), file, day, ...}]: winner, ties (same value, other drives), runner-up on another day. Ties by the earliest file."""
    c = sorted(cands, key=lambda x: (-x["value"], x["day"], x["file"]))
    if not c:
        return None
    w = c[0]
    return {"winner": w, "ties": [x for x in c[1:] if abs(x["value"] - w["value"]) <= resolution + EPS], "runnerUp": next((x for x in c if x["day"] != w["day"]), None)}


def pick_single(per_drive, unit):
    """R1 over all drives. per_drive = [{file, day, peak, supported}] with larger = more extreme. A reading counts when a neighbour supports it or when another day reaches within the margin."""
    top = {}
    for r in per_drive:
        top[r["day"]] = max(top.get(r["day"], -np.inf), r["peak"])
    days = sorted(top.items(), key=lambda x: -x[1])
    c = []
    for r in per_drive:
        o = next((x for d, x in days if d != r["day"]), -np.inf)
        by_day, by_n = o >= r["peak"] - margin(r["peak"], unit) - EPS, r["supported"] is not None and abs(r["supported"] - r["peak"]) <= EPS
        if by_n or by_day:
            c.append(dict(r, value=r["peak"], supportedBy=[n for n, ok in ((r.get("via") or "neighbouring reading", by_n), ("another day", by_day)) if ok]))
        elif r["supported"] is not None:
            c.append(dict(r, value=r["supported"], t=r.get("tSupported"), supportedBy=[r.get("via") or "neighbouring reading"]))
    return pick(c)


# ---------------------------------------------------------------- raw extraction
def extract(data):
    import compute_drive_summary_v6 as M
    import power_peak_temp as PPT
    df, t = M._prep_bytes(data)
    t0 = t.min().normalize()
    ch = {}

    def get(c, lo=None, hi=None):
        if c not in ch:
            s = M._series(df, t, c, lo, hi)
            ch[c] = None if s is None else ((s["t"] - t0).dt.total_seconds().to_numpy(), s["v"].to_numpy(float))
        return ch[c]

    vcm, obd = get("speed"), get("speed_obd")
    rec = {"singles": {}, "power": None, "state": {}, "accel": {}, "t0": str(t0)}
    for name, (c, sign, unit) in SINGLES.items():
        s = get(c)
        if c == "speed" and (s is None or len(s[0]) < 20):          # the master's speed fallback
            s = obd
        if s is not None:
            rec["singles"][name] = single_peak(s[0], s[1], sign, unit, slow=c.startswith("T"))      # every temperature channel is named T...
    I, V = get("I"), get("V")
    if I is not None and V is not None and len(I[0]) > 2:
        rec["power"] = power_peaks(I[0], I[1], V[0], V[1], sorted((*GAP_SENS, GAP_S, V_TOL_S)))
        w = rec["power"]["%.2f" % GAP_S]["discharge"]
        if w:                                                        # the Sensor-1 reading nearest the supported peak, same tiers as power_peak_temp
            T1 = M._series(df, t, "T1")
            x, age = PPT._near(T1, t0 + pd.Timedelta(seconds=w["t"]), PPT.LATE_S)
            w["t1"] = {"x": x, "tier": PPT._cls(age) if x is not None else "none", "ageS": None if age is None else round(age, 3)}
        k, gap = nearest(I[0], V[0])                                 # the master takes the current extrema over voltage-paired readings
        x = I[1][gap <= V_TOL_S + EPS]
        rec["pairedCurrent"] = [float(x.max()), float(x.min())] if len(x) else None
    if I is not None:
        for tol in (STATE_S, STATE_SENS_S):
            rec["state"]["%g" % tol] = state_peaks(I[0], I[1], get("eng_rpm"), get("target_torque"), tol)
    for c, s in (("speed_obd", obd), ("speed", vcm)):
        if s is not None and len(s[0]) >= 20:
            rec["accel"][c] = {"rule": accel_peaks(*s), "loose": accel_peaks(*s, min_n=2)}
    return rec


def src_hash():
    import power_peak_temp as PPT
    h = hashlib.sha256("".join(inspect.getsource(f) for f in (margin, single_peak, nearest, power_peaks, sides, state_peaks, accel_peaks, extract, PPT._near, PPT._cls)).encode())
    h.update(repr((SINGLES, NEIGHBOUR_S, SLOW_S, REL, UNIT, GAP_S, GAP_SENS, V_TOL_S, STATE_S, STATE_SENS_S, RPM_ON, TORQUE_REGEN, ACC_MIN_S, ACC_MAX_S, ACC_MIN_N, 2)).encode())
    for m in ("compute_drive_summary_v6.py", "sample_bounds.py", "soc_spike.py", "clock_unwrap.py"):
        with open(os.path.join(ROOT, m), "rb") as f:
            h.update(f.read().replace(b"\r\n", b"\n"))
    return h.hexdigest()[:16]


def one(a):
    fn, sh = a
    import project_paths as PP
    with open(PP.resolve_raw_any(fn, os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw")), "rb") as f:
        data = f.read()
    dg = hashlib.sha256(data).hexdigest()
    cp = os.path.join(CACHE, f"{dg}_{sh}.json")
    if os.path.exists(cp):
        with open(cp, encoding="utf-8") as f:
            r = json.load(f)
    else:
        r = extract(data)
        with open(cp, "w", encoding="utf-8") as f:
            json.dump(r, f)
    return dict(r, file=fn, rawSha256=dg)


def load_records(files):
    from concurrent.futures import ProcessPoolExecutor
    os.makedirs(CACHE, exist_ok=True)
    sh = src_hash()
    with ProcessPoolExecutor(min(6, os.cpu_count() or 1)) as ex:
        return list(ex.map(one, [(f, sh) for f in files], chunksize=8))


# ---------------------------------------------------------------- reproduction of the master columns
REPRO = (("engCoolant", "T_eng_coolant_max", 1, 1), ("hvCoolant", "T_coolant_max", 1, 1), ("motor", "T_motor_max", 1, 1), ("oil", "T_oil_max", 1, 1), 
         ("torque", "target_torque_max", 1, 1), ("load", "eng_load_abs_max", 1, 1), ("rpm", "eng_rpm_max", 1, 0), ("boost", "boost_max", 1, 3), ("map", "map_kpa_max", 1, 1), ("speed", "speed_max", 1, 1),
         ("socMax", "soc_max", 1, 1), ("socMin", "soc_min", 1, 1))


def reproduction(dm, recs):
    out = {}
    by = dm.set_index("file")
    for name, col, sg, nd in REPRO:
        n, bad = 0, []
        for r in recs:
            m, x = by.at[r["file"], col], r["singles"].get(name)
            if pd.isna(m):
                continue
            n += 1
            if x is None or abs(round(sg * x["peak"], nd) - float(m)) > 0.5 * 10 ** -nd + EPS:
                bad.append(r["file"])
        out[col] = {"n": n, "nMismatch": len(bad), "examples": bad[:3]}
    for j, col in ((1, "peak_I_discharge"), (0, "peak_I_charge")):
        rows = [(r["file"], r.get("pairedCurrent"), float(by.at[r["file"], col])) for r in recs if pd.notna(by.at[r["file"], col])]
        bad = [f for f, x, m in rows if x is None or abs(-x[j] - m) > 0.05 + 1e-6]
        out[col] = {"n": len(rows), "nMismatch": len(bad), "examples": bad[:3]}
    for side, col, sg in (("discharge", "peak_discharge_kw", 1), ("charge", "peak_charge_kw", -1)):
        n, bad = 0, []
        for r in recs:
            m = by.at[r["file"], col]
            if pd.isna(m) or sg * float(m) <= 0:
                continue
            n += 1
            x = (r["power"] or {}).get("%.2f" % V_TOL_S, {}).get(side)
            if x is None or abs(round(sg * x["kw"], 1) - float(m)) > 0.05 + EPS:
                bad.append(r["file"])
        out[col] = {"n": n, "nMismatch": len(bad), "examples": bad[:3]}
    return out


# ---------------------------------------------------------------- the rule on every row
def clock(t):
    ms = int(round(float(t) * 1000)) % 86400000
    return "%02d:%02d:%02d.%03d" % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, ms % 1000)


class Ctx:
    def __init__(self, dm, recs, A):
        import compute_summary_arrays as C
        self.C, self.dm, self.A = C, dm, A
        self.ix = {f: i for i, f in dm["file"].items()}
        bad = C._canonical_bad(dm)
        self.ok = {f for f, b in zip(dm["file"], bad) if not b}
        self.recs = recs
        import exposure_frame as XF
        self.ref_ah = float(XF.exposure_frame(dm)["cap_ah_est"].median())      # the capacity reference of the builder's C-rates (rated 5 Ah)
        self.lab = {}

    def label(self, f):
        if f not in self.lab:
            self.lab[f] = self.C._day_label(self.dm, self.ix[f])
        return self.lab[f]

    def day(self, f):
        return str(self.dm.at[self.ix[f], "date"])

    def eligible(self):
        return [r for r in self.recs if r["file"] in self.ok]


def show(cx, w, nd, extra=()):
    o = {"value": round(w["value"], nd), "file": w["file"], "drive": cx.label(w["file"]), "day": w["day"]}
    if w.get("t") is not None:
        o["clock"] = clock(w["t"])
    o.update({k: (round(w[k], 3) if isinstance(w[k], float) else w[k]) for k in extra if k in w})
    return o


def outcome(cx, p, nd, extra=(), **kw):
    """winner, ties, runner-up of one pick, rounded for the payload"""
    if p is None:
        return {"shown": None, **kw}
    ru = p["runnerUp"]
    return {"shown": show(cx, p["winner"], nd, extra), "ties": [cx.label(x["file"]) for x in p["ties"]], "tieFiles": [x["file"] for x in p["ties"]],
            "runnerUpOtherDay": None if ru is None else dict(show(cx, ru, nd), margin=round(p["winner"]["value"] - ru["value"], nd)), **kw}


def r1(cx, names, unit, sign, nd):
    rows = []
    for r in cx.eligible():
        xs = [(n, r["singles"][n]) for n in names if n in r["singles"]]
        if not xs:
            continue
        n, x = max(xs, key=lambda q: sign * q[1]["peak"])
        ss = [(sign * q["supported"], q["tSupported"], q["via"]) for _, q in xs if q["supported"] is not None]
        s = max(ss) if ss else (None, None, None)
        # the per-drive peak is neighbour-supported when any channel that reaches it is
        rows.append({"file": r["file"], "day": cx.day(r["file"]), "peak": round(sign * x["peak"], nd), "t": x["tPeak"], "supported": None if s[0] is None else round(s[0], nd), "tSupported": s[1], "via": s[2], "channel": n})      # the master's resolution, so equal rounded values are ties
    p = pick_single(rows, unit)
    o = outcome(cx, p, nd, ("supportedBy", "channel"), nDrives=len(rows), nDays=len({x["day"] for x in rows}))
    if sign < 0 and p:                                                # minima are ranked as negated values: the payload carries the logged value
        o["shown"]["value"] = -o["shown"]["value"]
        if o["runnerUpOtherDay"]:
            o["runnerUpOtherDay"]["value"] = -o["runnerUpOtherDay"]["value"]
    return o


def r2_power(cx, side):
    def at(lim):
        c = [dict(x, value=x["kw"], file=r["file"], day=cx.day(r["file"])) for r in cx.eligible() for x in [(r["power"] or {}).get("%.2f" % lim, {}).get(side)] if x]
        return outcome(cx, pick(c), 3, ("currentA", "voltageV", "gapS"), nDrives=len(c), nDays=len({x["day"] for x in c}))
    main, former = at(GAP_S), at(V_TOL_S)
    main["byGapLimitS"] = {"%.2f" % g: at(g)["shown"] for g in GAP_SENS}
    main["formerPairing"] = former["shown"]
    main["formerReturnsAtS"] = next((g for g in sorted((*GAP_SENS, GAP_S)) if former["shown"]["gapS"] <= g + EPS), None)
    return main


def r2_state(cx, name):
    def at(tol):
        c = [{"value": x["a"], "t": x["t"], "file": r["file"], "day": cx.day(r["file"])} for r in cx.eligible() for x in [(r["state"].get("%g" % tol) or {}).get(name)] if x]
        return outcome(cx, pick(c), 1, nDrives=len(c), nDays=len({x["day"] for x in c}))
    main, s1 = at(STATE_S), at(STATE_SENS_S)
    main["at1s"] = {"shown": s1["shown"], "nDrives": s1["nDrives"]}
    return main


def r3(cx, side):
    sg = 1 if side == "max" else -1

    def at(rule):
        c = []
        for r in cx.eligible():
            xs = [dict(x[rule][side], channel=ch) for ch, x in r["accel"].items() if x[rule][side]]
            if xs:
                b = max(xs, key=lambda x: sg * x["g"])
                c.append(dict(b, value=sg * b["g"], file=r["file"], day=cx.day(r["file"])))
        o = outcome(cx, pick(c), 3, ("durS", "v0", "v1", "nReadings", "nSpeeds", "channel"), nDrives=len(c), nDays=len({x["day"] for x in c}))
        for k in ("shown", "runnerUpOtherDay"):
            if o.get(k):
                o[k]["value"] = sg * o[k]["value"]
        return o, c
    (main, c), (loose, _) = at("rule"), at("loose")
    if main["shown"]:                                                 # the winner's other speed channel over the same rule
        r = next(x for x in cx.recs if x["file"] == main["shown"]["file"])
        main["shown"]["byChannel"] = {ch: (None if x["rule"][side] is None else round(x["rule"][side]["g"], 3)) for ch, x in r["accel"].items()}
    main["withTwoReadings"] = loose["shown"]
    return main


def r4(cx, col, floors, floor_col, mask=None, nd=2, sg=1):
    """holder of a per-drive statistic at the declared floor (first) and at higher floors"""
    v, f = pd.to_numeric(cx.dm[col], errors="coerce"), pd.to_numeric(cx.dm[floor_col], errors="coerce") if floor_col else None
    rows = []
    for fl, op in floors:
        m = v.notna() & cx.dm["file"].isin(cx.ok)
        if f is not None:
            m &= (f > fl) if op == ">" else (f >= fl)
        if mask is not None:
            m &= mask
        c = [{"value": sg * float(v[i]), "file": cx.dm.at[i, "file"], "day": str(cx.dm.at[i, "date"])} for i in v.index[m]]
        o = outcome(cx, pick(c), nd, nDrives=len(c), nDays=len({x["day"] for x in c}))
        rows.append(dict(o, floor=fl, op=op))
    main = {k: x for k, x in rows[0].items() if k not in ("floor", "op")}
    if floor_col:
        main["byFloor"] = {"column": floor_col, "rows": [{"floor": x["floor"], "op": x["op"], "nDrives": x["nDrives"], **({k: x["shown"][k] for k in ("value", "drive", "file")} if x["shown"] else {"value": None})} for x in rows]}
        main["dependsOnFloor"] = len({x["shown"]["file"] for x in rows if x["shown"]}) > 1
    return main


def evaluate(cx):
    """{metric: outcome} for all rows; the rule id says which part of the rule applies"""
    A, dm = cx.A, cx.dm
    out = {}

    def put(metric, rule, o):
        out[metric] = dict(rule=rule, **o)
    t4 = ["T1max", "T2max", "T3max", "T4max"]
    put("Battery temp max", "R1", r1(cx, t4, True, 1, 1))
    for m, n, unit, sg, nd in (("Engine coolant peak", "engCoolant", True, 1, 1), ("HV coolant peak", "hvCoolant", True, 1, 1), ("Traction motor temperature", "motor", True, 1, 1), ("Oil temperature peak", "oil", True, 1, 1),
                               ("Battery intake air temperature max", "intakeMax", True, 1, 1), ("Peak discharge current", "Idis", False, -1, 1), ("Peak charge current", "Ichg", False, 1, 1), ("Peak motor torque", "torque", False, 1, 1),
                               ("Peak engine load", "load", False, 1, 1), ("Max engine speed", "rpm", False, 1, 0), ("Peak boost", "boost", False, 1, 3), ("Peak intake manifold pressure", "map", False, 1, 1),
                               ("Max speed", "speed", False, 1, 1), ("Maximum SoC", "socMax", True, 1, 1), ("Minimum SoC", "socMin", True, -1, 1), ("Battery intake air temperature min", "intakeMin", True, -1, 1)):
        put(m, "R1", r1(cx, [n], unit, sg, nd))
    for k in ("shown", "runnerUpOtherDay"):                            # discharge current is logged negative: shown as a magnitude
        out["Peak discharge current"][k]["value"] = abs(out["Peak discharge current"][k]["value"])
    put("Battery temp min", "R1", r1(cx, ["T1min", "T2min", "T3min", "T4min"], True, -1, 1))
    lab = lambda f: {"file": f, "drive": cx.label(f), "day": cx.day(f)}
    T = A["temperatureRecordComplete"]["record"]["primary"]
    ru = T["runnerUpOtherDay"]
    put("Battery temp (pack mean)", "R2", {"shown": dict(lab(T["drive"]), value=T["value"], clock=T["clock"]), "ties": [], "tieFiles": [], "nDrives": T["nDrives"], "nDays": T["nDays"], "source": "temperatureRecordComplete.record.primary",
                                           "runnerUpOtherDay": None if not ru else dict(lab(ru["drive"]), value=ru["value"], margin=ru["marginC"])})
    put("Peak discharge power", "R2", r2_power(cx, "discharge"))
    put("Peak charge power", "R2", r2_power(cx, "charge"))
    put("Peak dual-channel charge (engine + regen)", "R2", r2_state(cx, "dual"))
    put("Peak pure-regen charge (engine off)", "R2", r2_state(cx, "regen"))
    put("Peak charge current, engine on", "R2", r2_state(cx, "engOn"))
    S = A["steadySpreadRecords"]["steadyPairs"]["floor20"]
    x = S["max"]
    put("Cell spread under load (single-sample)", "R2", {"shown": dict(lab(x["drive"]), value=x["value"], clock=x["maxClock"], nPairs=x["nSteady"]), "ties": [], "tieFiles": [], "nDrives": S["nDrives"], "nDays": S["nDays"],
                                                         "source": "steadySpreadRecords.steadyPairs.floor20.max", "rankingResolved": x["rankingResolved"],
                                                         "runnerUpOtherDay": None if not x["runnerUpOtherDay"] else dict(lab(x["runnerUpOtherDay"]["drive"]), value=x["runnerUpOtherDay"]["value"], margin=x["runnerUpOtherDay"]["marginMv"])})
    a, b = r3(cx, "max"), r3(cx, "min")
    put("Peak acceleration", "R3", {"shown": None, "acceleration": a, "braking": b, "nDrives": a["nDrives"], "nDays": a["nDays"],
                                  "windowDrives": dict({n: sum(any(x["rule"][s] for x in r["accel"].values() for s in ss) for r in cx.recs) for n, ss in (("either", ("max", "min")), ("acceleration", ("max",)), ("braking", ("min",)))}, of=len(cx.recs))})
    # R4: per-drive statistics
    x = A["cellSpreadSupport"]["records"]["floor20"]
    y = A["cellSpreadSupport"]["records"]["floor50"]
    ru = x["runnerUpOtherDay"]
    put("Cell spread under load (per-drive p95)", "R4", {"shown": dict(lab(x["drive"]), value=x["value"], nPairs=x["nLoaded"]), "ties": [], "tieFiles": [], "nDrives": x["nEligibleDrives"], "source": "cellSpreadSupport.records.floor20",
                                                         "runnerUpOtherDay": None if not ru else dict(lab(ru["drive"]), value=ru["value"], margin=ru["marginMv"]), "rankingResolved": None if not ru else bool(ru["marginMv"] >= 1.0 - EPS),
                                                         "byFloor": {"column": "loaded pairs", "rows": [{"floor": f, "op": ">=", "value": q["value"], "drive": cx.label(q["drive"]), "file": q["drive"], "nDrives": q["nEligibleDrives"]} for f, q in ((20, x), (50, y))]},
                                                         "dependsOnFloor": x["drive"] != y["drive"]})
    X = A["bufferPowerBand"]["strictRecord"]["2.5"]["canonicalCleanLegacyPopulation"]
    x, ru = X["record"], X["record"]["runnerUpOtherDay"]
    put("Longest contiguous 130+ km/h discharge run", "R4", {"shown": dict(lab(x["drive"]), value=x["value"], clock=x["clock"]), "ties": [], "tieFiles": [], "nDrives": X["nEligible"], "source": "bufferPowerBand.strictRecord['2.5'].canonicalCleanLegacyPopulation",
                                                             "runnerUpOtherDay": None if not ru else dict(lab(ru["drive"]), value=ru["value"], margin=ru["marginS"])})
    valid = dm["deficit_80_120_valid"].map(lambda q: q is True or str(q).strip().lower() == "true")
    put("Deepest 80-120 km/h engine-on discharge share", "R4", r4(cx, "deficit_80_120_pct", ((120, ">="), (180, ">="), (240, ">=")), "band_80_120_s", mask=valid, nd=1))
    put("Highest key-on standstill draw", "R4", r4(cx, "standstill_draw_kw", ((10, ">="), (20, ">="), (50, ">=")), "n_standstill_samples"))
    put("Most stationary", "R4", r4(cx, "stationary_pct", ((0.5, ">"), (1, ">="), (2, ">="), (5, ">=")), "distance_km", nd=1))
    put("Highest moving-average speed", "R4", r4(cx, "speed_mean_moving", ((1, ">="), (5, ">="), (20, ">=")), "distance_km", nd=1))
    F = next(r for r in A["records"] if r["metric"] == NET1)["distanceFloor"]
    P = next(r for r in F["byFloor"] if r["floorKm"] == F["declaredFloorKm"])
    ru = P["runnerUpOtherDay"]
    put(NET1, "R4", {"shown": dict(lab(P["file"]), value=P["value"]), "ties": [], "tieFiles": [], "nDrives": P["nEligible"], "nDays": P["nDays"], "dependsOnFloor": F["dependsOnFloor"], "source": "records row distanceFloor (M969)",
                     "runnerUpOtherDay": None if not ru else dict(lab(ru["file"]), value=ru["value"], margin=ru["margin"])})
    put(NET0, "R4", dict(r4(cx, "net_draw_per100km", ((0, ">"),), "distance_km"), belowDeclaredFloorKm=F["declaredFloorKm"]))
    # totals and spans of a whole drive: no window and no second channel, ranked over all drives
    for m, col, nd in (("Longest single drive", "distance_km", 2), ("Longest duration drive", "duration_s", 0), ("Largest single-drive throughput", "gross_throughput_kwh", 1), ("Widest SoC excursion (single drive)", "soc_band", 1),
                       ("Rainflow \u2014 most counted cycles in one drive", "rf_n_cycles", 1), ("Rainflow \u2014 largest equivalent-full-cycle (EFC) drive", "rf_efc", 2),
                       ("Cumulative 130+ km/h discharge exposure (single drive)", "highspeed_discharge_s_130p", 1)):
        put(m, "whole-drive total", r4(cx, col, ((None, None),), None, nd=nd))
    return out


NET0, NET1 = "Highest net battery draw", "Highest net battery draw (drives of at least 1 km)"
# rows whose own gate is applied elsewhere and stated in the row note; the rule adds nothing
OWN_GATE = {"Lowest net battery draw (SoC-neutral)": "audit only (M295); near zero by construction",
            "Pack resistance proxy \u2014 excitation-gated maximum (V-regression)": "excitation gate of records_resistance.py (741 samples); holder by gate in the row note"}


# ---------------------------------------------------------------- texts (every number from the outcomes)
SAMPLED = "A sampled maximum: it carries counts, not an interval."


def _ru(o, fmt):
    r = o.get("runnerUpOtherDay")
    return "" if not r else f" Runner-up on another day: {fmt(r['value'])} ({r['drive']})."


STATE_TEXT = {"Peak dual-channel charge (engine + regen)": f"the engine above {RPM_ON:.0f} rpm and the motor torque below {TORQUE_REGEN:.0f} Nm",
              "Peak pure-regen charge (engine off)": f"the engine at or below {RPM_ON:.0f} rpm and the motor torque below {TORQUE_REGEN:.0f} Nm", "Peak charge current, engine on": f"the engine above {RPM_ON:.0f} rpm"}
_C0, _C1, _AMP = (lambda v, c: f"{v:.0f}\u00b0C"), (lambda v, c: f"{v:.1f}\u00b0C"), (lambda v, c: f"{v:.0f} A ({c(v):.1f}C)")
_PCT = lambda v, c: f"{v:.1f}%"
R1_FMT = {"Battery temp max": _C0, "Battery temp min": _C0, "Engine coolant peak": _C0, "HV coolant peak": _C0, "Traction motor temperature": _C0, "Oil temperature peak": _C0, "Battery intake air temperature max": _C1,
          "Battery intake air temperature min": _C1, "Peak discharge current": _AMP, "Peak charge current": _AMP, "Peak motor torque": lambda v, c: f"+{v:.0f} Nm", "Peak engine load": _PCT, "Max engine speed": lambda v, c: f"{v:.0f} rpm",
          "Peak boost": lambda v, c: f"{v:.2f} bar", "Peak intake manifold pressure": lambda v, c: f"{v:.0f} kPa abs", "Max speed": lambda v, c: f"{v:.0f} km/h", "Maximum SoC": _PCT, "Minimum SoC": _PCT}
R1_UNIT = {m: ("temp" in m.lower() or "coolant" in m or "SoC" in m) for m in R1_FMT}


def add_sentence(note, s):
    """before the ' Set on:' context, which stays last"""
    i = note.rfind(" Set on:")
    return note + s if i < 0 else note[:i] + s + note[i:]


def compose(m, o, base, cx):
    """display fields of one row: {value, drive, note, label, displayValue} (only what changes), replaced = the headline value changed"""
    s, dm, ctx = o.get("shown"), cx.dm, lambda f, keys: cx.C._ctx(dm, cx.ix[f], keys)
    former = f"Former value, kept as context: {base['value']} ({base['drive']})"
    so = lambda f, *keys: (lambda c: f" Set on: {c}." if c else "")(ctx(f, keys))
    crate = lambda a: a / cx.ref_ah
    if m == "Battery temp (pack mean)":
        return dict(replaced=True, label="Battery temp (pack mean, all four probes)", value=f"{s['value']:.2f}\u00b0C", drive=s["drive"],
                    note=f"Highest mean of the four pack probes, each read within {cx.A['temperatureRecordComplete']['rule']['primaryToleranceS']} s of the others ({o['nDrives']} drives on {o['nDays']} days). Estimated from app-reported probe channels; not a cell temperature."
                    + _ru(o, lambda v: f"{v}\u00b0C") + f" {former}: it averages the probes present at that moment, so one probe can set it. {SAMPLED}" + so(s["file"], "class", "trip", "vmax", "engon"))
    if m in ("Peak discharge power", "Peak charge power"):
        dis = m == "Peak discharge power"
        g = o["byGapLimitS"]
        hold = "; ".join(f"{k} s {x['value']:.1f} kW ({x['drive']})" for k, x in g.items() if x)
        head = ("Highest power delivered by the buffer in one sample" if dis else "Highest power absorbed by the buffer in one sample") + ", calculated from the logged current and voltage"
        t = (f"{head} ({abs(s['currentA']):.0f} A and {s['voltageV']:.0f} V read {s['gapS']:.2f} s apart). The voltage must be read within {GAP_S:g} s of the current. Holder by that limit: {hold}." + _ru(o, lambda v: f"{v:.1f} kW"))
        rep = s["file"] != o["formerPairing"]["file"]
        if rep:
            back = o["formerReturnsAtS"]
            t += f" {former}: its voltage was read {o['formerPairing']['gapS']:.2f} s away from the current" + (f", so it returns at the {back:g} s limit." if back else ", beyond every limit tested.")
        t += (" It is not a rated limit. " if dis else " An observed maximum, not a rated acceptance limit. ") + SAMPLED + so(s["file"], "class", "vmax", "engon")
        return dict(replaced=rep, value=f"{s['value']:.1f} kW", drive=s["drive"], note=t)
    if m in STATE_TEXT:
        z = o["at1s"]["shown"]
        rep = f"{s['value']:.0f} A ({crate(s['value']):.1f}C)" != base["value"] or s["drive"] != base["drive"]
        if not rep:
            return {}
        return dict(replaced=True, value=f"{s['value']:.0f} A ({crate(s['value']):.1f}C)", drive=s["drive"],
                    note=f"Highest charge current with {STATE_TEXT[m]} in the readings on both sides of the current reading, each within {STATE_S:g} s ({o['nDrives']} drives have such a sample)."
                    + _ru(o, lambda v: f"{v:.0f} A") + (f" With both sides within {STATE_SENS_S:g} s: {z['value']:.0f} A ({z['drive']})." if z else "")
                    + (f" The lead over {o['runnerUpOtherDay']['value']:.0f} A is under {math.floor(o['runnerUpOtherDay']['margin']) + 1} A" + (f" and depends on the {STATE_S:g} s limit." if z and z["file"] != s["file"] else ".") if o["runnerUpOtherDay"] else "")
                    + f" {former}: the readings on its two sides do not both show this state. " + SAMPLED + so(s["file"], "class", "vmax", "rpm"))
    if m in R1_FMT and s["drive"] != base["drive"] and base["drive"] not in o["ties"]:
        return dict(replaced=True, value=R1_FMT[m](s["value"], crate), drive=s["drive"],
                    note=f"The most extreme reading of this channel that other readings support. {former}: no nearby reading of the channel and no other day comes close to it (within " + ("1 unit" if R1_UNIT[m] else "5 %")
                    + "), so the support rule does not take it." + _ru(o, lambda v: R1_FMT[m](v, crate)) + " A sampled extreme: it carries counts, not an interval." + so(s["file"], "class", "trip", "pack"))
    if m == "Peak acceleration":
        a, b = o["acceleration"], o["braking"]
        x, y = a["shown"], b["shown"]
        ch = {"speed_obd": "OBD speed", "speed": "VCM speed"}
        d = lambda q: f"{q['v0']:.0f} to {q['v1']:.0f} km/h in {q['durS']:.1f} s, {q['nReadings']} readings of the {ch[q['channel']]} channel"
        t = (f"Strongest qualifying mean acceleration and braking over {ACC_MIN_S:.1f} to {ACC_MAX_S:.1f} s, calculated from the logged speed. The window needs at least {ACC_MIN_N} readings with {ACC_MIN_N} different speeds and no reversal; {o['windowDrives']['either']} of {o['windowDrives']['of']} drives have such a window (acceleration {o['windowDrives']['acceleration']}, braking {o['windowDrives']['braking']}). "
             f"Acceleration: {d(x)}. Braking: {d(y)}. Runners-up on another day: {a['runnerUpOtherDay']['value']:+.2f}g ({a['runnerUpOtherDay']['drive']}) and {b['runnerUpOtherDay']['value']:+.2f}g ({b['runnerUpOtherDay']['drive']}).")
        for lo, hd in ((a["withTwoReadings"], x), (b["withTwoReadings"], y)):
            if lo and (lo["file"] != hd["file"] or abs(lo["value"] - hd["value"]) > 0.005):
                t += f" {lo['value']:+.2f}g ({lo['drive']}, {lo['v0']:.0f} to {lo['v1']:.0f} km/h in {lo['durS']:.1f} s) is left out: its window holds only {lo['nReadings']} readings."
        t += f" {former}: single readings of the app-calculated acceleration channel. Sampled extrema: they carry counts, not an interval."
        return dict(replaced=True, label="Peak acceleration / braking (mean over 1.0 to 2.5 s)", value=f"{x['value']:+.2f}g / {y['value']:+.2f}g", drive=" / ".join(dict.fromkeys([x["drive"], y["drive"]])), note=t)
    if m == "Cell spread under load (per-drive p95)":
        z = o["byFloor"]["rows"][1]
        t = (f"Highest per-drive 95th percentile of the max-min cell-voltage spread over a drive's loaded pairs, among the {o['nDrives']} drives with at least 20 loaded pairs ({s['nPairs']} pairs in this drive). "
             + ("A minimum of 50 pairs gives the same drive." if not o["dependsOnFloor"] else f"A minimum of 50 pairs gives {z['value']:.1f} mV ({z['drive']}).") + _ru(o, lambda v: f"{v:.1f} mV")
             + ("" if o["rankingResolved"] in (None, True) else " The difference is below the resolution of the readings, so the lead is not resolved.")
             + (f" {former}: a 95th percentile of only {cx.A['cellSpreadSupport']['records']['legacyNoFloor']['nLoaded']} loaded pairs." if s["drive"] != base["drive"] else "") + f" The cause of a high value is not identified. {SAMPLED}")
        return dict(replaced=True, label="Cell spread under load (per-drive p95, at least 20 loaded pairs)", value=f"{s['value']:.1f} mV", drive=s["drive"], note=t + so(s["file"], "class", "vmax", "pack"))
    if m == "Cell spread under load (single-sample)":
        t = (f"Highest single max-min cell-voltage spread at steady current, among the {o['nDrives']} drives with at least 20 steady-current pairs ({s['nPairs']} in this drive)." + _ru(o, lambda v: f"{v:.0f} mV")
             + ("" if o["rankingResolved"] in (None, True) else " The lead is not resolved.") + (f" {former}: taken without the steady-current condition." if s["drive"] != base["drive"] else "") + f" The cause of a high value is not identified. {SAMPLED}")
        return dict(replaced=True, label="Cell spread under load (single sample, steady-current pairs)", value=f"{s['value']:.0f} mV", drive=s["drive"], note=t + so(s["file"], "class", "vmax", "pack"))
    if m == "Longest contiguous 130+ km/h discharge run":
        t = ("Longest unbroken run at 130 km/h or more with the engine above 400 rpm and the battery discharging at every reading, no interval longer than 2.5 s." + _ru(o, lambda v: f"{v:.1f} s")
             + f" {former}: a less strict rule that checks the state only at the end of each time step and counts steps of up to 5 s. An observed run, not a limit set by the SoC floor. {SAMPLED}")
        return dict(replaced=True, label="Longest contiguous 130+ km/h engine-on discharge run", value=f"{s['value']:.1f} s", drive=s["drive"], note=t + so(s["file"], "class", "vmax", "soc"))
    if m == "Cumulative 130+ km/h discharge exposure (single drive)":
        return dict(label="Cumulative 130+ km/h engine-on discharge exposure (single drive)")
    if m in ("Peak motor torque", "Peak boost"):
        r = {"label": {"Peak motor torque": "Peak motor torque (target)", "Peak boost": "Peak boost (app-calculated)"}[m]}
        if o["ties"]:
            r["drive"] = " / ".join([s["drive"], *o["ties"]])
            x = f" The same value was also logged on {' and '.join(o['ties'])}."
            if m == "Peak boost":
                top = {q["file"] for q in cx.recs if (q["singles"].get("map") or {}).get("peak", 0) >= 255}
                hit = [cx.label(f) for f in [s["file"], *o["tieFiles"]] if f in top]
                if hit:
                    x += f" On {' and '.join(hit)} the pressure channel was at its ceiling, so the boost there is at least this value."
            r["note"] = add_sentence(base["note"], x)
        return r
    if m == "Peak intake manifold pressure":
        return dict(label=m, displayValue=("at least " + base["value"]) if s["value"] >= 255 else base["value"])
    if m == "Highest key-on standstill draw":
        return dict(label="Highest typical standstill draw in one drive (median, engine off)")
    if m == "Most stationary":
        f5 = o["byFloor"]["rows"][-1]
        return dict(label="Most stationary (below 3 km/h)", displayValue=f"{s['value']:.0f}% of the time",
                    note=add_sentence(base["note"], f" Among drives of at least {f5['floor']:g} km the holder is {f5['drive']} ({f5['value']:.0f}%)." if o["dependsOnFloor"] else ""))
    if m == "Deepest 80-120 km/h engine-on discharge share" and o["dependsOnFloor"]:
        return dict(note=add_sentence(base["note"], " The holder depends on the minimum time in the band: " + "; ".join(f"{x['floor']} s {x['value']:.1f}% ({x['drive']})" for x in o["byFloor"]["rows"] if x["value"] is not None) + "."))
    if m == NET0:
        return dict(label="Highest net battery draw, no distance minimum (context: this drive is below the 1 km minimum)")
    return {}


# rows whose value must stay what the builder shows; a difference is a finding, not a silent change
def same_as_builder(m, o, base):
    s = o.get("shown")
    if s is None:
        return None
    return s["drive"] == base["drive"] or base["drive"] in o.get("ties", [])


def base_rows(dm, A):
    """the builder's rows (compute_summary_arrays._records) in payload order; rows of other producers as they are in the payload"""
    import compute_summary_arrays as C
    import exposure_frame as XF
    built = {r["metric"]: r for r in json.loads(json.dumps(C._records(XF.exposure_frame(dm), A.get("highSpeedEngineLoad")), default=float))}
    pay = [copy.deepcopy(r) for r in A["records"]]
    for r in pay:
        for k in ("label", "displayValue", "former", "support"):
            r.pop(k, None)
    assert set(built) <= {r["metric"] for r in pay}, ("builder rows missing in the payload", sorted(set(built) - {r["metric"] for r in pay}))
    out = [dict(built[r["metric"]]) if r["metric"] in built else r for r in pay]
    i0, i1 = (next(i for i, r in enumerate(out) if r["metric"] == m) for m in (NET0, NET1))
    if i1 > i0:                                                       # the row with the 1 km minimum is the headline of the pair
        out[i0], out[i1] = out[i1], out[i0]
    return out


def build_rows(cx, base, ev):
    rows, dec = [], []
    for b in base:
        m, r = b["metric"], dict(b)
        o = ev.get(m)
        if o is None:
            assert m in OWN_GATE, ("a Records row without a rule", m)
            dec.append({"metric": m, "rule": "own gate", "decision": "kept", "reason": OWN_GATE[m], "value": b["value"], "drive": b["drive"]})
            rows.append(r)
            continue
        c = compose(m, o, b, cx)
        rep = c.pop("replaced", False)
        same = same_as_builder(m, o, b)
        if not rep and same is False:
            sys.exit("STOP: the support rule picks another holder for a row that has no text for it (a decision is needed): %s: builder %s, rule %s" % (m, b["drive"], json.dumps(o["shown"], ensure_ascii=False)))
        r.update(c)
        if rep and "sensor" in r:                                     # the probe number belongs to the holder
            r["sensor"] = int(o["shown"]["channel"][1])
        changed = [k for k in ("value", "drive") if r[k] != b[k]]
        if rep:
            r["former"] = {"value": b["value"], "drive": b["drive"], "note": b["note"]}
            r["support"] = {"rule": o["rule"], "label": LABEL, "nEligible": o.get("nDrives"), "eligibilityRule": R2_TEXT.get(m, RULE_TEXT[o["rule"]]) + " (" + LABEL + "); a canonically invalid drive cannot win"}
        rows.append(r)
        dec.append({"metric": m, "decision": "better-supported value" if rep else ("relabelled" if ("label" in c or "displayValue" in c) else "kept"), "value": r.get("displayValue", r["value"]), "drive": r["drive"],
                    "former": r.get("former") and {k: r["former"][k] for k in ("value", "drive")}, "changedFields": changed, **o})
    return rows, dec


# the support of the two-channel rows, one text per row
R2_TEXT = {"Battery temp (pack mean)": "all four pack probes are read within 3 s of each other", "Peak discharge power": "the voltage is read within 0.25 s of the current", "Peak charge power": "the voltage is read within 0.25 s of the current",
           "Cell spread under load (single-sample)": "the pair is taken at steady current, in a drive with at least 20 such pairs", **{m: "the state holds in the readings on both sides, each within 3 s" for m in STATE_TEXT}}
RULE_TEXT = {"R1": "a neighbouring reading within 3 s or another calendar day within 5 % (1 unit for temperature and SoC); a temperature reading with no other reading of its channel within 3 s uses the previous or next one within 30 s",
             "R2": "the second channel supports the value at that moment (voltage within 0.25 s; engine and braking state in the readings on both sides within 3 s; all four probes within 3 s; steady current for one cell-spread sample)",
             "R3": "mean speed change over 1.0 to 2.5 s with at least 3 readings, 3 different speeds and no reversal",
             "R4": "the declared minimum of the statistic is met (20 loaded pairs, 1 km, 120 s)"}


def compute():
    dm = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), low_memory=False, encoding="utf-8")
    dm = _rule_frame(dm)
    with open(os.path.join(ROOT, "drive_master.csv"), "rb") as f:
        md5 = hashlib.md5(f.read()).hexdigest()
    with open(ARR, encoding="utf-8") as f:
        A = json.load(f)
    for k in ("temperatureRecordComplete", "cellSpreadSupport", "steadySpreadRecords", "bufferPowerBand"):
        if A[k].get("inputs", {}).get("driveMasterMd5", md5) != md5:
            sys.exit("STOP: %s was built on another master" % k)
    recs = load_records(list(dm["file"]))
    rep = reproduction(dm, recs)
    if any(x["nMismatch"] for x in rep.values()):
        sys.exit("STOP: per-drive extrema do not reproduce the master columns: %s" % json.dumps({k: v for k, v in rep.items() if v["nMismatch"]}))
    cx = Ctx(dm, recs, A)
    base = base_rows(dm, A)
    cx.A = dict(A, records=base)
    ev = evaluate(cx)
    rows, dec = build_rows(cx, base, ev)
    import records_disclosure as RD
    rows = RD.apply({"records": rows}, dm)["records"]
    P = ev["Peak discharge power"]["shown"]
    t1 = next(r for r in recs if r["file"] == P["file"])["power"]["%.2f" % GAP_S]["discharge"]["t1"]
    block = {"_provenance": "GENERATED by tools/records_support.py (M976, spec analyses/M976_spec.md Rev 2). Do not hand-edit.", "schemaVersion": 1, "label": LABEL, "postHoc": True,
             "basis": "app-reported channels; power is calculated from logged current and voltage; raw/ = sha256-verified originals (M366); master columns unchanged",
             "inputs": {"driveMasterMd5": md5, "rawListSha256": hashlib.sha256(json.dumps(sorted((r["file"], r["rawSha256"]) for r in recs)).encode()).hexdigest()},
             "rule": {"neighbourS": NEIGHBOUR_S, "relativeMargin": REL, "unitMargin": UNIT, "voltageGapS": GAP_S, "voltageGapSensitivityS": list(GAP_SENS), "stateSideS": STATE_S, "stateSideSensitivityS": STATE_SENS_S, "engineRpmAbove": RPM_ON,
                      "torqueBelowNm": TORQUE_REGEN, "accelWindowS": [ACC_MIN_S, ACC_MAX_S], "accelMinReadings": ACC_MIN_N, "accelMinSpeeds": ACC_MIN_N, "slowTemperatureGapS": SLOW_S, "slowTemperatureNote": "Rev 2, set after the first audit; the 30 s limit is a choice, not derived from the data", "text": RULE_TEXT},
             "population": {"nDrives": len(recs), "nCanonicalClean": len(cx.ok), "preselection": "none: every drive is a candidate"},
             "nRows": len(dec), "counts": {k: sum(1 for d in dec if d["decision"] == k) for k in ("kept", "better-supported value", "relabelled")}, "rows": dec, "reproduction": rep,
             "limits": ["the rule was set after seeing the data", "sampled extrema: counts and a runner-up on another day, no interval", "whole-drive totals are ranked over all drives without a further support test"], "extractorSourceHash": src_hash()}
    assert len(rows) == len(A["records"]) and {r["metric"] for r in rows} == {r["metric"] for r in A["records"]}, "a Records row was lost"
    return json.loads(json.dumps(block, default=float)), json.loads(json.dumps(rows, default=float)), A, dict(kw=round(P["value"], 1), drive=P["drive"], pk=t1)


def apply_power(A, peak):
    """the peak-power leaves of officialDisclosureCorrelation carry the value of the Records row"""
    import compute_summary_arrays as C
    C._od_set_peak(A["officialDisclosureCorrelation"], peak["kw"], peak["drive"], peak["pk"])


def splice(block, rows, A, peak):
    own = (KEY, "records", "officialDisclosureCorrelation", "_artifactStamps")
    old = {k: json.dumps(v, sort_keys=True) for k, v in A.items() if k not in own}
    old_st = {k: json.dumps(v, sort_keys=True) for k, v in A["_artifactStamps"].items() if k != KEY}
    A[KEY], A["records"] = block, rows
    apply_power(A, peak)
    st = copy.deepcopy(A["_artifactStamps"]["fuelContract"])
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    st.update(corpusHash=block["inputs"]["driveMasterMd5"], generatedAt=now, computedAt=now, includedInReleaseAt=now, computationStatus="computed", upstreamHashes=dict(block["inputs"]),
              computationStatusNote="M976: computed by tools/records_support.py from the raw bytes and the M923 / M924 / M925 / M969 blocks; also sets the Records rows and the peak-power leaves of officialDisclosureCorrelation; not M299-reproducible.")
    for k in ("carriedForward", "reissuedFrom", "reissueNote"):
        st.pop(k, None)
    A["_artifactStamps"][KEY] = st
    assert old == {k: json.dumps(v, sort_keys=True) for k, v in A.items() if k not in own}
    assert old_st == {k: json.dumps(v, sort_keys=True) for k, v in A["_artifactStamps"].items() if k != KEY}
    with open(ARR, "w", encoding="utf-8", newline="\n") as f:
        json.dump(A, f, ensure_ascii=False, indent=1)


def main():
    if not {"--check", "--splice"} & set(sys.argv):
        sys.exit("usage: python tools/records_support.py --check|--splice")
    block, rows, A, peak = compute()
    same = A.get(KEY) == block and A["records"] == rows
    print(json.dumps({"equalsPayload": same, "counts": block["counts"], "peakPower": peak, "rows": [[d["metric"], d["decision"], d["value"], d["drive"]] for d in block["rows"]]}, ensure_ascii=False, indent=0))
    if "--splice" in sys.argv:
        splice(block, rows, A, peak)
        print(json.dumps({KEY: "written"}))
    elif KEY in A and not same:
        sys.exit(1)


if __name__ == "__main__":
    main()
