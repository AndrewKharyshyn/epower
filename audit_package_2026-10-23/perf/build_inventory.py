"""PF stream: assemble evidence/inventory.json from the evidence files written this session (no new computation).
Usage: python build_inventory.py   (run from audit_package_2026-10-23/perf)"""
import json, os
E = "evidence"
j = lambda n: json.load(open(os.path.join(E, n), encoding="utf-8")) if os.path.exists(os.path.join(E, n)) else None
st, da, el, env = j("static_inventory.json"), j("data_inventory.json"), j("eligibility_inventory.json"), j("env.json")
inv = {
    "_provenance": "assembled by build_inventory.py from static_inventory.json, data_inventory.json, eligibility_inventory.json, env.json (this session)",
    "environment": env,
    "corpus": {k: el[k] for k in ("masterMd5", "raw", "master", "separation", "exclusion", "ivAvailability", "cohorts", "fuel")},
    "eligibilityFamilies": el["eligibilityFamilies"], "perMetricNotNull": el["perMetricNotNull"],
    "code": {k: st[k] for k in ("nTracked", "nPy", "nJs", "nSh", "pyLoc", "reachableCounts", "nAutomatedReachableCode", "nUnreachablePyNonTest", "unreachableLoc",
                                "nUnreachableNoIncomingRef", "nDeadTopLevelFunctions", "deadTopLevelFunctions", "nDuplicateGroups", "testsNotRunByCiOrRelease", "largestPy")},
    "unreachableRootAndTools": [p for p in st["unreachablePyNonTest"] if not p.startswith("analyses/")],
    "dataArtefacts": {"refClassCounts": da["refClassCounts"], "unreferencedByCode": da["unreferencedByCode"], "filesWithStaleMasterStamp": da["filesWithStaleMasterStamp"]},
}
open(os.path.join(E, "inventory.json"), "w", encoding="utf-8").write(json.dumps(inv, indent=1, default=str))
print("inventory.json written", len(json.dumps(inv)))
