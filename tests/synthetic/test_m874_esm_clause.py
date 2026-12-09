#!/usr/bin/env python3
"""M874 (analyses/M874_spec.md Rev 2): the former state-machine clause is gone from the payload; the four cohort copies carry the M858 clause
verbatim; the builder constant is the single source; rule M874-esm-off-clause-former forbids the former wording."""
import json, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT)
import compute_summary_arrays as C
import language_gate as LG

with open("summary_arrays.json", encoding="utf-8") as f:
    A = json.load(f)
n_former = 0
def walk(o):
    global n_former
    if isinstance(o, dict):
        for v in o.values(): walk(v)
    elif isinstance(o, list):
        for v in o: walk(v)
    elif isinstance(o, str) and C._ESM_OFF_CLAUSE_FORMER in o:
        n_former += 1
walk(A)
assert n_former == 0, n_former
data = A["seasonalCharts"]["charts"]["EngineStateMachine"]["data"]
for c in ("all", "warm", "shoulder", "cold"):
    m = data[c]["methodology"]
    assert m.count(C._ESM_OFF_CLAUSE) == 1, c
    assert "off rpm<%d; " % C._ESM_EDGES[0] in m, c      # non-strict build; strict sentence never used
assert C._ESM_OFF_CLAUSE in A["engineStateMachine"]["methodology"]
rule = [r for r in LG.RULES if r.rid == "M874-esm-off-clause-former"]
assert len(rule) == 1
r = rule[0]
assert r.hits(C._ESM_OFF_CLAUSE_FORMER)
assert not r.hits(C._ESM_OFF_CLAUSE)
assert not r.hits("Former wording: " + C._ESM_OFF_CLAUSE_FORMER)
assert not r.hits("Sensitivity: " + C._ESM_OFF_CLAUSE_FORMER)
print("test_m874_esm_clause OK")
