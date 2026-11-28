"""M799 known-answer tests (analyses/M799_spec.md Rev 2) for the pure kernels of tools/pm_convention_sensitivity.py and the identity of the recorded result file."""
import json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import pm_convention_sensitivity as X

assert X.flatten({"a": {"b": 1, "c": [2, {"d": 3}]}}) == {"/a/b": 1, "/a/c[0]": 2, "/a/c[1]/d": 3}
d = X.leaf_diff({"x": 1.0, "y": "a", "z": 5, "w": None}, {"x": 1.5, "y": "b", "z": 5, "w": None})
assert {r["path"]: r["diff"] for r in d} == {"/x": 0.5, "/y": None}, d
ip = X.interval_pairs({"coef": {"est": 2.0, "ci95": [1.0, 3.0]}, "other": {"estimate": -1.0, "ci": [-2.0, 0.5]}, "no": {"est": 1.0}})
assert [(p, e, c) for p, e, c in ip] == [("/coef", 2.0, [1.0, 3.0]), ("/other", -1.0, [-2.0, 0.5])], ip
R = json.load(open("analyses/M799_pm_convention_sensitivity.json", encoding="utf-8"))
assert R["provenance"]["driveMasterMd5"] == "d514d6009d6d9a0a168ad4fb09b9bb98" and R["specRev"].startswith("analyses/M799_spec.md")
assert R["leafDifferences"]["mustBeZero"] == {"thermalDecay": 0, "nLinkedPairs": 0} and R["leafDifferences"]["count"] == len(R["leafDifferences"]["all"])
fl = R["flags"]; assert len(fl["F1_estimateOutsideRegisteredInterval"]) == 0 and len(fl["F3_binMedianOutsideRegisteredDayClusteredCi"]) == 0 and len(fl["F2_signSupportOrStatusChange"]) == 17
assert all("soakFitQuality" in json.dumps(x) or x.get("flag", "").startswith("fit-quality") for x in fl["F2_signSupportOrStatusChange"])
assert R["drives"] == {"withAlternative": 709, "pmStartChanged": 114, "pmEndChanged": 128} and sum(b["changed"] for b in R["changedPairsByBin"]) == 215
assert "corrected" not in json.dumps({k: v for k, v in R.items() if k != "leafDifferences"}).lower().replace("neither convention is called corrected, true or more accurate", "")
print("ok test_pm_convention_sensitivity")
