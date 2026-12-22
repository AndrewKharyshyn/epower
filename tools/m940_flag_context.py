#!/usr/bin/env python3
"""m940_flag_context.py (M940, spec analyses/M940_spec.md Rev 4): context analysis of the 14 flagged engine-coolant / oil readings of M939 (flag only; nothing is written to the corpus or the payload).
Questions: Q1 shape (descriptive) and rule-independent code count; Q2 co-occurrence with the out-of-range samples of other channels (circular-shift null, calendar-day descriptive interval);
Q3 specificity by month (header presence, cadence, flagged drives per testable drive); Q4 sensitivity of the statistics the readers consume. Writes analyses/M940_result.json.
Raw files are read only. Every open() passes encoding="utf-8"."""
import glob
import hashlib
import json
import math
import os
import re
import shutil
import sys
import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, ROOT)
import sample_bounds as SB

SEED = 42
DRAWS = 4000
MERGE_GAP_S = 10.0
WINDOW_S = 120.0
SENS_WINDOWS_S = (30.0, 60.0, 300.0)
SMOOTH_C, ISOLATED_C = 5.0, 20.0
SMOOTH_SHARE_FALSIFIER = 0.25
MIN_INFORMATIVE_FILES = 5
MIN_TESTABLE_MONTH = 10
CHANGE_C = 0.05
CHANNELS = ("T_eng_coolant", "T_oil")


# ---------------------------------------------------------------- pure functions (known-answer tested)
def merge_events(times, gap=MERGE_GAP_S):
    """Sorted sample times -> list of (start, end) intervals; samples closer than `gap` seconds form one event."""
    t = np.sort(np.asarray(times, dtype=float))
    out = []
    for x in t:
        if out and x - out[-1][1] < gap:
            out[-1][1] = float(x)
        else:
            out.append([float(x), float(x)])
    return [(a, b) for a, b in out]


def edge_distance(a, b, c, d):
    """Edge-to-edge distance between intervals [a, b] and [c, d] (0 if they overlap)."""
    return max(0.0, c - b, a - d)


def nearest(flag_iv, other_ivs):
    if not other_ivs:
        return math.inf
    return min(edge_distance(flag_iv[0], flag_iv[1], c, d) for c, d in other_ivs)


def shift_events(other_ivs, t0, t1, u):
    """Circular shift of event starts by u within [t0, t1]; the event length is kept."""
    span = t1 - t0
    out = []
    for c, d in other_ivs:
        s = t0 + ((c - t0 + u) % span)
        out.append((s, s + (d - c)))
    return out


def cooccurrence(files, windows=(WINDOW_S,) + SENS_WINDOWS_S, draws=DRAWS, seed=SEED):
    """files: list of dicts {flag_ivs, other_ivs, t0, t1}. Informative file = at least one other event. Statistic per window: share of flagged events of informative files within the window.
    Returns observed shares, null mean / 2.5 / 97.5 percentiles and the Monte Carlo p = (k + 1) / (N + 1) (one-sided: null >= observed)."""
    inf = [f for f in files if f["other_ivs"] and f["flag_ivs"] and f["t1"] > f["t0"]]
    n_flag = sum(len(f["flag_ivs"]) for f in inf)
    res = {"nInformativeFiles": len(inf), "nFlaggedEvents": n_flag, "windows": {}}
    if not inf or n_flag == 0:
        return res
    rng = np.random.default_rng(seed)
    obs = {w: sum(1 for f in inf for iv in f["flag_ivs"] if nearest(iv, f["other_ivs"]) <= w) / n_flag for w in windows}
    cnt = {w: [] for w in windows}
    for _ in range(draws):
        hits = {w: 0 for w in windows}
        for f in inf:
            u = rng.uniform(0.0, f["t1"] - f["t0"])
            sh = shift_events(f["other_ivs"], f["t0"], f["t1"], u)
            for iv in f["flag_ivs"]:
                d = nearest(iv, sh)
                for w in windows:
                    if d <= w:
                        hits[w] += 1
        for w in windows:
            cnt[w].append(hits[w] / n_flag)
    for w in windows:
        a = np.asarray(cnt[w])
        k = int((a >= obs[w] - 1e-12).sum())
        res["windows"][str(int(w))] = {"observedShare": round(obs[w], 4), "nullMean": round(float(a.mean()), 4), "null2p5": round(float(np.percentile(a, 2.5)), 4),
                                      "null97p5": round(float(np.percentile(a, 97.5)), 4), "mcP": round((k + 1) / (draws + 1), 5), "nullAtOrAboveObserved": k}
    return res


def clopper_pearson(k, n, alpha=0.05):
    from scipy.stats import beta
    if n == 0:
        return [None, None]
    lo = 0.0 if k == 0 else float(beta.ppf(alpha / 2, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(1 - alpha / 2, k + 1, n - k))
    return [round(lo, 4), round(hi, 4)]


def neighbour_steps(vals, i):
    """Absolute steps to the previous and next valid sample of the same sensor (None if absent) and the larger one."""
    p = abs(vals[i] - vals[i - 1]) if i > 0 else None
    n = abs(vals[i] - vals[i + 1]) if i + 1 < len(vals) else None
    ss = [x for x in (p, n) if x is not None]
    return p, n, (max(ss) if ss else 0.0)


def day_bootstrap_share(items, draws=DRAWS, seed=SEED):
    """items: list of (day, hit 0/1). Descriptive percentile interval of the share, resampling calendar days."""
    days = sorted({d for d, _ in items})
    by = {d: [h for dd, h in items if dd == d] for d in days}
    rng = np.random.default_rng(seed)
    out = []
    for _ in range(draws):
        pick = rng.choice(len(days), size=len(days), replace=True)
        hs = [h for j in pick for h in by[days[j]]]
        out.append(sum(hs) / len(hs))
    return [round(float(np.percentile(out, 2.5)), 4), round(float(np.percentile(out, 97.5)), 4)]


# ---------------------------------------------------------------- data access
def _same_run(vals, k, j):
    """True if sample j lies in the contiguous run of valid samples with the same value as sample k."""
    if vals[j] != vals[k]:
        return False
    lo, hi = min(j, k), max(j, k)
    return all(vals[i] == vals[k] for i in range(lo, hi + 1))


def digits(n):
    return re.sub(r"\D", "", os.path.basename(str(n)))[:14]


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def main():
    import compute_drive_summary_v6 as v6
    dm = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), low_memory=False)
    with open(os.path.join(ROOT, "data_health.json"), encoding="utf-8") as f:
        dh = json.load(f)
    flags = dh["sample_quarantine"]["implausibleContextFlags"]["flags"]
    assert len(flags) == 14, len(flags)
    with open(os.path.join(ROOT, "ambient_samples.json"), encoding="utf-8") as f:
        amb = {digits(k): v for k, v in json.load(f).items()}
    raw_dir = os.environ.get("XT_RAW_DIR") or os.path.join(ROOT, "raw")
    idx = {digits(p): p for p in glob.glob(os.path.join(raw_dir, "*.csv"))}
    flag_values = sorted({fl["value"] for fl in flags})
    codes = sorted(set(flag_values) | {-40.0})
    flag_files = {fl["file"] for fl in flags}
    chans = [c for c in SB.BOUNDS if c != "soc"]

    per_file, code_rows, month_rows = {}, [], {}
    located = {}
    for f in dm["file"].astype(str):
        path = idx.get(digits(f))
        if not path:
            continue
        df = pd.read_csv(path, low_memory=False)
        df = df.rename(columns={k: v for k, v in v6.COL_MAP.items() if k in df.columns})
        t = pd.to_datetime(df["time"], format="mixed", errors="coerce") if "time" in df.columns else None
        ts = ((t - pd.Timestamp("1900-01-01")).dt.total_seconds()).to_numpy() if t is not None else None
        d = digits(f)
        month = "%s-%s" % (d[:4], d[4:6])
        day = d[:8]
        amb_ok = bool([s for s in amb.get(d, {}).get("samples", []) if s.get("temperatureC") is not None])
        dt = np.diff(ts[np.isfinite(ts)]) if ts is not None and np.isfinite(ts).any() else np.array([])
        med_dt = float(np.median(dt[dt > 0])) if (dt > 0).any() else None
        t0 = float(np.nanmin(ts)) if ts is not None and np.isfinite(ts).any() else None
        t1 = float(np.nanmax(ts)) if t0 is not None else None
        info = {"file": f, "month": month, "day": day, "testable": amb_ok, "medDt": med_dt, "t0": t0, "t1": t1,
                "hasCol": {c: c in df.columns and bool(pd.to_numeric(df[c], errors="coerce").notna().any()) for c in CHANNELS},
                "events": {}, "eventsNA": {}}
        # other-channel events
        for c in chans:
            if c not in df.columns or ts is None:
                continue
            v = pd.to_numeric(df[c], errors="coerce").to_numpy(float)
            rs = SB.reasons(c, v)
            bad = np.where((rs != "") & np.isfinite(ts))[0]
            if len(bad):
                na = rs[bad] == SB.REASON_NA
                if (~na).any():
                    info["events"][c] = ts[bad[~na]].tolist()
                if na.any():
                    info["eventsNA"][c] = ts[bad[na]].tolist()
        # code samples and flag location per sensor
        for c in CHANNELS:
            if c not in df.columns:
                continue
            v = pd.to_numeric(df[c], errors="coerce").to_numpy(float)
            rs = SB.reasons(c, v)
            keep = np.where(np.isfinite(v) & (rs == ""))[0]
            vals = v[keep]
            tk = ts[keep] if ts is not None else np.full(len(keep), np.nan)
            info["n_" + c] = int(len(keep))
            for k in range(len(vals)):
                if vals[k] in codes:
                    p, n, jump = neighbour_steps(vals, k)
                    code_rows.append({"file": f, "month": month, "channel": c, "value": float(vals[k]), "jump": jump, "pos": k + 1})
            for fl in flags:
                if fl["file"] != f or fl["channel"] != c:
                    continue
                prev, nxt = fl["adjacentValues"]
                for k in range(len(vals)):
                    if vals[k] == fl["value"] and (None if k == 0 else float(vals[k - 1])) == prev and (None if k + 1 >= len(vals) else float(vals[k + 1])) == nxt:
                        located.setdefault((f, c, fl["value"], prev, nxt), []).append({"pos": k + 1, "t": float(tk[k]), "of": int(len(vals)), "row": int(keep[k]), "runRows": [int(keep[j]) for j in range(len(vals)) if _same_run(vals, k, j)]})
            if f in flag_files:
                info.setdefault("series", {})[c] = {"vals": vals.tolist(), "t": [float(x) for x in tk]}
        per_file[f] = info
    # --- locate the flags: each exactly once
    flag_rows = []
    for fl in flags:
        key = (fl["file"], fl["channel"], fl["value"], fl["adjacentValues"][0], fl["adjacentValues"][1])
        loc = located.get(key, [])
        if len(loc) != 1:
            raise SystemExit("flag not located exactly once: %r -> %d" % (key, len(loc)))
        flag_rows.append({**fl, **loc[0], "impliedRawByte": fl["value"] + 40.0})
    # ---- Q1
    flag_keys = {(r["file"], r["channel"], r["pos"]) for r in flag_rows}
    cd = pd.DataFrame(code_rows)
    cd["isFlag"] = [(r.file, r.channel, r.pos) in flag_keys for r in cd.itertuples()]
    rest = cd[~cd["isFlag"]]
    smooth = rest[rest["jump"] <= SMOOTH_C]
    isolated = rest[rest["jump"] > ISOLATED_C]
    winter = rest["month"].str[5:7].isin(["11", "12", "01", "02", "03"])
    by_code = {}
    for (ch, val), g in cd.groupby(["channel", "value"]):
        r2 = g[~g["isFlag"]]
        by_code["%s %g" % (ch, val)] = {"nTotal": int(len(g)), "nFlagged": int(g["isFlag"].sum()), "nOther": int(len(r2)), "nSmooth": int((r2["jump"] <= SMOOTH_C).sum()),
                                        "nIsolated": int((r2["jump"] > ISOLATED_C).sum()), "months": sorted(set(r2["month"]))[:12]}
    smooth_share = float(len(smooth) / len(rest)) if len(rest) else 0.0
    q1 = {"flaggedValues": flag_values, "impliedRawBytesAssumingAminus40": [v + 40 for v in flag_values], "repeatedRawByte": {str(int(k)): int(n) for k, n in pd.Series([r["impliedRawByte"] for r in flag_rows]).value_counts().items()},
          "candidateCodes": codes, "nCodeSamplesAllDrives": int(len(cd)), "nOutsideFlags": int(len(rest)), "nSmoothOutsideFlags": int(len(smooth)), "nIsolatedOutsideFlags": int(len(isolated)),
          "smoothShareOutsideFlags": round(smooth_share, 4), "smoothInWinterMonths": int(((rest["jump"] <= SMOOTH_C) & winter).sum()), "outsideFlagsInWinterMonths": int(winter.sum()),
          "byCode": by_code, "falsifierThreshold": SMOOTH_SHARE_FALSIFIER, "physicalReadingNotExcluded": bool(smooth_share >= SMOOTH_SHARE_FALSIFIER),
          "note": "descriptive only (the 14 values were seen before the spec); A-40 decoding is an unconfirmed assumption (owner 2026-12-22)"}
    # ---- Q2
    def build_files(include_na):
        out = []
        for f in sorted({r["file"] for r in flag_rows}):
            info = per_file[f]
            rows = [r for r in flag_rows if r["file"] == f]
            fl_iv = []
            for c in CHANNELS:
                ts_c = [r["t"] for r in rows if r["channel"] == c]
                fl_iv += merge_events(ts_c)
                # events of every channel other than the flagged one(s) in this file
            other_t = []
            flagged_channels = {r["channel"] for r in rows}
            for ch, tt in info["events"].items():
                if ch not in flagged_channels:
                    other_t += tt
            if include_na:
                for ch, tt in info["eventsNA"].items():
                    if ch not in flagged_channels:
                        other_t += tt
            out.append({"file": f, "flag_ivs": fl_iv, "other_ivs": merge_events(other_t), "t0": info["t0"], "t1": info["t1"], "day": info["day"]})
        return out
    files_p, files_na = build_files(False), build_files(True)
    q2 = cooccurrence(files_p)
    q2["perFile"] = [{"file": x["file"], "nFlaggedEvents": len(x["flag_ivs"]), "nOtherEvents": len(x["other_ivs"]),
                      "nearestOtherS": [None if nearest(iv, x["other_ivs"]) == math.inf else round(nearest(iv, x["other_ivs"]), 1) for iv in x["flag_ivs"]]} for x in files_p]
    q2["estimable"] = bool(q2["nInformativeFiles"] >= MIN_INFORMATIVE_FILES)
    q2["filesWithOtherEvent"] = int(sum(1 for x in files_p if x["other_ivs"]))
    q2["flaggedFiles"] = len(files_p)
    q2["sensitivityNotAvailableCodeIncluded"] = cooccurrence(files_na, windows=(WINDOW_S,))
    items = [(x["day"], 1 if nearest(iv, x["other_ivs"]) <= WINDOW_S else 0) for x in files_p if x["other_ivs"] for iv in x["flag_ivs"]]
    if items:
        q2["dayClusteredIntervalDescriptive"] = day_bootstrap_share(items)
        q2["nDays"] = len({d for d, _ in items})
    q2["primaryWindowS"] = WINDOW_S
    w = q2["windows"].get(str(int(WINDOW_S))) if q2.get("windows") else None
    q2["supported"] = bool(q2["estimable"] and w and w["observedShare"] > w["null97p5"] and w["mcP"] <= 0.025)
    # ---- Q3
    months = sorted({x["month"] for x in per_file.values()})
    flagged_drive_set = {r["file"] for r in flag_rows}
    q3 = []
    for m in months:
        fs = [x for x in per_file.values() if x["month"] == m]
        test = [x for x in fs if x["testable"]]
        fl_d = [x for x in test if x["file"] in flagged_drive_set]
        dd = [x["medDt"] for x in fs if x["medDt"]]
        q3.append({"month": m, "nDrives": len(fs), "nTestable": len(test), "nFlaggedDrives": len(fl_d),
                   "nDaysTestable": len({x["day"] for x in test}), "nDaysFlagged": len({x["day"] for x in fl_d}),
                   "hasT_eng_coolant": int(sum(x["hasCol"]["T_eng_coolant"] for x in fs)), "hasT_oil": int(sum(x["hasCol"]["T_oil"] for x in fs)),
                   "medianOfMedianDtS": round(float(np.median(dd)), 3) if dd else None, "shareDtAtLeast2s": round(float(np.mean([v >= 2.0 for v in dd])), 3) if dd else None,
                   "monthTestable": bool(len(test) >= MIN_TESTABLE_MONTH),
                   "flaggedDriveRate": round(len(fl_d) / len(test), 4) if test else None,
                   "flaggedDriveRateCI95ClopperPearson": clopper_pearson(len(fl_d), len(test)) if len(test) >= MIN_TESTABLE_MONTH else None,
                   "flaggedDayRateCI95ClopperPearson": clopper_pearson(len({x["day"] for x in fl_d}), len({x["day"] for x in test})) if len(test) >= MIN_TESTABLE_MONTH else None})
    # ---- Q4
    def stats(vals):
        a = np.asarray(vals, dtype=float)
        if not len(a):
            return None
        return {"n": int(len(a)), "min": float(a.min()), "first": float(a[0]), "mean_first3": float(a[:3].mean()), "mean": float(a.mean()), "max": float(a.max())}
    q4 = []
    for f in sorted(flag_files):
        for c in CHANNELS:
            rows = [r for r in flag_rows if r["file"] == f and r["channel"] == c]
            ser = per_file[f].get("series", {}).get(c)
            if not rows or not ser:
                continue
            vals = np.asarray(ser["vals"], dtype=float)
            drop = {r["pos"] - 1 for r in rows}
            wo = vals[[i for i in range(len(vals)) if i not in drop]]
            a, b = stats(vals), stats(wo)
            ch = {k: round(b[k] - a[k], 3) for k in a if k != "n" and b and abs(b[k] - a[k]) > CHANGE_C}
            q4.append({"file": f, "channel": c, "with": a, "without": b, "changedStatistics": ch, "flaggedPositions": sorted(r["pos"] for r in rows),
                       "inFirstThreeValid": [p for p in sorted(r["pos"] for r in rows) if p <= 3]})
    readers = [{"file": r["file"], "channels": [c for c in r["channels"] if c in CHANNELS], "importsSampleBounds": r["importsSampleBounds"]}
               for r in json.load(open(os.path.join(ROOT, "analyses", "M939_conditions.json"), encoding="utf-8"))["C2_readers"]["readers"] if set(r["channels"]) & set(CHANNELS)]
    max_changed = [x for x in q4 if "max" in x["changedStatistics"]]
    q4b = {"perDriveChannel": q4, "nDriveChannels": len(q4), "nWithAnyChangedStatistic": sum(1 for x in q4 if x["changedStatistics"]),
           "nMaxChanged": len(max_changed), "masterColumns": "T_eng_coolant_max and T_oil_max are maxima: unchanged unless the maximum changed (nMaxChanged)",
           "readersOfTheTwoChannels": readers, "limit": "reader code is not re-run with the 14 samples removed (spec Rev 4)"}
    # ---- Q4 (downstream carrier): raw_temp_pass.py (no shared table) writes raw_temperature_triplets.csv, which feeds cohort_arrays.py, tools/build_ambient_table.py, compute_seasonal.py and
    #      tools/extend_session_ledgers.py. Re-run raw_temp_pass.process_file on each flagged file as written and with the flagged samples set to missing (variant A) and with the whole equal-value run
    #      around each flag set to missing (variant B). A removed sample is replaced by the nearest valid sample within the bin tolerance, so a cell can keep its value or take a neighbour's.
    import tempfile
    import raw_temp_pass as RTP
    trip = pd.read_csv(os.path.join(ROOT, "raw_temperature_triplets.csv")).set_index("file")
    inv = {}
    for k_, v_ in v6.COL_MAP.items():
        inv.setdefault(v_, []).append(k_)
    OUT = {"T_oil": "oil", "T_eng_coolant": "coolant"}
    fields = ["oil_temp_start_c", "oil_temp_time_mean_c", "oil_temp_max_c", "engine_coolant_start_c", "engine_coolant_time_mean_c", "engine_coolant_max_c"] + \
             ["%s_wu_%ds" % (p_, b_) for p_ in ("oil", "cool") for b_ in RTP.WARMUP_BINS]
    rerun, tmpdir = [], tempfile.mkdtemp(prefix="m940_")
    for f in sorted(flag_files):
        path = idx[digits(f)]
        raw = pd.read_csv(path, low_memory=False)
        base_out = RTP.process_file(path)
        vari = {}
        for name, key in (("A", "row"), ("B", "runRows")):
            d2 = raw.copy()
            for r in [r for r in flag_rows if r["file"] == f]:
                col = [c_ for c_ in inv[r["channel"]] if c_ in d2.columns][0]
                rows_ = [r["row"]] if key == "row" else r["runRows"]
                d2.loc[rows_, col] = np.nan
            tp = os.path.join(tmpdir, name + "_" + os.path.basename(path))
            d2.to_csv(tp, index=False, lineterminator="\n")
            vari[name] = RTP.process_file(tp)
        row = trip.loc[f]
        entry = {"file": f, "baselineEqualsSidecar": all((pd.isna(row[k_]) and base_out.get(k_) is None) or (not pd.isna(row[k_]) and base_out.get(k_) is not None and abs(float(row[k_]) - float(base_out[k_])) < 1e-6) for k_ in fields if k_ in row.index),
                 "fields": {}}
        for k_ in fields:
            a, b, c2 = base_out.get(k_), vari["A"].get(k_), vari["B"].get(k_)
            if a != b or a != c2:
                entry["fields"][k_] = {"sidecar": a, "withoutFlaggedSamples": b, "withoutWholeEqualValueRun": c2}
        rerun.append(entry)
    # pooled effect on the displayed means: replace the changed cells and recompute the corpus means to the 2 decimals of cohort_arrays
    pooled = {}
    for k_ in fields:
        col = trip[k_].astype(float).copy()
        a_col, b_col = col.copy(), col.copy()
        changed = False
        for e in rerun:
            if k_ in e["fields"]:
                changed = True
                va, vb = e["fields"][k_]["withoutFlaggedSamples"], e["fields"][k_]["withoutWholeEqualValueRun"]
                a_col[e["file"]] = np.nan if va is None else va
                b_col[e["file"]] = np.nan if vb is None else vb
        if changed:
            pooled[k_] = {"meanSidecar": round(float(col.mean()), 2), "meanWithoutFlaggedSamples": round(float(a_col.mean()), 2), "meanWithoutWholeRun": round(float(b_col.mean()), 2),
                          "nSidecar": int(col.notna().sum()), "nWithoutFlaggedSamples": int(a_col.notna().sum()), "nWithoutWholeRun": int(b_col.notna().sum()),
                          "minSidecar": round(float(col.min()), 2), "minWithoutFlaggedSamples": round(float(a_col.min()), 2), "minWithoutWholeRun": round(float(b_col.min()), 2)}
    q4b["rawTempPassRerun"] = {"method": "raw_temp_pass.process_file on each flagged file as written, with the flagged samples set to missing (A) and with the whole equal-value run around each flag set to missing (B)",
                               "baselineReproducesSidecar": bool(all(e["baselineEqualsSidecar"] for e in rerun)), "perDrive": rerun, "pooledMeans2dp": pooled,
                               "cellsEqualFlaggedValueInSidecar": [{"file": str(fn), "column": c_, "value": float(trip.loc[fn, c_])} for c_ in trip.columns if re.match(r"^(oil|cool)_wu_\d+s$", c_)
                                                                    for fn in trip.index if np.isfinite(trip.loc[fn, c_]) and str(fn) in flag_files and trip.loc[fn, c_] in set(flag_values)],
                               "consumers": ["cohort_arrays.py (WarmupCurve cohort means to 2 decimals)", "tools/build_ambient_table.py (per-drive ow / cw)", "compute_seasonal.py (oil and coolant start and time means)",
                                             "tools/extend_session_ledgers.py (start values, 30 s medians)"],
                               "open": "whether the dashboard draws the cohort_arrays means (the JSX warm-up chart also reads S.warmupCurve) is not checked here",
                               "note": "the readings are inside the range of the shared table (-40..200) and of raw_temp_pass (-40..160 oil, -40..130 coolant): routing raw_temp_pass through the table would not remove them"}
    shutil.rmtree(tmpdir, ignore_errors=True)
    # ---- classification
    smooth_flag = q1["physicalReadingNotExcluded"]
    if smooth_flag:
        cls = "physical reading not excluded, flag-only"
    elif q2["supported"]:
        cls = "artefact-consistent, flag-only"
    else:
        cls = "unexplained, flag-only"
    escalate = bool(q4b["nMaxChanged"] or q4b["rawTempPassRerun"]["pooledMeans2dp"])
    out = {"milestone": "M940", "spec": "analyses/M940_spec.md", "specGitBlobSha1": os.popen("git hash-object analyses/M940_spec.md").read().strip(),
           "driveMasterMd5": hashlib.md5(open(os.path.join(ROOT, "drive_master.csv"), "rb").read()).hexdigest(), "boundsTableSha256": SB.table_sha256(),
           "scriptSha256": sha256_file(os.path.abspath(__file__)), "ambientSamplesSha256": sha256_file(os.path.join(ROOT, "ambient_samples.json")),
           "dataHealthSha256": sha256_file(os.path.join(ROOT, "data_health.json")), "nDrives": len(per_file), "nFlagged": len(flag_rows), "nFlaggedDrives": len(flag_files),
           "nFlaggedDays": len({per_file[f]["day"] for f in flag_files}), "seed": SEED, "draws": DRAWS,
           "flags": [{k: r[k] for k in ("file", "channel", "value", "impliedRawByte", "pos", "of", "driveAmbientMeanC", "belowAmbientC", "adjacentValues")} for r in flag_rows],
           "Q1": q1, "Q2": q2, "Q3": q3, "Q4": q4b, "classification": cls, "escalateToDirector": escalate,
           "wording": "flagged, kept in range, not quarantined; the A-40 decoding is an unconfirmed assumption; not cleared for the article"}
    with open(os.path.join(ROOT, "analyses", "M940_result.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1, ensure_ascii=False, default=lambda o: o.item() if hasattr(o, "item") else str(o))
    print(json.dumps({"classification": cls, "Q2": {k: q2[k] for k in ("nInformativeFiles", "filesWithOtherEvent", "estimable", "supported")}, "Q1smoothShare": q1["smoothShareOutsideFlags"],
                      "Q4changed": q4b["nWithAnyChangedStatistic"], "escalate": escalate}))


if __name__ == "__main__":
    main()
