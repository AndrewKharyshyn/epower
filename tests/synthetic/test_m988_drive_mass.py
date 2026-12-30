"""M988 known answers: per-drive mass from the belt pattern, class-mean fallback, frozen rows, range order and the stop on a row that left the master."""
import os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, ROOT)
import drive_mass as D

ALL = {"P": 1, "L": 1, "C": 1, "R": 1}
NONE = {"P": 0, "L": 0, "C": 0, "R": 0}
REAR_RIGHT = {"P": 0, "L": 0, "C": 0, "R": 1}
means = D.class_means([("urban", NONE), ("urban", ALL), ("highway", NONE), ("mixed", None)])
assert means["urban"][1] == round((0 + 55.075 + 35 + 27.5 + 17.25) / 2, 3)
assert means["highway"] == [0.0, 0.0, 0.0]
assert means["mixed"] == means["unknown"]                                            # no mixed drive with a pattern: the all-drive mean
r = D.mass_row("a", "urban", NONE, means)
assert (r["source"], r["mass_low"], r["mass_kg"], r["mass_high"]) == ("belt", 1797.0, 1843.5, 1890.0)
assert D.mass_row("b", "highway", ALL, means)["mass_kg"] == round(1750 + 83.5 + 55.075 + 35 + 27.5 + 17.25 + 52.5, 1)
assert D.mass_row("c", "urban", REAR_RIGHT, means)["mass_kg"] == round(1750 + 83.5 + 17.25 + 10, 1)
f = D.mass_row("d", "urban", None, means)
assert f["source"] == "class-mean" and f["mass_kg"] == round(1750 + 83.5 + means["urban"][1] + 10, 1)
# frozen rows: a later build keeps old values even when the pattern would now differ, and only appends
t1, n1 = D.extend(None, ["a", "b"], {"a": "urban", "b": "highway"}, {"a": NONE, "b": NONE}, means)
t2, n2 = D.extend(t1, ["a", "b", "c"], {"a": "urban", "b": "highway", "c": "urban"}, {"a": ALL, "c": ALL}, means)
assert (n1, n2) == (2, 1) and t2.iloc[:2].equals(t1) and list(t2["file"]) == ["a", "b", "c"]
assert D.check(t2, ["a", "b", "c"]) == [] and D.check(t2, ["a", "b"]) != []
try:
    D.extend(t2, ["a"], {"a": "urban"}, {}, means)
    raise SystemExit("a row that left the master must stop")
except D.Stop:
    pass
print("test_m988_drive_mass OK")
