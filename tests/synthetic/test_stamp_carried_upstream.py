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
# verify_declared (M513 gate) accepts the carried identity pair (inputBasis.masterMd5 == upstream) and still rejects a carried stamp whose upstream is neither the own basis nor the declared master
import stamp_common as SC
D = {"b": {"inputFiles": [], "configSections": [], "readsRaw": False, "readsRawManifest": False}}
def _arr(up, status="carriedForward"):
    st = {"corpusHash": LIVE, "computationStatus": status, "inputBasis": {"nDrives": 717, "masterMd5": BASIS}, "dependencies": {"x": 1},
          "declaredIdentity": {"corpusHash": LIVE, "configSectionHashes": {}, "inputFileMd5": {}},
          "upstreamHashes": {"driveMasterMd5": up, "configSectionHashes": {}, "inputFileMd5": {}}}
    return {"_artifactStamps": {"b": st}}
ok = SC.verify_declared(_arr(BASIS), {}, D, None, LIVE, None)[0]
assert not any("disagree" in x for x in ok), ok
bad = SC.verify_declared(_arr("e" * 32), {}, D, None, LIVE, None)[0]
assert any("corpusHash and upstreamHashes disagree" in x for x in bad), bad                                                                # negative control: neither basis nor declared
live_up = SC.verify_declared(_arr(LIVE, "computed"), {}, D, None, LIVE, None)[0]
assert not any("disagree" in x for x in live_up), live_up                                                                                  # computed blocks keep the old rule
cmp_bad = SC.verify_declared(_arr(BASIS, "computed"), {}, D, None, LIVE, None)[0]
assert any("disagree" in x for x in cmp_bad), cmp_bad                                                                                      # a computed block may not use the carried pair
print("OK test_stamp_carried_upstream")
