"""M930b known-answer tests (analyses/M930_spec.md item 2): the exposure-scenario status sentences are built from the gate objects, never typed.
Constructed gate objects (pass states, relative errors, integration gap) must appear in the text with their direction, unit and pass state; the shipped payload must equal the sentences rebuilt from analyses/M713/scenario_gates.json."""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, os.path.join(ROOT, "tools"))
import exposure_scenarios_block as B


def gates(g2_pass, g2_err, g2b_pass, g2b_err, gap, clean=False):
    return {"G-S2": {"pass": g2_pass, "startsBelow15C": {"relError": g2_err}, "ahShare_ge35": {"diffPoints": -5.6, "relError": -0.139}},
            "G-S2b": {"pass": g2b_pass, "gate": {"tolerance": "|hot share diff| <= 8 points and |starts below 15 C relative error| <= 15 %", "cleanHoldout": clean},
                      "startsBelow15C": {"relError": g2b_err}, "ahShare_ge35": {"diffPoints": -2.39, "relError": -0.198}},
            "integrationRule": {"relDiffOfMeans": {"ah_throughput": gap}}}


T = B.status_text(gates(False, 0.1781, True, 0.0, -0.0338))["notSupported"]
assert "(G-S2) fails the 15 % rule (simulated +17.8 % against" in T and "(G-S2b) passes it (0.0 %)" in T and "not a clean hold-out" in T, T
T2 = B.status_text(gates(True, 0.05, False, -0.32, -0.0338, clean=True))["notSupported"]
assert "(G-S2) passes the 15 % rule (simulated +5.0 %" in T2 and "(G-S2b) fails it (-32.0 %)" in T2 and "not a clean hold-out" not in T2, T2   # pass state and sign follow the objects
assert B.status_text(gates(False, 0.2, True, 0.0, -0.0338))["_integrationGap"] == "3.4 % lower"
assert B.status_text(gates(False, 0.2, True, 0.0, 0.021))["_integrationGap"] == "2.1 % higher"
BR = B.status_text(gates(False, 0.2, True, 0.0, -0.0338))["bracket"]
assert "-5.6 points in-sample, -2.4 points" in BR and "-14 % / -20 % relative" in BR, BR

# the shipped payload equals the sentences rebuilt from the registered gate object
G = json.load(open(os.path.join(ROOT, "analyses", "M713", "scenario_gates.json"), encoding="utf-8"))
A = json.load(open(os.path.join(ROOT, "summary_arrays.json"), encoding="utf-8"))["exposureScenarios"]
S = B.status_text(G)
for k in ("supported", "notSupported", "bracket", "index"):
    assert A["supportStatus"]["byGroup"][k] == S[k], k
assert A["integrationRule"]["note"].endswith("is %s on throughput" % S["_integrationGap"])
# direction, unit and pass state of the payload gates agree with the sentence
assert A["gates"]["G-S2 consistency check (in-sample)"] is G["G-S2"]["pass"] and A["gates"]["G-S2b month-blocked hold-out"] is G["G-S2b"]["pass"]
assert ("(G-S2) fails" in A["supportStatus"]["byGroup"]["notSupported"]) == (not G["G-S2"]["pass"])
# Director (M930b): the G-S2 verb must follow its criteria, not only the overall flag: pass == (|starts below 15 C error| <= 15 % and |Arrhenius error| <= 5 %)
_crit = abs(G["G-S2"]["startsBelow15C"]["relError"]) <= 0.15 and abs(G["G-S2"]["arrCycleAF_Ea50"]["relError"]) <= 0.05
assert G["G-S2"]["pass"] is _crit, (G["G-S2"]["pass"], _crit)
for stale in ("+28 %", "+32 %", "3.5 % lower", "-5.8 points", "-3.3 points"):
    assert stale not in json.dumps(A), stale
print("OK test_m930b_scenario_text")
