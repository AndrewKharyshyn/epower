"""M834 (spec analyses/M834_spec.md section 5), extended by M942 (spec analyses/M942_spec.md Rev 2): no tool may test the change log through a bounded read window, and no code may open
CHANGELOG.md directly except the allow-list (the whole history is read through tools/changelog_io.py: the recent file plus the closed months).
(a) static: no `open("CHANGELOG.md" ...).read(<n>)` anywhere in repo Python; (b) static: `open(<expression naming "CHANGELOG.md">)` only in the allow-list; a synthetic offender is rejected;
(c) behavioural: the frozen_ok() functions see a hash past 1.5 M characters (cwd = a temporary tree)."""
import ast, glob, hashlib, os, sys, tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, ROOT)

# files that may name CHANGELOG.md as a path: the reader, the writers, the sha-pinned winter tool (not editable), and two existence checks that read through changelog_io
ALLOW = {"tools/changelog_io.py", "tools/changelog_draft.py", "tools/changelog_roll.py", "tools/winter_score.py"}


def _names_changelog(node):
    return any(isinstance(n, ast.Constant) and n.value == "CHANGELOG.md" for n in ast.walk(node))


def direct_opens(src):
    """Line numbers of open(...) calls whose arguments name CHANGELOG.md, and of bounded .read(n) calls on them."""
    tree = ast.parse(src)
    opens, bounded = [], []
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and getattr(n.func, "id", None) == "open" and n.args and _names_changelog(n.args[0]):
            opens.append(n.lineno)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == "read" and n.args and isinstance(n.func.value, ast.Call) \
                and getattr(n.func.value.func, "id", None) == "open" and n.func.value.args and _names_changelog(n.func.value.args[0]):
            bounded.append(n.lineno)
    return opens, bounded


files = glob.glob(os.path.join(ROOT, "*.py")) + glob.glob(os.path.join(ROOT, "tools", "*.py")) + glob.glob(os.path.join(ROOT, "tests", "**", "*.py"), recursive=True)
bad_bounded, bad_direct = [], []
for f in files:
    rel = os.path.relpath(f, ROOT).replace("\\", "/")
    try:
        opens, bounded = direct_opens(open(f, encoding="utf-8").read())
    except SyntaxError:
        continue
    bad_bounded += ["%s:%d" % (rel, k) for k in bounded]
    if not rel.startswith("tests/") and rel not in ALLOW:
        bad_direct += ["%s:%d" % (rel, k) for k in opens]
assert not bad_bounded, "bounded read window on CHANGELOG.md: %s" % bad_bounded
assert not bad_direct, "direct open of CHANGELOG.md outside the allow-list (use tools/changelog_io.py): %s" % bad_direct
# the scanner rejects a synthetic offender and accepts a call through changelog_io
o, b = direct_opens('import os\nx = open(os.path.join(ROOT, "CHANGELOG.md"), encoding="utf-8").read()\ny = open("CHANGELOG.md").read(1000)\n')
assert o == [2, 3] and b == [3], (o, b)
assert direct_opens("import changelog_io\nx = changelog_io.read_all()\n") == ([], [])

# behavioural: spec line past 1.5 M characters, spec file patched, cwd = a temp tree (no history parts: read_all tolerates that)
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
