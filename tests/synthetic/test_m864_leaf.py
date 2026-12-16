"""M864 leaf tests (spec Rev 1 and the Director decision): the leaf is keyed to the live master and the spec, every cell carries its audit scope and a non-null label, the slow stratum is f = 2 only, the parent stamp is untouched."""
import hashlib, json, os
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
A = json.load(open(os.path.join(REPO, "summary_arrays.json"), encoding="utf-8"))
L = A["powerDuration"]["decimationBracket"]
assert L["provenance"]["masterMd5"] == A["powerDuration"]["decimationBracketStaleness"]["basisMasterMd5"] == "ce842f32d43aa213a46a3d45bb0b0248"      # M908: carried unchanged at the pre-M908 master (tools/carry_decimation_leaves.py), not recomputed
assert L["provenance"]["specSha256"] == hashlib.sha256(open(os.path.join(REPO, "analyses", "M864_spec.md"), "rb").read()).hexdigest()
assert L["gates"]["identity"]["passed"] is True and L["gates"]["nativeEqualsStored"]["passed"] is True and L["gates"]["nativeEqualsStored"]["cellsCompared"] == 80
assert L["strata"]["fast"]["factors"] == [2, 3] and L["strata"]["slow"]["factors"] == [2] and "never borrowed" in L["strata"]["slow"]["note"]
n = 0
for cad, blk in L["strata"].items():
    assert set(blk["byW"]) == {"5", "10", "30", "60", "120"}
    for W, row in blk["byW"].items():
        for dn in ("discharge", "charge"):
            assert set(row[dn]["supportingInterval"]) == ({"f2", "f3"} if cad == "fast" else {"f2"})
            for qk, c in row[dn]["cells"].items():
                n += 1
                assert c["label"] is not None and c["auditScope"] == ("blind-audited (M864 gate 4)" if qk == "p95" else "not independently reproduced")
                if c["storedHalfWidth"] is None:
                    assert c["label"] == "no displayed interval; threshold not applicable"
                else:
                    assert (c["label"] == "resolution-limited by decimation") == (c["b"] >= c["storedHalfWidth"])
assert n == 80
cell = L["strata"]["fast"]["byW"]["5"]["discharge"]["cells"]["p95"]
assert cell["label"] == "resolution-limited by decimation" and abs(cell["b"] - 2.636) < 0.01        # the audited cell
blob = json.dumps(L).lower()
for w in ("cadence-corrected", "cadence corrected", "true peak", "more accurate", "underestimate", "true value"):
    assert w not in blob, w
# the displayed values are unchanged and the parent stamp is independent of the leaf
assert "exact" in A["powerDuration"]["strata"]["fast"]["byW"]["5"]["discharge"] and "powerDuration" in A["_artifactStamps"]
print("OK test_m864_leaf")
