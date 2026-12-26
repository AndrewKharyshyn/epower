"""M978: no function of the arrays builder or ingestion core may read a global name that does not exist
(M958 left `cfg` in build_summary_arrays: every import-based ingestion would have raised NameError)."""
import builtins, dis, importlib, os, sys, tempfile, types

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools")]


def missing(mod):
    out = set()

    def walk(code):
        for i in dis.get_instructions(code):
            if i.opname in ("LOAD_GLOBAL", "LOAD_NAME") and code.co_name != "<module>":
                n = i.argval
                if i.opname == "LOAD_GLOBAL" and n not in vars(mod) and not hasattr(builtins, n):
                    out.add("%s: %s" % (code.co_name, n))
        for c in code.co_consts:
            if isinstance(c, types.CodeType):
                walk(c)

    with open(mod.__file__, encoding="utf-8") as fh:
        walk(compile(fh.read(), mod.__file__, "exec"))
    return sorted(out)


# negative control: the same detector finds a planted undefined name
with tempfile.TemporaryDirectory() as d:
    probe = types.ModuleType("probe")
    probe.__file__ = os.path.join(d, "probe.py")
    with open(probe.__file__, "w", encoding="utf-8") as fh:
        fh.write("def f():\n    return cfg_planted\n")
    assert missing(probe) == ["f: cfg_planted"]

bad = {}
for name in ("compute_summary_arrays", "ingest_core"):
    m = missing(importlib.import_module(name))
    if m:
        bad[name] = m
assert not bad, "undefined global names: %r" % bad
print("OK test_no_undefined_globals")
