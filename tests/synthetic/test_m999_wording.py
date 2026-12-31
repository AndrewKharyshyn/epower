#!/usr/bin/env python3
"""M999: the M535 retired distance-mix rule still fails on the typed phrase after its narrowing, and passes the live f_gen list that triggered it."""
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
import language_gate as LG  # noqa: E402

R = next(r for r in LG.RULES if r.rid == "M535-retired-mix-note")
assert R.hits("19 pure-highway, 58 mixed_highway, 77 highway-blended km")
assert R.hits("58 mixed_highway")
assert not R.hits("urban 44%, mixed 58%, mixed_highway 68%, highway 79%")
print("test_m999_wording OK")
