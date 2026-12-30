"""M848 (spec analyses/M848_spec.md Rev 3): net pack-temperature change during stationary engine-on segments.

Modes: `geometry` (segment and probe reading times only, no temperature value is kept), `gate` (known-answer simulation on that geometry, no temperature values),
`run` (outcomes; refuses unless the gate file says PASS for the same spec and master). Descriptive; no source of a temperature change is identified."""
import argparse, hashlib, json, os, sys
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
sys.path.insert(0, HERE)
import project_paths as P          # noqa: E402
import sample_bounds as SB         # noqa: E402
import engine_on_rule as ER        # noqa: E402

SPEC = os.path.join(ROOT, "analyses", "M848_spec.md")
GEOM = os.path.join(ROOT, "analyses", "M848_geometry.json")
GATE = os.path.join(ROOT, "analyses", "M848_gate.json")
OUT = os.path.join(ROOT, "analyses", "M848_result.json")
RAW = {"rpm": "Оберти двигуна (rpm)", "I": "[BMS] HV Battery Current (A)", "V": "[BMS] HV Battery voltage (V)"}
RAW.update({f"T{i}": f"[BMS] HV Battery Temperature Sensor {i} (℃)" for i in range(1, 5)})
SPD_VCM, SPD_OBD = "[VCM] Vehicle Speed (km/h)", "Швидкість автомобіля (km/h)"
PROBES = ["T1", "T2", "T3", "T4"]
MIN_DUR, GAP_S, SPEED_MAX, WINDOW_S, SLOW_DT = 120.0, 10.0, 1.0, 30.0, 1.10
B, SEED = 4000, 42
VERDICT = {"segments": 20, "drives": 10, "effectiveDays": 10.0, "seconds": 3600.0}
DISPLAY = {"drives": 10, "days": 5, "seconds": 200.0}


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def master():
    d = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), encoding="utf-8")
    return d[~d["ens_outlier_v2"].astype(bool)]


def ambient():
    a = json.load(open(os.path.join(ROOT, "summary_arrays.json"), encoding="utf-8"))["ambientTable"]["rows"]
    return {r["f"]: r for r in a}


def native(df, t, col, channel):
    """Native (non-null, in-bounds) samples of one raw column as (times, values)."""
    if col not in df.columns:
        return np.empty(0), np.empty(0)
    v = pd.to_numeric(df[col], errors="coerce").to_numpy(float)
    keep = ~np.isnan(v)
    t, v = t[keep], v[keep]
    if SB.has_bound(channel) and v.size:
        bad = np.asarray(SB.quarantine_mask(channel, v), bool)
        t, v = t[~bad], v[~bad]
    return t, v


def load(path):
    df = pd.read_csv(path, encoding="utf-8-sig", low_memory=False, usecols=lambda c: c == "time" or c in RAW.values() or c in (SPD_VCM, SPD_OBD))
    s = pd.to_timedelta(df["time"].astype(str), errors="coerce").dt.total_seconds().to_numpy(float)
    ok = ~np.isnan(s)
    df, s = df[ok].reset_index(drop=True), s[ok]
    s = s + 86400.0 * np.concatenate([[0], np.cumsum(np.diff(s) < -43200)])
    spd = SPD_VCM if SPD_VCM in df.columns and df[SPD_VCM].notna().sum() >= 20 else SPD_OBD
    ch = {k: native(df, s, v, "eng_rpm" if k == "rpm" else k) for k, v in RAW.items()}
    ch["speed"] = native(df, s, spd, "speed")
    return ch


def segments(ch):
    """Maximal runs with speed <= 1 km/h and engine on (latest native values), cut at a gap over 10 s in either channel."""
    (ts, vs), (tr, vr) = ch["speed"], ch["rpm"]
    if ts.size < 2 or tr.size < 2:
        return []
    t = np.union1d(ts, tr)
    i, j = np.searchsorted(ts, t, "right") - 1, np.searchsorted(tr, t, "right") - 1
    have = (i >= 0) & (j >= 0)
    t, i, j = t[have], i[have], j[have]
    good = (vs[i] <= SPEED_MAX) & np.asarray(ER.engine_on(vr[j]), bool) & (t - ts[i] <= GAP_S) & (t - tr[j] <= GAP_S)
    out, start, last = [], None, None
    for tk, g in zip(t, good):
        if start is not None and (not g or tk - last > GAP_S):
            out.append((start, last))
            start = None
        if g:
            start = tk if start is None else start
            last = tk
    if start is not None:
        out.append((start, last))
    return [(a, b) for a, b in out if b - a >= MIN_DUR]


def windows(ch, a, b, w):
    """Reading times and values of each probe in the first and last w seconds; None if any window has fewer than 2 readings."""
    res = {}
    for p in PROBES:
        t, v = ch[p]
        first, last = (t >= a) & (t <= a + w), (t >= b - w) & (t <= b)
        if first.sum() < 2 or last.sum() < 2:
            return None
        res[p] = (t[first], v[first], t[last], v[last])
    return res


def drives():
    amb = ambient()
    for _, r in master().iterrows():
        a = amb.get(r["file"])
        if a is None or a.get("m") is None:
            continue
        path = P.resolve_raw_any(r["file"])
        if path is None:
            raise SystemExit("raw file not found: " + r["file"])
        yield r, a, path


def geometry():
    segs, excluded = [], {}
    for r, a, path in drives():
        ch = load(path)
        for k, (s0, s1) in enumerate(segments(ch)):
            win = windows(ch, s0, s1, WINDOW_S)
            if win is None:
                excluded[a["c"]] = excluded.get(a["c"], 0) + 1
                continue
            segs.append({"file": r["file"], "day": a["d"], "class": a["c"], "dur": s1 - s0, "k": k,
                         "probes": {p: [[round(float(x - s0), 3) for x in win[p][0]], [round(float(x - s0), 3) for x in win[p][2]]] for p in PROBES}})
    json.dump({"specSha256": sha(SPEC), "masterMd5": hashlib.md5(open(os.path.join(ROOT, "drive_master.csv"), "rb").read()).hexdigest(),
               "excludedForProbeReadings": excluded, "segments": segs}, open(GEOM, "w", encoding="utf-8"))
    for c in ("cold", "shoulder", "warm"):
        x = [s for s in segs if s["class"] == c]
        print(c, "segments", len(x), "drives", len({s["file"] for s in x}), "days", len({s["day"] for s in x}), "seconds", round(sum(s["dur"] for s in x)), "excluded", excluded.get(c, 0))


def boot_counts(n_days):
    idx = np.random.default_rng(SEED).integers(0, n_days, (B, n_days))
    return np.stack([np.bincount(row, minlength=n_days) for row in idx]).astype(float)


def gate():
    g = json.load(open(GEOM, encoding="utf-8"))
    segs = [s for s in g["segments"] if s["class"] == "cold"]
    days = sorted({s["day"] for s in segs})
    D, n = len(days), 1000
    M = boot_counts(D)
    dt = np.array([s["dur"] - WINDOW_S for s in segs])
    di = np.array([days.index(s["day"]) for s in segs])
    day_dt = np.bincount(di, weights=dt, minlength=D)
    rng = np.random.default_rng(SEED)
    cells = []
    for rate in (0.0, 0.5, -0.5, 1.0, -1.0, 2.0, -2.0):
        for sd in (0.0, 0.5, 1.0):
            for quant in ("round", "floor"):
                for phase in ("shared", "independent"):
                    day_dT = np.zeros((n, D))
                    eff = rng.normal(0.0, sd, (n, D))
                    for s, d, span in zip(segs, di, dt):
                        r = (rate + eff[:, d])[:, None] / 600.0
                        base = rng.uniform(0, 1, (n, 1))
                        total = 0.0
                        for p in PROBES:
                            t0 = 10.0 + (base if phase == "shared" else rng.uniform(0, 1, (n, 1)))
                            first, last = (np.asarray(x, float)[None, :] for x in s["probes"][p])
                            q = np.round if quant == "round" else np.floor
                            total = total + q(t0 + r * last).mean(axis=1) - q(t0 + r * first).mean(axis=1)
                        day_dT[:, d] += total / len(PROBES)
                    est = day_dT.sum(axis=1) / day_dt.sum() * 600
                    boot = (M @ day_dT.T) / (M @ day_dt)[:, None] * 600
                    lo, hi = np.percentile(boot, [2.5, 97.5], axis=0)
                    cells.append({"rate": rate, "sd": sd, "quant": quant, "phase": phase, "coverage": float(np.mean((lo <= rate) & (rate <= hi))),
                                  "rose": float(np.mean(lo > 0)), "bias": float(np.mean(est) - rate)})
    bad = [c for c in cells if c["coverage"] < 0.90 or abs(c["bias"]) > 0.1 or (c["rate"] == 0.0 and c["rose"] > 0.05)]
    power = [c["rose"] for c in cells if c["rate"] == 1.0 and c["sd"] == 0.5]
    verdict = "PASS" if not bad and min(power) >= 0.80 else "STOP"
    json.dump({"specSha256": g["specSha256"], "masterMd5": g["masterMd5"], "geometrySha256": sha(GEOM), "scriptSha256": sha(os.path.abspath(__file__)),
               "coldSegments": len(segs), "coldDays": D, "replicates": n, "minPowerAtRate1Sd05": float(min(power)), "nFailingCells": len(bad),
               "minCoverage": min(c["coverage"] for c in cells), "maxAbsBias": max(abs(c["bias"]) for c in cells),
               "maxFalseRose": max(c["rose"] for c in cells if c["rate"] == 0.0), "verdict": verdict, "cells": cells}, open(GATE, "w", encoding="utf-8"), indent=1)
    print(verdict, "failing cells", len(bad), "min coverage", min(c["coverage"] for c in cells), "max |bias|", round(max(abs(c["bias"]) for c in cells), 3),
          "false rose", max(c["rose"] for c in cells if c["rate"] == 0.0), "min power", min(power))


def measure(min_dur=MIN_DUR, window=WINDOW_S):
    rows, excluded = [], {}
    for r, a, path in drives():
        ch = CACHE.get(r["file"]) or CACHE.setdefault(r["file"], load(path))
        for k, (s0, s1) in enumerate(segments(ch)):
            if s1 - s0 < min_dur:
                continue
            win = windows(ch, s0, s1, window)
            if win is None:
                excluded[a["c"]] = excluded.get(a["c"], 0) + 1
                continue
            start = {p: float(np.mean(win[p][1])) for p in PROBES}
            end = {p: float(np.mean(win[p][3])) for p in PROBES}
            (ti, vi), (tv, vv) = ch["I"], ch["V"]
            inside = (ti >= s0) & (ti <= s1)
            cur = vi[inside]
            power = cur * np.interp(ti[inside], tv, vv) / 1000 if tv.size and cur.size else np.empty(0)
            rows.append({"file": r["file"], "day": a["d"], "class": a["c"], "amb": a["m"], "dur": s1 - s0, "dt": s1 - s0 - window, "k": k,
                         "dT": float(np.mean([end[p] - start[p] for p in PROBES])), "dT1": end["T1"] - start["T1"],
                         "packStart": float(np.mean(list(start.values()))),
                         "iRms": float(np.sqrt(np.mean(cur ** 2))) if cur.size else None, "pKw": float(np.mean(power)) if power.size else None,
                         "slow": bool(float(r["ev_rpm_dt_med_s"]) >= SLOW_DT) if pd.notna(r["ev_rpm_dt_med_s"]) else None})
    return rows, excluded


CACHE = {}


def estimate(rows, key="dT", ci=True):
    if not rows:
        return {"segments": 0}
    days = sorted({x["day"] for x in rows})
    di = np.array([days.index(x["day"]) for x in rows])
    D = len(days)
    dT = np.bincount(di, weights=[x[key] for x in rows], minlength=D)
    dt = np.bincount(di, weights=[x["dt"] for x in rows], minlength=D)
    sec = np.bincount(di, weights=[x["dur"] for x in rows], minlength=D)
    out = {"segments": len(rows), "drives": len({x["file"] for x in rows}), "days": D, "effectiveDays": float(sec.sum() ** 2 / np.sum(sec ** 2)),
           "seconds": float(sec.sum()), "sumChangeC": float(dT.sum()), "rateCPer10Min": float(dT.sum() / dt.sum() * 600)}
    out["displayFloorMet"] = bool(out["drives"] >= DISPLAY["drives"] and D >= DISPLAY["days"] and out["seconds"] >= DISPLAY["seconds"])
    if ci and D >= 2:
        M = boot_counts(D)
        boot = (M @ dT) / (M @ dt) * 600
        out["ci95"] = [float(x) for x in np.percentile(boot, [2.5, 97.5])]
        out["mde80"] = float(2.8 * np.std(boot, ddof=1))
        out["leaveOneDayOut"] = [float((dT.sum() - dT[i]) / (dt.sum() - dt[i]) * 600) for i in range(D)]
    return out


def run():
    gt = json.load(open(GATE, encoding="utf-8"))
    md5 = hashlib.md5(open(os.path.join(ROOT, "drive_master.csv"), "rb").read()).hexdigest()
    if gt["verdict"] != "PASS" or gt["specSha256"] != sha(SPEC) or gt["masterMd5"] != md5:
        raise SystemExit("gate not passed for this spec and master: STOP")
    rows, excluded = measure()
    cold = [x for x in rows if x["class"] == "cold"]
    primary = estimate(cold)
    t1 = estimate(cold, "dT1")
    floors = bool(primary["segments"] >= VERDICT["segments"] and primary["drives"] >= VERDICT["drives"]
                  and primary["effectiveDays"] >= VERDICT["effectiveDays"] and primary["seconds"] >= VERDICT["seconds"])
    lodo = primary.get("leaveOneDayOut", [])
    if not floors:
        verdict = "exploratory (verdict floors not met)"
    elif primary["ci95"][0] > 0 and t1["rateCPer10Min"] > 0 and min(lodo) > 0:
        verdict = "rose"
    elif primary["ci95"][1] < 0 and t1["rateCPer10Min"] < 0 and max(lodo) < 0:
        verdict = "fell"
    else:
        verdict = "not established"
    diff = {id(x): x["packStart"] - x["amb"] for x in cold}
    med = float(np.median(list(diff.values()))) if diff else None
    by_class = {}
    for c in ("cold", "shoulder", "warm"):
        x = [r for r in rows if r["class"] == c]
        if not x:
            continue
        by_class[c] = {"rate": estimate(x), "shareRise": float(np.mean([r["dT"] >= 0.25 for r in x])), "shareNoChange": float(np.mean([abs(r["dT"]) < 0.25 for r in x])),
                       "shareFall": float(np.mean([r["dT"] <= -0.25 for r in x])),
                       "medianCurrentRmsA": float(np.median([r["iRms"] for r in x if r["iRms"] is not None])),
                       "medianNetBatteryPowerKwAsLogged": float(np.median([r["pKw"] for r in x if r["pKw"] is not None])),
                       "firstSegmentOfDrive": estimate([r for r in x if r["k"] == 0]), "laterSegments": estimate([r for r in x if r["k"] > 0]),
                       "loggerFast": estimate([r for r in x if r["slow"] is False]), "loggerSlow": estimate([r for r in x if r["slow"] is True])}
    sens = {"probeT1": t1, "minDuration180s": estimate([r for r in cold if r["dur"] >= 180]), "minDuration300s": estimate([r for r in cold if r["dur"] >= 300])}
    for w in (10.0, 60.0):
        alt, ex = measure(window=w)
        sens[f"endWindow{int(w)}s"] = dict(estimate([r for r in alt if r["class"] == "cold"]), excludedCold=ex.get("cold", 0))
    sens["ambientAtOrBelow0C"] = estimate([r for r in cold if r["amb"] <= 0])
    sens["packMinusAmbientBelowMedian"] = estimate([r for r in cold if diff[id(r)] < med])
    sens["packMinusAmbientAtOrAboveMedian"] = estimate([r for r in cold if diff[id(r)] >= med])
    json.dump({"milestone": "M848", "spec": "analyses/M848_spec.md Rev 3", "specSha256": sha(SPEC), "masterMd5": md5, "scriptSha256": sha(os.path.abspath(__file__)),
               "gateSha256": sha(GATE), "ambientSource": "ambientTable rows: class c, time-weighted driver-recorded mean m", "excludedForProbeReadings": excluded,
               "endValueRule": "plain mean of the native probe readings in each end window", "verdictFloors": VERDICT, "verdictFloorsMet": floors, "verdict": verdict,
               "primaryCold": primary, "packMinusAmbientMedianC": med, "byClass": by_class, "coldSensitivities": sens}, open(OUT, "w", encoding="utf-8"), indent=1)
    print(json.dumps({"verdict": verdict, "floorsMet": floors, "primary": {k: v for k, v in primary.items() if k != "leaveOneDayOut"}, "T1": t1["rateCPer10Min"]}))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["geometry", "gate", "run"])
    {"geometry": geometry, "gate": gate, "run": run}[ap.parse_args().mode]()
