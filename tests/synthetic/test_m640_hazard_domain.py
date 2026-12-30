"""M640 (W1-15): the M119-v2 temperature hazard chart shows its fit domain and the not-in-fit drive count, bound to the payload keys."""
import json, os
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
J = open(os.path.join(REPO, "xtrail_summary.jsx"), encoding="utf-8").read()
for frag in ("const fitMin = B.tpackMinC", "MON.sides[tag].observedRangeC", "not in fit", "MON.newDrivesSinceBasis} of {MON.currentNDrives} drives are not in the fit (basis {MON.basisNDrives})"):
    assert frag in J, frag
A = json.load(open(os.path.join(REPO, "summary_arrays.json"), encoding="utf-8"))
M = A["socHysteresisV2"]["tempLadderMonitor"]
assert M["newDrivesSinceBasis"] == M["currentNDrives"] - M["basisNDrives"]
for side in ("start", "stop"):
    lo, fit = M["sides"][side]["observedRangeC"][0], A["socHysteresisV2"]["tempLadder"][side]["tpackMinC"]
    # a carried fit leaves a region outside its domain (shaded); a fit on the whole corpus (M984 refit) leaves none
    assert lo < fit if M["newDrivesSinceBasis"] else lo >= fit, side
print("PASS test_m640_hazard_domain")
