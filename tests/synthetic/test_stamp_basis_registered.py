"""M827: a carried block that declares its basis master as registeredMasterMd5 (the cloud-import blocks) keeps it as inputBasis.masterMd5 on every stamp_basis pass, also after stamp_dependencies has
rewritten upstreamHashes with the live master (stamp_basis was not idempotent: it fell back to the live master and the semantic gate check M419 failed). The upstream carry rule is applied in both
branches of stamp_dependencies_apply.derive_all (producer ran / producer not run)."""
import copy, os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import stamp_basis as SB

LIVE, BASIS = "c" * 32, "d" * 32


def arrays(block, up):
    st = {"corpusHash": LIVE, "computationStatus": "carriedForward", "carriedForward": True, "basisNDrives": 717, "generatedAt": "2026-12-03T00:00:00+00:00",
          "upstreamHashes": {"driveMasterMd5": up}}
    return {"meta": {"totalDrives": 796}, "blk": block, "_artifactStamps": {"blk": st}}


# the block declares its basis master as registeredMasterMd5: the stamp keeps it although the stamp's upstream is the live master
A = arrays({"registeredMasterMd5": BASIS}, LIVE)
ib = SB.derive(A)["blk"]["inputBasis"]
assert ib["masterMd5"] == BASIS and ib["nDrives"] == 717, ib
# idempotent: a second pass over the derived stamp gives the same inputBasis
A2 = copy.deepcopy(A)
A2["_artifactStamps"] = SB.derive(A)
assert SB.derive(A2)["blk"]["inputBasis"] == ib
# negative control: no declared basis master anywhere and the upstream is the live master -> the documented fallback (the live master) is used, which is what the registeredMasterMd5 key prevents
nb = SB.derive(arrays({}, LIVE))["blk"]["inputBasis"]
assert nb["masterMd5"] == LIVE, nb
# an own masterMd5 of the block still wins over registeredMasterMd5 (order of the derivation unchanged)
assert SB.derive(arrays({"masterMd5": "e" * 32, "registeredMasterMd5": BASIS}, LIVE))["blk"]["inputBasis"]["masterMd5"] == "e" * 32
# wiring: derive_all applies carry_upstream_basis in both branches (definition + two calls)
src = open(os.path.join(ROOT, "tools", "stamp_dependencies_apply.py"), encoding="utf-8").read()
assert len(re.findall(r"carry_upstream_basis\(", src)) == 3, "carry_upstream_basis must be defined once and called in both derive_all branches"
print("OK test_stamp_basis_registered")
