#!/usr/bin/env python3
"""M1023 (spec analyses/M1023_spec.md Rev 3): how battery power moves with model-derived traction demand, by time scale.

  python tools/buffer_timescale.py            # all canonical-clean drives, writes analyses/M1023_result.json

The scale constant K = reduction ratio / rolling radius is unknown, so traction demand is in arbitrary units: no share level is published,
only the sign of the short-minus-long contrast and ratios of shares. Per-drive 1 s grids are cached by raw sha256 in buffer_timescale_cache/.
"""
import hashlib
import json
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

from engine_on_rule import ENGINE_OFF_PROXY_RPM  # noqa: E402  (M845: the one engine On/Off threshold)

CACHE = os.path.join(ROOT, "buffer_timescale_cache")
VERSION = 1
SCALES = (5, 15, 30, 60, 300, 600, 1800)
BANDS = tuple("%d-%d s" % (a, b) for a, b in zip(SCALES[:-1], SCALES[1:]))
SHORT, LONG = "15-30 s", "600-1800 s"
BUFFER_TAUS = (5, 15, 30, 60, 300, 600)
SHIFTS = (-2, -1, 0, 1, 2)
TRIM_SHIFT, TRIM_BUFFER, SEG_BUFFER = 2, 300, 1800
EFF = 0.90
SEED, NBOOT = 42, 4000
MIN_DAYS, MIN_SEGMENTS, ESS_MIN = 10, 50, 10.0


# ------------------------------------------------------------------------------------------------ pure functions
def hold_cap(t):
    return max(3.0, 2.0 * float(np.median(np.diff(t)))) if len(t) > 1 else 3.0


def to_grid(t, v, grid):
    """Last observation at or before each grid second, held at most hold_cap; NaN otherwise."""
    j = np.searchsorted(t, grid, side="right") - 1
    ok = j >= 0
    out = np.full(len(grid), np.nan)
    out[ok] = v[j[ok]]
    out[ok & (grid - t[np.clip(j, 0, None)] > hold_cap(t))] = np.nan
    return out


def demand(torque, speed_kmh, reverse, eff=EFF):
    """Model-derived traction demand in arbitrary units (K = 1 m^-1): torque x speed, divided by eff driving, times eff braking; sign flips in reverse."""
    p = torque * (speed_kmh / 3.6) / 1000.0
    p = np.where(reverse, -p, p)
    return np.where(p > 0, p / eff, p * eff)


def segments(ok):
    """[start, end) runs of True."""
    d = np.diff(np.concatenate([[0], ok.astype(np.int8), [0]]))
    return list(zip(np.flatnonzero(d == 1), np.flatnonzero(d == -1)))


def block_mean(x, tau):
    return np.repeat(x.reshape(-1, tau).mean(axis=1), tau)


def band_sums(pt, pb, scales=SCALES):
    """Per band, over complete blocks of the band's larger scale: (sum bt, sum tt, sum bb, seconds). Pure; used with common support by passing arrays of a complete 1800 s length."""
    out = []
    for a, b in zip(scales[:-1], scales[1:]):
        n = len(pt) // b * b
        if n == 0:
            out.append((0.0, 0.0, 0.0, 0.0))
            continue
        t = block_mean(pt[:n], a) - block_mean(pt[:n], b)
        p = block_mean(pb[:n], a) - block_mean(pb[:n], b)
        out.append((float(p @ t), float(t @ t), float(p @ p), float(n)))
    return np.array(out)


def segment_sums(pt, pb, shift):
    """One gap-free segment with the battery series shifted by `shift` s (positive = battery later). Returns (common-support sums or None, all-long-enough sums)."""
    n = len(pt) - 2 * TRIM_SHIFT
    if n < SCALES[1]:
        return None, None
    a = pt[TRIM_SHIFT:TRIM_SHIFT + n]
    b = pb[TRIM_SHIFT + shift:TRIM_SHIFT + shift + n]
    whole = n // SCALES[-1] * SCALES[-1]
    return (band_sums(a[:whole], b[:whole]) if whole else None), band_sums(a, b)


def buffer_swing_wh(p_kw, tau):
    """Range of the integral of p minus its centred tau-second moving mean, 300 s trimmed at each end, in Wh."""
    k = np.ones(tau) / tau
    hp = p_kw - np.convolve(p_kw, k, mode="same")
    e = np.cumsum(hp[TRIM_BUFFER:len(p_kw) - TRIM_BUFFER]) / 3.6
    return float(e.max() - e.min())


def shares(sums):
    """sums: (bands, 4). Share and r2 per band (None where there is no variance)."""
    out = {}
    for name, (bt, tt, bb, n) in zip(BANDS, sums):
        out[name] = {"share": bt / tt if tt > 0 else None, "r2": bt * bt / (tt * bb) if tt > 0 and bb > 0 else None, "seconds": int(n)}
    return out


def contrast(sums):
    s = shares(sums)
    return s[SHORT]["share"] - s[LONG]["share"], (s[LONG]["share"] / s[SHORT]["share"] if s[SHORT]["share"] else np.nan)


def boot(day_sums, b=NBOOT, seed=SEED):
    """day_sums: (days, bands, 4). Percentile intervals of the paired contrast, the scale-free ratio and each band share relative to the short band."""
    rg = np.random.default_rng(seed)
    nd = len(day_sums)
    i_s, i_l = BANDS.index(SHORT), BANDS.index(LONG)
    c, r, rel = np.empty(b), np.empty(b), np.empty((b, len(BANDS)))
    for k in range(b):
        s = day_sums[rg.integers(0, nd, nd)].sum(axis=0)
        with np.errstate(divide="ignore", invalid="ignore"):
            sh = s[:, 0] / s[:, 1]
        c[k], r[k], rel[k] = sh[i_s] - sh[i_l], sh[i_l] / sh[i_s], sh / sh[i_s]
    q = lambda x: [round(float(v), 6) for v in np.nanpercentile(x, [2.5, 97.5])]
    return {"contrast": q(c), "ratioLongToShort": q(r), "relativeShare": {n: q(rel[:, j]) for j, n in enumerate(BANDS)}}


def pooled(recs, key, shift=0, b=NBOOT):
    """recs: per segment {day, file, common: {shift: sums or None}, all: {...}}."""
    use = [r for r in recs if r[key][shift] is not None]
    if not use:
        return {"status": "no support", "nSegments": 0}
    days = sorted({r["day"] for r in use})
    ds = np.array([sum(r[key][shift] for r in use if r["day"] == d) for d in days])
    sec = ds[:, 0, 3]
    ess = float(sec.sum() ** 2 / (sec ** 2).sum()) if sec.sum() > 0 else 0.0
    tot = ds.sum(axis=0)
    s = shares(tot)
    ref = s[SHORT]["share"]
    out = {"nSegments": len(use), "nDrives": len({r["file"] for r in use}), "nDays": len(days), "effectiveDays": round(ess, 2), "secondsShortBand": int(tot[0, 3]),
           "supported": bool(len(days) >= MIN_DAYS and len(use) >= MIN_SEGMENTS and ess >= ESS_MIN),
           "bands": {n: {"relativeShare": None if (v["share"] is None or not ref) else round(v["share"] / ref, 6), "r2": None if v["r2"] is None else round(v["r2"], 4),
                         "seconds": v["seconds"]} for n, v in s.items()}}
    if all(s[n]["share"] is not None for n in (SHORT, LONG)):
        c, ratio = contrast(tot)
        out.update(contrastSign=int(np.sign(c)), ratioLongToShort=round(float(ratio), 6), ci95=boot(ds, b))
    out["_levels"] = {n: v["share"] for n, v in s.items()}             # arbitrary units; used only for the alignment rule, removed before writing
    return out


def reading(primary, variants):
    """The declared rule: primary contrast must be above 0 in the primary and in every variant; below 0 in the primary = opposite."""
    def state(p):
        if not p.get("supported") or "ci95" not in p:
            return "unsupported"
        lo, hi = p["ci95"]["contrast"]
        return "above" if lo > 0 else ("below" if hi < 0 else "includes0")
    st = {"primary": state(primary), **{k: state(v) for k, v in variants.items()}}
    limited = []
    for band in BANDS:
        base = primary.get("_levels", {}).get(band)
        for k in ("shift-1", "shift+1"):
            other = variants.get(k, {}).get("_levels", {}).get(band)
            if base and other is not None and abs(other - base) > 0.10 * abs(base):
                limited.append(band)
                break
    if all(v == "above" for v in st.values()) and SHORT not in limited and LONG not in limited:
        verdict = "consistent with buffering"
    elif st["primary"] == "below":
        verdict = "opposite"
    else:
        verdict = "not established"
    return {"verdict": verdict, "states": st, "alignmentLimitedBands": limited}


# ------------------------------------------------------------------------------------------------ per drive
def drive_grid(csv_bytes, tau0, tau0_obd):
    """1 s grid of one drive: demand inputs, battery power, engine state, reverse and ambiguous flags; None if a channel is absent."""
    import compute_drive_summary_v6 as D
    import reverse_mask as RM
    df, t = D._prep_bytes(csv_bytes)
    t0 = t.min()

    def series(name, lo=None, hi=None):
        s = D._series(df, t, name, lo=lo, hi=hi)
        if s is None:
            return None
        return (s["t"] - t0).dt.total_seconds().to_numpy(float), s["v"].to_numpy(float)

    tq, act = series("target_torque"), series("motor_torque")
    sp = series("speed", 0, 260) or series("speed_obd", 0, 260)
    cur, volt, rpm = series("I"), series("V", 200, 450), series("eng_rpm", 0)
    if any(x is None for x in (tq, sp, cur, volt, rpm)):
        return None
    keep = np.abs(cur[1]) < 900
    cur = (cur[0][keep], cur[1][keep])
    grid = np.arange(0.0, float((t.max() - t0).total_seconds()) + 1.0)
    g = {"torque": to_grid(*tq, grid), "speed": to_grid(*sp, grid), "rpm": to_grid(*rpm, grid),
         "pb": -to_grid(*cur, grid) * to_grid(*volt, grid) / 1000.0}   # discharge positive: the project current convention is negative on discharge
    if act is None:
        g["actual"] = np.full(len(grid), np.nan)
    else:
        a = to_grid(*act, grid) * 256.0
        g["actual"] = np.where(np.abs(a) <= 400.0, a, np.nan)
    rev, amb = np.zeros(len(grid), bool), np.zeros(len(grid), bool)
    al = RM.aligned(csv_bytes)
    if al is not None and len(al["ts"]) >= 3:
        lab = RM.analyse(al, tau0_obd if al["speedSource"] == "OBD" else tau0, detail=True).get("labels")
        if lab is not None:
            j = np.searchsorted(al["ts"], grid, side="right") - 1
            at = np.where(j >= 0, lab[np.clip(j, 0, None)], 0)
            rev, amb = at == 3, (at == 1) | (at == 2)
    g["reverse"], g["ambiguous"] = rev, amb
    return g


def drive_records(g, fn, day, eff=EFF, torque="torque", engine_off=False):
    """Segment records of one drive grid for one variant, plus the buffer swings."""
    pt = demand(g[torque], g["speed"], g["reverse"], eff)
    pb = g["pb"]
    ok = np.isfinite(pt) & np.isfinite(pb) & ~g["ambiguous"]
    if engine_off:
        ok &= np.isfinite(g["rpm"]) & (g["rpm"] <= ENGINE_OFF_PROXY_RPM)
    recs, swings = [], {tau: 0.0 for tau in BUFFER_TAUS}
    long_seen = False
    for a, b in segments(ok):
        rec = {"day": day, "file": fn, "common": {}, "all": {}}
        for sh in SHIFTS:
            rec["common"][sh], rec["all"][sh] = segment_sums(pt[a:b], pb[a:b], sh)
        if rec["all"][0] is not None:
            recs.append(rec)
        if b - a >= SEG_BUFFER:
            long_seen = True
            for tau in BUFFER_TAUS:
                swings[tau] = max(swings[tau], buffer_swing_wh(pb[a:b], tau))
    return recs, (swings if long_seen else None)


def swing_summary(items, b=NBOOT, seed=SEED):
    """items: [(day, {tau: Wh})]. Median and 95th percentile over drives with day-bootstrap intervals."""
    if not items:
        return None
    days = sorted({d for d, _ in items})
    by = {d: [s for x, s in items if x == d] for d in days}
    out = {"nDrives": len(items), "nDays": len(days), "byTau": {}}
    rg = np.random.default_rng(seed)
    picks = [rg.integers(0, len(days), len(days)) for _ in range(b)]
    for tau in BUFFER_TAUS:
        per = [np.array([s[tau] for s in by[d]]) for d in days]
        allv = np.concatenate(per)
        bs = np.array([np.percentile(np.concatenate([per[i] for i in p]), [50, 95]) for p in picks])
        out["byTau"][str(tau)] = {"medianWh": round(float(np.median(allv)), 1), "medianCi95": [round(float(v), 1) for v in np.percentile(bs[:, 0], [2.5, 97.5])],
                                  "p95Wh": round(float(np.percentile(allv, 95)), 1), "p95Ci95": [round(float(v), 1) for v in np.percentile(bs[:, 1], [2.5, 97.5])]}
    return out


def present(res):
    """Director decision on the M1023 result: presentation only, no number changes."""
    rd = res["reading"]
    rd["scaleSensitivity"] = {k: rd["states"].pop(k) for k in list(rd["states"]) if k.startswith("eff")}
    low = [k for k, v in rd["states"].items() if v == "unsupported"]
    rd["verdictReason"] = ("support below the floor: %s" % ", ".join(low)) if low else None
    for name, block in [*res["variants"].items(), *res["secondary"].items()]:
        if "contrastInterval" in block and (not block.get("supported") or name.startswith("thermal_")):
            block["contrastInterval"] = None
    res["notes"] = ["the buffer swing is each drive's largest value over its segments of at least 1800 s (not stated in the protocol)",
                    "the engine-off control has no 600-1800 s data, so the long band is not checked by it",
                    "drives with a blank ens_outlier_v2 flag count as canonical-clean (project convention)"]
    return res


def main():
    import compute_summary_arrays as C
    from ah_throughput import raw_loader
    dm = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), low_memory=False)
    cad = dict(pd.read_csv(os.path.join(ROOT, "cadence_regime.csv"))[["file", "regime"]].values)
    with open(os.path.join(ROOT, "analyses", "M698_tau0.json"), encoding="utf-8") as fh:
        tau_doc = json.load(fh)
    tau0 = tau_doc["tau0Nm"]
    with open(os.path.join(ROOT, "analyses", "M698_tau0_obd.json"), encoding="utf-8") as fh:
        tau0_obd = json.load(fh)["tau0Nm"]
    bad = C._canonical_bad(dm)
    seas = pd.read_csv(os.path.join(ROOT, "seasonal_drive_master.csv"), low_memory=False)
    thermal = {f: str(v).replace("_insufficient", "") for f, v in zip(seas["file"], seas["thermal_regime"])}
    loader = raw_loader()
    os.makedirs(CACHE, exist_ok=True)
    with open(os.path.abspath(__file__), "rb") as fh:
        src = hashlib.sha256(fh.read()).hexdigest()[:10]
    variants = {"primary": {}, "eff0.85": {"eff": 0.85}, "eff0.95": {"eff": 0.95}, "actualTorque": {"torque": "actual"}, "engineOff": {"engine_off": True}}
    recs = {k: [] for k in variants}
    swings, meta, counts = [], {}, {"drives": 0, "excludedCanonical": 0, "noRaw": 0, "missingChannel": 0, "ambiguousSeconds": 0, "reverseSeconds": 0, "gridSeconds": 0, "usableSeconds": 0}
    for i, r in dm.iterrows():
        fn = r["file"]
        if bad.iloc[i]:
            counts["excludedCanonical"] += 1
            continue
        raw = loader(fn)
        if raw is None:
            counts["noRaw"] += 1
            continue
        cp = os.path.join(CACHE, "%s_%s_%d.npz" % (hashlib.sha256(raw).hexdigest(), src, VERSION))
        if os.path.exists(cp):
            with np.load(cp) as z:
                g = {k: z[k] for k in z.files} or None
        else:
            g = drive_grid(raw, tau0, tau0_obd)
            np.savez_compressed(cp, **(g or {}))
        if g is None:
            counts["missingChannel"] += 1
            continue
        day = C._day_key(fn)
        meta[fn] = {"cadence": cad.get(fn), "thermal": thermal.get(fn)}
        counts["drives"] += 1
        counts["gridSeconds"] += int(len(g["pb"]))
        counts["ambiguousSeconds"] += int(g["ambiguous"].sum())
        counts["reverseSeconds"] += int(g["reverse"].sum())
        counts["usableSeconds"] += int((np.isfinite(g["pb"]) & np.isfinite(g["torque"]) & np.isfinite(g["speed"]) & ~g["ambiguous"]).sum())
        for name, kw in variants.items():
            rs, sw = drive_records(g, fn, day, **kw)
            recs[name] += rs
            if name == "primary" and sw:
                swings.append((day, sw))
        if counts["drives"] % 100 == 0:
            print("drives", counts["drives"], flush=True)

    prim = pooled(recs["primary"], "common")
    var = {k: pooled(recs[k], "common") for k in ("eff0.85", "eff0.95", "actualTorque")}
    var.update({"shift%+d" % s: pooled(recs["primary"], "common", s) for s in SHIFTS if s})
    for c in ("fast", "slow"):
        var["cadence_" + c] = pooled([x for x in recs["primary"] if meta[x["file"]]["cadence"] == c], "common")
    rule_variants = {k: v for k, v in var.items() if not k.startswith("eff")} | {k: v for k, v in var.items() if k.startswith("eff")}
    verdict = reading(prim, rule_variants)
    secondary = {"allLongEnough": pooled(recs["primary"], "all"), "engineOffControl": pooled(recs["engineOff"], "all")}
    for c in ("warm", "shoulder", "cold"):
        secondary["thermal_" + c] = pooled([x for x in recs["primary"] if meta[x["file"]]["thermal"] == c], "common")
    res = {"spec": "analyses/M1023_spec.md", "units": "traction demand in arbitrary units (scale constant unknown): no share level is published",
           "counts": counts, "reading": verdict, "primary": prim, "variants": var, "secondary": secondary, "batterySwingFasterThanTau": swing_summary(swings)}
    for block in [prim, *var.values(), *secondary.values()]:
        block.pop("_levels", None)
        if "ci95" in block:                                            # Rev 2: arbitrary units; only whether the contrast interval lies above or below 0 is published
            lo, hi = block["ci95"].pop("contrast")
            block["contrastInterval"] = "above 0" if lo > 0 else ("below 0" if hi < 0 else "includes 0")
    with open(os.path.join(ROOT, "drive_master.csv"), "rb") as fh:
        res["provenance"] = {"masterMd5": hashlib.md5(fh.read()).hexdigest(), "scriptSha256Prefix": src, "bootB": NBOOT, "seed": SEED, "tau0": tau0,
                             "specSha256": hashlib.sha256(open(os.path.join(ROOT, "analyses", "M1023_spec.md"), "rb").read()).hexdigest()}
    present(res)
    with open(os.path.join(ROOT, "analyses", "M1023_result.json"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(res, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps({"reading": verdict, "counts": counts}, indent=1))


if __name__ == "__main__":
    main()
