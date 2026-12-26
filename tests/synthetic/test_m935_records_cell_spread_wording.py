"""M935 known-answer test: the two legacy cell-spread notes of the Records tab (wording only): the generator source and the payload carry the new text and neither old phrase; the two records keep value, drive and disclosure;
the leaf splice is exact-prefix, idempotent and isolated; the language rules detect the old phrases and do not fire on the new text."""
import ast, json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import m935_records_wording_splice as W
import language_gate as lg

OLD_PHRASES = ["the defensible statistic", "collapses back to the ~10 mV resting baseline", "A polarization/thermal artifact, not divergence"]

# ---- the generator source: the tuple note of each row equals the splice constant (the next ingestion rebuilds the same text)
src = open(os.path.join(ROOT, "compute_summary_arrays.py"), encoding="utf-8").read()
tree = ast.parse(src)
got = {}
for n in ast.walk(tree):
    if isinstance(n, ast.Tuple) and len(n.elts) >= 4 and isinstance(n.elts[0], ast.Constant) and n.elts[0].value in W.ROWS and isinstance(n.elts[3], ast.Constant):
        got[n.elts[0].value] = n.elts[3].value
assert set(got) == set(W.ROWS), got.keys()
for k, (old, new) in W.ROWS.items():
    assert got[k] == new, k
for ph in OLD_PHRASES:
    assert ph not in src, ph

# ---- the payload: the notes start with the new text, keep the 'Set on' suffix, and no old phrase remains anywhere in the payload
raw = open(os.path.join(ROOT, "summary_arrays.json"), encoding="utf-8").read()
A = json.loads(raw)
for ph in OLD_PHRASES:
    assert ph not in raw, ph
for r in A["records"]:
    if r["metric"] in W.ROWS:
        old, new = W.ROWS[r["metric"]]
        n = r.get("former", r)["note"]                                                  # M976: the builder note stays with the former value
        assert n.startswith(new) and "Set on:" in n[len(new):] and r["value"] and r["drive"] and r["disclosure"]["winnerValidity"], r["metric"]

# ---- the splice: exact prefix, idempotent, isolated (on a copy)
import copy
rows = [copy.deepcopy(r) for r in A["records"] if r["metric"] in W.ROWS]
arr = {"records": [dict(r, note=W.ROWS[r["metric"]][0] + " Set on: x.") for r in rows]}
ch = W.apply(arr)
assert ch == ["/records/0/note", "/records/1/note"] and all(r["note"].startswith(W.ROWS[r["metric"]][1]) and r["note"].endswith(" Set on: x.") for r in arr["records"])
assert W.apply(arr) == []                                                                 # idempotent
bad = {"records": [dict(rows[0], note="Something else entirely.")]}
try:
    W.apply(bad)
    raise AssertionError("an unexpected note must STOP")
except SystemExit:
    pass

# ---- the language rules: old phrases detected, new text not
rules = {x.rid: x for x in lg.RULES}
for rid, ph in (("M935-cell-spread-defensible", OLD_PHRASES[0]), ("M935-cell-spread-collapses", OLD_PHRASES[1]), ("M935-cell-spread-artifact", OLD_PHRASES[2])):
    assert rules[rid].hits("... " + ph + " ..."), rid
for k, (old, new) in W.ROWS.items():
    for rid in ("M935-cell-spread-defensible", "M935-cell-spread-collapses", "M935-cell-spread-artifact"):
        assert not rules[rid].hits(new), (rid, k)
        assert lg.scan_text(new) == [], (k, lg.scan_text(new))
print("test_m935_records_cell_spread_wording: OK")
