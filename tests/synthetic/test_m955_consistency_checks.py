"""M955 known-answer tests (analyses/M955_spec.md): every rule has a case that must fail and a case that must pass; the failing cases are the audited sentences."""
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import consistency_checks as CC  # noqa: E402

# R1: the audited sentence, a correct one, a negated one, and a word that belongs to another interval
n, bad = CC.interval_wording({"a": "temperature-controlled trend CI [0.065, 3.038] mΩ/month spans zero."})
assert n == 1 and len(bad) == 1
n, bad = CC.interval_wording({"a": "95% CI [1.13, 1.79] mV/month — excludes zero.", "b": "interval [-0.16, 0.58] (the interval includes zero)", "c": "95% CI -3.74 to -0.07 does not include zero"})
assert n == 3 and not bad, bad
assert len(CC.interval_wording({"a": "[-1.0, 2.0]) — the interval excludes zero"})[1]) == 1
assert CC.interval_wording({"a": "[+1.64, +12.68]Cold: n=3 the interval includes zero"})[0] == 0, "a digit between interval and word breaks the pairing"
assert CC.interval_wording({"a": "[1.0, 2.0]. The other one includes zero"})[0] == 0, "a new sentence breaks the pairing"

# R2
for s in ("there is no winter data", "Cold-pack behaviour has not been observed; cold starts not yet observed", "no sub-zero pack data"):
    assert CC.winter_phrases({"a": s}, 238), s
assert not CC.winter_phrases({"a": "no complete winter is covered; sub-zero pack data are sparse; no cold-tail response curve is claimed"}, 238)
assert not CC.winter_phrases({"a": "there is no winter data"}, 0)

# R3
now = CC.literal_drive_counts("a 259 drives b 259 drives c {n} drives d 17 drives")
assert now == {"259 drives": 2, "17 drives": 1}
assert CC.new_literals(now, {"259 drives": 2, "17 drives": 1}) == []
assert CC.new_literals(now, {"259 drives": 1}) == ["17 drives", "259 drives"]

# R4
for s in ("Any reading between and °C here", "published (, deferred", "95% CI [ , ]", "range of °C", "± %"):
    assert CC.empty_values({"a": s}), s
assert not CC.empty_values({"a": "Any reading betweenand°CDownload; (95% CI) Kaplan-Meier; between 3 and 5 °C"})

# R5
n, bad = CC.point_in_interval({"a": {"value": 2.0, "ci95": [1.0, 1.5]}, "b": [{"estimate": 1.2, "ci95": [1.0, 1.5]}], "matched2040Ratio": 2, "c": {"matched2040Ratio": 3.0, "matched2040Ci95": [2.0, 4.0]}})
assert n == 3 and [b[0] for b in bad] == ["/a"], (n, bad)
n, bad = CC.point_in_interval({"spreadFitProvenance": {"latest": {"slopeI": {"value": 1.033, "ci95OlsFirstStage": [0.612, 1.025]}}}})
assert n == 0 and not bad and not CC.POINT_ALLOWED, "M957: a differently named interval is not read as the interval of the point"
print("test_m955_consistency_checks: OK")
