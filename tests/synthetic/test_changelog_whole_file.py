"""M834 (spec analyses/M834_spec.md section 5): no tool may test CHANGELOG.md through a bounded read window (the M442/M444/M460 spec lines sit past character 1.39 M).
(a) static: no `open("CHANGELOG.md" ...).read(<n>)` anywhere in repo Python (tools/, tests/, root); (b) behavioural: the three frozen_ok() functions (pcl_gate is covered by the static scan) find a spec hash that sits past 1.5 M characters."""
import ast, glob, hashlib, os, sys, tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, ROOT)


def _opens_changelog(node):
    return (isinstance(node, ast.Call) and getattr(node.func, "id", None) == "open" and node.args
            and isinstance(node.args[0], ast.Constant) and node.args[0].value == "CHANGELOG.md")


bad = []
files = glob.glob(os.path.join(ROOT, "*.py")) + glob.glob(os.path.join(ROOT, "tools", "*.py")) + glob.glob(os.path.join(ROOT, "tests", "**", "*.py"), recursive=True)
for f in files:
    try:
        tree = ast.parse(open(f, encoding="utf-8").read())
    except SyntaxError:
        continue
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "read" and n.args and _opens_changelog(n.func.value):
            bad.append("%s:%d" % (os.path.relpath(f, ROOT), n.lineno))
assert not bad, "bounded read window on CHANGELOG.md: %s" % bad

# behavioural: spec line past 1.5 M characters, spec file patched, cwd = a temp tree
tmp = tempfile.mkdtemp()
cwd = os.getcwd()
try:
    import m442_gate, regen_std, zero_fuel
    for mod, tag in ((m442_gate, "M442"), (regen_std, "M444"), (zero_fuel, "M460")):
        h = hashlib.sha256(tag.encode()).hexdigest()
        mod.spec_sha = lambda h=h: h
        with open(os.path.join(tmp, "CHANGELOG.md"), "w", encoding="utf-8", newline="") as f:
            f.write("x" * 1_500_000 + "\n%s spec sha256 %s\n" % (tag, h))
        os.chdir(tmp)
        assert mod.frozen_ok() is True, "%s.frozen_ok() does not see a hash past 1.5 M characters" % mod.__name__
        with open(os.path.join(tmp, "CHANGELOG.md"), "w", encoding="utf-8", newline="") as f:
            f.write("x" * 1_500_000 + "\n")
        assert mod.frozen_ok() is False
        os.chdir(cwd)
finally:
    os.chdir(cwd)
print("test_changelog_whole_file: OK")
