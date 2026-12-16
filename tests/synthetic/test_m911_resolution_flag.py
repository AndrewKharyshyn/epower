"""M911 known-answer test (analyses/M911_director_ruling.json, second ruling analyses/M911_director_ruling_2.json): the resolution-sensitive flag of the 6-12 h set C cell in tools/heatsoak_gap_decimation.py.
Slow stratum: crosses 5 pp now, did not at the prior basis -> flag set; fast stratum: crossed at both -> no flag; a stratum that crosses 0 only now -> flag set; no crossing -> no flag. Every open() passes encoding="utf-8"."""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools")); sys.path.insert(0, ROOT)
os.environ.setdefault("XT_RAW_DIR", os.path.join(ROOT, "raw"))
import heatsoak_gap_decimation as G

K = "e2|6|C|shiftPp"
def res(nat, vs):
    return {"leaves": {K: {"native": nat, "perVariant": {str(i): v for i, v in enumerate(vs)}}}}
now = {"slow": res(4.34, [4.34, 5.40]), "fast": res(4.34, [3.39, 5.09, 5.13, 4.44, 2.36]), "zero": res(1.0, [0.5, -0.2]), "none": res(6.0, [5.5, 6.5])}
was = {"slow": res(5.56, [5.56, 6.84]), "fast": res(5.56, [4.71, 6.04, 5.67, 4.76, 2.68]), "zero": res(1.0, [0.5, 0.2]), "none": res(6.0, [5.5, 6.5])}
out = G.resolution_sensitive_words({"strata": now}, {"strata": was})
assert out["slow"]["flag"] == G.FLAG_WORD and out["slow"]["crosses5pp"] and not out["slow"]["crossed5ppAtPriorBasis"], out["slow"]
assert out["fast"]["flag"] is None and out["fast"]["crosses5pp"] and out["fast"]["crossed5ppAtPriorBasis"], out["fast"]
assert out["zero"]["flag"] == G.FLAG_WORD and out["zero"]["crosses0"] and not out["zero"]["crossed0AtPriorBasis"], out["zero"]
assert out["none"]["flag"] is None and not out["none"]["crosses5pp"] and not out["none"]["crosses0"], out["none"]
assert G.FLAG_WORD == "verdict word resolution-sensitive"
print("OK test_m911_resolution_flag")
