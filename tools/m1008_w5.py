#!/usr/bin/env python3
"""M1008 (spec analyses/M1008_spec.md Rev 2): coverage selectivity ranges and the decimation resolution bracket table.
Writes S.coverageBounds and S.decimationTable (additive). No released figure changes; nothing is imputed or corrected.
Usage: python tools/m1008_w5.py [--splice]; without --splice writes analyses/M1008_result.json only."""
import copy, datetime, hashlib, json, os, sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import throughput_frame as TF  # noqa: E402  (M999: gross energy on the active throughput integration rule)

ARR = os.path.join(ROOT, "summary_arrays.json")
NB, SEED = 4000, 42
M_ASSUMED = (0.10, 0.15, 0.20)          # assumed weights of driving outside the logs, not measured shares (M776 D3 bars an OBD+cloud percentage)
MIN_DRIVES, MIN_DAYS = 30, 10
CLASSES = ("warm", "shoulder", "cold")
U2_KEYS = (("below30", "speed below 30 km/h"), ("30to80", "speed 30 to 80 km/h"), ("above80", "speed above 80 km/h"),
           ("length_t1", "shortest third of trips"), ("length_t2", "middle third"), ("length_t3", "longest third"),
           ("weekend", "weekend"), ("night", "night"))
BRACKETS = (  # (payload key, path under strata.fast, metric, unit, audit note)
    ("bufferImpulse", ("cells", "eventsPer100km"), "Buffer impulse events per 100 km", "", ""),
    ("rampLatency", ("cells", "zeroLatencyPct"), "Ramp latency: share of zero-latency events", "%", "the median latency itself thins to zero and is not shown"),
    ("powerDuration", ("byW", "5", "discharge", "cells", "p95"), "Discharge power held for 5 s, 95th percentile", "kW", ""),
    ("powerPeakTemperature", ("cells", "S1_medianPeakChargeKw"), "Median peak charge power", "kW", ""),
    ("socHysteresisV2", ("leaves", "startRatePct"), "Engine START rate per exposure", "%", "audited on raw starts only"),
    ("socEpisodes", ("leaves", "pair|eligible"), "Eligible consecutive-drive pairs", "", "audit differed by one pair"),
)
NOT_SHOWN = ("generator and traction reconstruction", "warm-up curve", "short-trip warm-up", "carry-over between drives", "fuel states",
             "fuel warm-up", "heat-soak gap sensitivity", "engine state-machine rule", "exposure vector", "heat-soak carry-over",
             "heat-soak change", "state-of-charge ceiling view", "state-of-charge hysteresis")


def overall(m, r_obs, r_u):
    return (1.0 - m) * r_obs + m * r_u


def class_cells(d, cuts):
    """length bin x thermal class cells meeting the support floor; returns {name: boolean mask}."""
    lb = np.where(d.km <= cuts[0], "short", np.where(d.km <= cuts[1], "middle", "long"))
    out = {}
    for b in ("short", "middle", "long"):
        for c in CLASSES:
            k = (lb == b) & (d.cohort.values == c)
            if k.sum() >= MIN_DRIVES and d.day[k].nunique() >= MIN_DAYS:
                out[f"{b} trips, {c}"] = k
    return out


def ranges(d, cuts, scale=100.0):
    """d: columns day, km, num, cohort. Ratio of totals overall and under three assumptions about the unlogged driving."""
    cells = class_cells(d, cuts)
    if not cells:
        return None
    rate = {n: float(d.num[k].sum() / d.km[k].sum() * scale) for n, k in cells.items()}
    lo, hi = min(rate, key=rate.get), max(rate, key=rate.get)     # fixed on the point estimate, kept in the bootstrap
    masks = {"lowest": cells[lo], "highest": cells[hi], "short": (d.km <= cuts[0]).values}
    days = np.array(sorted(d.day.unique()))
    idx = pd.Categorical(d.day, categories=days).codes

    def sums(k):
        return (np.bincount(idx[k], weights=d.num.values[k], minlength=len(days)),
                np.bincount(idx[k], weights=d.km.values[k], minlength=len(days)))
    allk = np.ones(len(d), bool)
    draws = np.random.default_rng(SEED).integers(0, len(days), (NB, len(days)))

    def boot(k):
        n, q = sums(k)
        return n[draws].sum(1) / np.where(q[draws].sum(1) == 0, np.nan, q[draws].sum(1)) * scale
    b_obs = boot(allk)
    r_obs = float(d.num.sum() / d.km.sum() * scale)
    scen = []
    for name, label in (("lowest", f"like the lowest class ({lo})"), ("short", "like logged short trips"),
                        ("highest", f"like the highest class ({hi})")):
        k = masks[name]
        r_u = float(d.num[k].sum() / d.km[k].sum() * scale)
        b_u = boot(k)
        by_m = []
        for m in M_ASSUMED:
            v = overall(m, b_obs, b_u)
            v = v[np.isfinite(v)]
            by_m.append({"m": m, "est": round(overall(m, r_obs, r_u), 3),
                         "ci95": [round(float(np.percentile(v, 2.5)), 3), round(float(np.percentile(v, 97.5)), 3)]})
        scen.append({"id": name, "label": label, "rateUnlogged": round(r_u, 3), "nDrives": int(k.sum()), "byM": by_m})
    g = d.assign(month=d.day.str[:7]).groupby("month")
    monthly = [float(x.num.sum() / x.km.sum() * scale) for _, x in g if x.day.nunique() >= MIN_DAYS]
    wide = [s["byM"][-1]["est"] for s in scen]
    spread = round(max(monthly) - min(monthly), 3) if monthly else None
    return {"observed": round(r_obs, 3), "nDrives": int(len(d)), "nDays": int(len(days)), "km": round(float(d.km.sum()), 1),
            "firstDay": str(days[0]), "lastDay": str(days[-1]), "scenarios": scen,
            "rangeAtLargestM": [round(min(wide), 3), round(max(wide), 3)], "monthlySpread": spread, "nMonths": len(monthly),
            "coverageLimitsReading": bool(spread is not None and max(wide) - min(wide) > spread)}


def bracket_rows(A):
    rows = []
    for key, path, metric, unit, note in BRACKETS:
        b = A[key]["decimationBracket"]
        leaf = b["strata"]["fast"]
        n = leaf.get("nDrives")
        for p in path:
            leaf = leaf[p]
        nat, bb = leaf["native"], leaf["b"]
        rows.append({"study": key, "metric": metric, "unit": unit, "native": nat, "b": bb,
                     "bShare": (round(abs(bb / nat), 4) if nat else None), "nDrives": n,
                     "basisMasterMd5": b["provenance"]["masterMd5"], "carried": bool((A[key].get("decimationBracketStaleness") or {}).get("carried")),
                     "note": note})
    return rows


def keys_to_write(A, new, mmd5):
    """Blocks to (re)stamp: content changed, or the stamp carries another master. The second case is M1010 (audit E1): decimationTable copies carried brackets, so it does not change when
    drives are added, its stamp kept the old master and restamp_ingest stopped the run."""
    stamps = A.get("_artifactStamps", {})
    return [k for k in new if A.get(k) != new[k] or (stamps.get(k) or {}).get("corpusHash") != mmd5]


def md5(path):
    return hashlib.md5(open(path, "rb").read()).hexdigest()


def main():
    A = json.load(open(ARR, encoding="utf-8"))
    master = os.path.join(ROOT, "drive_" + "master.csv")
    mmd5 = md5(master)
    fa = A["fuelAnalytics"]
    assert fa["inputs"]["driveMasterMd5"] == mmd5, "M1008: fuelAnalytics is stale against the master"
    cov = A["cloudMonthlyCoverage"]
    m739_rel = cov["crossReferenceM739"]["m739File"]
    m739 = json.load(open(os.path.join(ROOT, m739_rel), encoding="utf-8"))
    cuts = [round(float(x), 2) for x in m739["V1_strata"]["length_tercile_cuts_km_cloud"]]
    u2 = m739["U2_representativeness"]["km_weighted_primary"]
    sm = pd.read_csv(os.path.join(ROOT, "seasonal_drive_master.csv"), usecols=["file", "thermal_regime"])
    key = lambda f: "".join(c for c in str(f) if c.isdigit())[:14]
    cohort = dict(zip(sm.file.map(key), sm.thermal_regime))

    t = pd.DataFrame(fa["trips"])
    fuel = pd.DataFrame({"day": t.day, "km": t.km, "num": t.V_cnt, "cohort": [cohort.get(key(i)) for i in t.id]})
    dm = TF.throughput_frame(pd.read_csv(master))
    dm = dm[["file", "distance_km", "gross_throughput_kwh", "ens_outlier_v2"]]
    ok = dm[(dm.ens_outlier_v2.astype(str) != "True") & dm.gross_throughput_kwh.notna() & (dm.distance_km > 0)]
    energy = pd.DataFrame({"day": [f"{key(f)[:4]}-{key(f)[4:6]}-{key(f)[6:8]}" for f in ok.file], "km": ok.distance_km.values,
                           "num": ok.gross_throughput_kwh.values, "cohort": [cohort.get(key(f)) for f in ok.file]})

    mo = [x for x in cov["months"]]
    cb = {"_provenance": "GENERATED by tools/m1008_w5.py (M1008, spec analyses/M1008_spec.md). Do not hand-edit.",
          "status": "auxiliary; range under stated assumptions; not a correction of any rate; not an article figure",
          "assumedWeights": list(M_ASSUMED), "lengthCutsKm": cuts, "support": {"minDrives": MIN_DRIVES, "minDays": MIN_DAYS},
          "cloud": {"outsideKm": cov["totals"]["cloudOutsideKm"], "g1Km": cov["totals"]["g1Km"],
                    "e2MinKmGap35Plus": round(sum(x["e2SensitivityMinKmGap35Plus"] for x in mo), 1),
                    "e2MaxKmGap35Plus": round(sum(x["e2SensitivityMaxKmGap35Plus"] for x in mo), 1),
                    "obdKm": cov["totals"]["obdKm"]},
          "selection": [{"id": k, "label": lab, "est": round(u2[k]["estimate"], 4), "ci95": [round(v, 4) for v in u2[k]["ci95_day"]]} for k, lab in U2_KEYS],
          "selectionSource": m739_rel.replace("\\", "/"),
          "fuel": ranges(fuel, cuts), "energy": dict(ranges(energy, cuts), nUnscreened=int(ok.ens_outlier_v2.isna().sum())),
          "inputs": {"driveMasterMd5": mmd5, "m739Sha256": hashlib.sha256(open(os.path.join(ROOT, m739_rel), "rb").read()).hexdigest()}}
    table = {"_provenance": "GENERATED by tools/m1008_w5.py (M1008): copies of stored decimation resolution brackets; no recomputation.",
             "stratum": "fast-logger drives thinned by factors 2 and 3", "rows": bracket_rows(A), "notShown": list(NOT_SHOWN)}
    new = json.loads(json.dumps({"coverageBounds": cb, "decimationTable": table}))
    with open(os.path.join(ROOT, "analyses", "M1008_result.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(new, f, indent=1, ensure_ascii=False)
    if "--splice" not in sys.argv:
        print(json.dumps(new, ensure_ascii=False))
        return
    keep = lambda: {k: json.dumps(v, sort_keys=True) for k, v in A.items() if k not in ("coverageBounds", "decimationTable", "_artifactStamps")}
    before = keep()
    changed = keys_to_write(A, new, mmd5)
    for k in changed:
        A[k] = new[k]
        st = copy.deepcopy(A["_artifactStamps"]["fuelAnalytics"])
        now = datetime.datetime.now(datetime.timezone.utc).isoformat()
        st.update(corpusHash=mmd5, generatedAt=now, computedAt=now, includedInReleaseAt=now, computationStatus="computed",
                  computationStatusNote="M1008: computed by tools/m1008_w5.py; additive, no published value recomputed.",
                  upstreamHashes=dict(cb["inputs"]))
        st.pop("carriedForward", None)
        A["_artifactStamps"][k] = st
    assert before == keep()
    if changed:
        with open(ARR, "w", encoding="utf-8", newline="\n") as f:
            json.dump(A, f, ensure_ascii=False, indent=1)
    print(json.dumps({"m1008": changed or "unchanged"}))


if __name__ == "__main__":
    main()
