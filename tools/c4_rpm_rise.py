#!/usr/bin/env python3
"""M862 (analyses/M862_spec.md Rev 2, N-12 C4): engine rpm rise at engine starts in high-demand accelerations (descriptive, resolution-bounded).
Derived from app-logged rpm (asynchronously polled; native samples = the non-missing rows of the un-forward-filled rpm column). Onset of record = the released
engineStartRate detector (tools/engine_start_rate.py: 1 Hz grid, ffill 15 s, NaN off, rpm above the engine_on_rule constant, run >= 2 s).
Modes:
  --extract OUT.csv   one row per onset event of every clean drive (reproduction gate first: the full-corpus count must equal engineStartRate.primary.all.nStarts)
  --analyze EVENTS.csv OUT.json   matching, day bootstrap, sign test, sensitivities, ladder, coverage count for companion (b) (no battery-power number)
  --run OUT.json      both
No manufacturer figure is compared; nothing here is a rate limit or an instantaneous slope."""
import io, hashlib, json, os, sys, time
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
from engine_on_rule import ONSET_RPM

SEED, NBOOT = 42, 4000
SPEC = os.path.join(ROOT, "analyses", "M862_spec.md")
GATE_STARTS = 9042                      # engineStartRate.primary.all.nStarts (stored), re-read from the payload at run time
PRE_MAX_S, POST_LO, POST_HI = 2.0, 3.0, 4.0
KEYON_S = 60.0
ACC_THR, ACC_WIN, SPEED_MIN = 1.0, 3.0, 5.0
SOC_CALIPER, SPEED_BIN = 2.0, 10.0
RES_GATE_S = 1.5
MIN_DRIVES, MIN_DAYS, MIN_DAYS_CI = 10, 5, 7
PLATEAU_BIN, PLATEAU_MIN_S = 250, 3.0


def dedupe_native(tn_ms, rn):
    """spec RC2: rows with missing rpm dropped upstream; per equal time (whole milliseconds) the LAST row in file order is kept; then a stable sort by time.
    tn_ms: integer milliseconds in FILE order. Returns (seconds as float, rpm), ascending."""
    d = pd.DataFrame({"t": np.asarray(tn_ms, dtype="int64"), "r": np.asarray(rn, float)})
    d = d.drop_duplicates("t", keep="last").sort_values("t", kind="stable")
    return d["t"].values / 1000.0, d["r"].values


wrap_flag = {}


def native_from_text(raw_bytes, t0_tod_ms):
    """spec Rev 4 section 11.3, written from the text only: raw `time` column parsed as HH:MM:SS.fff time of day; +86400 s accumulated whenever the time of day is lower than the previous row's;
    minus the frame T0 time of day; rows with a finite rpm and a valid time; per equal whole millisecond the LAST row in file order; stable sort by time. Returns (seconds, rpm)."""
    import compute_summary_arrays as C
    hdr = next(k for k, v in C.RAW_MAP.items() if v == "eng_rpm")
    try:
        d = pd.read_csv(io.BytesIO(raw_bytes), usecols=["time", hdr], encoding="utf-8")
    except Exception:
        return None, None
    tod = pd.to_datetime(d["time"], format="%H:%M:%S.%f", errors="coerce")
    ok = tod.notna()
    sec = (tod.dt.hour * 3600 + tod.dt.minute * 60 + tod.dt.second + tod.dt.microsecond / 1e6).values
    ms = np.round(sec * 1000.0).astype("int64")
    v = ms[ok.values]
    wrap = np.concatenate([[0], np.cumsum(np.diff(v) < 0)]) * 86400000
    full = np.full(len(ms), -1, dtype="int64")
    full[ok.values] = v + wrap
    wrap_flag["w"] = bool(len(v) and wrap.max() > 0)
    rp = pd.to_numeric(d[hdr], errors="coerce").values
    keep = ok.values & np.isfinite(rp)
    tn_ms = full[keep] - t0_tod_ms
    return dedupe_native(tn_ms, rp[keep].astype(float))


def native_event(t, rpm, g, thr=ONSET_RPM):
    """spec RC1-RC3. t: native sample times (seconds, ascending, unique), rpm: finite values, g: the grid onset second on the native clock.
    NATIVE ONSET = the first native sample with rpm > thr and time in [g, g + 1) (inclusive lower bound). All window comparisons are inclusive."""
    cand = np.flatnonzero((t >= g) & (t < g + 1.0) & (rpm > thr))
    if len(cand) == 0:
        return {"drop": "noNativeOnset"}
    i_on = int(cand[0])
    t0 = t[i_on]
    j = i_on - 1
    if j < 0:
        return {"drop": "noPreSample"}
    pre_ok_native = bool(t0 - t[j] <= PRE_MAX_S)                       # age measured from the NATIVE onset sample (spec 9.3)
    pre_ok_grid = bool(g - t[j] <= PRE_MAX_S)                          # registered sensitivity: age from the grid onset second
    pre_over = bool(rpm[j] > thr)                                      # RC1: the PRE sample itself above the constant is counted
    k = int(np.searchsorted(t, t0 + POST_LO, side="left"))
    if k >= len(t) or t[k] > t0 + POST_HI:
        return {"drop": "noPostSample", "preOkNative": pre_ok_native, "preOkGrid": pre_ok_grid, "preOverThr": pre_over}
    r1 = (rpm[k] - rpm[j]) / (t[k] - t[j])
    last = int(np.searchsorted(t, t0 + 5.0, side="right")) - 1
    steps = [((rpm[i + 1] - rpm[i]) / (t[i + 1] - t[i]), t[i + 1] - t[i]) for i in range(j, max(last, j))] if last > j else []
    r2, r2dt = (max(steps, key=lambda s: s[0]) if steps else (np.nan, np.nan))
    # RC3: first plateau: runs of consecutive native samples in one bin floor(rpm / 250 + 0.5); the search stops before the first later sample with rpm <= thr
    stop = len(rpm)
    low = np.flatnonzero(rpm[i_on + 1:] <= thr)
    if len(low):
        stop = i_on + 1 + int(low[0])
    bins = np.floor(rpm[i_on:stop] / PLATEAU_BIN + 0.5).astype(int)
    tt = t[i_on:stop]
    a_ = 0
    first = None
    for b_ in range(1, len(bins) + 1):
        if b_ == len(bins) or bins[b_] != bins[a_]:
            if tt[b_ - 1] - tt[a_] >= PLATEAU_MIN_S:
                first = (a_ + i_on, int(bins[a_]) * PLATEAU_BIN)
                break
            a_ = b_
    if first is None:
        plateau_bin, resolved = np.nan, False                          # no plateau: unresolved, stays in the denominator
    else:
        plateau_bin = float(first[1])
        resolved = bool(first[0] - j >= 2)                             # at least one native sample strictly between the PRE sample and the first plateau sample
    return {"drop": (None if pre_ok_native else "noPreSample"), "preOkNative": pre_ok_native, "preOkGrid": pre_ok_grid, "preOverThr": pre_over, "tOnset": float(t0), "rpmPre": float(rpm[j]),
            "rpmPost": float(rpm[k]), "dtElapsed": float(t[k] - t[j]), "dRpm": float(rpm[k] - rpm[j]), "R1": float(r1), "R2": float(r2), "R2step": float(r2dt), "plateauBin": plateau_bin, "resolved": resolved}


def accel_features(speed, i_on):
    """speed: 1 Hz grid (km/h, may hold NaN). Central difference over 2 s in m/s^2. Returns the max acceleration in the windows used by the demand definitions."""
    v = np.asarray(speed, float) / 3.6
    a = np.full(len(v), np.nan)
    a[1:-1] = (v[2:] - v[:-2]) / 2.0
    out = {}
    for w in (2, 3, 5):
        lo, hi = max(0, i_on - w), min(len(a), i_on + w + 1)
        out[f"accMax{w}"] = float(np.nanmax(a[lo:hi])) if np.isfinite(a[lo:hi]).any() else np.nan
    lo, hi = max(0, i_on - 3), min(len(a), i_on + 1)
    out["accPre3"] = float(np.nanmax(a[lo:hi])) if np.isfinite(a[lo:hi]).any() else np.nan
    return out


def extract(out_csv, inputs_csv=None):
    import compute_summary_arrays as C
    import drive_raw_cache as drc
    from drive_raw_cache import fast_time as _ft
    import engine_start_rate as ES
    import start_hazard as SH
    A = json.load(open(os.path.join(ROOT, "summary_arrays.json"), encoding="utf-8"))
    stored = int(A["engineStartRate"]["primary"]["all"]["nStarts"])
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    reg = pd.read_csv("seasonal_drive_master.csv", usecols=["file", "thermal_regime"]); cls = dict(zip(reg.file, reg.thermal_regime))
    cad = pd.read_csv("cadence_regime.csv"); cadm = {r.file: r.regime for r in cad.itertuples()}
    bad = C._canonical_bad(dm)
    sha_by, cache = SH.load_rev_mask()
    fl = drc.make_frame_loader()
    rows, drops, gate_starts, drive_info = [], {}, 0, []
    inp = []
    import ah_throughput as AH
    raw_loader = AH.raw_loader()
    clk = {"drives": 0, "equal": 0, "midnightWrap": 0}
    for i_row, r in dm.iterrows():
        fn, km = r["file"], r["distance_km"]
        if bool(bad.iloc[i_row]):
            continue
        df = fl(fn)
        if df is None:
            continue
        d2, _ = C._apply_speed_priority(df)
        d2 = d2.rename(columns={k: v for k, v in C.RAW_MAP.items() if k in d2.columns})
        if "time" not in d2 or "eng_rpm" not in d2:
            continue
        ts = _ft(d2["time"], mixed=True)
        hz = ES.build_hz(df)
        if hz is None or "eng_rpm" not in hz.columns:
            continue
        s_idx, seg, _lc = ES.onsets(hz)
        gate_cls = C._cond_class(r["drive_type"])
        if km and km > 0 and gate_cls:
            gate_starts += int(len(s_idx))
        # native rpm samples (non-missing rows of the un-forward-filled column) and the 1 Hz auxiliaries
        rp = pd.to_numeric(d2["eng_rpm"], errors="coerce")
        m = rp.notna() & ts.notna()
        tn_ms = np.round((ts[m] - hz.index[0]).dt.total_seconds().values * 1000.0).astype("int64")    # file order, whole milliseconds
        tn, rn = dedupe_native(tn_ms, rp[m].values.astype(float))
        if inputs_csv:
            tt, rt = native_from_text(raw_loader(fn), int(round((hz.index[0] - hz.index[0].normalize()).total_seconds() * 1000)))
            clk["drives"] += 1
            clk["equal"] += int(tt is not None and len(tt) == len(tn) and bool(np.array_equal(np.round(tt * 1000), np.round(tn * 1000))) and bool(np.array_equal(rt, rn)))
            clk["midnightWrap"] += int(bool(wrap_flag.get("w")))
        ivals = []
        for j0 in s_idx:                                                    # RC4: intervals with both samples in [g - 5, g + 5] s, pooled over the drive's starts
            w = tn[(tn >= j0 - 5.0) & (tn <= j0 + 5.0)]
            if len(w) > 1:
                ivals.extend(np.diff(w).tolist())
        med_int = float(np.median(ivals)) if ivals else np.nan
        g = pd.DataFrame({"t": ts, "speed": pd.to_numeric(d2["speed"], errors="coerce") if "speed" in d2 else np.nan,
                          "soc": pd.to_numeric(d2["soc"], errors="coerce") if "soc" in d2 else np.nan,
                          "boost": pd.to_numeric(d2["boost"], errors="coerce") if "boost" in d2 else np.nan}).dropna(subset=["t"]).set_index("t")
        g1 = g.resample("1s").mean().ffill(limit=15).reindex(hz.index).ffill(limit=15)
        sp1 = g1["speed"].values
        sha = sha_by(fn); rev = None
        if sha and sha in cache:
            rec = json.load(open(cache[sha], encoding="utf-8")); rev = [(e["tStart"], e["tStart"] + e["duration"]) for e in (rec.get("episodes") or [])]
        tc = hz["T_coolant"].values if "T_coolant" in hz.columns else np.full(len(hz), np.nan)
        load = hz["eng_load_calc"].values if "eng_load_calc" in hz.columns else np.full(len(hz), np.nan)
        s300, _seg3, _lc3 = ES.onsets(hz, 300)
        todo = [(int(j), int(ONSET_RPM)) for j in s_idx] + [(int(j), 300) for j in s300]
        for j, thr_row in todo:
            ev = native_event(tn, rn, float(j), thr=thr_row)
            if ev["drop"]:
                drops[ev["drop"]] = drops.get(ev["drop"], 0) + 1
            mot = bool(np.isfinite(np.nanmean(load[j:j + 3])) and np.nanmean(load[j:j + 3]) < ES.MOTORED_LOAD) if np.isfinite(load[j:j + 3]).any() else False
            in_rev = bool(rev and any(int(a) <= j <= int(b) for a, b in rev))
            lo, hi = int(j), min(len(g1), int(j) + 6)
            boost_cov = float(np.isfinite(g1["boost"].values[lo:hi]).mean()) if hi > lo else 0.0
            row = {"thr": thr_row, "file": fn, "day": str(r["date"])[:10], "gridOnsetS": int(j), "keyOnS": float(j),
                   "drop": ev["drop"], "medRpmIntervalS": med_int, "cadence": cadm.get(fn, "unknown"), "thermal": cls.get(fn, "unknown"), "motored": mot, "inReverse": in_rev,
                   "speed": float(sp1[j]) if j < len(sp1) else np.nan, "soc": float(g1["soc"].values[j]) if j < len(g1) else np.nan, "coolant": float(tc[j]) if j < len(tc) else np.nan,
                   "boostCov5s": boost_cov, **accel_features(sp1, int(j))}
            row.update({k: v for k, v in ev.items() if k != "drop"})
            rows.append(row)
            sp = {("speedKmh_%+d" % k): (float(sp1[j + k]) if 0 <= j + k < len(sp1) else np.nan) for k in range(-6, 7)}      # spec Rev 4 (section 11): inputs of record for the blind audit; no native rpm, no estimate
            inp.append({"thr": thr_row, "file": fn, "day": row["day"], "gridOnsetS": int(j), "frameT0TodMs": int(round((hz.index[0] - hz.index[0].normalize()).total_seconds() * 1000)),
                        "gateEligible": bool(km and km > 0 and gate_cls), "cadence": row["cadence"], "thermal": row["thermal"], "motoredProxy": mot, "inReverseMask": in_rev,
                        "soc": row["soc"], "coolant": row["coolant"], **sp})
        drive_info.append({"file": fn, "medRpmIntervalS": med_int})
    ev = pd.DataFrame(rows)
    gate = {"stored": stored, "reproduced": int(gate_starts), "passed": bool(gate_starts == stored)}
    meta = {"clockCheck": clk, "gate": gate, "dropCounts": drops, "nEvents": int(len(ev)), "nDrives": int(len(drive_info))}
    ev.to_csv(out_csv, index=False, encoding="utf-8", lineterminator="\n")
    if inputs_csv:
        pd.DataFrame(inp).to_csv(inputs_csv, index=False, encoding="utf-8", lineterminator="\n")
    json.dump(meta, open(out_csv + ".meta.json", "w", encoding="utf-8", newline="\n"), indent=1)
    print(json.dumps(meta))
    if not gate["passed"]:
        raise SystemExit(f"STOP: reproduction gate failed ({gate_starts} against {stored})")
    return ev


# ------------------------------------------------------------------ analysis
def _filters(ev, include_motored=False, thr=None, pre_grid=False):
    """C4 filters after the gate, each count reported."""
    ev = ev[ev["thr"] == (int(ONSET_RPM) if thr is None else thr)]
    counts = {"events": int(len(ev))}
    if pre_grid:
        e = ev[(ev["drop"].isna() | (ev["drop"] == "noPreSample")) & (ev["preOkGrid"] == True)]
    else:
        e = ev[ev["drop"].isna()]
    counts["afterNativeDrops"] = int(len(e))
    e = e[e["keyOnS"] >= KEYON_S]; counts["afterKeyOn60s"] = int(len(e))
    e = e[~e["inReverse"]]; counts["afterReverseMask"] = int(len(e))
    e = e[e["medRpmIntervalS"] <= RES_GATE_S]; counts["afterResolutionGate"] = int(len(e))
    if not include_motored:
        e = e[~e["motored"]]; counts["afterMotoredExcluded"] = int(len(e))
    e = e[np.isfinite(e["speed"]) & np.isfinite(e["soc"])]; counts["withSpeedAndSoc"] = int(len(e))
    e = e[np.isfinite(e["coolant"]) & (e["thermal"] != "unknown")]; counts["eligibleAfterCovariates"] = int(len(e))        # RC5: missing coolant or pack-temperature class = ineligible, counted
    return e.reset_index(drop=True), counts


def _flag(e, thr=ACC_THR, win=3, pre_only=False):
    col = "accPre3" if pre_only else f"accMax{win}"
    return ((e[col] >= thr) & (e["speed"] >= SPEED_MIN)).values


def _cool(v):
    return "unknown" if not np.isfinite(v) else ("<60" if v < 60 else ">=60")


def match(e, hi_mask, same_day_only=False, speed_caliper=False):
    """greedy in chronological order of the high-demand events; nearest unused comparison event, same-day candidates first; calipers fixed in the spec."""
    e = e.copy()
    e["tAbs"] = pd.to_datetime(e["day"]).astype("int64") // 10**9 + e["gridOnsetS"]
    e["sbin"] = np.floor(e["speed"] / SPEED_BIN)
    e["cool"] = e["coolant"].map(_cool)
    H = e[hi_mask].sort_values(["day", "file", "gridOnsetS"])        # RC5: order key (master date, file name, offset)
    Cc = e[~hi_mask]
    used, pairs = set(), []
    for _, h in H.iterrows():
        sp = ((Cc["speed"] - h["speed"]).abs() <= SPEED_BIN) if speed_caliper else (Cc["sbin"] == h["sbin"])
        cand = Cc[(Cc["cadence"] == h["cadence"]) & sp & ((Cc["soc"] - h["soc"]).abs() <= SOC_CALIPER) & (Cc["thermal"] == h["thermal"]) & (Cc["cool"] == h["cool"]) & (~Cc.index.isin(used))]
        if len(cand) == 0:
            continue
        same = cand[cand["day"] == h["day"]]
        if same_day_only:
            pool = same
        else:
            pool = same if len(same) else cand
        if len(pool) == 0:
            continue
        pool = pool.assign(_dt=(pool["tAbs"] - h["tAbs"]).abs()).sort_values(["_dt", "file", "gridOnsetS"])      # spec 9.6: ties by file name then offset
        pick = pool.index[0]
        used.add(pick)
        pairs.append((h.name, pick))
    return pairs, int(hi_mask.sum()), len(pairs)


def _pair_table(e, pairs, metric="R1"):
    rows = []
    for hi, ci in pairs:
        h, c = e.loc[hi], e.loc[ci]
        rows.append({"day": h["day"], "file": h["file"], "diff": float(h[metric] - c[metric]), "rH": float(h[metric]), "rC": float(c[metric]),
                     "plH": h["plateauBin"], "plC": c["plateauBin"], "resH": bool(h["resolved"]), "resC": bool(c["resolved"]), "fileC": c["file"]})
    return pd.DataFrame(rows)


def day_bootstrap_median(p, col="diff", nb=NBOOT, seed=SEED):
    days = p["day"].unique()
    if len(days) < MIN_DAYS_CI:
        return None
    groups = {d: p[p["day"] == d][col].values for d in days}
    rng = np.random.default_rng(seed)
    out = np.empty(nb)
    for b in range(nb):
        pick = rng.integers(0, len(days), len(days))
        out[b] = np.median(np.concatenate([groups[days[i]] for i in pick]))
    return [float(np.percentile(out, 2.5)), float(np.percentile(out, 97.5))]


def sign_test(p, col="diff"):
    from scipy.stats import binomtest
    dm = p.groupby("day")[col].median()
    pos, neg = int((dm > 0).sum()), int((dm < 0).sum())
    if pos + neg == 0:
        return {"pos": pos, "neg": neg, "p": 1.0, "days": int(len(dm))}
    return {"pos": pos, "neg": neg, "p": float(binomtest(pos, pos + neg, 0.5).pvalue), "days": int(len(dm))}


def summarise(e, thr=ACC_THR, win=3, pre_only=False, same_day_only=False, label="primary", speed_caliper=False):
    hi = _flag(e, thr, win, pre_only)
    pairs, nH, nP = match(e, pd.Series(hi, index=e.index), same_day_only, speed_caliper)
    out = {"label": label, "nHighDemand": nH, "nPairs": nP, "unmatchedShare": float(1 - nP / nH) if nH else None}
    if nP == 0:
        return {**out, "status": "not estimable: no matched pairs"}
    p = _pair_table(e, pairs)
    drives_h, drives_c = p["file"].nunique(), p["fileC"].nunique()
    days = p["day"].nunique()
    out.update({"nDrivesH": int(drives_h), "nDrivesC": int(drives_c), "nDays": int(days)})
    if not (drives_h >= MIN_DRIVES and drives_c >= MIN_DRIVES and days >= MIN_DAYS):
        return {**out, "status": "not estimable: fewer than 10 drives on 5 days per arm"}
    med = float(np.median(p["diff"]))
    ci = day_bootstrap_median(p)
    st = sign_test(p)
    res_share = float(np.mean(np.concatenate([p["resH"].values, p["resC"].values])))
    same_bin = p[(p["plH"] == p["plC"]) & p["plH"].notna()]
    out.update({"status": "estimated", "medianPairDiffR1": med, "ci95": ci, "signTest": st, "resolvedShare": res_share,
                "distributionHigh": {f"p{q}": float(np.percentile(p["rH"], q)) for q in (10, 25, 50, 75, 90)}, "distributionComparison": {f"p{q}": float(np.percentile(p["rC"], q)) for q in (10, 25, 50, 75, 90)},
                "plateauConditioned": {"nPairs": int(len(same_bin)), "medianPairDiffR1": float(np.median(same_bin["diff"])) if len(same_bin) else None,
                                       "ci95": day_bootstrap_median(same_bin) if len(same_bin) else None}})
    return out


def raw_contrast(e, thr=ACC_THR, win=3):
    hi = _flag(e, thr, win)
    a, b = e[hi], e[~hi]
    if len(a) == 0 or len(b) == 0:
        return None
    return {"nHigh": int(len(a)), "nOther": int(len(b)), "medianHigh": float(a["R1"].median()), "medianOther": float(b["R1"].median()), "difference": float(a["R1"].median() - b["R1"].median())}


def ladder(primary, sens, raw):
    if primary.get("status") != "estimated":
        return {"verdict": "not estimable", "parts": {}}
    est = {k: v for k, v in sens.items() if v.get("status") == "estimated"}
    sign = np.sign(primary["medianPairDiffR1"])
    same = sum(1 for v in est.values() if np.sign(v["medianPairDiffR1"]) == sign and sign != 0)
    ci = primary["ci95"]
    ci_ex = ci is not None and (ci[0] > 0 or ci[1] < 0)
    st = primary["signTest"]
    st_ex = st["p"] < 0.05 and ((st["pos"] > st["neg"]) == (sign > 0))
    parts = {"resolvedShare": primary["resolvedShare"], "intervalExcludesZero": bool(ci_ex), "signTestExcludesZero": bool(st_ex), "sensitivitiesSameSign": int(same), "sensitivitiesEstimated": len(est),
             "rawUnmatched": raw}
    if primary["resolvedShare"] < 0.5:
        v = "not resolved"
    elif not ci_ex:
        v = "difference not established"
    elif ci_ex != st_ex or len(est) < 6 or same < 6:
        v = "mixed"
    else:
        v = "observed (descriptive)"
    return {"verdict": v, "parts": parts}


def analyze(events_csv, out_json):
    ev = pd.read_csv(events_csv, encoding="utf-8")
    meta = json.load(open(events_csv + ".meta.json", encoding="utf-8"))
    res = {"spec": "analyses/M862_spec.md", "specSha256": hashlib.sha256(open(SPEC, "rb").read()).hexdigest(), "scriptSha256": hashlib.sha256(open(__file__, "rb").read()).hexdigest(),
           "masterMd5": hashlib.md5(open(os.path.join(ROOT, "drive_master.csv"), "rb").read()).hexdigest(), "reproductionGate": meta["gate"], "dropCounts": meta["dropCounts"], "onsetRpm": int(ONSET_RPM)}
    if not meta["gate"]["passed"]:
        res["status"] = "reproduction gate FAILED: no rate is read"
        json.dump(res, open(out_json, "w", encoding="utf-8", newline="\n"), indent=1); return res
    e_all, counts = _filters(ev)
    res["filterCounts"] = counts
    strata = {}
    for cad in ("fast", "slow"):
        e = e_all[e_all["cadence"] == cad].reset_index(drop=True)
        strata[cad] = summarise(e, label=f"{cad}-polled, gate-passing")
        strata[cad]["rawContrast"] = raw_contrast(e)
    res["strata"] = strata
    primary = strata["fast"]
    ef = e_all[e_all["cadence"] == "fast"].reset_index(drop=True)
    sens = {"acc0.7": summarise(ef, thr=0.7, label="acceleration threshold 0.7"), "acc1.5": summarise(ef, thr=1.5, label="acceleration threshold 1.5"),
            "win2": summarise(ef, win=2, label="window +-2 s"), "win5": summarise(ef, win=5, label="window +-5 s"),
            "sameDayOnly": summarise(ef, same_day_only=True, label="same-day-only pairs"), "preOnsetWindow": summarise(ef, pre_only=True, label="pre-onset window [-3, 0] s")}
    # onset threshold 300 rpm sensitivity and the pedal/target-torque demand definition need the extractor at another threshold / channel: reported as not run when the columns are absent
    e300, c300 = _filters(ev, thr=300)
    sens["onset300"] = summarise(e300[e300["cadence"] == "fast"].reset_index(drop=True), label="onset threshold 300 rpm (the M701 basis)")
    sens["onset300"]["filterCounts"] = c300
    sens["pedalDemand"] = {"label": "pedal or target-torque demand definition", "status": "not run: no demand-channel threshold was registered in the spec and pedal exists only from mid-August (recorded deviation; 7 of the 8 counted sensitivities are estimable)"}
    sens_extra = {"speedCaliper10": summarise(ef, speed_caliper=True, label="speed caliper +-10 km/h instead of the 10 km/h bin")}
    eg, cg = _filters(ev, pre_grid=True)
    sens_extra["preAgeFromGridSecond"] = summarise(eg[eg["cadence"] == "fast"].reset_index(drop=True), label="PRE age measured from the grid onset second")
    sens_extra["preAgeFromGridSecond"]["filterCounts"] = cg
    res["sensitivitiesRegisteredNotCounted"] = sens_extra
    res["sensitivities"] = sens
    res["thermalStrata"] = {c: summarise(ef[ef["thermal"] == c].reset_index(drop=True), label=f"{c} class") for c in ("cold", "shoulder", "warm")}
    e_m, _ = _filters(ev, include_motored=True)
    res["motoredIncluded"] = summarise(e_m[e_m["cadence"] == "fast"].reset_index(drop=True), label="motored-proxy onsets included")
    res["ladder"] = ladder(primary, sens, strata["fast"].get("rawContrast"))
    pc = primary.get("plateauConditioned") or {}
    ci_p, ci_c = primary.get("ci95"), pc.get("ci95")
    sep = not (ci_p and (ci_p[0] > 0 or ci_p[1] < 0) and ci_c is not None and not (ci_c[0] > 0 or ci_c[1] < 0))
    res["plateauReading"] = ("separable from the first-plateau level (the plateau-conditioned interval excludes zero or the primary does not)" if sep else
                             "the difference is not separable from the first-plateau level (never a rate): the primary interval excludes zero while the plateau-conditioned interval includes zero")
    hi = _flag(ef)
    sub = ef[hi]
    res["boostCoverageForCompanionB"] = {"eventsHighDemand": int(len(sub)), "withBoost": int((sub["boostCov5s"] > 0.9).sum()), "drivesWithBoost": int(sub[sub["boostCov5s"] > 0.9]["file"].nunique()),
                                         "daysWithBoost": int(sub[sub["boostCov5s"] > 0.9]["day"].nunique()), "floor": "10 drives on 5 days",
                                         "note": "count only; no battery-power number is computed; companion (b) needs its own spec if the floor is met; relation: bufferImpulse integrates excess discharge at the same restart events, handoffSequence orders the events"}
    res["status"] = "descriptive, derived from app-logged rpm, resolution-bounded"
    json.dump(res, open(out_json, "w", encoding="utf-8", newline="\n"), indent=1, default=float)
    return res


if __name__ == "__main__":
    a = sys.argv[1:]
    if "--extract" in a:
        extract(a[a.index("--extract") + 1], a[a.index("--inputs") + 1] if "--inputs" in a else None)
    elif "--analyze" in a:
        i = a.index("--analyze"); r = analyze(a[i + 1], a[i + 2]); print(r.get("status"), r.get("ladder", {}).get("verdict"))
    elif "--run" in a:
        out = a[a.index("--run") + 1]
        ev = os.path.splitext(out)[0] + "_events.csv"
        extract(ev); r = analyze(ev, out); print(r.get("status"), r.get("ladder", {}).get("verdict"))
    else:
        print(__doc__)
