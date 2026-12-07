"""M419 (audit F06): the stamp schema split. Known-answer tests on the live payload and mutation controls: includedInReleaseAt / computedAt / inputBasis are derived from the blocks' own fields, a carried block states its own basis
(masterRefitAudit 446 = nRowsPublished, masterRefitProvenance 489), nothing outside /_artifactStamps is touched, the tool is idempotent, and every incoherent stamp is caught by check()."""
import copy, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import stamp_basis as S

A = json.load(open("summary_arrays.json", encoding="utf-8"))
assert S.check(A) == [], S.check(A)
st = A["_artifactStamps"]
a = st["masterRefitAudit"]
assert a["computationStatus"] == "carriedForward" and a["carriedForward"] is True
assert a["basisNDrives"] == a["inputBasis"]["nDrives"] == A["masterRefitAudit"]["nRowsPublished"]
assert a["inputBasis"]["masterMd5"] == A["masterRefitAudit"]["publishedMasterMD5"] and a["computedAt"] == A["masterRefitAudit"]["generatedAt"]
assert a["computedAt"] < a["includedInReleaseAt"] and str(a["basisNDrives"]) in a["computationStatusNote"]
p = st["masterRefitProvenance"]
assert p["basisNDrives"] == p["inputBasis"]["nDrives"] == A["masterRefitProvenance"]["rebuildFromRepositoryArchive"]["nRowsRebuilt"]
if st["socHysteresisV2"].get("carriedForward"):
    assert st["socHysteresisV2"]["basisNDrives"] == A["socHysteresisV2"]["nDrivesCovered"]
else:      # M463: a fresh M119-v2 refit is not a carried block; its input basis is its own covered count
    assert "basisNDrives" not in st["socHysteresisV2"] and st["socHysteresisV2"]["inputBasis"]["nDrives"] == A["socHysteresisV2"]["nDrivesCovered"]
assert all("carriedFromMaster" not in v for v in st.values())
assert st["generatorTractionRecon"]["carriedBlocks"] == A["generatorTractionRecon"]["staleBlocks"]["blocks"] and st["seasonalCharts"]["carriedBlocks"] == A["seasonalCharts"]["_staleness"]["stillStale"]
# derive() is idempotent and writes only the stamps
new = S.derive(A)
assert new == A["_artifactStamps"], "derive() must be a fixed point on the committed payload"
B = copy.deepcopy(A); B["_artifactStamps"] = S.derive(B)
assert B == A
# default (computed) stamps: the stamping pass
c = st["thermalSupportLedger"]
assert c["computedAt"] == c["includedInReleaseAt"] == c["generatedAt"] and c["inputBasis"]["nDrives"] == A["meta"]["totalDrives"] and c["inputBasis"]["masterMd5"] == c["corpusHash"]


def bad(f):
    X = copy.deepcopy(A); f(X); return S.check(X)
assert bad(lambda X: X["_artifactStamps"]["masterRefitAudit"].update(basisNDrives=489)), "a hand-edited basis must fail"
assert bad(lambda X: X["_artifactStamps"]["masterRefitAudit"].update(computationStatus="computed")), "carry flag without status must fail"
assert bad(lambda X: X["_artifactStamps"]["serialDependence"].update(carriedForward=True, basisNDrives=554)), "a carry flag on a computed stamp must fail"
assert bad(lambda X: X["_artifactStamps"]["masterRefitAudit"].update(computationStatusNote="carried at the 489-drive basis")), "a note with another count must fail"
assert bad(lambda X: X["_artifactStamps"]["cohortMeta"].pop("inputBasis")), "a missing inputBasis must fail"
assert bad(lambda X: X["_artifactStamps"]["cohortMeta"].update(includedInReleaseAt="2000-01-01T00:00:00+00:00")), "includedInReleaseAt != generatedAt must fail"
assert bad(lambda X: X["_artifactStamps"]["cohortMeta"].update(carriedFromMaster=True)), "the outdated flag must fail"
assert bad(lambda X: X["masterRefitAudit"].update(nRowsPublished=489)), "a block whose own count differs from the stamp must fail"
assert bad(lambda X: X["_artifactStamps"]["cohortMeta"].update(computedAt="2999-01-01T00:00:00+00:00")), "computedAt after the inclusion must fail"
# M468 (audit F03): a carried block's input master is the one it records itself, never the live master; a fresh refit is 'computed' without a NOT-recomputed note
for k in ("regenCaptureV2Study", "regenCaptureV2HStudy", "regenSocStandardizedStudy"):
    ib = st[k]["inputBasis"]
    if st[k]["computationStatus"] == "computed":      # M845: the M441 study was re-run at the unified rpm > 400 on the live master; a fresh study is computed, not carried (same pattern as socHysteresisV2 below)
        assert ib["masterMd5"] == A[k]["masterMd5"] == st[k]["corpusHash"] and "NOT recomputed" not in st[k]["computationStatusNote"], k
        continue
    assert ib["nDrives"] == st[k]["basisNDrives"] < A["meta"]["totalDrives"] and ib["masterMd5"] == A[k]["masterMd5"] == st[k]["upstreamHashes"]["driveMasterMd5"] != st[k]["corpusHash"], k
    assert bad(lambda X, k=k: X["_artifactStamps"][k]["inputBasis"].update(masterMd5=X["_artifactStamps"][k]["corpusHash"])), "the live master on a carried smaller basis must fail"
sh = st["socHysteresisV2"]
if A["socHysteresisV2"]["recomputeMode"] == "fresh":
    assert sh["computationStatus"] == "computed" and "NOT recomputed" not in sh["computationStatusNote"] and sh["inputBasis"]["masterMd5"] == sh["corpusHash"]
    assert bad(lambda X: X["_artifactStamps"]["socHysteresisV2"].update(computationStatusNote="This block was NOT recomputed in this build")), "computed + NOT recomputed must fail"
    assert bad(lambda X: X["socHysteresisV2"].update(recomputeMode="carriedForward")), "status computed vs recomputeMode carriedForward must fail"
else:      # M575: the M119-v2 refit is deferred by the owner; the block is a disclosed carry-forward and the stamp must say so
    assert A["socHysteresisV2"]["recomputeMode"] == "carriedForward" and A["socHysteresisV2"]["frozenBasis"] is True and sh["computationStatus"] == "carriedForward" and "NOT recomputed" in sh["computationStatusNote"]
print("OK test_stamp_basis")
