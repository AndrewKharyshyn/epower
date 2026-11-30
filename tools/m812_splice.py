"""M812 (analyses/M812_spec.md Rev 2): put the builder-computed fuelAnalytics.headline2km into summary_arrays.json WITHOUT replacing the whole fuelAnalytics block.

tools/fuel_analytics.py computes headline2km (it replaces fuelAnalytics whole at an ingestion and drops the hand-carried fuel12.m366Shift leaf), so for the current payload
this script copies only that one leaf from the builder output analyses/M337_fuel_analytics_preview.json (written by `python tools/fuel_analytics.py --dry-run`),
after a deep diff proves nothing else of the payload changes. At the next ingestion the builder writes the leaf itself.
Usage: python tools/m812_splice.py [--dry-run]"""
import json, sys, copy
ARR, PREV = "summary_arrays.json", "analyses/M337_fuel_analytics_preview.json"
dry = "--dry-run" in sys.argv
A = json.load(open(ARR, encoding="utf-8")); P = json.load(open(PREV, encoding="utf-8"))
h = P.get("headline2km")
if not h:
    sys.exit("builder output has no headline2km: run python tools/fuel_analytics.py --dry-run first")
if P["inputs"]["driveMasterMd5"] != A["fuelAnalytics"]["inputs"]["driveMasterMd5"]:
    sys.exit("builder output and payload stand on different masters")
# the builder's set of keys other than headline2km must equal the payload's, except the hand-carried fuel12.m366Shift
for k in set(A["fuelAnalytics"]) | set(P):
    if k in ("headline2km", "_provenance") or k not in P:
        continue
    a, b = copy.deepcopy(A["fuelAnalytics"].get(k)), copy.deepcopy(P[k])
    if k == "fuel12" and isinstance(a, dict):
        a.pop("m366Shift", None)
    if a != b:
        sys.exit("builder output differs from the payload outside headline2km: " + k)
B = copy.deepcopy(A); B["fuelAnalytics"]["headline2km"] = h
def diff(x, y, p=""):
    if isinstance(x, dict) and isinstance(y, dict):
        return [d for k in set(x) | set(y) for d in diff(x.get(k), y.get(k), p + "/" + k)]
    return [] if x == y else [p]
d = diff(A, B)
if not d or any(not (x == "/fuelAnalytics/headline2km" or x.startswith("/fuelAnalytics/headline2km/")) for x in d):
    sys.exit("deep diff lies outside the new leaf: " + str(d[:5]))
print("deep diff: only inside /fuelAnalytics/headline2km (%d leaf paths)" % len(d))
if not dry:
    with open(ARR, "w", encoding="utf-8", newline="\n") as f:
        json.dump(B, f, ensure_ascii=False, indent=1)
    print("spliced", ARR)
