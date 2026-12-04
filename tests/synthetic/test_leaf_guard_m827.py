"""M827 (Director): a leaf-guard rule may carry a count bound (maxCount); leaves beyond the bound are unexpected. Known-answer on a synthetic list that shortens by two."""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import leaf_guard as LG

prev = {"blk": {"cells": {"a": {"degenerateIntervals": ["median", "p5", "p95"]}}}}
cur = {"blk": {"cells": {"a": {"degenerateIntervals": ["p95"]}}}}
rule = {"id": "t-shrunk", "rationale": "test", "milestone": "M827", "pathTemplate": "blk/cells/{key}/degenerateIntervals/{i}", "condition": "list_shortened_nonempty"}
r = LG.guard(prev, cur, [dict(rule, maxCount=2)])
assert r["nLost"] == 2 and r["nUnexpected"] == 0 and r["expectedByRule"] == {"t-shrunk": 2}, r
r = LG.guard(prev, cur, [dict(rule, maxCount=1)])
assert r["nUnexpected"] == 1 and r["expectedByRule"] == {"t-shrunk": 1}, r
r = LG.guard(prev, cur, [rule])
assert r["nUnexpected"] == 0, r        # no bound: unchanged behaviour
print("OK test_leaf_guard_m827")
