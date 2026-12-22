"""M943 known-answer tests (analyses/M943_spec.md): the registry of the plausibility limits that raw readers apply on their own, the band counts against the shared table, and the flag-only preflight scan."""
import os
import sys

import numpy as np

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import json
import reader_limits as RL
import sample_bounds as SB
import ingest_static_preflight as SP

reg = RL.load()
# 1. every registered limit is still in its reader's source (a changed limit means the registry must be re-read)
assert RL.registry_problems() == [], RL.registry_problems()
assert len(reg["limits"]) >= 60 and all(e["channel"] in SB.BOUNDS for e in reg["limits"])

# 2. the recorded inventory (M939 master): every reader limit has an empty band against the table, from the counts alone
inv = json.load(open(os.path.join(ROOT, reg["scanFile"]), encoding="utf-8"))
assert inv["nDrives"] == 878 and inv["boundsTableSha256"] == SB.table_sha256()


def key(x):
    return str(int(x)) if float(x) == int(x) else str(float(x))


def count(c, side, x):
    d = inv["counts"][c][side]
    for k in (key(x), str(float(x))):
        if k in d:
            return d[k]["samples"]
    return None


known = {(k["file"], k["channel"]): k["samplesInBand"] for k in reg["knownDifferences"]["items"]}
assert sorted(known.values()) == [10, 13, 15, 18, 20], known
seen = {}
checked = 0
for e in reg["limits"]:
    c = e["channel"]
    if c not in inv["counts"]:
        continue
    tlo, thi = SB.BOUNDS[c]["lo"], SB.BOUNDS[c]["hi"]
    for side, rdr, tbl in (("above", e["hi"], thi), ("below", e["lo"], tlo)):
        a, b = count(c, side, rdr), count(c, side, tbl)
        if a is None or b is None:
            continue                      # a threshold not scanned (the table bound itself is not a candidate for some channels)
        if (e["file"], c) in known and side == "above":
            seen[(e["file"], c)] = abs(a - b)                      # the one documented difference: scenario_frame keeps the 107 C artefacts of the pack probes and the battery intake
            continue
        assert a == b, "%s %s %s: reader limit %s and table %s disagree on %d samples" % (e["file"], c, side, rdr, tbl, abs(a - b))
        checked += 1
assert seen == known, (seen, known)                                   # the documented counts equal the recorded inventory
assert checked >= 40, checked

# 3. band_counts known answers
v = np.array([100.0, 600.0, 950.0, 1200.0, np.nan])
bc = RL.band_counts("I", v, reg)
assert RL.band_counts("I", v, reg)["energy_mc_precompute.py"] == 1, RL.band_counts("I", v, reg)           # 600: the table drops it, the +-900 copy keeps it
assert "tools/m902_warmup_factors.py" not in RL.band_counts("I", v, reg)                                    # +-500 equals the table
assert RL.band_counts("I", np.array([0.0, 10.0, -400.0]), reg) == {}
assert RL.band_counts("speed", np.array([150.0, 200.0]), reg).get("raw_temp_pass.py") == 1                  # 200 km/h: the table drops it, the 0..260 reader keeps it
assert RL.band_counts("T_intake", np.array([-100.0, 20.0, 85.0]), reg).get("raw_temp_pass.py") == 1        # -100 is the not-available code (excluded); 85 C: table keeps, the 0..80 reader drops
assert RL.band_counts("nonexistent", v, reg) == {}

# 4. the preflight scan: flag only, injected files
flags = SP.scan_new_raw_limit_bands(ROOT, files=["x/a.csv", "x/b.csv"], read_cols=lambda p: {"I": np.array([10.0, 600.0])} if p.endswith("a.csv") else {"I": np.array([10.0, 20.0])})
assert len(flags) == 1 and flags[0]["file"] == "a.csv" and flags[0]["channel"] == "I" and flags[0]["readersDisagreeingWithTheTable"].get("energy_mc_precompute.py") == 1, flags
assert SP.scan_new_raw_limit_bands(ROOT, files=[], read_cols=lambda p: {}) == []
bad = SP.scan_new_raw_limit_bands(ROOT, files=["x/a.csv"], read_cols=lambda p: (_ for _ in ()).throw(RuntimeError("boom")))
assert len(bad) == 1 and "scanError" in bad[0]
src = open(os.path.join(ROOT, "tools", "ingest_static_preflight.py"), encoding="utf-8").read()
assert 'out["ok"] = all(c["ok"] for c in out["checks"])' in src and '"readerLimitBands"' in src          # flags stay outside "ok"
print("test_m943_reader_limits: OK")
