"""M877 (analyses/M877_spec.md): known answers for the socEpisodes decimation bracket tool: the bracket definition (max over f of the mean over phases), the per-drive tally diagnostics,
the flattening of the stored block (the unreachable leaves are present), and the effect of thinning on an engine-state tally of a hand-built 1 Hz frame."""
import os, sys, json
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import soc_episodes_decimation as D
import powerduration_decimation as PDD
import engine_on_rule as R

# bracket: f=2 phases (|10-12|, |10-8|) mean 2; f=3 phases (|10-15|, 0, |10-10|) mean 5/3 -> max over f = 2
assert D._bracket({(2, 0): 12, (2, 1): 8, (3, 0): 15, (3, 1): 10, (3, 2): 10}, 10) == 2.0
assert D._bracket({(2, 0): 10, (2, 1): 10}, 10) == 0.0 and D._bracket({(2, 0): None}, 10) is None

# tally diagnostics: one head flip, one drive turning unknown, loggedS unchanged, throughput relative change 0.1
nat = {"a": {"eonHead": False, "eonTail": False, "throughputPp": 100.0, "loggedS": 50}, "b": {"eonHead": True, "eonTail": False, "throughputPp": 10.0, "loggedS": 50}}
thin = {"a": {"eonHead": True, "eonTail": False, "throughputPp": 90.0, "loggedS": 50}, "b": {"eonHead": None, "eonTail": False, "throughputPp": 10.0, "loggedS": 50}}
d = D._drive_diag(nat, thin)
assert d["nDrives"] == 2 and d["headFlips"] == 1 and d["becameUnknown"] == 1 and d["loggedSChanged"] == 0 and abs(d["throughputRelChangeP95"] - 0.095) < 1e-9, d

# thinning reaches the engine state of a 10 s boundary window: rpm sample >400 only at an odd index of a 1 Hz frame; f=2 phase 0 keeps k even -> the window may lose the engine-on sample
fr = pd.DataFrame({"rpm": [0.0, 0, 0, 0, 0, 0, 0, 0, 0, 900.0]})
assert bool(R.engine_on(fr["rpm"].to_numpy()).any())
t0, t1 = PDD.thin_frame(fr, 2, 0), PDD.thin_frame(fr, 2, 1)
a0 = bool(R.engine_on(t0["rpm"].to_numpy()).any()); a1 = bool(R.engine_on(t1["rpm"].to_numpy()).any())
assert (a0, a1) != (True, True), "a single sample must be lost under one of the two phases"

# the stored block flattens, the unreachable leaves are present and finite
A = json.load(open("summary_arrays.json", encoding="utf-8"))["socEpisodes"]
L = D.flatten(A)
assert L["pair|excludedDrive"] == 7 and L["pair|eligible"] + L["pair|engineOnBoundary"] + L["pair|engineStateUnknown"] + 14 == A["nPairsTotal"]
assert isinstance(L["informativeStrata"], tuple) and "E|falsified" in L and any(k.endswith("|swing") for k in L)
print("test_m877_soc_episodes_decimation OK")
