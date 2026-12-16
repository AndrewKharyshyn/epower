"""M908: tools/carry_decimation_leaves.py known-answer test (Director ruling analyses/M908_carry_director_ruling.json)."""
import copy, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import carry_decimation_leaves as C

leaf = {"_provenance": "x", "provenance": {"nMasterDrives": 796}, "strata": {"fast": {"nDrives": 358}}, "masterMd5": "abc"}
leaf2 = {"strata": {"fast": {"nDrives": 5}}}                       # no provenance: basis unknown
prev = {"exposureVector": {"a": 1, "decimationBracket": leaf}, "fuelWarmup": {"decimationBracket": leaf2},
        "fuelStates": {"decimationBracket": leaf}, "powerDuration": {"decimationBracket": leaf},
        "engineStateMachineRule": {"decimationBracket": leaf}, "powerPeakTemperature": {"decimationBracket": leaf}, "other": {"decimationBracket": leaf}}
builder = {"fresh": True}
cur = {"exposureVector": {"a": 2}, "fuelWarmup": {"b": 1}, "fuelStates": {"decimationBracket": builder},      # builder value present
       "powerDuration": None, "engineStateMachineRule": {"c": 1}, "other": {"x": 1}}                         # block absent / other block outside the closed table
snap = copy.deepcopy(cur)
rec = {r["block"]: r for r in C.carry(prev, cur)}
assert rec["exposureVector"]["action"] == "carried" and cur["exposureVector"]["decimationBracket"] == leaf and cur["exposureVector"]["a"] == 2
assert cur["exposureVector"]["decimationBracketStaleness"]["basisNDrives"] == 796 and cur["exposureVector"]["decimationBracketStaleness"]["basisMasterMd5"] == "abc"
assert cur["fuelWarmup"]["decimationBracketStaleness"]["basisNDrives"] == "basis unknown"                  # no number typed
assert "decimationBracket" not in (cur["fuelWarmup"].get("decimationBracketStaleness") or {})              # the marker is never inside the leaf
assert cur["fuelStates"]["decimationBracket"] == builder and "decimationBracketStaleness" not in cur["fuelStates"]   # a builder value beats the carry
assert rec["fuelStates"]["action"].startswith("builder value present")
assert cur["powerDuration"] is None and rec["powerDuration"]["action"].startswith("block absent")
assert rec["powerPeakTemperature"]["action"].startswith("block absent")
assert cur["other"] == snap["other"]                                                                       # closed table: nothing outside it is touched
assert C.carry(prev, cur)[0]["action"].startswith("builder value present")                                 # idempotent
print("test_carry_decimation_leaves: OK")