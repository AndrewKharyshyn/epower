"""M863 known-answer test: the inventory classifies a synthetic payload with planted cadence treatments correctly (no corpus number is read)."""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import cadence_inventory as CI

A = {"meta": {"x": 1},
     "regen": {"b_nat": {"pp": 1.2}, "note": "decimation factors 2 and 3"},
     "loggerCadence": {"effectOnKeys": "quantified by an emulated sampling-sensitivity study (M379b)"},
     "strata": {"fast": {"n": 3}, "slow": {"n": 4}},
     "textOnly": {"note": "logger polling cadence may matter"},
     "plain": {"a": 1, "b": [1, 2, 3]},
     "powerPeakTemperature": {"v": 1}, "allYearModel": {"v": 2}}
rows = CI.inventory(A)
assert rows["regen"]["treatment"] == "decimationBracket"
assert rows["loggerCadence"]["treatment"] == "emulation"
assert rows["strata"]["treatment"] == "regimeStrata"
assert rows["textOnly"]["treatment"] == "cadenceTextOnly"
assert rows["plain"]["treatment"] == "none" and "meta" not in rows
assert rows["powerPeakTemperature"]["rank"] == 1 and rows["allYearModel"]["rank"] == 8 and rows["plain"]["rank"] is None
print("OK test_m863_inventory")
