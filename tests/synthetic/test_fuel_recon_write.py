"""M961 (audit A7): fuel_recon --all writes exactly the computed set, and fails closed (file untouched) on a missing or unreadable raw file or an empty result; a file-argument run keeps the upsert."""
import os, sys, tempfile
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT)
import pandas as pd
import fuel_recon as F

d = tempfile.mkdtemp()
F.MASTER = os.path.join(d, "m.csv")
F.BASE = d + os.sep
row = lambda f: {"file": f, "drive_type": "city", "date": "2026-01-01"}
files = lambda: list(pd.read_csv(F.MASTER)["file"])
F.upsert_master([row("a.csv"), row("b.csv")])
F.upsert_master([row("c.csv")])
assert files() == ["a.csv", "b.csv", "c.csv"]
F.replace_master([row("b.csv"), None])
assert files() == ["b.csv"] and not os.path.exists(F.MASTER + ".tmp")

def stops(fn, *a):
    before = open(F.MASTER, encoding="utf-8").read()
    try:
        fn(*a)
    except SystemExit:
        assert open(F.MASTER, encoding="utf-8").read() == before
        return True
    return False

assert stops(F.replace_master, [None])
assert stops(F.all_targets, ["nope.csv"])
open(os.path.join(d, "empty.csv"), "w", encoding="utf-8").close()
assert stops(F.all_targets, ["empty.csv"])
with open(os.path.join(d, "nofuel.csv"), "w", encoding="utf-8") as h:
    h.write("time,Engine RPM\n")
assert F.all_targets(["nofuel.csv"]) == []
print("OK test_fuel_recon_write")
