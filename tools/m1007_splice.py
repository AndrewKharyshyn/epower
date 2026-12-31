#!/usr/bin/env python3
"""M1007 (analyses/M1007_spec.md Rev 2): leaf-level splice of the turnover basis switch into summary_arrays.json.
Inputs: control build A (code before M1007) and build B (M1007 code) from tools/exposure_control_build.py on the same master and sidecars.
Every leaf that differs B vs A must match ALLOWED; the published payload must equal A at that leaf. Anything else: exit 1, nothing written.
Writes the spliced leaves only (stamps and exposureBasis are re-issued by their own tools). Usage: python tools/m1007_splice.py A.json B.json [--write]"""
import json, os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import exposure_control_diff as D

N = r"[^/]+"
RATE = r"(annualCyclesPerKm/%s|rate/%s|accumulated/%s|warmFloorGtcPerKm)" % (N, N, N)
ALLOWED = [re.compile("^/(%s)$" % p) for p in (
    r"cycleLife/(intensityGtcPerKm/%s|highwayBlendedIntensity|cycleAtOdo/%s|projections/%s/(rate|accumulated|warmFloorRate|warmFloorAccumulated|gtcPerKm|rateBand/%s|accumulatedBand/%s))" % (N, N, N, N, N),
    r"seasonalLife/(intensityGtcPerKm/%s|cRateObserved/%s|monthly/%s/(cyclesPerKm/%s|throughputMult/%s|calendarFactor|platingShare)|annualCyclesPerKm/%s|rate/%s|accumulated/%s|platingCycleShare|platingSensitivity/%s/effRate|(selectedConstant|observedConstant)/%s)" % (N, N, N, N, N, N, N, N, N, RATE),
    r"fadeModes/capacity/rows/%s/(rateGtcYr|accumulatedGtc|gtcPerKm)" % N,
    r"fadeModes/capacity/whyNoObservable",
    r"officialDisclosureCorrelation/capacityFadeAnchor/(rows/%s/(gtcPerKm|gtcAtOfficialLife)|rangeLowGtc|rangeHighGtc|bracketsThreshold|note)" % N,
    r"observedMix/(observedGtcPerKm|selectedGtcPerKm|intensityInflationPct|observedRateGtcYr|selectedRateGtcYr|note)",
    r"kLadderScenarios/corpus/fceSum",
)] + [re.compile("^/%s$" % re.escape(p)) for p in (   # spec Rev 3 (added after the build was seen; Director)
    "seasonalLife/hotTail/selected/afWeightedRate",
    "seasonalLife/hotTail/selected/flatSensitivity/0/rate",
    "seasonalLife/hotTail/selected/flatSensitivity/1/rate",
    "seasonalLife/hotTail/selected/flatSensitivity/2/rate",
    "seasonalLife/hotTail/observed/afWeightedRate",
    "seasonalLife/hotTail/observed/flatSensitivity/0/rate",
    "seasonalLife/hotTail/observed/flatSensitivity/1/rate",
    "seasonalLife/hotTail/observed/flatSensitivity/2/rate",
    "seasonalLife/hotTail/allYear/afWeightedRate",
    "seasonalLife/hotTail/allYear/flatSensitivity/0/rate",
    "seasonalLife/hotTail/allYear/flatSensitivity/1/rate",
    "seasonalLife/hotTail/allYear/flatSensitivity/2/rate",
    "officialDisclosureCorrelation/rows/5/note",
)]


def get(o, path):
    for k in path.strip("/").split("/"):
        o = o[int(k)] if isinstance(o, list) else o[k]
    return o


def put(o, path, v):
    ks = path.strip("/").split("/")
    o = get(o, "/".join(ks[:-1]))
    o[int(ks[-1]) if isinstance(o, list) else ks[-1]] = v


def main(argv):
    arr = os.path.join(ROOT, "summary_arrays.json")
    with open(argv[0], encoding="utf-8") as f:
        A = json.load(f)
    with open(argv[1], encoding="utf-8") as f:
        B = json.load(f)
    raw = open(arr, encoding="utf-8", newline="").read()
    P = json.loads(raw)
    D.IGNORE.clear(); D.IGNORE.add("generatedAt")
    ops, bad = [], []
    for path, kind, a, b in D.diff(A, B):
        if not any(r.match(path) for r in ALLOWED):
            bad.append((path, "differs outside the allowed list", kind))
            continue
        try:
            same = not D.diff({"x": get(P, path)}, {"x": get(A, path)})
        except (KeyError, IndexError, ValueError, TypeError):
            same = False
        if not same:
            bad.append((path, "published differs from build A", kind))
            continue
        ops.append(path)
    by = {}
    for p in ops:
        by[p.split("/")[1]] = by.get(p.split("/")[1], 0) + 1
    print(json.dumps({"spliced": len(ops), "byBlock": by, "stopped": len(bad), "first": bad[:25]}, ensure_ascii=False))
    if bad:
        return 1
    if "--write" in argv:
        for p in ops:
            put(P, p, get(B, p))
        with open(arr, "w", encoding="utf-8", newline="") as f:
            f.write(json.dumps(P, indent=1, ensure_ascii=False) + ("\n" if raw.endswith("\n") else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
