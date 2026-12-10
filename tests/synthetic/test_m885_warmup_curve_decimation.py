"""M885 (analyses/M885_spec.md Rev 2): known answers for the warm-up curve decimation bracket tool: the bracket definition, the kinds, the hvc numerics replica of the released string, the accumulator on a hand-built drive in
which thinning moves the cold-start anchor (hand-computed), the loader-exception class, the stored leaf layout and the generic carry."""
import copy, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import warmup_curve_decimation as W
import powerduration_decimation as PDD
import compute_summary_arrays as C

assert W._bracket({(2, 0): 12, (2, 1): 8, (3, 0): 15, (3, 1): 10, (3, 2): 10}, 10) == 2.0 and W._bracket({(2, 0): None}, 10) is None
assert W.kind_of("wc|urban|nDrives") == "supportOnly" and W.kind_of("wc|urban|km1.5|med") == "temperature" and W.kind_of("wc|urban|crossKm") == "km"
assert W.kind_of("hvc|urban|reachedPct") == "pct" and W.kind_of("hvc|urban|p25Min") == "minutes" and W.kind_of("hvc|urban|unrounded|p25Min") == "other"
assert issubclass(W._AddFailure, BaseException) and not issubclass(W._AddFailure, Exception)       # category_B swallows Exception from the loader, never a BaseException

# hvc numerics replicate the released string: 3 of 4 reached, times 2 / 4 / 6 -> "75% of drives (n=4), typically within 3-5 min"
class A_:
    hvc_warm = {"urban": [(True, 2.0), (True, 4.0), (True, 6.0), (False, None)], "mixed": [], "mixed_highway": [], "highway": []}
nm = W.hvc_numerics(A_)
assert nm["hvc|urban|n"] == 4 and nm["hvc|urban|reached"] == 3 and nm["hvc|urban|reachedPct"] == 75 and nm["hvc|urban|p25Min"] == 3 and nm["hvc|urban|p75Min"] == 5
assert "hvc|mixed|n" not in nm and "hvc|highway_blend|n" not in nm

# hand-built drive: coolant 40 C at the first sample, 60 C afterwards; speed 36 km/h (0.01 km per s). Thinning f = 2, p = 1 drops the first coolant cell (k = 0): the anchor moves to 60 C > 50, the drive stops qualifying
cool = next(k for k, v in C.RAW_MAP.items() if v == "T_coolant"); spd = next(k for k, v in C.RAW_MAP.items() if v == "speed")
n = 12
fr = pd.DataFrame({"time": ["2026-01-01 00:00:%02d.000" % i for i in range(n)], cool: [40.0] + [60.0] * (n - 1), spd: [36.0] * n})
def one(frame):
    acc = C._RawAccum(); acc.add(frame, 1.0, "urban", "x", "x.csv")
    return acc
nat = one(fr)
assert len(nat.warm_curve["urban"]) == 1 and abs(nat.warm_curve["urban"][0][0] - 40.0) < 1e-9
t0 = PDD.thin_frame(fr.copy(), 2, 0); t1 = PDD.thin_frame(fr.copy(), 2, 1)
assert t0["time"].equals(fr["time"]) and t0[cool].notna().sum() == 6
assert len(one(t0).warm_curve["urban"]) == 1                      # p = 0 keeps k = 0: anchor and qualification unchanged
assert len(one(t1).warm_curve["urban"]) == 0                      # p = 1 drops the 40 C cell: first valid 60 C > 50, no longer a cold start
# row-level fact (spec 3(d)): a gated row >= 80 C
fr2 = fr.copy(); fr2[cool] = [40.0] * 4 + [85.0] * 8
r_n = W.rowlevel(C, fr2); r_t = W.rowlevel(C, PDD.thin_frame(fr2.copy(), 3, 1))
assert r_n[0] and r_n[1] == 4.0 and r_t[0] and r_t[1] >= r_n[1]

# the stored leaf layout and the generic carry (M651)
A = json.load(open("summary_arrays.json", encoding="utf-8"))
leaf = A["warmupCurve"].get("decimationBracket")
if leaf is not None:
    assert leaf["covers"] == ["warmupCurve", "hvcEngine80C"] and leaf["displayStatus"].startswith("not displayed") and set(leaf["strata"]) == {"fast", "slow"}
import ingest_core as IC
prev = copy.deepcopy(A); prev["warmupCurve"]["decimationBracket"] = {"marker": 1}
fresh = copy.deepcopy(prev); del fresh["warmupCurve"]["decimationBracket"]
carried = IC.carry_lost_leaves(fresh, prev, json.load(open("analyses/leaf_guard_rules.json", encoding="utf-8")))
assert "warmupCurve/decimationBracket" in carried and fresh["warmupCurve"]["decimationBracket"] == {"marker": 1}
print("test_m885_warmup_curve_decimation OK")
