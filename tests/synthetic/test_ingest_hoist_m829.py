"""M829 (R4, spec analyses/M829_spec.md section 2): chain keys of the early stages no longer follow edits of pure-check code.
R4a used-symbol view of NARROWED_MODULES (tools/stamp_common.py, tools/leaf_guard.py): a stage that IMPORTS such a module hashes its top-level statements plus the definitions its importers can reach; a fix of
verify_declared (or of the leaf guard's check/report code) does not restart the stages that import the module for carry_declared / the leaf walkers. R4b observer stages: report-only stages whose outputs
nothing downstream reads contribute a constant to the chain key; their own code change is listed as a stale report and does not cut the restored prefix; an observer that writes an undeclared file ends the chain.
Negative controls: a bare name, a star import, getattr, a path string, the module as a stage script, an edit of a reachable helper, of a module-level statement or of a docstring all hash the code they touch;
a module outside the allowlist hashes whole; a data-stage edit before an observer still re-runs everything after it."""
import json, os, shutil, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "..", "tools"))
import test_ingest_checkpoint as T
import test_ingest_tooling_m828 as M
import ingest_checkpoint as ICP

REPO = T.REPO
SC = '''"""toy stamp_common."""
import copy
LIMIT = 3


def _helper(x):
    return x + LIMIT


def _only_verify(x):
    return x - 1


def carry(x):
    """carry docstring"""
    return _helper(copy.copy(x))


def verify(x):
    return _only_verify(x)


if __name__ == "__main__":
    print(carry(1))
'''
USERS = {"a_carry": "import stamp_common as sc\nprint(sc.carry(1))\n",
         "b_verify": "import stamp_common as sc\nprint(sc.verify(1))\n",
         "c_bare": "import stamp_common\nm = stamp_common\n",
         "d_star": "from stamp_common import *\n",
         "e_dyn": "import stamp_common as sc\ngetattr(sc, 'verify')\n",
         "f_path": "import stamp_common as sc\nsc.carry(1)\nPATH = 'tools/stamp_common.py'\n",
         "g_from": "from stamp_common import carry\ncarry(1)\n",
         "h_dotted": "import tools.stamp_common\ntools.stamp_common.carry(1)\n"}


def hashes(root, extra=()):
    stages = [{"id": k, "cmd": ["python3", "tools/%s.py" % k]} for k in list(USERS) + ["stamp_common"] + list(extra)]
    cp = ICP.Checkpoints(root, stages)
    return {s["id"]: cp.code_hash(s) for s in stages}


def sub(path, old, new):
    t = open(path, encoding="utf-8", newline="").read()
    assert old in t, old
    T.write(path, t.replace(old, new, 1))


def part_symbols():
    tmp = tempfile.mkdtemp(prefix="xt_m829_")
    try:
        tools = os.path.join(tmp, "tools")
        os.makedirs(tools)
        T.write(os.path.join(tools, "stamp_common.py"), SC)
        for k, v in USERS.items():
            T.write(os.path.join(tools, k + ".py"), v)
        base = hashes(tmp)
        sc = os.path.join(tools, "stamp_common.py")
        # (1) the verify side (a function and the helper only it reaches) is not part of the carry user's view
        sub(sc, "    return _only_verify(x)", "    return _only_verify(x) + 0")
        sub(sc, "    return x - 1", "    return x - 2")
        h = hashes(tmp)
        assert h["a_carry"] == base["a_carry"] and h["g_from"] == base["g_from"], "a pure-check edit must not change the carry users"
        assert h["b_verify"] != base["b_verify"], "the verify user must see its own function and helper"
        # whole-file users (negative controls)
        for k in ("c_bare", "d_star", "e_dyn", "f_path", "h_dotted", "stamp_common"):
            assert h[k] != base[k], "%s hashes the whole file and must see the edit" % k
        # (2) edits of what the carry user reaches
        for old, new in (("    return x + LIMIT", "    return x + LIMIT + 0"),        # a helper reachable from carry
                         ("LIMIT = 3", "LIMIT = 4"),                                  # a module-level statement
                         ('    """carry docstring"""\n', '    """carry docstring 2"""\n'),
                         ('"""toy stamp_common."""', '"""toy stamp_common 2."""')):   # the module docstring
            for f in os.listdir(tools):
                pass
            before = hashes(tmp)
            sub(sc, old, new)
            after = hashes(tmp)
            assert after["a_carry"] != before["a_carry"], "edit %r must change the carry user" % old
        before = hashes(tmp)
        sub(sc, "    print(carry(1))", "    print(carry(2))")          # the `if __name__ == "__main__":` block never runs on import: outside the view of an importer, inside the view of the script root
        after = hashes(tmp)
        assert after["a_carry"] == before["a_carry"] and after["stamp_common"] != before["stamp_common"]
        # (3) a comment between definitions is outside every view (documented limit); a comment inside a reachable function is inside it
        before = hashes(tmp)
        sub(sc, "\n\ndef verify(x):", "\n# a comment between definitions\n\ndef verify(x):")
        assert hashes(tmp)["a_carry"] == before["a_carry"]
        before = hashes(tmp)
        sub(sc, "    return _helper(copy.copy(x))", "    # inner comment\n    return _helper(copy.copy(x))")
        assert hashes(tmp)["a_carry"] != before["a_carry"]
        # (4) a module outside NARROWED_MODULES hashes whole
        T.write(os.path.join(tools, "other_mod.py"), SC)
        T.write(os.path.join(tools, "u_other.py"), "import other_mod as sc\nsc.carry(1)\n")
        b0 = hashes(tmp, ("u_other",))["u_other"]
        sub(os.path.join(tools, "other_mod.py"), "    return _only_verify(x)\n", "    return _only_verify(x) + 1\n")
        assert hashes(tmp, ("u_other",))["u_other"] != b0
        # (5) two importers in one closure: the union of their uses
        T.write(os.path.join(tools, "mid.py"), "import stamp_common as sc\nsc.verify(1)\n")
        T.write(os.path.join(tools, "top.py"), "import mid\nimport stamp_common as sc\nsc.carry(1)\n")
        s = [{"id": "top", "cmd": ["python3", "tools/top.py"]}]
        h1 = ICP.Checkpoints(tmp, s).code_hash(s[0])
        sub(sc, "    return x - 2", "    return x - 3")
        assert ICP.Checkpoints(tmp, s).code_hash(s[0]) != h1, "verify is reachable through mid.py: the union view must include it"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def part_fallbacks():
    """Blind-review fixes (C1): constructs whose import-time effects a name walk does not see hash the WHOLE module (importer side and module side). Each case: the carry user of a verify-only edit must change."""
    imp_cases = {                     # importer variants that must NOT get a narrowed view
        "sysmod": "import stamp_common as sc\nimport sys\nsc.carry(1)\nsys.modules['stamp_common'].verify(1)\n",
        "relative": "import stamp_common as sc\nsc.carry(1)\nfrom .stamp_common import verify\n",
        "unused_alias": "import stamp_common as sc\n",
        "via_other": "from a import stamp_common as X\nX.carry(1)\n",
        "attr_chain": "import stamp_common as sc\nsc.carry(1)\nimport pkg\npkg.stamp_common.verify(1)\n",
        "mflag": "import stamp_common as sc\nsc.carry(1)\nimport subprocess\nsubprocess.run(['python', '-m', 'stamp_common'])\n"}
    mod_cases = {                     # module variants that must hash whole even for a clean importer
        "decorator": SC.replace("def verify(x):", "@deco\ndef verify(x):").replace("LIMIT = 3\n", "LIMIT = 3\n\n\ndef deco(f):\n    return f\n"),
        "classdef": SC.replace("def verify(x):", "class K:\n    y = _only_verify(1)\n\n\ndef verify(x):"),
        "call_default": SC.replace("def verify(x):", "def verify(x, d=_helper(1)):"),
        "name_test_ne": SC.replace('if __name__ == "__main__":', 'if __name__ != "__main__":'),
        "def_and_assign": SC + "\nverify = None\n",
        "sysmodules": SC.replace("def verify(x):\n    return _only_verify(x)", "def verify(x):\n    import sys\n    return sys.modules[__name__]"),
        "dict_dispatch": SC.replace("def verify(x):\n    return _only_verify(x)", "def verify(x):\n    return globals()['_only_verify'](x)")}
    for name, body in imp_cases.items():
        tmp = tempfile.mkdtemp(prefix="xt_m829c_")
        try:
            tools = os.path.join(tmp, "tools")
            T.write(os.path.join(tools, "stamp_common.py"), SC)
            T.write(os.path.join(tools, "u.py"), body)
            T.write(os.path.join(tools, "a.py"), "import stamp_common\n")          # a re-exporting module for the `from a import stamp_common` case
            T.write(os.path.join(tools, "pkg.py"), "import stamp_common\n")
            s = [{"id": "u", "cmd": ["python3", "tools/u.py"]}]
            h1 = ICP.Checkpoints(tmp, s).code_hash(s[0])
            sub(os.path.join(tools, "stamp_common.py"), "    return _only_verify(x)", "    return _only_verify(x) + 0")
            assert ICP.Checkpoints(tmp, s).code_hash(s[0]) != h1, "importer variant %s must hash the whole module" % name
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    for name, body in mod_cases.items():
        tmp = tempfile.mkdtemp(prefix="xt_m829c_")
        try:
            tools = os.path.join(tmp, "tools")
            T.write(os.path.join(tools, "stamp_common.py"), body)
            T.write(os.path.join(tools, "u.py"), USERS["a_carry"])
            s = [{"id": "u", "cmd": ["python3", "tools/u.py"]}]
            h1 = ICP.Checkpoints(tmp, s).code_hash(s[0])
            t = open(os.path.join(tools, "stamp_common.py"), encoding="utf-8", newline="").read()
            T.write(os.path.join(tools, "stamp_common.py"), t.replace("def verify(x", "def _unused_probe():\n    return 1\n\n\ndef verify(x", 1))
            assert ICP.Checkpoints(tmp, s).code_hash(s[0]) != h1, "module variant %s must hash whole" % name
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    tmp = tempfile.mkdtemp(prefix="xt_m829c_")                # control: the clean module and importer still narrow, and the source order of the kept parts matters
    try:
        tools = os.path.join(tmp, "tools")
        T.write(os.path.join(tools, "stamp_common.py"), SC)
        T.write(os.path.join(tools, "u.py"), USERS["a_carry"])
        s = [{"id": "u", "cmd": ["python3", "tools/u.py"]}]
        h1 = ICP.Checkpoints(tmp, s).code_hash(s[0])
        T.write(os.path.join(tools, "stamp_common.py"), SC.replace("def _only_verify(x):\n    return x - 1", "def _only_verify(x):\n    return x - 7"))
        assert ICP.Checkpoints(tmp, s).code_hash(s[0]) == h1, "control: an unreachable definition does not change the carry user"
        a, b = "def _helper(x):\n    return x + LIMIT\n\n\n", "def _only_verify(x):\n    return x - 1\n\n\n"
        T.write(os.path.join(tools, "stamp_common.py"), SC.replace(a + b, b + a))
        assert ICP.Checkpoints(tmp, s).code_hash(s[0]) != h1, "the order of definitions is part of the view (placeholders keep their place)"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def part_real_tree():
    """The real modules and stage scripts, copied into a temp root: the pure-check code is outside the early stages' view and the used code is inside it."""
    stages = {s["id"]: s for s in json.load(open(os.path.join(REPO, "tools", "ingest_stages.json"), encoding="utf-8"))["stages"]}
    tmp = tempfile.mkdtemp(prefix="xt_m829r_")
    try:
        os.makedirs(os.path.join(tmp, "tools"))
        for f in ("stamp_common.py", "leaf_guard.py", "build_ambient_table.py", "ingest_core.py"):
            shutil.copy(os.path.join(REPO, "tools", f), os.path.join(tmp, "tools", f))
        sel = [stages[i] for i in ("ingest_core", "build_ambient_table", "leaf_guard_early", "leaf_guard")]

        def hs():
            cp = ICP.Checkpoints(tmp, sel)
            return {s["id"]: cp.code_hash(s) for s in sel}
        base = hs()
        scp, lgp = os.path.join(tmp, "tools", "stamp_common.py"), os.path.join(tmp, "tools", "leaf_guard.py")
        sub(scp, "def verify_declared(A, cfg, deps, live_manifest, live_master=None, root=None):", "def verify_declared(A, cfg, deps, live_manifest, live_master=None, root=None):\n    _probe = 1")
        h = hs()
        assert h["build_ambient_table"] == base["build_ambient_table"], "stage 14 no longer restarts on a verify_declared fix"
        sub(scp, "def carry_declared(old, new):", "def carry_declared(old, new):\n    _probe = 1")
        assert hs()["build_ambient_table"] != base["build_ambient_table"], "carry_declared is its own code"
        sub(lgp, "def check_rules(rules):", "def check_rules(rules):\n    _probe = 1")
        sub(lgp, "def main():", "def main():\n    _probe = 1")
        h = hs()
        assert h["ingest_core"] == base["ingest_core"], "stage 3 no longer restarts on the leaf guard's check / report code"
        assert h["leaf_guard"] != base["leaf_guard"] and h["leaf_guard_early"] != base["leaf_guard_early"], "the guard's own stages (script roots) hash the whole file"
        sub(lgp, "def nodes(o, p=(), out=None):", "def nodes(o, p=(), out=None):\n    _probe = 1")
        assert hs()["ingest_core"] != base["ingest_core"], "the leaf walkers carry data: their edit restarts at stage 3"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


OBS_PY = "import toylib\ntoylib.run('%s', 'data/in.txt', '%s')\n"


def part_observer():
    tmp = tempfile.mkdtemp(prefix="xt_m829o_")
    try:
        root, logd = os.path.join(tmp, "root"), os.path.join(tmp, "log")
        os.makedirs(logd)
        L = lambda n: os.path.join(logd, n + ".log")
        spec = [("o", False, "data/o.txt"), ("a", False, "data/a.txt"), ("b", False, "data/b.txt"), ("c", False, "data/c.txt")]
        srcs = {"o": OBS_PY % ("o", "data/o.txt"), "a": M.DATA_PY % ("a", "data/in.txt", "data/a.txt"), "b": M.DATA_PY % ("b", "data/a.txt", "data/b.txt"), "c": M.C_PY}
        M.setup(root, spec, srcs)
        sj = os.path.join(root, "tools", "ingest_stages.json")

        def flag(observer):
            sd = json.load(open(sj, encoding="utf-8"))
            if observer:
                sd["stages"][0]["observer"] = True
            else:
                sd["stages"][0].pop("observer", None)
            T.write(sj, json.dumps(sd))
        flag(True)
        rc, st, _ = T.run(root, L("1"))
        assert rc == 1 and T.executed(L("1")) == ["o", "a", "b", "c"], T.executed(L("1"))
        # (1) an observer's own code edit does not cut the restored prefix; the stale report is listed
        T.write(os.path.join(root, "tools", "o.py"), OBS_PY % ("o", "data/o.txt") + "X = 1\n")
        rc, st, _ = T.run(root, L("2"))
        assert rc == 1 and T.executed(L("2")) == ["c"] and st["checkpoint"]["restoredStages"] == 3 and st["checkpoint"].get("staleObserverReports") == ["o"], (T.executed(L("2")), st["checkpoint"])
        # (2) control: the same edit of an ordinary stage re-runs everything after it
        flag(False)
        T.run(root, L("3"), "--fresh")
        T.write(os.path.join(root, "tools", "o.py"), OBS_PY % ("o", "data/o.txt") + "X = 2\n")
        rc, st, _ = T.run(root, L("4"))
        assert T.executed(L("4")) == ["o", "a", "b", "c"], T.executed(L("4"))
        # (3) an observer that writes an undeclared file ends the chain (fail closed)
        flag(True)
        T.write(os.path.join(root, "tools", "o.py"), OBS_PY % ("o", "data/o.txt") + "open('data/stray.txt', 'w').write('x')\n")
        rc, st, _ = T.run(root, L("5"), "--fresh")
        assert any("observer stage o wrote undeclared" in n for n in st["checkpoint"]["notes"]), st.get("checkpoint")
        # (4) an edit of the data stage after the observer still re-runs from that stage (the observer entry is kept, the rest is stale)
        T.write(os.path.join(root, "tools", "o.py"), OBS_PY % ("o", "data/o.txt"))
        T.run(root, L("6"), "--fresh")
        T.write(os.path.join(root, "tools", "b.py"), M.DATA_PY % ("b", "data/a.txt", "data/b.txt") + "Z = 1\n")
        rc, st, _ = T.run(root, L("7"))
        assert T.executed(L("7")) == ["b", "c"] and st["checkpoint"]["restoredStages"] == 2, (T.executed(L("7")), st["checkpoint"])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def part_stage_list():
    """The real stage list: exactly the declared observers, each with declared outputs, and nothing in the closure of another stage reads an observer's output."""
    sd = json.load(open(os.path.join(REPO, "tools", "ingest_stages.json"), encoding="utf-8"))["stages"]
    obs = [s for s in sd if s.get("observer")]
    assert [s["id"] for s in obs] == ["leaf_guard_early"], [s["id"] for s in obs]
    for s in obs:
        assert s.get("outputs") and not s.get("gate"), s["id"]
        for o in s["outputs"]:
            for other in sd:
                if other["id"] == s["id"]:
                    continue
                assert o not in other.get("cmd", []) and o not in (other.get("outputs") or []), "%s is read or written by %s" % (o, other["id"])
            base = os.path.basename(o)[:-5]                      # the basename without .json: a reader that joins the path in pieces is caught too
            for root, _d, files in os.walk(REPO):
                if any(x in root for x in (os.sep + ".git", "node_modules", os.sep + "runs")):
                    continue
                for f in files:
                    if f.endswith((".py", ".js", ".jsx", ".sh")) and f not in ("ingest_checkpoint.py", "dry_tail.py") and not f.startswith("test_") and "_spec" not in f and not (os.path.basename(root) == "analyses" and f[:1] == "M" and f[1:2].isdigit()):      # one-off milestone scripts of analyses/ (M649_edit2.py wrote the stage definition) are history, not readers
                        p = os.path.join(root, f)
                        txt = open(p, encoding="utf-8", errors="replace").read()
                        assert base not in txt, "%s names the observer output %s" % (p, o)


def main():
    part_symbols()
    part_fallbacks()
    part_real_tree()
    part_observer()
    part_stage_list()
    print("OK test_ingest_hoist_m829")


if __name__ == "__main__":
    main()
