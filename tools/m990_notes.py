"""M990: splice the builder's mass wording into summary_arrays.json (mass provenance entry, assumptions registry, descent note, mass model block). Values come from the builder; no other leaf changes."""
import json, sys

sys.path.insert(0, ".")
sys.path.insert(0, "tools")
import pandas as pd
import compute_summary_arrays as C
import build_assumptions_registry as R

raw = open("summary_arrays.json", "rb").read().decode("utf-8")
A = json.loads(raw)
dm = pd.read_csv("drive_" + "master.csv", low_memory=False)
prov = A["constantProvenance"]
items = [(("MASS_PER_DRIVE_KG" if k == "MASS_BY_DRIVE_TYPE_KG" else k), (C.CONSTANT_PROVENANCE["MASS_PER_DRIVE_KG"] if k == "MASS_BY_DRIVE_TYPE_KG" else v)) for k, v in prov.items()]
A["constantProvenance"] = dict(items)
src = open("compute_summary_arrays.py", encoding="utf-8").read()
i = src.index("'note': ('capture fraction is pack charge energy")
j = src.index("')}", i)
A["mountainPattern"]["descentBudget"]["note"] = eval("(" + src[i + len("'note': ("):j] + "')")
A["regenCaptureMeta"]["massModel"] = C._mass_model_block(dm)
E = R.build(json.load(open("summary_config.json", encoding="utf-8")), A)
new = {e["id"]: e for e in E}["mass_kg"]
entries = A["assumptionsRegistry"]["entries"]
entries[[e["id"] for e in entries].index("mass_kg")] = new
open("summary_arrays.json", "w", encoding="utf-8", newline="\n").write(json.dumps(A, ensure_ascii=False, indent=1))
print(A["regenCaptureMeta"]["massModel"])
