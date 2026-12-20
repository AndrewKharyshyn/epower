"""M930c (Director conditions of analyses/M930c_leaf_director_ruling.json): tools/distance_source_leaf_ack.check accepts the relabelling of the empty-string bucket and STOPs on anything else. Constructed blocks; nothing is read from the repository."""
import copy, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
cwd0 = os.getcwd()
import distance_source_leaf_ack as L
os.chdir(cwd0)

prev = {"nDrives": 1, "km": 0.4, "pctOfAllValidKm": 0.0037, "distanceSources": {"": 468, "odo_endpoint": 406, "trip_meter": 1}}
new = {"nDrives": 1, "km": 0.4, "pctOfAllValidKm": 0.0037, "distanceSources": {"odo_endpoint": 874, "trip_meter": 1}}
assert L.check(prev, new) == []                                          # the intended relabelling: sum 875 -> 875, odo_endpoint = 406 + 468

def bad(**edit):
    n = copy.deepcopy(new)
    for k, v in edit.items():
        if k == "src":
            n["distanceSources"] = v
        else:
            n[k] = v
    return L.check(prev, n)

assert bad(src={"odo_endpoint": 873, "trip_meter": 1})                    # sum or odo_endpoint differs
assert bad(src={"odo_endpoint": 874, "trip_meter": 2})                    # trip_meter changed
assert bad(src={"odo_endpoint": 874, "trip_meter": 1, "x": 0})            # another key appears
assert bad(src={"": 1, "odo_endpoint": 873, "trip_meter": 1})             # the empty bucket is still there
assert bad(km=0.5) and bad(nDrives=2) and bad(pctOfAllValidKm=0.0038)    # a sibling field changed
p2 = copy.deepcopy(prev)
del p2["distanceSources"][""]
assert L.check(p2, new)                                                  # HEAD has no empty bucket: nothing to acknowledge
print("OK test_distance_source_leaf_ack")
