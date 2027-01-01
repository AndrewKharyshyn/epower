#!/usr/bin/env python3
"""M1027 (spec analyses/M1027_spec.md Rev 1): how far below its logged maximum the BMS-reported input possible power sits, by coldest probe and SoC, and how much of
it the logged charge power uses. Register values (logged / app-calculated), never delivered power or capability. Writes analyses/M1027_result.json (not for display).
"""
import hashlib
import io
import json
import os
import sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))

FLAG_KW, HOLD_S, NEAR_S, IV_S = 63.70, 15.0, 5.0, 2.0
SOC_BANDS = ((40, 55), (55, 60), (60, 66), (66, 72), (72, 100))
UNIT_MIN_S, MIN_DRIVES, MIN_DAYS, MIN_SECONDS, ESS_MIN = 60.0, 10, 5, 600.0, 10.0
NBOOT, SEED = 4000, 42


# ------------------------------------------------------------------------------------------------ pure functions
def soc_label(v):
    if v < SOC_BANDS[0][0]:
        return "<40"
    for a, b in SOC_BANDS:
        if a <= v < b or (b == 100 and v <= 100):
            return "%d-%d" % (a, b)
    return None


def wquantile(v, w, q):
    o = np.argsort(v, kind="stable")
    c = np.cumsum(w[o])
    return float(v[o][min(int(np.searchsorted(c, q * c[-1] - 1e-9)), len(v) - 1)])


def ess_days(sec_by_day):
    s = np.asarray(sec_by_day, float)
    return float(s.sum() ** 2 / (s ** 2).sum()) if s.sum() > 0 else 0.0


def show(x):
    return "at the logged maximum" if x >= FLAG_KW else round(float(x), 2)


def support_status(n_drives, n_days, seconds, ess):
    if n_drives < MIN_DRIVES or n_days < MIN_DAYS or seconds < MIN_SECONDS:
        return "not shown"
    return "supported" if ess >= ESS_MIN else "exploratory"


def unit_cell(units, nboot=NBOOT, seed=SEED):
    """units: rows (day, file, value = the drive's time-weighted median limit in the cell, seconds, hist {value: seconds}). One unit per drive; >= 60 s."""
    u = units[units["seconds"] >= UNIT_MIN_S]
    if not len(u):
        return {"status": "not shown", "nDrives": 0}
    days = sorted(u["day"].unique())
    by = [u[u["day"] == d] for d in days]
    sec = [g["seconds"].sum() for g in by]
    ess = ess_days(sec)
    out = {"nDrives": int(len(u)), "nDays": len(days), "seconds": round(float(u["seconds"].sum()), 0), "effectiveDays": round(ess, 2)}
    out["status"] = support_status(out["nDrives"], out["nDays"], out["seconds"], ess)
    if out["status"] == "not shown":
        return out
    vals = [g["value"].to_numpy(float) for g in by]

    def stat(v):
        share = float((v >= FLAG_KW).mean())
        return share, (float(np.median(v)) if share < 0.5 else FLAG_KW)
    share, med = stat(np.concatenate(vals))
    rg = np.random.default_rng(seed)
    bs = np.array([stat(np.concatenate([vals[i] for i in rg.integers(0, len(days), len(days))])) for _ in range(nboot)])
    lo, hi = np.percentile(bs[:, 0], [2.5, 97.5])
    out["shareAtMaximum"] = {"estimate": round(share, 4), "ci95": [round(float(lo), 4), round(float(hi), 4)], "degenerate": bool(lo == hi)}
    if share >= 0.5:
        out["medianKw"] = "at the logged maximum"
    else:
        mlo, mhi = np.percentile(bs[:, 1], [2.5, 97.5])
        out["medianKw"] = {"estimate": show(med), "ci95": [show(mlo), show(mhi)], "degenerate": bool(mlo == mhi)}
    # sensitivity: time-weighted samples (M657 style)
    v = np.array([float(k) for h in u["hist"] for k in h])
    w = np.array([s for h in u["hist"] for s in h.values()])
    tw_share, tw_med = float(w[v >= FLAG_KW].sum() / w.sum()), wquantile(v, w, 0.5)
    out["timeWeighted"] = {"shareAtMaximum": round(tw_share, 4), "medianKw": show(tw_med)}
    out["classDisagrees"] = bool((out["medianKw"] == "at the logged maximum") != (tw_med >= FLAG_KW))
    return out


def util_cell(rows, nboot=NBOOT, seed=SEED):
    """rows: DataFrame (day, file, ratio, w) of samples with charge power and a positive limit."""
    days = sorted(rows["day"].unique())
    sec = rows.groupby("day")["w"].sum()
    ess = ess_days(sec.to_numpy())
    out = {"nDrives": int(rows["file"].nunique()), "nDays": len(days), "seconds": round(float(rows["w"].sum()), 0), "effectiveDays": round(ess, 2)}
    out["status"] = support_status(out["nDrives"], out["nDays"], out["seconds"], ess)
    if out["status"] == "not shown":
        return out
    edges = np.arange(0.0, 2.005, 0.005)
    idx = np.clip((rows["ratio"].to_numpy(float) / 0.005).astype(int), 0, len(edges) - 1)
    H = np.zeros((len(days), len(edges)))
    over = np.zeros((len(days), 3))                       # seconds above 0.8, above 1.0, total
    di = {d: i for i, d in enumerate(days)}
    d_i = rows["day"].map(di).to_numpy()
    w, r = rows["w"].to_numpy(float), rows["ratio"].to_numpy(float)
    np.add.at(H, (d_i, idx), w)
    np.add.at(over[:, 0], d_i, w * (r > 0.8))
    np.add.at(over[:, 1], d_i, w * (r > 1.0))
    np.add.at(over[:, 2], d_i, w)

    def stat(mult):
        h = mult @ H
        c = np.cumsum(h)
        o = mult @ over
        return [float(edges[np.searchsorted(c, q * c[-1] - 1e-9)]) for q in (0.5, 0.95)] + [float(o[0] / o[2]), float(o[1] / o[2])]
    point = stat(np.ones(len(days)))
    rg = np.random.default_rng(seed)
    bs = np.array([stat(rg.multinomial(len(days), np.full(len(days), 1.0 / len(days))).astype(float)) for _ in range(nboot)])
    for j, name in enumerate(("medianRatio", "p95Ratio", "shareAbove0.8", "shareAbove1.0")):
        lo, hi = np.percentile(bs[:, j], [2.5, 97.5])
        if name == "shareAbove1.0" and point[j] == 0:
            out[name] = "none observed"
        else:
            out[name] = {"estimate": round(point[j], 4), "ci95": [round(float(lo), 4), round(float(hi), 4)]}
    return out


# ------------------------------------------------------------------------------------------------ per drive
def samples(csv_bytes):
    """Input possible-power samples of one drive with weight, coldest and mean probe, SoC and charge power; None without the channel."""
    import compute_drive_summary_v6 as v6
    import compute_summary_arrays as C
    import n06_bms_power_map as N
    head = pd.read_csv(io.BytesIO(csv_bytes), nrows=0).columns
    if not any(c in head for pair in C._HDRM_PP_COLS.values() for c in pair):
        return None
    df_raw = pd.read_csv(io.BytesIO(csv_bytes), low_memory=False)
    df = df_raw.rename(columns={k: v for k, v in v6.COL_MAP.items() if k in df_raw.columns})
    t = C._ft(df["time"], mixed=True)

    def ser(col, lo=None, hi=None, absmax=None):
        if col not in df.columns:
            return None
        x = pd.to_numeric(df[col], errors="coerce")
        m = x.notna()
        if lo is not None:
            m &= x >= lo
        if hi is not None:
            m &= x <= hi
        if absmax is not None:
            m &= x.abs() < absmax
        return pd.DataFrame({"t": t[m].values, "v": x[m].astype(float).values}).sort_values("t").reset_index(drop=True) if m.any() else None

    s, era = C._hdrm_pp_series(df_raw, 0)
    if s is None:
        return None
    pp = pd.DataFrame({"t": t, "pp": s}).dropna().sort_values("t").reset_index(drop=True)
    if not len(pp):
        return None
    gaps = pp["t"].diff().dt.total_seconds().to_numpy()
    med = float(np.nanmedian(gaps)) if np.isfinite(gaps[1:]).any() else 1.0
    w = np.where(np.isfinite(np.append(gaps[1:], np.nan)), np.minimum(np.append(gaps[1:], np.nan), HOLD_S), min(med, HOLD_S))
    probes = [x for x in (ser(c, -40, 90) for c in ("T1", "T2", "T3", "T4")) if x is not None]
    soc, cur, volt = ser("soc", 0, 100), ser("I", absmax=900), ser("V", 200, 450)
    P = np.vstack([N._nearest(pp["t"], x, NEAR_S) for x in probes]) if probes else np.full((1, len(pp)), np.nan)
    full = np.isfinite(P).all(axis=0)                                  # every logged probe must answer
    out = pd.DataFrame({"pp": pp["pp"].to_numpy(float), "w": w, "tmin": np.where(full, np.min(np.where(np.isfinite(P), P, np.inf), axis=0), np.nan),
                        "tmean": np.where(full, np.mean(np.where(np.isfinite(P), P, 0.0), axis=0), np.nan),
                        "soc": N._nearest(pp["t"], soc, NEAR_S) if soc is not None else np.nan})
    if cur is not None and volt is not None:
        out["pChargeKw"] = N._nearest(pp["t"], cur, IV_S) * N._nearest(pp["t"], volt, IV_S) / 1000.0
    else:
        out["pChargeKw"] = np.nan
    out["era"] = era
    return out


def disclose(res):
    """Director decision on the M1027 result: caveats and print format only, no number changes."""
    crossing = []
    for era, cells in res["limitCells"].items():
        for key, c in cells.items():
            s = c.get("shareAtMaximum")
            if s and s["ci95"][0] < 0.5 < s["ci95"][1]:
                crossing.append("%s %s" % (era, key))
    for by_t in res["utilisation"].values():
        for d in by_t.values():
            for c in d.values():
                x = c.get("shareAbove0.8")
                if isinstance(x, dict) and x["estimate"] == 0 and x["ci95"] == [0.0, 0.0]:
                    c["shareAbove0.8"] = "none observed"
    n = res["counts"]
    n["shareSecondsBinChangeVsMeanProbe"] = round(n["secondsBinChangeVsMeanProbe"] / n["secondsUsed"], 3)
    res["notes"] = [
        "utilisation: with the limit at its maximum the ratio is an upper bound if the register byte saturates; below the maximum the samples are selected on the outcome; a ratio above 1 is a pairing or register property",
        "a zero-width interval ([0, 0] or [1, 1]) is degenerate, not certainty",
        "the interval of the at-maximum share crosses one half, so the class is unstable, in: %s" % (", ".join(crossing) or "no cell"),
        "the coldest probe puts %.0f %% of the used seconds into another 5 C bin than the probe mean would" % (100 * n["shareSecondsBinChangeVsMeanProbe"]),
        "effective days use seconds shares; on unit shares four exploratory cells would count as supported; they stay exploratory (audit)",
        "the blind audit saw the result before writing its code, so choices the protocol left open were settled by comparison, not independently",
        "%d of %d samples lack a probe or SoC reading and are dropped; whether they differ from the rest is not assessed; no multiplicity control" % (n["droppedNoProbeOrSoc"], n["samples"]),
    ]
    return res


def main():
    import compute_summary_arrays as C
    from ah_throughput import raw_loader
    dm = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), low_memory=False)
    bad = C._canonical_bad(dm)
    loader = raw_loader()
    units, util = [], []
    counts = {"drivesWithChannel": 0, "samples": 0, "droppedNoProbeOrSoc": 0, "secondsSocBelow40": 0.0, "secondsBinChangeVsMeanProbe": 0.0, "secondsUsed": 0.0, "excludedLimitNotPositive": 0}
    for i, r in dm.iterrows():
        if bad.iloc[i]:
            continue
        fn = r["file"]
        raw = loader(fn)
        s = samples(raw) if raw is not None else None
        if s is None:
            continue
        day, era = C._day_key(fn), s["era"].iloc[0]
        counts["drivesWithChannel"] += 1
        counts["samples"] += len(s)
        ok = s["tmin"].notna() & s["soc"].notna()
        counts["droppedNoProbeOrSoc"] += int((~ok).sum())
        s = s[ok].copy()
        s["tbin"] = (np.floor(s["tmin"] / 5.0) * 5).astype(int)
        s["band"] = [soc_label(v) for v in s["soc"]]
        counts["secondsUsed"] += float(s["w"].sum())
        counts["secondsSocBelow40"] += float(s.loc[s["band"] == "<40", "w"].sum())
        counts["secondsBinChangeVsMeanProbe"] += float(s.loc[np.floor(s["tmean"] / 5.0) * 5 != s["tbin"], "w"].sum())
        for (tb, band), g in s[s["band"] != "<40"].groupby(["tbin", "band"]):
            h = {}
            for v, ww in zip(np.round(g["pp"] / 0.05) * 0.05, g["w"]):
                h["%.2f" % v] = h.get("%.2f" % v, 0.0) + float(ww)
            units.append({"era": era, "tbin": int(tb), "band": band, "day": day, "file": fn, "seconds": float(g["w"].sum()),
                          "value": wquantile(g["pp"].to_numpy(float), g["w"].to_numpy(float), 0.5), "hist": h})
        chg = s[s["pChargeKw"] > 0.1]
        counts["excludedLimitNotPositive"] += int((chg["pp"] <= 0).sum())
        chg = chg[chg["pp"] > 0]
        util.append(pd.DataFrame({"era": era, "tbin": chg["tbin"], "atMax": chg["pp"] >= FLAG_KW, "day": day, "file": fn, "ratio": chg["pChargeKw"] / chg["pp"], "w": chg["w"]}))
    units = pd.DataFrame(units)
    util = pd.concat(util, ignore_index=True)
    cells = {}
    for (era, tb, band), g in units.groupby(["era", "tbin", "band"]):
        cells.setdefault(era, {})["%d C, SoC %s" % (tb, band)] = unit_cell(g)
    ucells = {}
    for (era, tb, at_max), g in util.groupby(["era", "tbin", "atMax"]):
        ucells.setdefault(era, {}).setdefault("%d C" % tb, {})["limit at maximum" if at_max else "limit below maximum"] = util_cell(g)
    for k in ("secondsUsed", "secondsSocBelow40", "secondsBinChangeVsMeanProbe"):
        counts[k] = round(counts[k], 0)
    res = {"milestone": "M1027", "spec": "analyses/M1027_spec.md", "status": "descriptive, not for display",
           "quantity": "BMS-reported input possible power (logged / app-calculated), kW; temperature = coldest probe, lower edge of a 5 C bin; never delivered power or capability",
           "flagKw": FLAG_KW, "counts": counts, "limitCells": cells, "utilisation": ucells}
    with open(os.path.join(ROOT, "drive_master.csv"), "rb") as fh:
        res["provenance"] = {"masterMd5": hashlib.md5(fh.read()).hexdigest(), "bootB": NBOOT, "seed": SEED}
    with open(os.path.abspath(__file__), "rb") as fh:
        res["provenance"]["scriptSha256"] = hashlib.sha256(fh.read()).hexdigest()
    disclose(res)
    with open(os.path.join(ROOT, "analyses", "M1027_result.json"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(res, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps(counts))


if __name__ == "__main__":
    main()
