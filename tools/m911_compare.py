#!/usr/bin/env python3
"""M911 (analyses/M911_spec.md Rev 2, section 4 / 6): comparison of the refreshed `socCeilingView` with the carried 796-drive block.
Writes analyses/M911_comparison.json (triggers a, b, c, coverage, regen taper, STOP checks). Reports only; nothing is tuned.
Usage: python tools/m911_compare.py <carried.json> [summary_arrays.json]"""
import json, os, sys, hashlib

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
LEAVES = ("cells", "cellsByEra", "contrast", "contrastByEra", "rawContrast")


def walk(o, path=()):
    """yield (path, dict) for every metric dict (has est + ci95) and every cell dict (has status)."""
    if isinstance(o, dict):
        if "status" in o and "band" in o:
            yield path, o
        if "ci95" in o and ("est" in o or "diff" in o):
            yield path, o
        for k, v in o.items():
            if isinstance(v, (dict, list)):
                yield from walk(v, path + (k,))


def excl0(ci):
    return None if not ci else bool(ci[0] > 0 or ci[1] < 0)


def main():
    old = json.load(open(sys.argv[1], encoding="utf-8"))
    new_all = json.load(open(sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "summary_arrays.json"), encoding="utf-8"))["socCeilingView"]
    trig = {"a_supportChanged": [], "b_pointOutsidePriorInterval": [], "c_zeroExclusionFlip": [], "c_signFlip": [], "newCells": [], "droppedCells": [],
            "supportBecameSupported": [], "hpEraLeafChanges": [], "contrastSidecarDisagree": []}
    nb = nc = 0
    for leaf in LEAVES:
        O = {"/".join(p): d for p, d in walk(old[leaf], (leaf,))}
        N = {"/".join(p): d for p, d in walk(new_all[leaf], (leaf,))}
        for p in sorted(set(O) | set(N)):
            o, n = O.get(p), N.get(p)
            if o is None:
                trig["newCells"].append(p); continue
            if n is None:
                trig["droppedCells"].append(p); continue
            if "status" in o:
                if o["status"] != n["status"]:
                    trig["a_supportChanged"].append({"path": p, "old": o["status"], "new": n["status"], "nDrivesOld": o.get("nDrives"), "nDrivesNew": n.get("nDrives")})
                    if n["status"] == "supported":
                        trig["supportBecameSupported"].append(p)
                continue
            nb += 1
            oc, nc_ = o.get("ci95"), n.get("ci95")
            if "diff" in o:                                   # contrast-type metric
                if (o["diff"] > 0) != (n["diff"] > 0) and o["diff"] != 0 and n["diff"] != 0:
                    trig["c_signFlip"].append({"path": p, "old": o["diff"], "new": n["diff"]})
                if excl0(oc) is not None and excl0(oc) != excl0(nc_):
                    trig["c_zeroExclusionFlip"].append({"path": p, "oldCi": oc, "newCi": nc_, "oldDiff": o["diff"], "newDiff": n["diff"]})
            est = n.get("est"); oest = o.get("est")
            if isinstance(est, (int, float)) and oc and not (oc[0] <= est <= oc[1]):
                trig["b_pointOutsidePriorInterval"].append({"path": p, "oldEst": oest, "oldCi": oc, "newEst": est})
            elif isinstance(est, dict) and "diff" not in n:
                pass
        if leaf in ("cellsByEra", "contrastByEra"):
            hp_o = old[leaf].get("hp"); hp_n = new_all[leaf].get("hp")
            if json.dumps(hp_o, sort_keys=True) != json.dumps(hp_n, sort_keys=True):
                trig["hpEraLeafChanges"].append(leaf)
    def strip_ci(o):
        if isinstance(o, dict):
            return {k: strip_ci(v) for k, v in o.items() if k != "ci95"}
        if isinstance(o, list):
            return [strip_ci(v) for v in o]
        return o
    trig["hpEraPointValuesIdentical"] = all(json.dumps(strip_ci(old[l]["hp"]), sort_keys=True) == json.dumps(strip_ci(new_all[l]["hp"]), sort_keys=True) for l in ("cellsByEra", "contrastByEra"))
    # primary vs sidecar contrast sign disagreement (pooled contrast), old vs new
    def dis(blk):
        out = []
        for cls, d in blk.items():
            a, b = (d.get("motPrimaryPerEngineS") or {}).get("diff"), (d.get("motSidecarPerEngineS") or {}).get("diff")
            if a is not None and b is not None and (a > 0) != (b > 0):
                out.append(cls)
        return out
    trig["contrastSidecarDisagree"] = {"old": dis(old["contrast"]), "new": dis(new_all["contrast"])}
    ctrl = new_all["control"]
    cov_o, cov_n = old["coverage"], new_all["coverage"]
    cov = {"control": ctrl, "nDrivesMaster": [cov_o["nDrivesMaster"], cov_n["nDrivesMaster"]], "nTallied": [cov_o["nTallied"], cov_n["nTallied"]],
           "skippedOldStillSkippedSameReason": all(cov_n["skipped"].get(f) == r for f, r in cov_o["skipped"].items()),
           "previouslyTalliedNowSkipped": sorted(set(cov_n["skipped"]) - set(cov_o["skipped"]) - set(cov_n.get("notInFrameStore", []))),
           "newSkipped": {f: r for f, r in cov_n["skipped"].items() if f not in cov_o["skipped"]}, "supportOld": old["support"], "supportNew": new_all["support"]}
    reg = {"declineByStratumChanged": json.dumps(old["regenAssembled"].get("declineByStratum"), sort_keys=True) != json.dumps(new_all["regenAssembled"].get("declineByStratum"), sort_keys=True),
           "envelopeChanged": json.dumps(old["regenAssembled"].get("envelopeBySoc"), sort_keys=True) != json.dumps(new_all["regenAssembled"].get("envelopeBySoc"), sort_keys=True),
           "declineByStratumOld": old["regenAssembled"].get("declineByStratum"), "declineByStratumNew": new_all["regenAssembled"].get("declineByStratum")}
    res = {"milestone": "M911", "spec": "analyses/M911_spec.md", "specSha256": hashlib.sha256(open(os.path.join(ROOT, "analyses", "M911_spec.md"), "rb").read()).hexdigest(),
           "carriedMasterMd5": old["masterMd5"], "refreshedMasterMd5": new_all["masterMd5"], "nMetricComparisons": nb,
           "counts": {k: (len(v) if isinstance(v, list) else v) for k, v in trig.items()}, "triggers": trig, "coverage": cov, "regenTaper": reg}
    with open(os.path.join(ROOT, "analyses", "M911_comparison.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(res, f, indent=1, ensure_ascii=False)
    print(json.dumps({"counts": res["counts"], "control": ctrl, "cov": {k: cov[k] for k in ("nTallied", "previouslyTalliedNowSkipped", "newSkipped")}, "regen": {k: reg[k] for k in ("declineByStratumChanged", "envelopeChanged")}}, default=str))


if __name__ == "__main__":
    main()
