#!/usr/bin/env python3
"""M939: static check that every repo-local module imported by a file that release_check.py stages is itself staged.
Why: release_check.py copies only its declared inputs (REQUIRED, TOOLS_REQUIRED, OPTIONAL) into a clean directory and runs apply_m284_post.sh there. A new shared module that a staged script imports
(M939: sample_bounds.py) but that is not declared crashes the post-step about 75 minutes into a full ingestion. This check finds that in seconds, with no data and no run.
Scope: the scripts that release_check.py runs in the clean directory WITHOUT a data-state escape hatch: every script named in apply_m284_post.sh plus cohort_arrays.py, and what they import
(the `--check` tools run in the clean directory too, but they fail loudly and early on their own; this check is for the post-step chain that fails about 75 minutes in).
Method: parse those staged .py files with ast, collect Import/ImportFrom module names (also inside functions and try blocks), keep those that exist as <name>.py at the repository root or in tools/, and
require them (transitively) to be in the staged set. Writes nothing. Exit 0 = nothing missing.
Usage: python tools/staging_imports_check.py [--json]"""
import ast, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))


def declared():
    sys.path.insert(0, ROOT)
    import release_check as RC
    staged = {}                                   # relative path -> source path
    for f in RC.REQUIRED + RC.OPTIONAL:
        staged[f] = os.path.join(ROOT, f)
    for f in RC.TOOLS_REQUIRED:
        staged["tools/" + f] = os.path.join(ROOT, "tools", f)
    return staged


def local_imports(path):
    try:
        with open(path, encoding="utf-8") as f:
            tree = ast.parse(f.read())
    except (OSError, SyntaxError):
        return set()
    out = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            out |= {a.name.split(".")[0] for a in n.names}
        elif isinstance(n, ast.ImportFrom) and n.module and n.level == 0:
            out.add(n.module.split(".")[0])
    return out


def check():
    staged = declared()
    have = {os.path.splitext(os.path.basename(k))[0]: k for k in staged if k.endswith(".py")}
    import re
    with open(os.path.join(ROOT, "apply_m284_post.sh"), encoding="utf-8") as f:
        roots = re.findall(r'python3 "\$\(S ([\w./-]+\.py)\)"', f.read()) + ["cohort_arrays.py"]
    missing, seen, todo = {}, set(), [r for r in roots if r in staged]
    while todo:
        rel = todo.pop()
        if rel in seen:
            continue
        seen.add(rel)
        src = staged.get(rel) or os.path.join(ROOT, rel)
        for m in local_imports(src):
            if m in have:
                continue
            for cand in (os.path.join(ROOT, m + ".py"), os.path.join(ROOT, "tools", m + ".py")):
                if os.path.isfile(cand):
                    rel_c = os.path.relpath(cand, ROOT).replace("\\", "/")
                    missing.setdefault(rel_c, set()).add(rel)
                    break
    return {k: sorted(v) for k, v in sorted(missing.items())}


if __name__ == "__main__":
    miss = check()
    if "--json" in sys.argv:
        print(json.dumps({"ok": not miss, "missing": miss}))
    else:
        for k, v in miss.items():
            print("NOT STAGED: %s (imported by %s)" % (k, ", ".join(v[:4])))
        print("staging imports: %s" % ("OK" if not miss else "%d module(s) missing from release_check.py REQUIRED / TOOLS_REQUIRED" % len(miss)))
    sys.exit(1 if miss else 0)
