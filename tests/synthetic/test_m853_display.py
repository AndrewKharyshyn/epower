"""M853 display and payload tests (analyses/M853_spec.md Rev 2): every registered variant is shown in one table, moved or not; the payload block is
keyed to the dated spec; wording stays within the language rules."""
import json, os, re
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
jsx = open(os.path.join(REPO, "xtrail_summary.jsx"), encoding="utf-8").read()
A = json.load(open(os.path.join(REPO, "summary_arrays.json"), encoding="utf-8"))
Z = A["allYearModel"]["sensitivities"]
assert list(Z["variants"]) == ["V0", "V2", "V3", "V4", "V5", "V6", "V7", "V8"]            # V1 withdrawn (spec Rev 3)
i = jsx.index("function AllYearModelView()"); j = jsx.index("\nfunction ", i + 10); body = jsx[i:j]
assert "data-ay-sensitivities" in body and "vn.map(n =>" in body                   # every variant, no filter on moved
assert "Z.thresholds.mixPp" in body and "Z.headlineBracketInvariantAcrossSeasonVariants" in body
spec = open(os.path.join(REPO, "analyses", "M853_spec.md"), "rb").read()
import hashlib
assert Z["provenance"]["specSha256"] == hashlib.sha256(spec).hexdigest()
assert open(os.path.join(REPO, "analyses", "M853_spec.sha256"), encoding="utf-8").read().split()[0] == hashlib.sha256(spec).hexdigest()   # the dated hash is the spec text
v0 = Z["variants"]["V0"]; assert abs(v0["mixExactPct"]["city"] - A["allYearModel"]["mix"]["allYear"]["exactPct"]["city"]) < 1e-9   # V0 = the headline composition point
assert Z["headlineBracketInvariantAcrossSeasonVariants"] is True and Z["blindReproductionRequired"] == Z["anyMoveFlagFired"]
assert Z["variants"]["V4"]["moves"]["annualMoved"][0]["quantity"] == "fce" and 1.1 < Z["variants"]["V4"]["fceRatioRatedOverLegacy"] < 1.25
for w in ("more accurate", "corrected", "typical year", "average driver", "years to end of life"):
    assert w not in json.dumps(Z).lower() and w not in body.lower(), w
print("OK test_m853_display")
