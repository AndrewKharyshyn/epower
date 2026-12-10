"""M879 (analyses/M879_spec.md): known answers for the generator-traction reconstruction decimation bracket tool: the bracket definition, the read_csv shim (identity at f = 1, k mod f per column at f > 1, time untouched,
files outside the stratum untouched, usecols passed through, other pandas attributes delegated), the leaf classification, and the survival of a spliced bracket leaf through refresh_gtr_headline.refresh."""
import copy, json, os, sys, tempfile
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import numpy as np, pandas as pd
import gtr_recon_decimation as D

assert D._bracket({(2, 0): 12, (2, 1): 8, (3, 0): 15, (3, 1): 10, (3, 2): 10}, 10) == 2.0 and D._bracket({(2, 0): None}, 10) is None
assert D.kind_of("flows.fuelChem") == "duplicate" and D.kind_of("flows.genToBatt") == "supportOnly" and D.kind_of("split.urban.km") == "supportOnly" and D.kind_of("corpus.generator") == "rate" and D.kind_of("flows.etaTankToTraction") == "ratio" and D.kind_of("corpus.fGen") == "ratio" and D.kind_of("split.urban.fGen") == "ratio"

d = tempfile.mkdtemp(prefix="m879t_")
a = os.path.join(d, "a.csv"); b = os.path.join(d, "b.csv")
txt = "time,rpm,flow\n" + "\n".join("00:00:%02d.000,%s,%s" % (i, ("" if i == 3 else str(1000 + i)), str(i * 0.5)) for i in range(10)) + "\n"
for pth in (a, b):
    open(pth, "w", encoding="utf-8", newline="").write(txt)
orig = pd.read_csv(a)
S1 = D._Shim(["a.csv"], 1, 0)
pd.testing.assert_frame_equal(S1.read_csv(a), orig, check_exact=True)                    # f = 1 identity (G1 in miniature)
S2 = D._Shim(["a.csv"], 2, 1)
th = S2.read_csv(a)
assert list(th["time"]) == list(orig["time"]) and len(th) == len(orig)                    # time untouched, all rows kept
ok_rpm = orig["rpm"].dropna().reset_index()                                               # k numbered over the surviving values: keep k = 1, 3, 5 ...
assert sorted(th["rpm"].dropna().tolist()) == [v for k, v in enumerate(orig["rpm"].dropna().tolist()) if k % 2 == 1]
pd.testing.assert_frame_equal(S2.read_csv(b), orig, check_exact=True)                     # a file outside the stratum is untouched
assert list(S2.read_csv(a, usecols=lambda c: c in ("time", "rpm")).columns) == ["time", "rpm"]   # usecols passed through
assert S2.DataFrame is pd.DataFrame                                                       # other attributes delegated

# the bracket leaf survives refresh_gtr_headline.refresh (it assigns keys, never replaces the block)
import refresh_gtr_headline as R
import wire_gtr_seasonal as W
P = json.load(open("summary_arrays.json", encoding="utf-8"))
P["generatorTractionRecon"]["decimationBracket"] = {"marker": "kept"}
out = R.refresh(copy.deepcopy(P), W.load_merged())[0]
assert out["generatorTractionRecon"].get("decimationBracket") == {"marker": "kept"}
print("test_m879_gtr_recon_decimation OK")
