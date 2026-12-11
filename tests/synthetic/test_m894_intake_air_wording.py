"""M894 (analyses/M894_spec.md Rev 2): the warmupPoints third value is the HV-battery intake-air flag, never an engine cold start. Known answers: the old wording fires the rule, the new and the legitimate wording stay silent;
no COLD_START_C remains in the Python sources; the renamed constant keeps the value 30; the analyzer differs from the pre-rename source only by names (AST check on a rename map when the backup is given)."""
import ast, glob, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT)
import language_gate as L
import compute_summary_arrays as C

RID = "M894-intake-air-flag-wording"
for old in ["Cold-start flag (warmupPoints) maps NaN to False = no data, not warm.", "the warmupPoints cold-start flag is set when T_intake is below 30 C",
            "T_intake is the intake air; the engine-coolant cold start threshold of 30 C", "intake air below the engine-coolant threshold"]:
    assert RID in L.scan_text(old), old
for ok in ["the warmupPoints cold flag is the HV-battery intake-air mean below 30 C, not an engine cold start",
           "The warmupPoints third value (HV-battery intake air below 30 C; not an engine cold start) maps NaN to False, so False means no data or intake air at or above 30 C.",
           "the warm-up curve uses a 50 C engine-coolant cold start ceiling on the first logged coolant sample", "coolant bands at the onset sample are start context only",
           "HV battery intake-air temperature logged on 270 drives"]:
    assert RID not in L.scan_text(ok), ok

assert C.BATTERY_INTAKE_AIR_COLD_C == 30.0 and not hasattr(C, "COLD_START_C")
bad = []
for p in glob.glob("*.py") + glob.glob("tools/*.py") + glob.glob("tests/**/*.py", recursive=True):
    if os.path.abspath(p) == os.path.abspath(__file__):
        continue
    if "COLD_START_C" in open(p, encoding="utf-8").read().replace("BATTERY_INTAKE_AIR_COLD_C", ""):
        bad.append(p)
assert not bad, bad
# R6: the semantic gate does not scan Python sources, docs or data_health.json: the old phrase must not survive there (history files are excluded)
hits = []
for p in glob.glob("*.py") + glob.glob("tools/*.py") + glob.glob("docs/*.md") + ["data_health.json"]:
    if os.path.abspath(p) == os.path.abspath(__file__) or not os.path.exists(p):
        continue
    t = open(p, encoding="utf-8").read().lower()
    if "cold-start flag" in t.replace("language_gate", ""):
        hits.append(p)
assert hits in ([], ["language_gate.py"]), hits                                   # language_gate.py quotes the old phrase inside the rule that forbids it
bk = os.environ.get("XT_M894_BACKUP")
if bk:                                                                          # name-only check: AST of the pre-rename source equals the current AST after mapping the new names back
    class _Map(ast.NodeTransformer):
        def visit_Name(self, n):
            n.id = {"BATTERY_INTAKE_AIR_COLD_C": "COLD_START_C", "intake_below_30c": "cold"}.get(n.id, n.id); return n
    a = ast.dump(_Map().visit(ast.parse(open("compute_summary_arrays.py", encoding="utf-8").read())))
    b = ast.dump(ast.parse(open(bk, encoding="utf-8").read()))
    assert a == b, "AST differs beyond the rename"
print("test_m894_intake_air_wording OK")
