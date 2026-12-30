"""M993: chain kernel known answers and the spec Rev 2 verdict rule."""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import window_use_episodes as W

# two drives: +1 then -1 (kWh): the trace returns, the summed ranges add
a = W.seg_stats([0.0, 1.0], [3600.0, 3600.0])
b = W.seg_stats([0.0, 1.0], [-3600.0, -3600.0])
c = W.chain([a, b])
assert abs(c["trace"] - 1.0) < 1e-12 and abs(c["upper"] - 2.0) < 1e-12 and abs(c["lower"] - 1.0) < 1e-12 and abs(c["net"]) < 1e-12
assert abs(W.chain([a, b], [-0.5])["trace"] - 1.5) < 1e-12          # a parked step down widens it
assert abs(W.chain([a, b], [0.5])["trace"] - 1.5) < 1e-12           # and so does a step up
# verdict: any disagreement is assumption-dependent, whichever way the basis came out
ok, no = {"verdict": "consistent with buffer use"}, {"verdict": "not supported"}
assert W.verdict_of({"upper": no, "trace": ok}) == "assumption-dependent"
assert W.verdict_of({"upper": ok, "trace": no}) == "assumption-dependent"
assert W.verdict_of({"upper": no, "trace": no}) == "not supported"
assert W.verdict_of({"upper": ok, "trace": ok}) == "consistent with buffer use"
print("OK test_m993_window_use_episodes")
