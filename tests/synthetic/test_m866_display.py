"""M866 display tests: the decimation bracket block is bound to the payload, shows p95 only, fast view only, and carries the Director wording."""
import json, os, re
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
jsx = open(os.path.join(REPO, "xtrail_summary.jsx"), encoding="utf-8").read()
A = json.load(open(os.path.join(REPO, "summary_arrays.json"), encoding="utf-8"))
L = A["powerDuration"]["decimationBracket"]
i = jsx.index('data-duration-bracket="1"'); j = jsx.index('data-duration-footnote="1"', i); seg = jsx[i - 700:j]
assert 'cur==="fast"' in jsx[i - 900:i] and "B.decimationBracket.strata.fast" in jsx[i - 900:i]                  # fast view only, bound to the payload
assert ".cells.p95" in seg and "cells.p50" not in seg and "cells.p90" not in seg and "cells.p99" not in seg and "supportingInterval" not in seg      # p95 only
assert "strata.slow" not in seg and "Z.byW" in seg
for ph in ("sensitivity on data already seen", "shifts each p95 by b on average over the sampling phases", "single phases can shift it more", "never applied to it", "at least half the width of that interval",
           "resolution-limited by decimation", "No contrast between the fast and the slow group is drawn"):
    assert ph in seg, ph
for w in ("corrected", "adjusted", "true peak", "cadence effect", "accuracy", "underestimate", "more accurate"):
    assert w not in seg.lower(), w
# the two rules are kept apart: the decimation term is not used for the M552 short-window rule
assert "short relative to the sample period" in jsx and '" (resolution-limited)"' not in jsx
cell = L["strata"]["fast"]["byW"]["5"]["discharge"]["cells"]["p95"]
assert cell["label"] == "resolution-limited by decimation" and 2.5 < cell["b"] < 2.8
print("OK test_m866_display")
