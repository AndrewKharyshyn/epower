"""M886 (analyses/M886_spec.md Rev 2): known answers for the fuel warm-up decimation bracket tool: the bracket definition, kinds and tiers, the shim on a hand-built CSV (f = 1 identity, k mod f per column,
time untouched, hits counted, pass-through reads counted), the capture-anchor replacement matching exactly once, a hand-built trip in which thinning moves t0 (hand-computed), the merge-fact checker, the stored leaf layout and the generic carry."""
import copy, json, os, sys, tempfile
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import fuel_warmup_decimation as W
import powerduration_decimation as PDD

assert W._bracket({(2, 0): 12, (2, 1): 8, (3, 0): 15, (3, 1): 10, (3, 2): 10}, 10) == 2.0 and W._bracket({(2, 0): None}, 10) is None
assert W.kind_of("g|all|<40C|h300|timeCum|30|est") == "litres" and W.kind_of("g|all|<40C|iv|0|est") == "litresPerHundredKm" and W.kind_of("g|all|<40C|h300|timeCum|30|n") == "supportOnly"
strs = {"g|all|<40C|h300|timeCum|30|status": "pointwise CI|ci=True"}
assert W.tier_of("g|all|<40C|h300|timeCum|30|est", strs) == "pointwise CI" and W.tier_of("top|nCurves", strs) == "top"

# the capture anchor matches exactly once in the released source
src = open(W.SRC, encoding="utf-8").read()
assert src.count(W.ANCHOR) == 1

# the shim on a hand-built CSV: a file of the stratum is thinned and counted; another file is passed through
d = tempfile.mkdtemp(prefix="m886t_")
fa_, fb_ = os.path.join(d, "a.csv"), os.path.join(d, "b.csv")
n = 12
pd.DataFrame({"time": ["00:00:%02d.000" % i for i in range(n)], "v": [float(i) for i in range(n)], "w": [1.0] * n}).to_csv(fa_, index=False)
pd.DataFrame({"time": ["00:00:%02d.000" % i for i in range(n)], "v": [float(i) for i in range(n)]}).to_csv(fb_, index=False)
sh = W._Shim([fa_], 2, 1)
x = sh.read_csv(fa_, usecols=["time", "v"], low_memory=False)
assert list(x["v"].dropna()) == [1.0, 3.0, 5.0, 7.0, 9.0, 11.0] and x["time"].tolist() == ["00:00:%02d.000" % i for i in range(n)] and len(x) == n
y = sh.read_csv(fb_, usecols=["time", "v"], low_memory=False)
assert y["v"].notna().all() and sh.passthrough == 1 and sum(sh.hits.values()) == 1
sh1 = W._Shim([fa_], 1, 0)
assert sh1.read_csv(fa_, usecols=["time", "v"])["v"].notna().all() and not sh1.hits

# t0 (first sample with rpm > 400 and flow > 0) moves under thinning: rpm 500 only at k = 1 -> at p = 0 (k = 0, 2, ..) the rpm cell is dropped, so the first sample with rpm > 400 is later (hand-computed)
rpm = [0, 500, 500, 500, 500, 500, 500, 500]
th0 = PDD.thin_frame(pd.DataFrame({"time": list(range(8)), "rpm": rpm}), 2, 0)       # keeps k = 0, 2, 4, 6 -> rpm 0, 500, 500, 500 at rows 0, 2, 4, 6
th1 = PDD.thin_frame(pd.DataFrame({"time": list(range(8)), "rpm": rpm}), 2, 1)       # keeps k = 1, 3, 5, 7 -> rpm 500 at rows 1, 3, 5, 7
f0 = next(i for i, v in enumerate(th0["rpm"]) if v > 400); f1 = next(i for i, v in enumerate(th1["rpm"]) if v > 400)
assert (f0, f1) == (2, 1)

# the merge-fact checker: a thinned trace that turns a native NaN into a value is flagged; sums of capped dt must not grow
nat = {"traces": {"r": {"t": np.array([0, 1, 2, 3]), "nan": {c: np.array([False, True, False, False]) for c in ("rpm", "coolant", "oil", "spd")}, "sumcap": 3.0, "spdSrc": "VCM"}}}
ok = {"traces": {"r": {"t": np.array([0, 2]), "nan": {c: np.array([False, False]) for c in ("rpm", "coolant", "oil", "spd")}, "sumcap": 2.0, "spdSrc": "VCM"}}}
bad = {"traces": {"r": {"t": np.array([1, 2]), "nan": {c: np.array([False, False]) for c in ("rpm", "coolant", "oil", "spd")}, "sumcap": 3.5, "spdSrc": "VCM"}}}
assert W.check_merge(nat, ok, {"r"}) == ([], [])
b5, b6 = W.check_merge(nat, bad, {"r"})
assert b5 == ["r"] and ("r", "rpm") in b6

# the stored leaf layout and the generic carry (M651)
A = json.load(open("summary_arrays.json", encoding="utf-8"))
leaf = A["fuelWarmup"].get("decimationBracket")
if leaf is not None:
    assert leaf["covers"] == ["fuelWarmup"] and leaf["displayStatus"].startswith("not displayed") and set(leaf["strata"]) == {"fast", "slow"} and leaf["fullTable"]["sha256"]
import ingest_core as IC
prev = copy.deepcopy(A); prev["fuelWarmup"]["decimationBracket"] = {"marker": 1}
fresh = copy.deepcopy(prev); del fresh["fuelWarmup"]["decimationBracket"]
carried = IC.carry_lost_leaves(fresh, prev, json.load(open("analyses/leaf_guard_rules.json", encoding="utf-8")))
assert "fuelWarmup/decimationBracket" in carried and fresh["fuelWarmup"]["decimationBracket"] == {"marker": 1}
print("test_m886_fuel_warmup_decimation OK")
