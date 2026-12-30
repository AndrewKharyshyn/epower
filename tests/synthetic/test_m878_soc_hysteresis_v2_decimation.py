"""M878 (analyses/M878_spec.md): known answers for the socHysteresisV2 corpus-table bracket tool: the bracket definition, the text-level thinning of CSV bytes (kept cells keep their exact text, dropped cells are
blanked, the time column is untouched, f = 1 is the identity), and the stored block's frozen basis."""
import io, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import soc_hysteresis_v2_decimation as D
import powerduration_decimation as PDD
import m119v2_model as M

assert D._bracket({(2, 0): 12, (2, 1): 8, (3, 0): 15, (3, 1): 10, (3, 2): 10}, 10) == 2.0 and D._bracket({(2, 0): None}, 10) is None

# hand-built 1 Hz CSV: rpm on at seconds 3 and 4 only (a 2 s run), a value with a long decimal text, a gap
rpm = ["0", "0", "0", "850.123456789", "900.5", "0", "", "0"]
raw = ("time," + M.RPM_COL + "\n" + "\n".join("00:00:%02d.000,%s" % (i, v) for i, v in enumerate(rpm)) + "\n").encode("utf-8")
same = pd.read_csv(io.BytesIO(D.thin_bytes(raw, 1, 0)), low_memory=False)
orig = pd.read_csv(io.BytesIO(raw), low_memory=False)
pd.testing.assert_frame_equal(same, orig, check_exact=True)                              # f = 1 identity (G1 in miniature)
for p in (0, 1):
    th = pd.read_csv(io.BytesIO(D.thin_bytes(raw, 2, p)), low_memory=False)
    assert list(th["time"]) == list(orig["time"])                                       # time untouched
    kept = th[M.RPM_COL].notna()
    assert int(kept.sum()) == int(np.ceil((orig[M.RPM_COL].notna().sum() - p) / 2)), (p, int(kept.sum()))
    ok = th[M.RPM_COL][kept].to_numpy(); src = orig[M.RPM_COL].to_numpy()
    assert all(v in src for v in ok)                                                    # kept values are bit-for-bit the original values
# the 2 s run is split by thinning at one phase and the other: exactly one of the two keeps only one of the two on samples
n_on = [int((pd.read_csv(io.BytesIO(D.thin_bytes(raw, 2, p)), low_memory=False)[M.RPM_COL] > 800).sum()) for p in (0, 1)]
assert sorted(n_on) == [1, 1] and int((orig[M.RPM_COL] > 800).sum()) == 2, n_on
# the stored block basis
A = json.load(open("summary_arrays.json", encoding="utf-8"))["socHysteresisV2"]
# M984: the block was refitted on 948 drives (owner request); the M878 bracket in analyses/ stays on the 606-drive frozen basis
assert A["nDrivesCovered"] == 948 and A["frozenBasis"] is False and A["nStartAtRisk"] == 615258
print("test_m878_soc_hysteresis_v2_decimation OK")
