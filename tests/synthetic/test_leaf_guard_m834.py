"""M834 known-answer tests (spec analyses/M834_spec.md section 6, Director conditions): rule R1 stamp_carried_to_computed and rule R2 key_step_count_normalised of tools/leaf_guard.py.
Synthetic payloads; the live drive_master.csv supplies only the MD5 and row count the rule compares against."""
import copy, hashlib, json, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import leaf_guard as LG

RULES = json.load(open(os.path.join(ROOT, "analyses", "leaf_guard_rules.json"), encoding="utf-8"))
LG.check_rules(RULES)
MD5, N = LG._live_master()
BLOCK = next(iter(json.load(open(os.path.join(ROOT, "tools", "stamp_dependencies.json"), encoding="utf-8"))["blocks"]))   # any declared block


def payload(carried):
    st = {"corpusHash": "old", "computationStatus": "carriedForward", "carriedForward": True, "basisNDrives": N - 5, "computedAt": "2026-01-01T00:00:00+00:00"} if carried else \
         {"corpusHash": MD5, "computationStatus": "computed", "computedAt": "2026-12-05T00:00:00+00:00"}
    return {"_artifactStamps": {BLOCK: st}, BLOCK: {"corpusDrives": N if not carried else N - 5, "v": 1}}


def run(prev, cur):
    return LG.guard(prev, cur, RULES)


PREV, CUR = payload(True), payload(False)
r = run(PREV, CUR)
assert r["nUnexpected"] == 0 and r["nLost"] == 2, r                                  # T1: carried -> computed passes (carriedForward + basisNDrives)

def bad(mut_prev=None, mut_cur=None):
    p, c = copy.deepcopy(PREV), copy.deepcopy(CUR)
    if mut_prev: mut_prev(p)
    if mut_cur: mut_cur(c)
    return run(p, c)["nUnexpected"]

assert bad(mut_cur=lambda c: c["_artifactStamps"][BLOCK].update(corpusHash="other")) == 2                      # T2: not the live master
assert bad(mut_prev=lambda p: p["_artifactStamps"][BLOCK].update(carriedForward=False)) >= 1                   # T3: previous stamp not carried (exactly True required)
assert bad(mut_cur=lambda c: c["_artifactStamps"][BLOCK].update(computedAt=None)) == 2                         # computedAt null
assert bad(mut_cur=lambda c: c["_artifactStamps"][BLOCK].update(computedAt="2025-01-01T00:00:00+00:00")) == 2  # rollback
assert bad(mut_cur=lambda c: c.pop(BLOCK)) >= 2                                                                # body missing
assert bad(mut_cur=lambda c: c.__setitem__(BLOCK, None)) >= 2                                                  # body null
assert bad(mut_cur=lambda c: c[BLOCK].update(staleness={"carried": True})) == 2                                # body says carried with a computed stamp
assert bad(mut_cur=lambda c: c[BLOCK].update(corpusDrives=N - 5)) == 2                                         # basis not the live master / not greater than the previous basis
assert bad(mut_cur=lambda c: c[BLOCK].pop("corpusDrives")) == 3                                                # no basis evidence
assert bad(mut_cur=lambda c: c["_artifactStamps"][BLOCK].update(carriedForward=True)) >= 1                     # still carried
assert bad(mut_cur=lambda c: c[BLOCK].pop("v")) == 1                                                           # T5: a body leaf lost in the same block still fails (stamp leaves pass)
undeclared = copy.deepcopy(PREV); cur2 = copy.deepcopy(CUR)                                                   # T4: block not declared in stamp_dependencies
for d in (undeclared, cur2):
    d["_artifactStamps"]["zzNotDeclared"] = d["_artifactStamps"].pop(BLOCK); d["zzNotDeclared"] = d.pop(BLOCK)
assert run(undeclared, cur2)["nUnexpected"] == 2

# R2
def gcs(keys, counts=None):
    d = {"gradeClassShares": {"fabdemSensitivityStepSharePct": {k: [3.4, 11.6, 70.4, 11.2, 3.4] for k in keys}}}
    if counts is not None:
        d["gradeClassShares"]["fabdemSensitivityStepCounts"] = counts
    return d

P2 = gcs(["pre_mask_set_11682_steps", "primary_set_11088_steps"])
C2 = gcs(["pre_mask_set", "primary_set"], {"pre_mask_set": 11682, "primary_set": 11088})
r = run(P2, C2)
assert r["nUnexpected"] == 0 and r["nLost"] == 10, r                                  # T7: normalisation passes
assert run(P2, gcs(["pre_mask_set", "primary_set"], {"pre_mask_set": 1, "primary_set": 11088}))["nUnexpected"] == 5      # count does not match the old key
assert run(P2, gcs(["pre_mask_set", "primary_set"]))["nUnexpected"] == 10             # no counts recorded
c = gcs(["pre_mask_set", "primary_set"], {"pre_mask_set": 11682, "primary_set": 11088}); c["gradeClassShares"]["fabdemSensitivityStepSharePct"]["primary_set"] = [1.0, 2.0, 3.0]
assert run(P2, c)["nUnexpected"] >= 5                                                  # list length/sum not preserved
assert run(gcs(["primary_set", "primary_set_11088_steps"]), gcs(["primary_set"], {"primary_set": 11088}))["nUnexpected"] == 5   # re-fire after migration (stable key already present)
assert run(gcs(["primary_set_1_steps", "primary_set_2_steps"]), gcs(["primary_set"], {"primary_set": 1}))["nUnexpected"] == 10  # two old keys map to one stable key
assert run(gcs(["foo_1_steps"]), gcs(["foo"], {"foo": 1}))["nUnexpected"] == 5          # T6: unrelated key rename still fails
other = {"zz": {"fabdemSensitivityStepSharePct": {"primary_set_5_steps": [1, 2, 3, 4, 90]}}}
assert run(other, {"zz": {}})["nUnexpected"] == 5                                      # rename-like loss under another block fails
print("test_leaf_guard_m834: OK")

# M841 (spec section 2): the rule is key-generic; the M838 blocks heatSoakGapSensitivity and heatSoakDelta are covered (carried -> computed passes, a wrong corpusHash does not)
_deps = json.load(open(os.path.join(ROOT, "tools", "stamp_dependencies.json"), encoding="utf-8"))["blocks"]
for _b in ("heatSoakGapSensitivity", "heatSoakDelta"):
    assert _deps[_b].get("producerStages"), _b
    BLOCK = _b
    PREV, CUR = payload(True), payload(False)
    _r = run(PREV, CUR)
    assert _r["nUnexpected"] == 0 and _r["nLost"] == 2, (_b, _r)
    _c = copy.deepcopy(CUR); _c["_artifactStamps"][_b]["corpusHash"] = "other"
    assert run(PREV, _c)["nUnexpected"] == 2, _b

