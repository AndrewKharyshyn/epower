"""M890 (analyses/M890_spec.md Rev 2): known answers for the first-start decomposition tool: the trigger channel classifier on hand-built parts, the cell outcomes (components E, L, X, C, T), the table builder in native order,
the reading rule on hand-computed numbers, the leaf layout and the generic carry."""
import copy, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import firststart_decomposition as W

S = 10 ** 9
assert W.outcome_of(0, 100 * S) == 100.0 and W.outcome_of(0, None) is None and W.outcome_of(5 * S, 4 * S) is None and W.outcome_of(None, 1) is None
# parts = (t0 ns, trigger ns)
n = (0, 100 * S)
assert W.channel(n, (0, 100 * S)) == "unchanged" and W.channel(n, (0, 90 * S)) == "earlier" and W.channel(n, (0, 120 * S)) == "later"
assert W.channel(n, (0, None)) == "lost" and W.channel((0, None), (0, 80 * S)) == "created" and W.channel((0, None), (0, None)) == "undefined"
assert W.channel(n, (10 * S, 100 * S)) == "t0only" and W.channel(None, n) == "undefinedParts"
# a later t0 at p > 0 makes the outcome SMALLER (the Rev 1 mislabel the Director caught)
assert W.cell_value(n, (10 * S, 100 * S), ("T",)) == 90.0 and W.cell_value(n, (10 * S, 100 * S), ()) == 100.0
# component cells on one pair per channel
assert W.cell_value(n, (0, 90 * S), ("E",)) == 90.0 and W.cell_value(n, (0, 90 * S), ("L",)) == 100.0
assert W.cell_value(n, (0, 120 * S), ("L",)) == 120.0 and W.cell_value(n, (0, 120 * S), ("E",)) == 100.0
assert W.cell_value(n, (0, None), ("X",)) is None and W.cell_value(n, (0, None), ("E",)) == 100.0
assert W.cell_value((0, None), (0, 80 * S), ("C",)) == 80.0 and W.cell_value((0, None), (0, 80 * S), ("E",)) is None
assert W.cell_value(n, (10 * S, 90 * S), ("E", "T")) == 80.0                           # earlier trigger and later t0 together

# table builder: native pair order, n identities
cols = ["prevFile", "nextFile", "parkingGapH", "arrivalPmC", "arrivalSocPct", "followingTimeToFirstStartS", "day"]
nat = {"prevFile": ["a", "b", "c", "d"], "nextFile": ["b", "c", "d", "e"], "parkingGapH": [1.0, 2.0, 3.0, 4.0], "arrivalPmC": [20, 22, 24, 26], "arrivalSocPct": [60.0, 61.0, 62.0, 63.0],
       "followingTimeToFirstStartS": [100.0, 110.0, 120.0, None], "day": ["d1", "d1", "d2", "d3"]}
pn = {"b": (0, 100 * S), "c": (0, 110 * S), "d": (0, 120 * S), "e": (0, None)}
pv = {"b": (0, 90 * S), "c": (0, None), "d": (0, 130 * S), "e": (0, 70 * S)}
t, ch = W.build_table(nat, pn, pv, ())
assert ch == ["earlier", "lost", "later", "created"] and t["followingTimeToFirstStartS"].tolist()[:3] == [100.0, 110.0, 120.0] and np.isnan(t["followingTimeToFirstStartS"].iloc[3])
tO, _ = W.build_table(nat, pn, pv, W.COMPONENTS)
assert tO["followingTimeToFirstStartS"].tolist()[0] == 90.0 and np.isnan(tO["followingTimeToFirstStartS"].iloc[1]) and tO["followingTimeToFirstStartS"].tolist()[2:] == [130.0, 70.0]
tc, _ = W.build_table(nat, pn, pv, W.COMPONENTS, common_only=True)
assert tc["followingTimeToFirstStartS"].notna().sum() == 2                              # only the pairs with both outcomes defined: earlier and later

# reading rule on hand-computed numbers (scale 0.4 -> threshold 0.1)
base = {"N": -2.0, "aE": -2.0, "aL": -2.0, "aX": -2.0, "aC": -2.0, "aT": -2.0, "rE": 1.0, "rL": 1.0, "rX": 1.0, "rC": 1.0, "rT": 1.0, "O": 1.5}
r = W.classify({**base, "aX": 1.0, "aE": -1.95}, 0.4)
assert r["reading"] == "lost-dominated" and r["addFromN"]["X"] == 3.0 and r["dO"] == 3.5 and r["channelFlags"] == ["X"]
r = W.classify({**base, "aE": 0.0, "aL": 0.0, "aX": 0.0}, 0.4)
assert r["reading"] in ("mixed", "interaction-dominated")
r = W.classify({**base, "O": -1.97}, 0.4)
assert r["reading"].startswith("no material change")
r = W.classify({**base, "O": -1.97, "aT": -1.5}, 0.4)
assert r["channelFlags"] == ["T"] and not r["materialChange"]

A = json.load(open("summary_arrays.json", encoding="utf-8"))
leaf = A["interDriveCarryover"].get("firstStartDecomposition")
if leaf is not None:
    assert leaf["components"] == list(W.COMPONENTS) and leaf["displayStatus"].startswith("not displayed") and set(leaf["strata"]) == {"fast", "slow"} and leaf["fullTable"]["sha256"]
import ingest_core as IC
prev = copy.deepcopy(A); prev["interDriveCarryover"]["firstStartDecomposition"] = {"marker": 1}
fresh = copy.deepcopy(prev); del fresh["interDriveCarryover"]["firstStartDecomposition"]
carried = IC.carry_lost_leaves(fresh, prev, json.load(open("analyses/leaf_guard_rules.json", encoding="utf-8")))
assert "interDriveCarryover/firstStartDecomposition" in carried and fresh["interDriveCarryover"]["firstStartDecomposition"] == {"marker": 1}
print("test_m890_firststart_decomposition OK")
