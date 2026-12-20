"""M929b (analyses/M929bc_spec.md Rev 2, b3): the preflight SoC range scan is FLAG-ONLY. Known-answer tests on injected readers: out-of-range SoC samples
(outside [0, 100] %; 0 and 100 valid; NaN not counted) are reported per file, nothing is written, a reader that fails is a flag and not an exception, and
the flags never enter the preflight "ok" (a routine out-of-range sample must not block an ingestion)."""
import os, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import ingest_static_preflight as SP

data = {"a.csv": [50.0, 101.0, -1.0, float("nan"), 100.0, 0.0],      # 2 out of range; 100 and 0 are valid; NaN is not counted
        "b.csv": [10.0, 20.0, 99.9, 100.0],                          # clean: no entry
        "c.csv": None}                                               # no SoC column: skipped
rd = lambda p: data[os.path.basename(p)]
res = SP.scan_new_raw_soc(ROOT, files=["x/a.csv", "x/b.csv", "x/c.csv"], read_soc=rd)
assert len(res) == 1, res
r = res[0]
assert (r["file"], r["nSamples"], r["nOutOfRange"], r["min"], r["max"]) == ("a.csv", 5, 2, -1.0, 101.0), r
assert SP.scan_new_raw_soc(ROOT, files=[], read_soc=rd) == []

# a reader that raises is a flag, never an exception
def boom(p):
    raise OSError("unreadable")
bad = SP.scan_new_raw_soc(ROOT, files=["x/a.csv"], read_soc=boom)
assert len(bad) == 1 and bad[0]["file"] is None and "unreadable" in bad[0]["scanError"], bad

# nothing is written (the working directory listing is unchanged) and the real CSV reader handles a file with and without the SoC column
import soc_spike as SS
with tempfile.TemporaryDirectory() as d:
    p1, p2 = os.path.join(d, "20261201_010101.csv"), os.path.join(d, "20261201_020202.csv")
    open(p1, "w", encoding="utf-8").write("time,%s\n0,50\n1,101\n2,-3\n3,70\n" % SS.SOC_RAW_COL)
    open(p2, "w", encoding="utf-8").write("time,other\n0,1\n")
    before = sorted(os.listdir(d))
    real = SP.scan_new_raw_soc(ROOT, files=[p1, p2])
    assert sorted(os.listdir(d)) == before
    assert len(real) == 1 and real[0]["file"] == "20261201_010101.csv" and real[0]["nOutOfRange"] == 2 and real[0]["nSamples"] == 4, real

# flags are outside "ok": the static source of run() ANDs only the checks
src = open(os.path.join(ROOT, "tools", "ingest_static_preflight.py"), encoding="utf-8").read()
assert 'out["ok"] = all(c["ok"] for c in out["checks"])' in src and '"flags"' in src
assert 'out["checks"].append' in src and 'checks"].append({"name": "socRange"' not in src
print("test_m929b_preflight_soc_flag: OK")
