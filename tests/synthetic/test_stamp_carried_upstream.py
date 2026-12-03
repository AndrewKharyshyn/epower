"""M827: a block carried at an older corpus basis keeps the master of its own basis as upstreamHashes.driveMasterMd5 after the dependency stamping, so stamp_basis.check stays coherent."""
import copy, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import stamp_dependencies_apply as SD

LIVE, BASIS = "c" * 32, "d" * 32
old = {"computationStatus": "carriedForward", "inputBasis": {"nDrives": 717, "masterMd5": BASIS}}
new = {"computationStatus": "carriedForward", "upstreamHashes": {"driveMasterMd5": LIVE, "inputFileMd5": {"x": "1"}}}
out = SD.carry_upstream_basis(old, copy.deepcopy(new))
assert out["upstreamHashes"]["driveMasterMd5"] == BASIS and out["upstreamHashes"]["inputFileMd5"] == {"x": "1"}
comp = {"computationStatus": "computed", "upstreamHashes": {"driveMasterMd5": LIVE}}
assert SD.carry_upstream_basis({"computationStatus": "computed", "inputBasis": {"masterMd5": BASIS}}, copy.deepcopy(comp)) == comp     # computed blocks unchanged
nob = {"computationStatus": "carriedForward", "upstreamHashes": {"driveMasterMd5": LIVE}}
assert SD.carry_upstream_basis({}, copy.deepcopy(nob)) == nob                                                                           # no recorded basis: unchanged
print("OK test_stamp_carried_upstream")
