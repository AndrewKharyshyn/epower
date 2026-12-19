"""M930c: restamp_ingest._previous_basis accepts the committed basisNDrives of a CARRIED block when a payload stage re-stamped it with its registered corpus, only if the block content equals the committed block.
git HEAD is replaced by a constructed payload (subprocess.check_output patched); nothing is read from the repository."""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
import restamp_ingest as R

HEAD = {"meta": {"totalDrives": 878},
        "_artifactStamps": {"blk": {"corpusHash": "a" * 32, "computationStatus": "carriedForward", "basisNDrives": 878},
                            "cmp": {"corpusHash": "a" * 32, "computationStatus": "computed", "basisNDrives": 878},
                            "same": {"corpusHash": "b" * 32, "computationStatus": "carriedForward", "basisNDrives": 700}},
        "blk": {"x": 1}, "cmp": {"x": 1}, "same": {"x": 1}}
R.subprocess.check_output = lambda *a, **k: json.dumps(HEAD).encode("utf-8")

# old rule: identical committed stamp corpus -> meta.totalDrives of HEAD
assert R._previous_basis("same", {"corpusHash": "b" * 32}) == 878
# new rule: different stamp corpus, block unchanged, committed stamp is a carry with an integer basis
assert R._previous_basis("blk", {"corpusHash": "c" * 32}, block={"x": 1}) == 878
assert R._previous_basis("blk", {"corpusHash": "c" * 32}, block={"x": 2}) is None          # content changed: no basis, STOP stays
assert R._previous_basis("blk", {"corpusHash": "c" * 32}) is None                            # no block given: unchanged behaviour
assert R._previous_basis("cmp", {"corpusHash": "c" * 32}, block={"x": 1}) is None          # the committed stamp is not a carry
assert R._previous_basis("nokey", {"corpusHash": "c" * 32}, block={"x": 1}) is None
print("OK test_restamp_unchanged_carry")
