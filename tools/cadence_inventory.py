#!/usr/bin/env python3
"""M863 (analyses/M863_spec.md): READ-ONLY inventory of how every top-level block of summary_arrays.json handles logger cadence.
Classifies by rule (first match wins): decimationBracket, emulation, regimeStrata, cadenceTextOnly, keyNamesOnly, none. No estimate is computed; no payload write.
Usage: python tools/cadence_inventory.py --build [OUT.json]"""
import hashlib, json, os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
ARR = os.path.join(ROOT, "summary_arrays.json")
SPEC = os.path.join(ROOT, "analyses", "M863_spec.md")
OUT = os.path.join(ROOT, "analyses", "M863_cadence_inventory.json")
KEY_RX = re.compile(r"fast|slow|cadence|regime|decimat|thinning|bracket|b_nat", re.I)
STR_RX = re.compile(r"cadence|decimat|thinning|polling|M379|regime", re.I)
STRATA_RX = re.compile(r"^(fast|slow|bycadence|cadencestrata\w*|cadence\w*strat\w*)$", re.I)
DECIMATION_RX = re.compile(r"decimat|b_nat|resolutionBracket", re.I)
EMULATION_RX = re.compile(r"M379b|emulat", re.I)
# the Director's predicted rank by mechanism (a frozen mapping, not a finding)
RANK_FAMILY = [(1, "peaks, power-duration, C-rate", ("powerPeakTemperature", "powerDuration", "bmsPowerMap", "powerDurationUninterrupted", "dualPeak", "peakCrate")),
               (2, "event detectors", ("engineStartRate", "engineStartHazard", "engineOnDuration", "engineStateMachine", "rampLatency", "handoffSequence", "bufferImpulse", "startRatio")),
               (3, "charge-current screens", ("exposureVector",)),
               (4, "rainflow, SoC hysteresis, linked SoC episodes", ("socHysteresis", "socHysteresisV2", "socEpisodes", "rainflow", "dodHistogram")),
               (5, "generator-traction reconstruction", ("generatorTractionRecon",)),
               (6, "SoC ceiling view", ("socCeilingView",)),
               (7, "heat-soak and warm-up endpoints", ("heatSoakCarryover", "heatSoakDelta", "heatSoakGapSensitivity", "warmupCurve", "shortTripWarmup", "fuelWarmup", "warmupPoints")),
               (8, "All-year model inputs", ("allYearModel", "seasonalLife"))]


def walk(o, path, keys, strs, depth=0):
    if depth > 6:
        return
    if isinstance(o, dict):
        for k, v in o.items():
            if KEY_RX.search(str(k)):
                keys.append("/".join(path + [str(k)]))
            walk(v, path + [str(k)], keys, strs, depth + 1)
    elif isinstance(o, list):
        for i, v in enumerate(o[:200]):
            walk(v, path + [str(i)], keys, strs, depth + 1)
    elif isinstance(o, str) and STR_RX.search(o):
        strs.append((("/".join(path)), o))


def classify(keys, strs):
    names = [k.split("/")[-1] for k in keys]
    if any(DECIMATION_RX.search(n) for n in names):
        return "decimationBracket"
    if any(EMULATION_RX.search(s) for _, s in strs):
        return "emulation"
    if any(STRATA_RX.match(n) for n in names):
        return "regimeStrata"
    if strs:
        return "cadenceTextOnly"
    if keys:
        return "keyNamesOnly"          # cadence-like key names (fast, regime, bracket, ...) without strata, emulation, decimation or any cadence text: needs a manual look
    return "none"


def rank_of(key):
    for r, fam, members in RANK_FAMILY:
        if key in members:
            return {"rank": r, "family": fam}
    return {"rank": None, "family": None}


def inventory(A):
    rows = {}
    for key, blk in A.items():
        if key.startswith("_") or key in ("meta",):
            continue
        keys, strs = [], []
        walk(blk, [key], keys, strs)
        basis = {}
        if isinstance(blk, dict):
            for b in ("masterMd5", "nDrives", "nDays"):
                if b in blk:
                    basis[b] = blk[b]
        rows[key] = {"treatment": classify(keys, strs), "cadenceKeyNames": sorted(set(keys))[:8], "nCadenceKeyNames": len(set(keys)), "nCadenceStrings": len(strs),
                     "firstExcerpt": (strs[0][1][:240] if strs else None), "basis": basis or None, **rank_of(key)}
    return rows


def build(out_path=OUT):
    A = json.load(open(ARR, encoding="utf-8"))
    rows = inventory(A)
    counts = {}
    for r in rows.values():
        counts[r["treatment"]] = counts.get(r["treatment"], 0) + 1
    ranked = {k: v for k, v in rows.items() if v["rank"]}
    res = {"spec": "analyses/M863_spec.md", "specSha256": hashlib.sha256(open(SPEC, "rb").read()).hexdigest(), "scriptSha256": hashlib.sha256(open(__file__, "rb").read()).hexdigest(),
           "masterMd5": hashlib.md5(open(os.path.join(ROOT, "drive_master.csv"), "rb").read()).hexdigest(), "nBlocks": len(rows), "countsByTreatment": counts,
           "rankedFamilies": {k: {kk: vv for kk, vv in v.items() if kk in ("treatment", "rank", "family", "nCadenceKeyNames", "nCadenceStrings", "basis")} for k, v in sorted(ranked.items(), key=lambda kv: kv[1]["rank"])},
           "blocksWithNoCadenceHandling": sorted(k for k, v in rows.items() if v["treatment"] == "none"),
           "blocksWithStrataOrBetter": sorted(k for k, v in rows.items() if v["treatment"] in ("regimeStrata", "emulation", "decimationBracket")),
           "toRefreshNotNew": "M379b energy keys (loggerCadence): stale basis (130 drives, 26 days, August to October; the fast regime is now 358 drives on 67 days and pools two PID sets)",
           "rows": rows, "notComputed": "runtime per variant from runs/ and every cadence effect: M864 inputs, nothing is estimated here"}
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(res, f, indent=1, ensure_ascii=False)
    return res


if __name__ == "__main__":
    if "--build" in sys.argv:
        r = build()
        print(json.dumps({"nBlocks": r["nBlocks"], "countsByTreatment": r["countsByTreatment"]}))
    else:
        print(__doc__)
