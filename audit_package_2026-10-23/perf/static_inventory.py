"""PF stream: static code inventory of the repository (read-only; ast-based, vulture-like).
Usage: python static_inventory.py REPO_ROOT OUT_JSON
Universe = the tracked files of the audit baseline (evidence/baseline_tracked_sha256.txt), raw/ excluded.
Edges: (a) Python imports resolved to repo modules (bare names -> root/X.py, else tools/X.py; tools.X -> tools/X.py),
(b) importlib.import_module("X") literals, (c) textual references "<path>.py"/"<name>.js"/"<name>.sh" in code, config, CI,
stage list, hooks and skills (a script that names another script is assumed to run it).
Entry sets: CI (ci.yml), INGEST (tools/ingest_stages.json), RELEASE (release_check.py), HOOKS (.claude/hooks, settings),
SKILLS (.claude/skills). Reachability = BFS over edges.
Dead-function heuristic: a top-level def whose name occurs nowhere in the Python universe (Name / Attribute / string
constant) except at its own definition. Heuristic, not proof (dynamic dispatch through computed strings is missed)."""
import ast, hashlib, json, re, sys
from collections import defaultdict, Counter
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve(); OUT = Path(sys.argv[2])
EV = Path(__file__).resolve().parent.parent / "evidence"
tracked = []
for line in (EV / "baseline_tracked_sha256.txt").read_text(encoding="utf-8").splitlines():
    if line.strip():
        p = line.split(" ", 1)[1].lstrip("*")
        tracked.append(p[2:] if p.startswith("./") else p)
tracked = [p for p in tracked if not p.startswith("raw/")]
py = [p for p in tracked if p.endswith(".py")]
js = [p for p in tracked if p.endswith(".js") and not p.startswith("node_modules/")]
sh = [p for p in tracked if p.endswith(".sh")]
code = py + js + sh

mod_root = {Path(p).stem: p for p in py if "/" not in p}
mod_tools = {Path(p).stem: p for p in py if p.startswith("tools/") and p.count("/") == 1}
shadow = sorted(set(mod_root) & set(mod_tools))


def resolve(name, src):
    if name.startswith("tools."):
        return mod_tools.get(name.split(".")[1])
    top = name.split(".")[0]
    if src.startswith("tools/") and top in mod_tools:   # tools scripts put tools/ first on sys.path in most files
        return mod_tools[top]
    return mod_root.get(top) or mod_tools.get(top)


base_names = defaultdict(set)
for p in code:
    base_names[Path(p).name].add(p)
REF = re.compile(r"[\w./\\-]*?([\w-]+\.(?:py|js|sh))\b")

edges = defaultdict(set); parse_err = []
names_all = Counter(); defs = {}; fn_hash = defaultdict(list); fn_names = defaultdict(list)
for p in py:
    src = (ROOT / p).read_text(encoding="utf-8", errors="replace")
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        parse_err.append([p, str(e)]); continue
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                t = resolve(a.name, p); t and edges[p].add(t)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            t = resolve(node.module, p); t and edges[p].add(t)
            if node.module == "tools":
                for a in node.names:
                    t = mod_tools.get(a.name); t and edges[p].add(t)
        elif isinstance(node, ast.Call) and getattr(node.func, "attr", getattr(node.func, "id", "")) == "import_module" and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
            t = resolve(node.args[0].value, p); t and edges[p].add(t)
        if isinstance(node, ast.Name):
            names_all[node.id] += 1
        elif isinstance(node, ast.Attribute):
            names_all[node.attr] += 1
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and len(node.value) < 80:
            for tok in re.findall(r"[A-Za-z_]\w*", node.value):
                names_all[tok] += 1
        elif isinstance(node, ast.alias):
            names_all[node.name.split(".")[-1]] += 1
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            defs[(p, node.name)] = node.lineno
            fn_names[node.name].append(p)
            body = node.body[1:] if (node.body and isinstance(node.body[0], ast.Expr) and isinstance(getattr(node.body[0], "value", None), ast.Constant)) else node.body
            if len(body) >= 4:
                d = ast.dump(ast.Module(body=body, type_ignores=[]), annotate_fields=False, include_attributes=False)
                fn_hash[hashlib.sha1((ast.dump(node.args) + d).encode()).hexdigest()].append(f"{p}:{node.name}@{node.lineno}")

# textual references (all code + configs + docs-like entry files)
text_files = code + [p for p in tracked if p.endswith((".json", ".yml", ".yaml", ".md")) and (p.startswith((".github/", ".claude/", "tools/")) or p in ("package.json",))]
for p in text_files:
    try:
        txt = (ROOT / p).read_text(encoding="utf-8", errors="replace")
    except Exception:
        continue
    for m in REF.finditer(txt):
        bn = m.group(1)
        for t in base_names.get(bn, ()):
            if t != p:
                full = m.group(0).replace("\\", "/")
                if "/" in full and not full.endswith(t) and not t.endswith(full.split("/")[-1]):
                    continue
                if len(base_names[bn]) > 1 and "/" in t and ("tools/" + bn) not in full and t.startswith("tools/"):
                    continue
                edges[p].add(t)


def bfs(starts):
    seen = set(); st = [s for s in starts if s in set(code) or s in set(text_files)]
    while st:
        x = st.pop()
        if x in seen:
            continue
        seen.add(x); st.extend(edges.get(x, ()))
    return seen


entry = {
    "CI": [".github/workflows/ci.yml"],
    "INGEST": ["tools/ingest_stages.json", "tools/run_ingest.py"],
    "RELEASE": ["release_check.py"],
    "HOOKS": [p for p in tracked if p.startswith(".claude/hooks/") or p.startswith(".claude/settings")],
    "SKILLS": [p for p in tracked if p.startswith(".claude/skills/")],
}
reach = {k: bfs(v) for k, v in entry.items()}
auto = set().union(*(reach[k] for k in ("CI", "INGEST", "RELEASE", "HOOKS")))
any_r = auto | reach["SKILLS"]
# referenced by anything at all (incoming edge from any file)
incoming = defaultdict(set)
for a, bs in edges.items():
    for b in bs:
        incoming[b].add(a)
unreach_py = sorted(p for p in py if p not in any_r and not p.startswith("tests/") and not Path(p).name.startswith("test_"))
no_incoming = sorted(p for p in unreach_py if not incoming.get(p))
tests_unreach = sorted(p for p in py if (p.startswith("tests/") or Path(p).name.startswith("test_")) and p not in reach["CI"] and p not in reach["RELEASE"])

skip = {"main", "setUp", "tearDown"}
dead = sorted(f"{p}:{n}@{l}" for (p, n), l in defs.items() if names_all[n] <= 0 and n not in skip and not n.startswith("test_") and not n.startswith("__"))
dups = sorted([v for v in fn_hash.values() if len(set(x.split(":")[0] for x in v)) > 1], key=len, reverse=True)
multi_name = {n: sorted(set(ps)) for n, ps in fn_names.items() if len(set(ps)) >= 3 and n not in skip}

# metric families with several implementations (name-pattern census over top-level defs)
fam_pat = {"day_bootstrap": r"boot", "wilson": r"wilson", "file_hash": r"^_?(sha256|md5|sha|file_sha|_sha256_file|sha_file|hash_file)", "tost": r"tost", "raw_loader": r"load_raw|read_raw|_load_drive|load_drive", "ols_slope": r"ols|sen_slope|theil"}
fams = {k: sorted(f"{p}:{n}" for (p, n) in defs if re.search(pat, n, re.I)) for k, pat in fam_pat.items()}

# lines of code
loc = {p: sum(1 for _ in open(ROOT / p, encoding="utf-8", errors="replace")) for p in py}
res = {
    "root": str(ROOT), "nTracked": len(tracked), "nPy": len(py), "nJs": len(js), "nSh": len(sh), "pyLoc": sum(loc.values()),
    "parseErrors": parse_err, "moduleNameShadowRootVsTools": shadow,
    "reachableCounts": {k: len([x for x in v if x.endswith((".py", ".js", ".sh"))]) for k, v in reach.items()},
    "nAutomatedReachableCode": len([x for x in auto if x.endswith((".py", ".js", ".sh"))]),
    "unreachablePyNonTest": unreach_py, "nUnreachablePyNonTest": len(unreach_py),
    "unreachableLoc": sum(loc[p] for p in unreach_py),
    "unreachableNoIncomingRef": no_incoming, "nUnreachableNoIncomingRef": len(no_incoming),
    "testsNotRunByCiOrRelease": tests_unreach,
    "deadTopLevelFunctions": dead, "nDeadTopLevelFunctions": len(dead),
    "exactDuplicateFunctionBodiesAcrossFiles": dups[:60], "nDuplicateGroups": len(dups),
    "sameNameDefinedIn3PlusModules": dict(sorted(multi_name.items(), key=lambda kv: -len(kv[1]))[:40]),
    "metricFamilies": fams,
    "largestPy": sorted(loc.items(), key=lambda kv: -kv[1])[:15],
}
OUT.write_text(json.dumps(res, indent=1), encoding="utf-8")
print(json.dumps({k: v for k, v in res.items() if isinstance(v, (int, str)) or k in ("reachableCounts", "moduleNameShadowRootVsTools")}, indent=0))
