#!/usr/bin/env python3
"""M981 (analyses/M981_spec.md Rev 1, item 3): calculated engine load in the engine-on seconds of the 80-120 km/h band -> S.highSpeedEngineLoad.
Population: drives with deficit_80_120_valid true and a logged calculated load. Seconds: speed 80 to 120 km/h, engine on by the one rule (tools/engine_on_rule.py), pack discharging (Id > 0) or charging (Id < 0);
native current samples with the master's own frame, alignment tolerances and step cap (compute_drive_summary_v6.py). raw/ = sha256-verified originals (M366).
Mean: time-weighted over the pooled seconds. Interval: percentile bootstrap over calendar days (seed 42, 4000 draws); differenceOfMeans resamples both arms by the same days. p50 and p95 from 0.5-point bins, no interval.
steadyDischargeCurrent: time-weighted median pack current and power of the steady part (the M41 split of the master: |dv/dt| < 0.5 km/h/s and Id <= 30 A); it replaces a typed range that did not reproduce.
Self-check: discharge seconds and steady seconds must give the master columns deficit_80_120_s and steer_s_80_120 for every drive, otherwise it stops.
The stage also rewrites the two payload texts that quote the block (compute_summary_arrays.py holds the wording); no number is typed.
Usage: python tools/high_speed_engine_load.py --check|--splice"""
import copy, datetime, hashlib, json, os, sys
from concurrent.futures import ProcessPoolExecutor
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools")]
import numpy as np
import pandas as pd
from engine_on_rule import engine_on
KEY, ARR, MASTER = "highSpeedEngineLoad", os.path.join(ROOT, "summary_arrays.json"), os.path.join(ROOT, "drive_master.csv")
RECORD = "Deepest 80-120 km/h engine-on discharge share"
BAND, SEED, DRAWS, STEP = (80, 120), 42, 4000, 0.5
EDGES = np.arange(0, 100 + STEP, STEP)
ARMS = ("discharge", "charge")
DEFINITION = {
    "population": "drives with at least 120 s in the 80-120 km/h band (deficit_80_120_valid) and a logged calculated engine load",
    "seconds": "speed 80 to 120 km/h, engine on (rpm > 400), pack discharging (Id > 0) or charging (Id < 0)",
    "timeBase": "native current samples; step cap 5 s; nearest alignment within 3 s (voltage within 1.5 s)",
    "mean": "time-weighted over the pooled seconds",
    "interval": "percentile bootstrap over calendar days, seed 42, 4000 draws",
    "differenceOfMeans": "discharge minus charge; both arms are resampled by the same days",
    "percentiles": "p50 and p95 from 0.5-point bins (centre of the bin), no interval",
    "steadyDischargeCurrent": "discharge seconds with speed changing by less than 0.5 km/h per second and current of 30 A or less; time-weighted median and quartiles, interval of the median by calendar day",
    "load": "app-reported calculated engine load; generator output and reserve are not logged"}


def from_bytes(b):
    """one raw CSV -> per arm: seconds, seconds with a load reading, load-weighted seconds, histogram of the load; None if the drive cannot be evaluated"""
    import compute_drive_summary_v6 as D
    df, t = D._prep_bytes(b)
    cur, vol = D._series(df, t, "I"), D._series(df, t, "V", lo=200, hi=450)
    eng, load, spd = D._series(df, t, "eng_rpm", lo=0), D._series(df, t, "eng_load_calc", lo=0, hi=100), D._series(df, t, "speed", lo=0, hi=260)
    if spd is None or len(spd) < 20:
        obd = D._series(df, t, "speed_obd", lo=0, hi=260)
        spd = spd if obd is None else obd
    if any(x is None for x in (cur, vol, eng, spd)):
        return None
    e = D._asof(cur.copy(), vol, "V", D.V_ALIGN_TOL).dropna(subset=["V"])
    e = D._asof(e, eng, "rpm", D.ENG_ALIGN_TOL)
    e = D._asof(e, spd, "speed", D.ENG_ALIGN_TOL)
    e = D._asof(e, load, "load", D.ENG_ALIGN_TOL)
    if len(e) < 2:
        return None
    dt = e["t"].diff().dt.total_seconds().clip(0, D.DT_CAP_S).fillna(0).to_numpy()
    on = engine_on(e["rpm"].to_numpy(float)) & e["speed"].between(*BAND).to_numpy()
    dis, ld = -e["v"].to_numpy(float), e["load"].to_numpy(float)
    r = {}
    for k, m in (("discharge", on & (dis > 0)), ("charge", on & (dis < 0))):
        v = m & np.isfinite(ld)
        r[k] = {"s": float(dt[m].sum()), "sLoad": float(dt[v].sum()), "loadS": float((dt[v] * ld[v]).sum()), "hist": np.histogram(ld[v], bins=EDGES, weights=dt[v])[0].tolist()}
    a = spd.copy()                                                      # acceleration as in compute_drive_summary_v6._m41_decompose
    step = a["t"].diff().dt.total_seconds()
    a["v"] = a["v"].diff() / step
    a = a[step.between(0.05, D.DT_CAP_S)]
    a = a[a["v"].abs() < 15]
    acc = D._asof(e[["t"]].copy(), a, "acc", D.ENG_ALIGN_TOL)["acc"].abs().to_numpy(float) if len(a) else np.full(len(e), np.nan)
    st = on & (dis > 0) & ~((acc >= D.BLEND_ACC_THRESH) | (dis > D.BLEND_I_THRESH_A))
    r["steady"] = {"s": float(dt[st].sum()), "a": dis[st].tolist(), "kw": (dis[st] * e["V"].to_numpy(float)[st] / 1000).tolist(), "w": dt[st].tolist()}
    return r


def one(f):
    import ah_throughput as AH
    b = AH.raw_loader()(f)
    if b is None:
        raise LookupError("no raw file for " + f)
    return from_bytes(b)


def quantile(h, p):
    c = np.cumsum(h)
    return float(EDGES[int(np.searchsorted(c, p * c[-1]))] + STEP / 2)


def steady_current(rows):
    """time-weighted median and quartiles of the steady discharge current; day bootstrap of the median"""
    g = [(d, r["steady"]) for d, r in rows if r["steady"]["s"] > 0]
    names, day = np.unique(np.repeat([d for d, _ in g], [len(x["w"]) for _, x in g]), return_inverse=True)
    w = np.concatenate([x["w"] for _, x in g])
    out = {}
    draws = np.random.default_rng(SEED).integers(0, len(names), (DRAWS, len(names)))
    for k, nd in (("a", 1), ("kw", 2)):
        v = np.concatenate([x[k] for _, x in g])
        o = np.argsort(v, kind="stable")
        q = lambda ww, p: float(v[o][np.searchsorted(np.cumsum(ww), p * ww.sum())])
        bs = [q(w[o] * np.bincount(x, minlength=len(names))[day[o]], .5) for x in draws]
        out[{"a": "medianA", "kw": "medianKw"}[k]] = {"est": round(q(w[o], .5), nd), "ci95": [round(float(x), nd) for x in np.percentile(bs, [2.5, 97.5])], "iqr": [round(q(w[o], p), nd) for p in (.25, .75)]}
    return dict(out, hours=round(float(w.sum() / 3600), 2), nDrives=len(g), nDays=len(names))


def summarise(rows):
    """rows: [(day, from_bytes result)] -> the block without provenance"""
    out = {}
    tot = {k: sum(r[k]["s"] for _, r in rows) for k in ARMS}
    for k in ARMS:
        g = [(d, r[k]) for d, r in rows if r[k]["sLoad"] > 0]
        days = pd.DataFrame([(d, x["loadS"], x["sLoad"]) for d, x in g], columns=["d", "w", "s"]).groupby("d").sum().to_numpy()
        bs = days[np.random.default_rng(SEED).integers(0, len(days), (DRAWS, len(days)))].sum(1)
        h = np.sum([x["hist"] for _, x in g], axis=0)
        out[k] = {"meanPct": round(float(days[:, 0].sum() / days[:, 1].sum()), 2), "ci95": [round(float(x), 2) for x in np.percentile(bs[:, 0] / bs[:, 1], [2.5, 97.5])],
                  "p50Pct": quantile(h, .5), "p95Pct": quantile(h, .95), "hours": round(float(days[:, 1].sum() / 3600), 2), "nDrives": len(g), "nDays": len(days)}
    g = [(d, *(r[k][q] for k in ARMS for q in ("loadS", "sLoad"))) for d, r in rows if all(r[k]["sLoad"] > 0 for k in ARMS)]
    days = pd.DataFrame(g).groupby(0).sum().to_numpy()
    bs = days[np.random.default_rng(SEED).integers(0, len(days), (DRAWS, len(days)))].sum(1)
    dif = lambda x: x[..., 0] / x[..., 1] - x[..., 2] / x[..., 3]
    out["differenceOfMeans"] = {"est": round(float(dif(days.sum(0))), 2), "ci95": [round(float(x), 2) for x in np.percentile(dif(bs), [2.5, 97.5])], "nDrives": len(g), "nDays": len(days)}
    out["steadyDischargeCurrent"] = steady_current(rows)
    out["loadCoverage"] = {k: round(sum(r[k]["sLoad"] for _, r in rows) / tot[k], 4) for k in ARMS}
    return out


def compute():
    dm = pd.read_csv(MASTER, low_memory=False, encoding="utf-8")
    d = dm[dm["deficit_80_120_valid"].astype(str).str.lower().isin(["true", "1", "1.0"])]
    with ProcessPoolExecutor(int(os.environ.get("XT_WORKERS", "4"))) as ex:
        res = list(ex.map(one, d["file"], chunksize=4))
    lost = [f for f, r in zip(d["file"], res) if r is None]
    if lost:
        sys.exit("STOP: %d drives with a valid band share could not be read: %s" % (len(lost), lost[:5]))
    off = [f for f, r, x, y in zip(d["file"], res, d["deficit_80_120_s"], d["steer_s_80_120"]) if abs(r["discharge"]["s"] - x) > 0.051 or abs(r["steady"]["s"] - y) > 0.11]
    if off:
        sys.exit("STOP: the discharge or steady seconds do not reproduce the master for %d drives: %s" % (len(off), off[:5]))
    block = summarise([(str(x), r) for x, r in zip(d["date"], res)])
    with open(MASTER, "rb") as f:
        md5 = hashlib.md5(f.read()).hexdigest()
    with open(os.path.abspath(__file__), "rb") as f:
        sha = hashlib.sha256(f.read().replace(b"\r\n", b"\n")).hexdigest()
    return dict(block, nDrivesValid=int(len(d)), definition=DEFINITION, masterMd5=md5, scriptSha256=sha)


def apply(A, block):
    """write the block and the two texts that quote it; returns the set of changed top-level keys"""
    import compute_summary_arrays as C
    if not C.hs_load_ci_includes_zero(block):
        sys.exit("STOP: the interval of the difference of the means does not include 0; the displayed wording needs a decision")
    B = copy.deepcopy(A)
    B[KEY] = block
    B["riskDischargeShare"]["detail"] = C._risk_discharge_detail(B["meta"], B["meta"]["totalDrives"], block)
    row = next(r for r in B["records"] if r["metric"] == RECORD)
    row["note"] = C.refresh_record_load_clause(row["note"], block)
    now = datetime.datetime.now(datetime.timezone.utc).isoformat()
    changed = {k for k in (KEY, "riskDischargeShare", "records") if A.get(k) != B[k]}
    for k in changed:
        st = B["_artifactStamps"].get(k) or copy.deepcopy(B["_artifactStamps"]["riskDischargeShare"])
        st.update(corpusHash=block["masterMd5"], generatedAt=now, computedAt=now, includedInReleaseAt=now)
        if k == KEY:
            st.update(computationStatus="computed", upstreamHashes={"driveMasterMd5": block["masterMd5"], "scriptSha256": block["scriptSha256"]},
                      computationStatusNote="M981: computed by tools/high_speed_engine_load.py from the raw bytes; not M299-reproducible.")
            for x in ("reissuedFrom", "reissueNote", "carriedForward"):
                st.pop(x, None)
        B["_artifactStamps"][k] = st
    return B, changed


def main():
    if not {"--check", "--splice"} & set(sys.argv):
        sys.exit("usage: python tools/high_speed_engine_load.py --check|--splice")
    block = compute()
    with open(ARR, encoding="utf-8") as f:
        text = f.read()
    A = json.loads(text)
    B, changed = apply(A, block)
    print(json.dumps({KEY: {k: v for k, v in block.items() if k != "definition"}, "changedKeys": sorted(changed)}, ensure_ascii=False))
    if "--splice" in sys.argv:
        if changed:
            with open(ARR, "w", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(B, ensure_ascii=False, indent=1) + ("\n" if text.endswith("\n") else ""))
            print("wrote " + ", ".join(sorted(changed)))
    elif changed:
        sys.exit(1)


if __name__ == "__main__":
    main()
