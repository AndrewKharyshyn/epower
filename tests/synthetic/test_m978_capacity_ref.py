"""M978 (analyses/M978_spec.md, stage S1): the battery capacity references live in tools/capacity_ref.py; a new hard-coded capacity literal in pipeline code fails here.
What is flagged (AST, tracked pipeline .py files; not analyses/, runs/, tests/, tabtext/, the audit package or tools/archive/):
  value     the number 2.1 anywhere
  name      any number other than 0 and 1 bound (assignment, default, keyword, dictionary key) to a capacity name: cap + kwh, or cap / rated / reference / ref / lead + ah
  divisor   a division by 5 or 5.0 (Ah or A on the rated reference), except inside floor() or ceil() (5-unit binning)
Every remaining hit is in ALLOW with its exact count and a reason; a stale entry also fails. Negative control: planted literals must be flagged."""
import ast, os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import capacity_ref as CR
from source_inventory import tracked_py

SKIP = ("analyses/", "runs/", "tests/", "tabtext/", "audit_package_2026-10-23/", "tools/archive/", "audit/")
PINNED = "file hash pinned by a frozen prediction or registry (%s): editing it would break the freeze"
ALLOW = {     # file: (number of hits, reason)
    "tools/capacity_ref.py": (2, "the one definition"),
    "compute_summary_arrays.py": (1, "_offset_capacity_sweep: 2.1 is one node of the fixed sensitivity grid 1.7-2.5 kWh, not a reference; the scaling divides by CAP_KWH"),
    "energy_uncertainty_mc.py": (1, "CAP_KWH_ALT = 1.80 has no reader (kept from M217); to be retired with the text in stage S5"),
    "semantic_gate.py": (6, "release gate: independent expected values, never routed through the module it checks"),
    "tools/exposure_state.py": (1, PINNED % "analyses/M832/freeze.json"),
    "tools/scenario_engine.py": (3, PINNED % "analyses/M832/freeze.json"),
    "tools/scenario_frame.py": (2, PINNED % "analyses/M832/freeze.json"),
    "tools/winter_freeze.py": (1, PINNED % "analyses/M831_winter_v2_freeze.json"),
    "tools/winter_p6.py": (1, PINNED % "analyses/M731, M732 and M736 extractor registries"),
}


def tokens(name):
    return {t.lower() for t in re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+", name)}


def is_capacity_name(name):
    t = tokens(name)
    return bool({"cap", "cape", "capacity"} & t and "kwh" in t) or bool({"cap", "capacity", "rated", "reference", "ref", "lead"} & t and "ah" in t)


def number(n):
    if isinstance(n, ast.UnaryOp):
        return number(n.operand)
    return n.value if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)) and not isinstance(n.value, bool) else None


def label(n):
    return n.id if isinstance(n, ast.Name) else n.attr if isinstance(n, ast.Attribute) else n.value if isinstance(n, ast.Constant) and isinstance(n.value, str) else None


def bindings(n):
    """(name, value node) pairs of one AST node."""
    if isinstance(n, ast.Assign):
        for t in n.targets:
            if isinstance(t, (ast.Tuple, ast.List)) and isinstance(n.value, (ast.Tuple, ast.List)) and len(t.elts) == len(n.value.elts):
                yield from ((label(a), b) for a, b in zip(t.elts, n.value.elts))
            else:
                yield label(t.slice if isinstance(t, ast.Subscript) else t), n.value
    elif isinstance(n, (ast.AnnAssign, ast.NamedExpr)) and n.value is not None:
        yield label(n.target), n.value
    elif isinstance(n, ast.keyword):
        yield n.arg, n.value
    elif isinstance(n, ast.Dict):
        yield from ((label(k), v) for k, v in zip(n.keys, n.values) if k is not None)
    elif isinstance(n, ast.arguments):
        pos = n.posonlyargs + n.args
        yield from ((a.arg, d) for a, d in zip(pos[len(pos) - len(n.defaults):], n.defaults))
        yield from ((a.arg, d) for a, d in zip(n.kwonlyargs, n.kw_defaults) if d is not None)


def scan(src):
    """[(line, rule)] of the capacity literals in one source text, one entry per literal."""
    tree, hits, binned = ast.parse(src), {}, set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and label(n.func) in ("floor", "ceil"):
            binned |= {id(m) for a in n.args for m in ast.walk(a)}
    for n in ast.walk(tree):
        v = number(n) if isinstance(n, ast.Constant) else None
        if v == 2.1:
            hits.setdefault(id(n), (n.lineno, "value"))
        if isinstance(n, (ast.BinOp, ast.AugAssign)) and isinstance(n.op, ast.Div) and id(n) not in binned:
            d = n.right if isinstance(n, ast.BinOp) else n.value
            if number(d) == 5:
                hits.setdefault(id(d), (d.lineno, "divisor"))
        for name, val in bindings(n):
            if name and is_capacity_name(name):
                vals = [val] + ([val.left, val.right] if isinstance(val, ast.BinOp) else [])
                if isinstance(val, ast.Dict):                             # {'CAP_X': {'value': 2.1, ...}}
                    vals += [b for a, b in zip(val.keys, val.values) if a is not None and label(a) == "value"]
                for x in vals:
                    if number(x) not in (None, 0, 1):
                        hits.setdefault(id(x), (x.lineno, "name"))
    return sorted(hits.values())


# ---- the module itself
assert CR.CAP_KWH_LEGACY == 2.1 and CR.CAP_AH_RATED == 5.0
assert CR.soc_points_to_kwh(100.0) == 2.1 and CR.soc_points_to_kwh(-50.0) == -1.05 and abs(CR.soc_points_to_kwh(10.0, 1.8) - 0.18) < 1e-15
assert CR.ah_to_turnover(25.0) == 5.0 and CR.ah_to_turnover(25.0, 10.0) == 2.5

# ---- negative control: planted literals are flagged, ordinary code is not
PLANTED = ["CAP_KWH = 2.1", "x = soc / 100 * 2.1", "def f(dm, cap_kwh=1.8): pass", "CAP_AH_RATED, B = 5.0, 3", "g = ah / 5.0", "g = cur / 5", "P = {'CAP_KWH': {'value': 1.8}}", "P = {'referenceAh': 5.0}", "h(cap_kwh=2.3)",
           "cap_ah = 5.0", "CAP_KWH = 2100 / 1000", "ah /= 5"]
for p in PLANTED:
    assert scan(p), "the scan misses the planted literal: " + p
for p in ["DT_CAP_S = 5.0", "b = np.floor(t / 5.0) * 5", "CAP_KWH = _CR.CAP_KWH_LEGACY", "x = a / 5.5", "n_ah = 0", "RPM = 2100", "s = 'CAP_KWH = 2.1 kWh'"]:
    assert not scan(p), "false alarm: " + p + " " + repr(scan(p))
real = open("compute_summary_arrays.py", encoding="utf-8").read()
anchor = "CAP_KWH        = _CR.CAP_KWH_LEGACY\n"
assert real.count(anchor) == 1 and len(scan(real.replace(anchor, "CAP_KWH        = 2.1\n"))) == len(scan(real)) + 1, "a literal planted back into the builder is not flagged"

# ---- the repository
found = {}
for f in tracked_py(ROOT):
    f = f.replace("\\", "/")
    if f.startswith(SKIP) or not os.path.exists(f):
        continue
    h = scan(open(f, encoding="utf-8-sig").read())
    if h:
        found[f] = h
if "--list" in sys.argv:
    for f, h in sorted(found.items()):
        L = open(f, encoding="utf-8-sig").read().split("\n")
        for ln, r in h:
            print("%s:%d %s | %s" % (f, ln, r, L[ln - 1].strip()[:150]))
    sys.exit(0)
bad = {f: h for f, h in found.items() if f not in ALLOW or len(h) != ALLOW[f][0]}
assert not bad, "hard-coded capacity literal(s): import from tools/capacity_ref.py or add to ALLOW with a reason: %r" % bad
stale = sorted(set(ALLOW) - set(found))
assert not stale, "listed in ALLOW but no literal is left (remove the entry): %r" % stale
print("test_m978_capacity_ref OK (%d files with allowed literals)" % len(found))
