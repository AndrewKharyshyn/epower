#!/usr/bin/env python3
"""M808 (spec analyses/M808_spec.md Rev 2) additive splice of the carried block heatSoakCarryover.startConventionSensitivity.
Every figure is COPIED or COMPUTED from analyses/M799_pm_convention_sensitivity.json (report-only M799 result, blind-audited) and the
current drive_master.csv row count / MD5; nothing is typed. Refuses (exit 3, nothing written) unless the deep diff of summary_arrays.json
lies only inside /heatSoakCarryover/startConventionSensitivity. Idempotent.
Usage: python tools/m808_splice.py [--dry-run]"""
import copy, hashlib, json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(ROOT)
CELL_LABEL = {"pooled": "pooled", "gapLt1h": "gap < 1 h", "gapGe1h": "gap ≥ 1 h"}


def walk(a, b, path=""):
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            yield from walk(a.get(k), b.get(k), f"{path}/{k}")
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            yield from walk(x, y, f"{path}[{i}]")
    elif a != b:
        yield path


def inside(p, ci):
    return ci[0] <= p <= ci[1]


def build():
    J = json.load(open("analyses/M799_pm_convention_sensitivity.json", encoding="utf-8"))
    h, fs, flags = J["headline"], J["fitSetMembership"], J["flags"]["F2_signSupportOrStatusChange"]
    if J["flags"]["F1_estimateOutsideRegisteredInterval"] or J["flags"].get("F3_binMedianOutsideRegisteredDayClusteredCi"):
        raise SystemExit("STOP: F1/F3 flags present in the M799 JSON")
    cells = []
    for f in flags:
        c = f.get("cell")
        if c is None and "/cells/" in f.get("path", ""):
            c = f["path"].split("/cells/")[1].split("/")[0]
        if c and c not in cells:
            cells.append(c)
    order = ["pooled", "gapLt1h", "gapGe1h"]
    cells = [c for c in order if c in cells] + [c for c in cells if c not in order]
    binok = all(inside(r["alternativeMedian"], r["registeredDayClusteredCi95"]) for r in J["perBinMedianIntervals"])
    tau_ci_r, tau_ci_a = h["soakTauCI"]["registered"], h["soakTauCI"]["alternative"]
    k_ci_r = h["soakDecayRateKCI"]["registered"]
    md5 = hashlib.md5(open("drive_master.csv", "rb").read()).hexdigest()
    nmaster = sum(1 for _ in open("drive_master.csv", encoding="utf-8")) - 1
    return {
        "sourceSpec": "M799", "specRev": J["specRev"], "result": "analyses/M799_pm_convention_sensitivity.json",
        "alternative": J["alternative"].split(" Neither")[0],
        "basis": {"nDrivesWithAlternative": J["drives"]["withAlternative"], "nDrivesMaster": nmaster, "nPairs": h["nPairs"]["registered"],
                  "driveMasterMd5": J["provenance"]["driveMasterMd5"], "masterMd5MatchesCurrent": J["provenance"]["driveMasterMd5"] == md5},
        "pmStartChangedDrives": J["drives"]["pmStartChanged"], "pmEndChangedDrives": J["drives"]["pmEndChanged"],
        "pairsWithChangedDelta": sum(b["changed"] for b in J["changedPairsByBin"]),
        "fitSet": {"registered": fs["registered"], "alternative": fs["alternative"]},
        "tau": {"registered": h["soakTauH"]["registered"], "alternative": h["soakTauH"]["alternative"],
                "registeredCI": tau_ci_r, "alternativeCI": tau_ci_a,
                "mutualOverlap": inside(h["soakTauH"]["alternative"], tau_ci_r) and inside(h["soakTauH"]["registered"], tau_ci_a)},
        "decayEstimatesInsideRegisteredIntervals": inside(h["soakTauH"]["alternative"], tau_ci_r) and inside(h["soakDecayRateK"]["alternative"], k_ci_r),
        "binMediansInsideRegisteredIntervals": binok,
        "f2Flags": len(flags), "affectedCells": cells, "affectedCellLabels": [CELL_LABEL.get(c, c) for c in cells],
        "scope": "pack held-out fit quality only; coolant and oil thermal decay are not affected",
        "status": "carried at the registered basis (not refreshed at ingestion)",
    }


def main(argv):
    p = "summary_arrays.json"
    raw = open(p, encoding="utf-8", newline="").read()
    A = json.loads(raw)
    B = copy.deepcopy(A)
    B["heatSoakCarryover"]["startConventionSensitivity"] = build()
    changed = list(walk(A, B))
    bad = [d for d in changed if not d.startswith("/heatSoakCarryover/startConventionSensitivity")]
    if bad:
        print("STOP: deep-diff outside the new leaf:", bad[:6]); return 3
    print(json.dumps(B["heatSoakCarryover"]["startConventionSensitivity"], indent=1))
    if "--dry-run" not in argv and changed:
        open(p, "w", encoding="utf-8", newline="").write(json.dumps(B, ensure_ascii=False, indent=1) + ("\n" if raw.endswith("\n") else ""))
        print("written; changed leaves:", len(changed))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
