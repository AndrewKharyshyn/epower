"""M851 known-answer tests (analyses/M851_spec.md Rev 2): F33 the legacy highSocRegen `thin` flag is not read by the dashboard source, F30 the Jun 19 label binds to the payload (695.5 km renders as 696), F28 bin labels, F27 label, F32 ratio from bound counts."""
import json, os, re, sys
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, REPO)
jsx = open(os.path.join(REPO, "xtrail_summary.jsx"), encoding="utf-8").read()
A = json.load(open(os.path.join(REPO, "summary_arrays.json"), encoding="utf-8"))

# F33: the HighSocRegen component body never reads a `thin` flag (the payload flag is a legacy label, docs/open_items.md)
i = jsx.index("function HighSocRegen()")
j = jsx.index("\nfunction ", i + 10)
body = jsx[i:j]
assert not re.search(r"\.thin\b|\[\s*[\"']thin[\"']\s*\]", body), "HighSocRegen reads a thin flag"

# F30: the label is bound, no typed literal; known answer 695.5 km -> 696 (one rounding of the one-decimal leaf)
assert ">696 km<" not in jsx and "j19Km" in jsx and "Math.round(j19Km)" in jsx
j19 = next(s for s in A["highwaySessionGtc"]["sessions"] if s["id"] == "jun19")
assert j19["km"] == 695.5 and A["highwaySessionGtc"]["perDayKm"]["2026-06-19"] == 695.5
import math
assert math.floor(j19["km"] + 0.5) == 696          # JavaScript Math.round of 695.5

# F28: the open-ended last bin reads 24+ on the charts and "24 h or more" in the table; payload bins unchanged
assert 'replace("-inf","+")' in jsx and "24-inf h" in [b["bin"] for b in A["heatSoakCarryover"]["soakFitQuality"]["bins"]]
assert re.sub(r"^(\d+)-inf h$", r"\1 h or more", "24-inf h") == "24 h or more"

# F27: the comparison rows carry the new label; the old label is gone from the source
assert "Earlier assumption (M28)" not in jsx and "input assumption (not fitted here)" not in jsx      # M852 superseded the M851 label: the comparison rows were removed

# F32: ratio from bound counts only (hp 25,340 / 27,829; kW 26,572 / 53,673 at M983), no interval, caption names no contrast
byE = A["headroomUtilization"]["ceiling"]["byEra"]
assert round(byE["hp"]["inputSamplesAtCeiling"] / byE["hp"]["inputSamples"] * 100, 1) == 91.1 and round(byE["kW"]["inputSamplesAtCeiling"] / byE["kW"]["inputSamples"] * 100, 1) == 49.5
assert "data-headroom-ceiling-share" in jsx and "no contrast is drawn" in jsx

# F31: the sentence binds the flag and the ceiling, never a typed number
assert "data-bms-maxshare" in jsx and "Number(B.rules.loggedMaximumFlagKw)" in jsx
print("OK test_m851_display")
