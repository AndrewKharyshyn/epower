"""M930a item 6 known-answer test: classification of same-timestamp cloud field disagreements (tools/cloud_conflict_classes.py)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "tools"))
import cloud_conflict_classes as C

# float representation noise (last digits of a double)
assert C.classify_pair("26.857625277777775", "26.857625277777778") == "float_representation"
assert C.classify_pair("50.294846944444444", "50.29484694444445") == "float_representation"
assert C.classify_values(["26.85599", "26.855990000000002"]) == "float_representation"
# the same quantity stored at a lower precision: the coarse value is the fine value rounded to the coarse decimals
assert C.classify_pair("50.43", "50.428586389") == "stored_precision"
# substantive: the Jun 19 geolocation pair (82 m in longitude) and the two odometer pairs
assert C.classify_pair("25.74163", "25.742789444") == "substantive"
assert C.classify_pair("50.42856", "50.428586389") == "substantive"
assert C.classify_values(["37701.3984375", "37701.48828125"]) == "substantive"
assert C.classify_values(["43428.94140625", "43429.19921875"]) == "substantive"
# a set takes the worst class over its pairs; non-numeric text is substantive
assert C.classify_values(["1.0", "1.0000000000001", "1.5"]) == "substantive"
assert C.classify_pair("a", "b") == "substantive"
print("OK test_cloud_conflict_classes: float noise, stored precision, substantive pairs")
