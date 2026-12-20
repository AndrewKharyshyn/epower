#!/usr/bin/env python3
"""M930c (Director ruling analyses/M930c_leaf_director_ruling.json): the leaf_guard acknowledgement for the ONE leaf that the distance_source backfill removes from the payload:
observedMixDetail/repairedDistance/distanceSources/ (the empty-string key = drives without a distance_source label). The new value is COMPUTED here from the live master with the producer's own
function (tools/driving_mix.py build_sidecar and the repairedDistance expression), compared with git HEAD, and only then the acknowledgement is written. Conditions asserted (any failure STOPs, nothing written):
 - the sibling fields nDrives, km, pctOfAllValidKm are byte-equal to HEAD;
 - the bucket sum is unchanged (script-computed, never a typed number);
 - new odo_endpoint == HEAD odo_endpoint + HEAD '' (the previously unlabelled drives are now labelled odo_endpoint); trip_meter unchanged; no other keys;
 - the acknowledgement lists exactly one leaf with previous = HEAD's '' count, bound to the live master MD5.
Usage: python tools/distance_source_leaf_ack.py     Wording: 'relabelled: unlabelled rows now carry distance_source=odo_endpoint (inferred from the M930c rule)'."""
import hashlib, json, os, subprocess, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np
import pandas as pd
import driving_mix as DM

RULING = "analyses/M930c_leaf_director_ruling.json"
OUT = "analyses/M930c_distance_source_lost_leaf_ack.json"
PATH = "observedMixDetail/repairedDistance/distanceSources/"


def stop(problems):
    print(json.dumps({"ok": False, "stop": problems}))
    sys.exit(1)


def check(prev, new):
    """Pure: the Director's conditions on the previous (HEAD) and the new repairedDistance block; returns the list of problems (empty = acknowledgement may be written)."""
    problems = []
    for k in ("nDrives", "km", "pctOfAllValidKm"):
        if json.dumps(new[k]) != json.dumps(prev[k]):
            problems.append("sibling %s differs from HEAD: %r vs %r" % (k, new[k], prev[k]))
    ps, ns = prev["distanceSources"], new["distanceSources"]
    if "" not in ps or "" in ns:
        problems.append("the empty-string bucket is not present in HEAD or still present now")
    if sum(ps.values()) != sum(ns.values()):
        problems.append("bucket sum changed: %d -> %d" % (sum(ps.values()), sum(ns.values())))
    if ns.get("odo_endpoint") != ps.get("odo_endpoint", 0) + ps.get("", 0):
        problems.append("odo_endpoint is not HEAD odo_endpoint + HEAD '' bucket")
    if ns.get("trip_meter") != ps.get("trip_meter"):
        problems.append("trip_meter changed")
    if set(ns) - {"odo_endpoint", "trip_meter"} or (set(ps) - {"", "odo_endpoint", "trip_meter"}):
        problems.append("other keys present")
    return problems


def main():
    head = json.loads(subprocess.run(["git", "show", "HEAD:summary_arrays.json"], capture_output=True, check=True).stdout.decode("utf-8"))
    prev = head["observedMixDetail"]["repairedDistance"]
    dm = pd.read_csv("drive_master.csv", low_memory=False)
    sc, md5 = DM.build_sidecar(dm)
    valid = sc[np.isfinite(sc["distance_km"]) & (sc["distance_km"] > 0)]
    rep = valid[valid["repaired"]]
    new = {"nDrives": int(len(rep)), "km": round(float(rep["distance_km"].sum()), 1), "pctOfAllValidKm": round(float(100 * rep["distance_km"].sum() / valid["distance_km"].sum()), 4),
           "distanceSources": {k: int(v) for k, v in valid.groupby("distance_source")["file"].nunique().items()}}
    problems = check(prev, new)
    if problems:
        stop(problems)
    ps, ns = prev["distanceSources"], new["distanceSources"]
    ack = {"ruling": RULING, "masterMd5": md5, "cause": {"source": "analyses/M930c_distance_source.json", "wording": "relabelled: unlabelled rows now carry distance_source=odo_endpoint (inferred from the M930c rule)"},
           "leaves": {PATH: {"previous": ps[""]}},
           "checked": {"bucketSum": sum(ns.values()), "headBuckets": ps, "newBuckets": ns},
           "note": "written by tools/distance_source_leaf_ack.py; exact path and previous value, valid for this master only"}
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(ack, f, indent=1, ensure_ascii=False)
    print(json.dumps({"ok": True, "file": OUT, "masterMd5": md5, "previous": ps[""], "bucketSum": sum(ns.values())}))


if __name__ == "__main__":
    main()
