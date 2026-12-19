"""M930a item 5 known-answer test: clock-offset selection with a tolerance tie (tools/mynissan_clock_offset.py pick_offset)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
import mynissan_clock_offset as C

assert C.pick_offset({0: 5.0, 14: 3.0, 15: 3.0 + 1e-12}) == 14        # tie within tolerance: smaller |offset|
assert C.pick_offset({0: 5.0, 15: 3.0, 14: 3.0 + 1e-12}) == 14        # independent of insertion order (before M930a the exact comparison picked 15)
assert C.pick_offset({-3: 2.0, 3: 2.0}) == -3                         # equal |offset|: the lower offset
assert C.pick_offset({0: 4.0, 7: 3.0, 8: 3.5}) == 7                   # a real minimum is not a tie
assert C.pick_offset({5: 1.0 + 2e-9, 6: 1.0}) == 6                    # outside the tolerance
print("OK test_clock_offset_tie: tolerance tie, order independence, real minimum")
