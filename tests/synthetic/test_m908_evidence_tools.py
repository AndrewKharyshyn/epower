"""M913: unit tests (known answers on toy inputs) for tools/m908_state_diff.py (build_report and helpers) and tools/m908_fuel_channel_check.py (file_row, unit_of, raw_names).
No repository file is read or written (the tools' main() functions are not run)."""
import os, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, ROOT)
import m908_state_diff as SD

# ---------------------------------------------------------------- state diff
assert SD.get({"a": {"b": [10, 20]}}, "a/b/1") == 20 and SD.get({"a": 1}, "a/b") is None and SD.get({"a": [1]}, "a/5") is None
assert SD.inside(5, [1, 10]) is True and SD.inside(11, [1, 10]) is False and SD.inside(None, [1, 10]) is None and SD.inside(5, None) is None
assert SD.margin({"n": 250, "drives": 4, "days": None}, {"n": 200, "drives": 10, "days": 5}) == {"n": 50, "drives": -6, "days": None} and SD.margin(None, {"n": 1}) is None


def row(fast, slow, status, eff, ci, comp=None):
    g = lambda n, dr, dy, st, sup: {"n": n, "drives": dr, "days": dy, "status": st, "ciSuppressed": sup}
    return {"status": status, "eff": eff, "ci95": ci, "n": comp, "groups": {"fast": g(*fast), "slow": g(*slow)}}


def payload(rows, held, cells):
    return {"regenDisplayV2Compiled": {"support": {"minStrictIntervals": 200, "minDrives": 10, "minDays": 5},
                                       "cohorts": {"all": {"views": {"temperature": {"bySoc": {"all": {"rows": rows}}}}}}, "heldCells": [{"key": k} for k in held]},
            "bmsPowerMapComposite": {"input": {"cells": cells}}}


h = payload({"a": row((250, 12, 4, "ok", False), (10, 1, 1, "thin", True), "shown", 50.0, [40, 60]),
             "b": row((300, 20, 9, "ok", False), (5, 1, 1, "thin", True), "shown", 55.0, [50, 60])},
            ["k1", "k2"], {"c1": {"reason": "fewer than 10 drives"}, "c2": {"reason": "same"}})
a = payload({"a": row((250, 12, 6, "ok", False), (10, 1, 1, "thin", True), "shown", 52.0, [41, 61]),           # status unchanged: not listed
             "b": row((300, 20, 9, "ok", True), (5, 1, 1, "thin", True), "shown", 70.0, [66, 74])},            # ciSuppressed changed: listed, new point outside the old interval
            ["k2", "k3"], {"c1": {"reason": None}, "c2": {"reason": "same"}})
rep = SD.build_report(h, a)
assert rep["floors"] == {"n": 200, "drives": 10, "days": 5}
assert [r["cell"] for r in rep["regenRows"]] == ["all/temperature/all/b"] and rep["nRegenRowsChanged"] == 1
r0 = rep["regenRows"][0]
assert r0["newPointInsideHeadInterval"] is False and r0["fastMeetsFloors"] is True and r0["fastFloorMargins"] == {"n": 100, "drives": 10, "days": 4}
assert rep["heldCells"] == {"head": ["k1", "k2"], "now": ["k2", "k3"], "left": ["k1"], "entered": ["k3"]}
assert rep["bmsCells"] == [{"cell": "c1", "headReason": "fewer than 10 drives", "nowReason": None}] and rep["nBmsCellsChanged"] == 1
assert "singles" not in rep
h2 = dict(h, other={"x": {"y": 1}})
a2 = dict(a, other={"x": {}})
rep2 = SD.build_report(h2, a2, ["other/x/y", "bmsPowerMapComposite/input/cells/c1/reason", "z/decimationBracket/q"])
assert [s["path"] for s in rep2["singles"]] == ["other/x/y"] and rep2["singles"][0]["presentAncestor"] == "other/x" and rep2["singles"][0]["head"] == 1

# ---------------------------------------------------------------- fuel channel check
import m908_fuel_channel_check as FC
assert FC.unit_of("Fuel (L/h)") == "L/h" and FC.unit_of("no unit") is None
with tempfile.TemporaryDirectory() as d:
    for n in ("2026-12-01_19-55-00.csv", "20261202_074012.csv", "20261202 074012.csv", "readme.txt"):
        open(os.path.join(d, n), "w", encoding="utf-8").close()
    assert FC.raw_names(d) == {"20261201_195500.csv": "2026-12-01_19-55-00.csv", "20261202_074012.csv": "20261202_074012.csv"} or \
        set(FC.raw_names(d)) == {"20261201_195500.csv", "20261202_074012.csv"}, FC.raw_names(d)
    P, A = "Fuel P (L/h)", "Fuel A (L/h)"

    def mk(name, cols):
        p = os.path.join(d, name)
        n = len(next(iter(cols.values())))
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(",".join(cols) + "\n")
            for i in range(n):
                f.write(",".join("" if cols[c][i] is None else str(cols[c][i]) for c in cols) + "\n")
        return p
    v = [0.0, 1.0, 2.5] * 5                                                            # 15 samples, 5 zeros
    r, same = FC.file_row("f1", mk("f1.csv", {P: v, A: v}), True, P, A)
    assert same is True and r["columnRead"] == "primary" and r["nNumeric"] == 15 and r["shareZeroOfNumeric"] == round(5 / 15, 4) and r["droppedByEngine"] is False
    assert r["status"].startswith("ok") and r["unitPrimary"] == "L/h" and r["inClosureTable"] is True and r["max"] == 2.5 and r["constant"] is False
    r, same = FC.file_row("f2", mk("f2.csv", {P: v, A: [x + 1 for x in v]}), False, P, A)
    assert same is False and r["inClosureTable"] is False                                 # both columns, not equal
    r, same = FC.file_row("f3", mk("f3.csv", {A: v}), True, P, A)
    assert same is None and r["columnRead"] == "alias" and r["hasPrimary"] is False and r["status"].startswith("ok")
    r, same = FC.file_row("f4", mk("f4.csv", {"other": v}), True, P, A)
    assert r["columnRead"] is None and r["status"].startswith("no fuel-rate column") and "nNumeric" not in r
    r, same = FC.file_row("f5", mk("f5.csv", {"t": [1, 2, 3], P: [1.0, None, 2.0]}), True, P, A)
    assert r["droppedByEngine"] is True and r["status"].startswith("fewer than 10") and r["shareMissing"] == round(1 / 3, 4)
    r, same = FC.file_row("f6", mk("f6.csv", {P: [3.0] * 12}), True, P, A)
    assert r["constant"] is True
print("test_m908_evidence_tools: OK")
