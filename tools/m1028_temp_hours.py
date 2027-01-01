#!/usr/bin/env python3
"""M1028 (spec analyses/M1028_spec.md Rev 1): drive hours per pack-temperature band with each second placed by the reading held at that time, with an unknown row,
beside the All-year model's drive-average row (tools/allyear_exposure.py, imported, not edited). Held-reading hours of logged driving only. Writes
analyses/M1028_result.json (descriptive; no dashboard change).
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
import allyear_exposure as AE
import allyear_mix as AM

BANDS = ("lt10", "10to25", "25to35", "ge35")
EDGES = (10.0, 25.0, 35.0)
HOLDS = (60.0, 10.0, 300.0)
CAUSES = ("beforeFirst", "gapRemainder", "channelAbsent", "rawMissing")
AE.BANDS = AE.BANDS + (("unknown", np.nan, np.nan),)              # this process only: a fifth row, filled below
AE.FIELDS = AE.FIELDS + ["b_unknown"]
AE.QS = AE.QS + ["h_unknown"]
ROWS = BANDS + ("unknown",)


# ------------------------------------------------------------------------------------------------ pure functions
def band_of(temp):
    return BANDS[int(np.searchsorted(EDGES, temp, side="right"))]


def held(t_s, temp, total_s, hold):
    """t_s: reading times in seconds from the drive start; total_s: drive duration. Returns band seconds and unknown seconds by cause."""
    o = np.argsort(t_s, kind="stable")
    t, v = np.asarray(t_s, float)[o], np.asarray(temp, float)[o]
    nxt = np.append(t[1:], total_s)
    w = np.clip(np.minimum(np.minimum(nxt - t, hold), total_s - t), 0.0, None)
    sec = {b: 0.0 for b in BANDS}
    for x, ww in zip(v, w):
        sec[band_of(x)] += float(ww)
    before = float(min(max(t[0], 0.0), total_s)) if len(t) else total_s
    rest = total_s - before - sum(sec.values())
    assert rest > -0.1, rest
    return sec, {"beforeFirst": before, "gapRemainder": max(rest, 0.0), "channelAbsent": 0.0, "rawMissing": 0.0}


def n_bands(t_s, temp, total_s, min_s):
    sec, _ = held(t_s, temp, total_s, HOLDS[0])
    if min_s is None:
        return len({band_of(x) for x in temp})
    return sum(1 for b in BANDS if sec[b] >= min_s)


# ------------------------------------------------------------------------------------------------ data
def readings(raw):
    """(times s from drive start, pack value, duration s) with the master's own readers; None when no probe channel."""
    import compute_drive_summary_v6 as v6
    df, t = v6._prep_bytes(raw)
    series = {c: v6._series(df, t, c, lo=-40, hi=90) for c in ("T1", "T2", "T3", "T4")}
    have = {k: s for k, s in series.items() if s is not None}
    if not have:
        return None
    merged = None
    for k, s in have.items():
        merged = s.rename(columns={"v": k}) if merged is None else v6._asof(merged, s, k, "3s")
    pack = merged[list(have)].mean(axis=1)
    ok = pack.notna() & merged["t"].notna()
    return (merged.loc[ok, "t"] - t.min()).dt.total_seconds().to_numpy(float), pack[ok].to_numpy(float), float((t.max() - t.min()).total_seconds())


def per_drive(d, loader):
    rows, mism = [], []
    for r in d.itertuples():
        total = float(r.duration_s) if np.isfinite(r.duration_s) else 0.0
        avg = float(r.T_pack_mean_avg) if np.isfinite(r.T_pack_mean_avg) else np.nan
        raw = loader(r.file)
        rd = readings(raw) if raw is not None else None
        rec = {"file": r.file, "date": r.date, "total": total, "avg": avg, "readings": rd}
        if rd is not None and len(rd[1]):
            m = float(np.mean(rd[1]))
            if not np.isfinite(avg) or abs(m - avg) > 0.051:
                mism.append({"file": r.file, "meanOfReadingsC": round(m, 2), "masterC": None if not np.isfinite(avg) else avg})
        rows.append((rec, "rawMissing" if raw is None else ("channelAbsent" if rd is None or not len(rd[1]) else None)))
    return rows, mism


def seconds(rows, hold):
    """Per-drive seconds by row for the three ways: time-resolved, drive average (full duration), matched (the assigned seconds at the drive average)."""
    out = []
    for rec, cause in rows:
        total, avg = rec["total"], rec["avg"]
        if cause is None:
            t, v, _ = rec["readings"]
            sec, unk = held(t, v, total, hold)
        else:
            sec = {b: 0.0 for b in BANDS}
            unk = {c: (total if c == cause else 0.0) for c in CAUSES}
        assigned = sum(sec.values())
        unknown = total - assigned
        assert unknown > -0.1
        a = {b: 0.0 for b in ROWS}
        m = {b: 0.0 for b in ROWS}
        a[band_of(avg) if np.isfinite(avg) else "unknown"] = total
        m[band_of(avg) if np.isfinite(avg) else "unknown"] += assigned
        m["unknown"] += unknown
        out.append({"date": rec["date"], "time": dict(sec, unknown=max(unknown, 0.0)), "average": a, "matched": m, "causes": unk})
    return out


def tables(d, first, last, secs, way):
    tabs = AE.day_tables(d, first, last)
    s = pd.DataFrame([dict({"date": x["date"]}, **{"b_" + k: v for k, v in x[way].items()}) for x in secs]).groupby("date").sum()
    for t in tabs.values():
        idx = s.index.intersection(t.index)
        t.loc[idx, list(s.columns)] = s.loc[idx].values
    return tabs


def compose(tabs, support, seasons, boot):
    point = {m: AE.per_day_vector(t.values.sum(0), len(t)) for m, t in tabs.items()}
    ann, _ = AE.annual_from_months(point, support, seasons)
    if not boot:
        return ann, None, None
    rng = np.random.default_rng(AE.SEED)
    draws = {}
    for m, t in tabs.items():
        if support[m]["supported"]:
            idx = rng.integers(0, len(t), size=(AE.NB, len(t)))
            draws[m] = AE.per_day_vector(t.values[idx].sum(1), len(t))
    return ann, AE.annual_from_months(draws, support, seasons)[0], AE.bracket(point, support)


def disclose(res, n_with_readings, n_months_unsupported):
    """Director decision on the M1028 result: notes only, no number changes."""
    h10 = res["holdSensitivity"]["10 s"]["windowHours"]["unknown"]
    res["notes"] += [
        "annual values are a range only (%d of 12 calendar months unsupported); the paired differences have no bracket; intervals are conditional on day sampling and the bands are not adjusted for multiplicity" % n_months_unsupported,
        "the two-band shares are over the %d drives with readings, not over all %d" % (n_with_readings, res["nDrives"]),
        "a 10 s hold raises the unknown window hours from %.2f to %.2f; the matched row is not recomputed there, so the hold sensitivity of the shift is untested" % (res["windowHours"]["time"]["unknown"], h10),
        "window hours carry no interval",
        "the blind audit did not review the code, the test or the order of protocol and result",
    ]
    return res


def main():
    from ah_throughput import raw_loader
    d = AE.load()
    first, last = d["date"].min(), d["date"].max()
    for c in ("duration_s", "T_pack_mean_avg"):
        d[c] = pd.to_numeric(d[c], errors="coerce")
    rows, mism = per_drive(d, raw_loader())
    seasons = AM.month_seasons(AM.kyiv_monthly_means(), AM.COLD_MAX, AM.WARM_MIN)
    support = AM.support_table(AM.eligible(pd.DataFrame({"date": d["date"], "drive_type": d["drive_type"], "distance_km": d["distance_km"], "ens_outlier_v2": False})))
    unobs = 1.0 - sum(1 for m in support if support[m]["supported"]) / 12.0
    secs = seconds(rows, HOLDS[0])
    ann, draws, brk = {}, {}, {}
    for way in ("time", "average", "matched"):
        ann[way], draws[way], brk[way] = compose(tables(d, first, last, secs, way), support, seasons, True)
    annual = {}
    for row in ROWS:
        q = "h_" + row
        cell = {way: {"point": round(float(ann[way][q]), 2), "ci95": [round(x, 2) for x in AE.ci(draws[way][q])], "bracket": [round(float(brk[way][0][q]), 2), round(float(brk[way][1][q]), 2)]}
                for way in ann}
        for other, name in (("matched", "differenceTimeMinusMatched"), ("average", "differenceTimeMinusAverage")):
            cell[name] = {"point": round(float(ann["time"][q] - ann[other][q]), 2), "ci95": [round(x, 2) for x in AE.ci(draws["time"][q] - draws[other][q])]}
        annual[row] = cell
    window = {way: {row: round(sum(x[way][row] for x in secs) / 3600.0, 2) for row in ROWS} for way in ("time", "average", "matched")}
    causes = {c: round(sum(x["causes"][c] for x in secs) / 3600.0, 2) for c in CAUSES}
    holds = {}
    for h in HOLDS[1:]:
        s2 = seconds(rows, h)
        a2 = compose(tables(d, first, last, s2, "time"), support, seasons, False)[0]
        holds["%d s" % h] = {"windowHours": {row: round(sum(x["time"][row] for x in s2) / 3600.0, 2) for row in ROWS}, "annualHours": {row: round(float(a2["h_" + row]), 2) for row in ROWS}}
    withT = [rec for rec, cause in rows if cause is None]
    total_h = sum(rec["total"] for rec in withT)
    multi = {}
    for name, min_s in (("atLeast60s", 60.0), ("atLeastOneReading", None)):
        flag = [n_bands(rec["readings"][0], rec["readings"][1], rec["total"], min_s) >= 2 for rec in withT]
        multi[name] = {"drivesShare": round(float(np.mean(flag)), 4), "hoursShare": round(sum(r["total"] for r, f in zip(withT, flag) if f) / total_h, 4)}
    res = {"milestone": "M1028", "spec": "analyses/M1028_spec.md", "status": "descriptive; held-reading hours of logged driving only, never measured or parked hours; no dashboard change",
           "nDrives": len(d), "nDays": int(d["date"].nunique()), "window": [first, last], "bandsC": "lt10 < 10 <= 10to25 < 25 <= 25to35 < 35 <= ge35",
           "windowHours": window, "unknownHoursByCause": causes, "annualHours": annual,
           "nDrivesWithReadings": len(withT), "nMonthsUnsupported": sum(1 for m in support if not support[m]["supported"]), "holdS": int(HOLDS[0]),
           "gap": {"unobservedCalendarShare": round(unobs, 4), "headlineRangeOnly": bool(unobs > AM.GAP_BOUND)},
           "holdSensitivity": holds, "spanningTwoBands": multi, "meanCheckMismatches": {"n": len(mism), "first": mism[:10]},
           "notes": ["intervals resample calendar days only; they do not cover the hold rule or probe error", "unknown is not redistributed"]}
    ref = os.path.join(ROOT, "analyses", "M852_allyear_exposure.json")
    with open(ref, encoding="utf-8") as fh:
        m852 = json.load(fh)
    with open(AE.MASTER, "rb") as fh:
        md5 = hashlib.md5(fh.read()).hexdigest()
    res["m852Check"] = {"m852MasterMd5": m852["provenance"]["masterMd5"], "sameMaster": m852["provenance"]["masterMd5"] == md5,
                        "rows": {b: {"m852": round(m852["annual"]["h_" + b]["point"], 2), "here": annual[b]["average"]["point"]} for b in BANDS}}
    with open(os.path.abspath(__file__), "rb") as fh:
        res["provenance"] = {"masterMd5": md5, "scriptSha256": hashlib.sha256(fh.read()).hexdigest(), "bootB": AE.NB, "seed": AE.SEED}
    disclose(res, len(withT), sum(1 for m in support if not support[m]["supported"]))
    with open(os.path.join(ROOT, "analyses", "M1028_result.json"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(res, indent=1) + "\n")
    print(json.dumps({"nDrives": len(d), "unknownHours": causes, "mismatches": len(mism), "sameMaster": res["m852Check"]["sameMaster"]}))


if __name__ == "__main__":
    main()
