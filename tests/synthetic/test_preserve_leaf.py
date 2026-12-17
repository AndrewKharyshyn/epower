"""M913: producers keep their own payload-only decimationBracket leaf (tools/carry_decimation_leaves.py preserve_leaf), so the late carry stage is a no-op guard."""
import copy, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import carry_decimation_leaves as C

leaf = {"provenance": {"nMasterDrives": 796}, "strata": {"fast": {"nDrives": 358}}, "masterMd5": "abc"}
marker = {"carried": True, "carriedAt": "M908", "basisNDrives": 796, "leafSha256": "x"}

# a rebuilt block without the leaf keeps the leaf byte-identical and gets a marker derived from the leaf's own provenance
old, new = {"a": 1, "decimationBracket": leaf}, {"a": 2}
assert C.preserve_leaf(old, new) is True
assert new["decimationBracket"] == leaf and new["decimationBracket"] is not leaf and new["a"] == 2
assert new["decimationBracketStaleness"]["basisNDrives"] == 796 and new["decimationBracketStaleness"]["leafSha256"] == C.sha(leaf)
# an existing marker is copied unchanged (carriedAt keeps naming the ingestion that first carried it)
old2, new2 = {"decimationBracket": leaf, "decimationBracketStaleness": marker}, {}
assert C.preserve_leaf(old2, new2) and new2["decimationBracketStaleness"] == marker
# a builder value wins; no old leaf, absent or non-dict blocks: nothing happens
builder = {"fresh": True}
nb = {"decimationBracket": builder}
assert C.preserve_leaf(old, nb) is False and nb == {"decimationBracket": builder}
for o, n in (({"a": 1}, {}), (None, {}), ({"decimationBracket": leaf}, None)):
    assert C.preserve_leaf(o, n) is False
# the late stage after a producer kept the leaf: builder value present, nothing carried (no-op guard)
cur = {"exposureVector": new}
snap = copy.deepcopy(cur)
rec = {r["block"]: r for r in C.carry({"exposureVector": old}, cur)}
assert rec["exposureVector"]["action"].startswith("builder value present") and cur == snap
# the six producers call it (source check: the call sits in each producer)
for f, n in (("exposure_vector.py", 1), ("power_duration.py", 1), ("power_peak_temp.py", 1), ("fuel_analytics2.py", 1), ("engine_state_machine_stage.py", 1)):
    assert open(os.path.join(ROOT, "tools", f), encoding="utf-8").read().count("_cdl.preserve_leaf(") == n, f
print("test_preserve_leaf: OK")
