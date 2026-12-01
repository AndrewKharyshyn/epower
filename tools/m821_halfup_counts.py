"""M821 (analyses/M821_spec.md Rev 2, roadmap F21): scripted recount of candidate half-up comparisons for pm_start and pm_end, to test whether the M799 audit-prose
counts (107 and 132) are reproduced by any registered candidate. Candidate set frozen in the spec (C0..C3, C5, C6; C4 dropped); no candidate is added after the run.
Reads only analyses/M799_audit/drives_float.csv (registered floats rsf/ref and all-four floats asf/aef from the untracked audit scratch; its sha256 is recorded) and
analyses/M815_pm_peakmin_diagnostic.json (C1). Writes analyses/M821_halfup_counts.json. Usage: python tools/m821_halfup_counts.py"""
import hashlib, json, math, os, sys
from decimal import Decimal, ROUND_HALF_UP
import pandas as pd

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
os.chdir(ROOT)
TARGET = {"pm_start": 107, "pm_end": 132}            # the retracted audit-prose figures: identifiers of the claim under test, never results
even = lambda x: int(round(float(x)))
hup = lambda x: int(math.floor(float(x) + 0.5))
trunc_half = lambda x: int(float(x) + 0.5)           # int(x + 0.5): truncation toward zero
dec_half = lambda x: int(Decimal(repr(float(x))).quantize(Decimal(1), rounding=ROUND_HALF_UP))   # away from zero on ties
pre = lambda x: hup(round(float(x), 1))              # C5: half-up applied to the mean pre-rounded to 0.1 C

CSV = os.path.join("analyses", "M799_audit", "drives_float.csv")
d = pd.read_csv(CSV, encoding="utf-8")
cols = {"pm_start": ("rsf", "asf"), "pm_end": ("ref", "aef")}
out = {}
def cand(name, desc, f):
    res = {q: dict(zip(("nChanged", "nCompared"), f(q))) for q in cols}
    res["matches107and132"] = all(res[q]["nChanged"] == TARGET[q] for q in cols) and res["pm_start"]["nCompared"] == res["pm_end"]["nCompared"]
    out[name] = dict(description=desc, **res)
def cmp(q, base_col, base_fn, alt_col, alt_fn):
    rc, ac = cols[q]
    bc = rc if base_col == "R" else ac; lc = rc if alt_col == "R" else ac
    sub = d.dropna(subset=[bc, lc])
    return sum(1 for b, a in zip(sub[bc], sub[lc]) if base_fn(b) != alt_fn(a)), len(sub)
cand("C0", "recount on drives_float.csv floats: registered ties-to-even versus registered half-up", lambda q: cmp(q, "R", even, "R", hup))
m815 = json.load(open(os.path.join("analyses", "M815_pm_peakmin_diagnostic.json"), encoding="utf-8"))["results"]["H"]
cand("C1", "M815 reimplementation (read from the record): registered rule versus half-up", lambda q: (m815[q]["nChanged"], m815[q]["nCompared"]))
cand("C2", "all-four floats: ties-to-even versus half-up", lambda q: cmp(q, "A", even, "A", hup))
cand("C3", "registered ties-to-even versus all-four half-up (the combined change)", lambda q: cmp(q, "R", even, "A", hup))
cand("C5", "registered ties-to-even versus half-up applied to the mean pre-rounded to 0.1 C", lambda q: cmp(q, "R", even, "R", pre))
cand("C6a", "registered ties-to-even versus int(x + 0.5) (truncation toward zero)", lambda q: cmp(q, "R", even, "R", trunc_half))
cand("C6b", "registered ties-to-even versus Decimal ROUND_HALF_UP (ties away from zero)", lambda q: cmp(q, "R", even, "R", dec_half))
rec = {"spec": "analyses/M821_spec.md Rev 2", "candidatesFrozenBeforeRun": ["C0", "C1", "C2", "C3", "C5", "C6a", "C6b"], "c4": "dropped (undefined as written)",
       "inputs": {"drives_float.csv": {"sha256": hashlib.sha256(open(CSV, "rb").read()).hexdigest(), "rows": int(len(d))},
                  "build_float.py": {"sha256": hashlib.sha256(open(os.path.join("analyses", "M799_audit", "build_float.py"), "rb").read()).hexdigest()},
                  "M815_record": {"sha256": hashlib.sha256(open(os.path.join("analyses", "M815_pm_peakmin_diagnostic.json"), "rb").read()).hexdigest()}},
       "targetUnderTest": "the two M799 audit-prose counts (identifiers of retracted prose, not results)", "candidates": out,
       "anyMatch": any(v["matches107and132"] for v in out.values())}
rec["closure"] = ("a candidate reproduces both counts on one population: a targeted blind audit is required before they are citable" if rec["anyMatch"] else
                  "not reproduced by the registered candidates C0 to C6; the defining comparison is unknown; do not cite; the script-written R-versus-H counts (M815) stand")
with open(os.path.join("analyses", "M821_halfup_counts.json"), "w", encoding="utf-8", newline="\n") as f:
    json.dump(rec, f, ensure_ascii=False, indent=1)
for k, v in out.items():
    print(k, v["pm_start"], v["pm_end"], v["matches107and132"])
print(rec["closure"])
