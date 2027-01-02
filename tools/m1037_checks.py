#!/usr/bin/env python3
"""M1037 (analyses/M1037_spec.md): engine starts per supported engine-off hour, and the atmospheric-pressure check of the resistance and cell-spread trends.

python tools/m1037_checks.py            # writes analyses/M1037_result.json
python tools/m1037_checks.py --splice   # also splices the additive blocks startsPerOffHour and calendarConfoundingCheck (+ stamps)"""
import copy, datetime, hashlib, io, json, os, sys

import numpy as np
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import compute_drive_summary_v6 as V6
import compute_summary_arrays as C
import degradation_trends as DT
import drive_raw_cache as drc
import engine_start_rate as ESR
import fuel_analytics as fa
import regime_reader as RR
from engine_on_rule import ONSET_RPM

PRESSURE = "Атмосферний тиск (абсолютний) (kPa)"
P_LO, P_HI, MAX_AGE_S, MIN_SHARE = 80.0, 110.0, 2.0, 0.8
OUT = os.path.join(ROOT, "analyses", "M1037_result.json")
ARR = os.path.join(ROOT, "summary_arrays.json")


def off_seconds(ts, rv, grid_s, thr=ONSET_RPM, max_age=MAX_AGE_S):
    """Boolean per grid second: a raw rpm sample at most max_age old at the END of the second, that sample and every sample inside the second at or below thr."""
    hi = np.searchsorted(ts, grid_s + 1.0, side="left")
    lo = np.searchsorted(ts, grid_s, side="left")
    above = np.concatenate([[0], np.cumsum(rv > thr)])
    have = hi > 0
    last = np.clip(hi - 1, 0, None)
    if not len(ts):
        return np.zeros(len(grid_s), bool)
    return have & (above[hi] - above[lo] == 0) & (grid_s + 1.0 - ts[last] <= max_age) & (rv[last] <= thr)


def starts_rows(dm, cohort):
    load = drc.make_frame_loader()
    bad = C._canonical_bad(dm)
    rows = []
    for i, r in dm.iterrows():
        fn, km, cls = r["file"], r["distance_km"], C._cond_class(r["drive_type"])
        if bad.iloc[i] or not (km and km > 0 and cls):
            continue
        df = load(fn)
        if df is None:
            continue
        hz = ESR.build_hz(df)
        if hz is None or "eng_rpm" not in hz.columns or not ESR.has_rpm(df):
            continue
        s_idx = ESR.onsets(hz)[0]
        ts, rv = ESR.raw_rpm(df)
        grid = hz.index.to_numpy("datetime64[ns]").astype("int64") / 1e9
        off = off_seconds(ts, rv, grid)
        er = hz["eng_rpm"].to_numpy(float)
        filled = np.isfinite(er) & (er <= ONSET_RPM)
        prev = [int(j) - 1 for j in s_idx if j > 0]
        rows.append({"file": fn, "day": str(fn)[:10].replace("_", "-") if "-" in str(fn)[:5] else f"{str(fn)[:4]}-{str(fn)[4:6]}-{str(fn)[6:8]}", "cohort": cohort.get(fn, "unknown"),
                     "cadence": RR.regime_of(r.get("I_sample_period_s")) or "unknown", "nOnsets": int(len(s_idx)), "n": int(sum(off[j] for j in prev)), "h": float(off.sum()) / 3600.0,
                     "nFilled": int(sum(filled[j] for j in prev)), "hFilled": float(filled.sum()) / 3600.0})
    return pd.DataFrame(rows)


def rate(sub, n="n", h="h"):
    if not len(sub):
        return None
    r = fa.ratio_ci(sub.assign(_n=sub[n].astype(float), _h=sub[h]), "_n", "_h", 1.0)
    days = int(sub.day.nunique())
    r["support"] = fa.support(days)
    if days < fa.MIN_DAYS_LOWCLUSTER:
        r["ci95"] = None
    r.update(nStarts=int(sub[n].sum()), offHours=round(float(sub[h].sum()), 1), nOnsetsAll=int(sub.nOnsets.sum()), shareOnsetsKept=round(float(sub[n].sum()) / max(float(sub.nOnsets.sum()), 1.0), 4))
    return r


def starts_block(dm):
    reg = pd.read_csv(os.path.join(ROOT, "seasonal_drive_master.csv"), low_memory=False)
    d = starts_rows(dm, dict(zip(reg.file, reg.thermal_regime)))
    groups = {"all": d, **{c: d[d.cohort == c] for c in ("warm", "shoulder", "cold")}}
    return {"primary": {k: rate(v) for k, v in groups.items()}, "byCadence": {k: rate(v) for k, v in d.groupby("cadence")},
            "sensitivityFilled": {k: rate(v, "nFilled", "hFilled") for k, v in groups.items()}, "nDrives": int(len(d)), "rpmThreshold": int(ONSET_RPM), "maxSampleAgeS": MAX_AGE_S}


def pressure_by_drive(files, load):
    out = {}
    for fn in files:
        df = pd.read_csv(io.BytesIO(load(fn)), usecols=lambda c: c == PRESSURE, low_memory=False)
        v = pd.to_numeric(df[PRESSURE], errors="coerce") if PRESSURE in df else pd.Series([], dtype=float)
        v = v[(v >= P_LO) & (v <= P_HI)]
        out[fn] = (float(v.mean()), int(len(v))) if len(v) else (np.nan, 0)
    return out


def block(slope, lo, hi, n, days):
    return {"slope": round(float(slope), 4), "ci95": [round(float(lo), 4), round(float(hi), 4)], "includesZero": bool(lo <= 0 <= hi),
            "absSlopeOverHalfWidth": round(abs(float(slope)) / ((float(hi) - float(lo)) / 2.0), 3), "n": int(n), "nDays": int(days)}


def resistance_block(dm, press, load, published):
    keep = ~dm["ens_outlier_v2"].fillna(False).astype(bool)
    rcol, icol = "vreg_R_pack_mohm", "vreg_I_p95_A"
    cc = dm[keep].dropna(subset=[rcol, "T_pack_mean_avg", icol, "date"])
    dens = V6._i_channel_sampling_density(cc["file"].tolist(), load)
    eff = np.array([dens[f][0] for f in cc["file"]], float)
    cov = np.array([dens[f][1] for f in cc["file"]], float)
    ok = np.isfinite(eff) & np.isfinite(cov)
    cc, eff, cov = cc[ok].reset_index(drop=True), eff[ok], cov[ok]

    def fit(mask, y):
        c = cc[mask]
        dt = pd.to_datetime(c["date"].astype(str))
        t = ((dt - dt.min()).dt.days / 30.44).values
        X = np.column_stack([np.ones(len(c)), t, c["T_pack_mean_avg"].values, c[icol].values, eff[mask], cov[mask]])
        b = np.linalg.lstsq(X, y, rcond=None)[0]
        boot = V6._ols_day_boot(X, y, dt.dt.date.values, t, V6.N_BOOT)
        lo, hi = np.percentile(boot, [2.5, 97.5])
        return block(b[1], lo, hi, len(c), dt.dt.date.nunique())

    full = fit(np.ones(len(cc), bool), cc[rcol].values)
    if abs(round(full["slope"], 3) - published["slopeMohmPerMoTctrl"]) > 1e-9 or [round(v, 3) for v in full["ci95"]] != published["ci95MohmPerMo"] or len(cc) != published["nClean"]:
        raise SystemExit("STOP: the published resistance trend is not reproduced: %s vs %s %s n %s" % (full, published["slopeMohmPerMoTctrl"], published["ci95MohmPerMo"], published["nClean"]))
    p = np.array([press.get(f, (np.nan, 0))[0] for f in cc["file"]], float)
    have = np.isfinite(p)
    if have.sum() < MIN_SHARE * len(cc):
        return {"status": "not available", "nWithPressure": int(have.sum()), "nPublished": int(len(cc))}
    return {"status": "computed", "controlUnit": "kPa/month", "trendUnit": "mOhm/month", "nPublished": int(len(cc)), "control": fit(have, p[have]), "trendSameDrives": fit(have, cc[rcol].values[have]),
            "medianSamplesPerDrive": float(np.median([press[f][1] for f in cc["file"][have]]))}


def spread_block(dm, press, published):
    d = DT._prep(dm, "cell_spread_loaded_p95_mv", "T_pack_mean_avg", "peak_I_discharge")
    full = DT._cluster_ols(d, covars=("T", "I"))
    ref = published["clusterRobustOLS"]
    if full["slope"] != ref["slope"] or full["ci95"] != ref["ci95"] or full["nObs"] != ref["nObs"]:
        raise SystemExit("STOP: the published cell-spread trend is not reproduced: %s vs %s" % (full, ref))
    p = d["file"].map(lambda f: press.get(f, (np.nan, 0))[0])
    have = p.notna()
    if have.sum() < MIN_SHARE * len(d):
        return {"status": "not available", "nWithPressure": int(have.sum()), "nPublished": int(len(d))}
    same = d[have]
    out = {}
    for key, y in (("control", p[have]), ("trendSameDrives", same["y"])):
        r = DT._cluster_ols(same.assign(y=y.values), covars=("T", "I"))
        out[key] = block(r["slope"], r["ci95"][0], r["ci95"][1], r["nObs"], r["nDays"])
    return {"status": "computed", "controlUnit": "kPa/month", "trendUnit": "mV/month", "nPublished": int(len(d)), "medianSamplesPerDrive": float(np.median([press[f][1] for f in same["file"]])), **out}


def run():
    from ah_throughput import raw_loader
    dm = pd.read_csv(os.path.join(ROOT, "drive_master.csv"), low_memory=False)
    with open(ARR, encoding="utf-8") as fh:
        A = json.load(fh)
    load = raw_loader()
    press = pressure_by_drive(dm["file"].tolist(), load)
    with open(os.path.join(ROOT, "drive_master.csv"), "rb") as fh:
        md5 = hashlib.md5(fh.read()).hexdigest()
    return {"spec": "analyses/M1037_spec.md", "startsPerOffHour": starts_block(dm),
            "calendarConfoundingCheck": {"outcome": "per-drive mean of the logged absolute atmospheric pressure", "resistance": resistance_block(dm, press, load, A["powerFade"]),
                                         "cellSpread": spread_block(dm, press, A["degradationTrends"]["cellSpread"])},
            "provenance": {"masterMd5": md5}}


def splice(res):
    with open(ARR, encoding="utf-8") as fh:
        A = json.load(fh)
    old = copy.deepcopy(A)
    keys = ("startsPerOffHour", "calendarConfoundingCheck")
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    for k in keys:
        A[k] = res[k]
        st = copy.deepcopy(A["_artifactStamps"]["engineStartRate"])
        st.update(corpusHash=res["provenance"]["masterMd5"], generatedAt=now, computedAt=now, includedInReleaseAt=now, computationStatus="computed",
                  computationStatusNote="M1037: computed by tools/m1037_checks.py (analyses/M1037_spec.md)")
        A["_artifactStamps"][k] = st
    changed = [k for k in A if k != "_artifactStamps" and json.dumps(A[k], sort_keys=True) != json.dumps(old.get(k), sort_keys=True)]
    assert set(changed) <= set(keys), changed
    with open(ARR, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(A, fh, ensure_ascii=False, indent=1)
    print("spliced", changed)


def main(argv):
    res = run()
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(res, fh, indent=1, default=float)
        fh.write("\n")
    print(json.dumps(res, default=float))
    if "--splice" in argv:
        splice(json.loads(json.dumps(res, default=float)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
