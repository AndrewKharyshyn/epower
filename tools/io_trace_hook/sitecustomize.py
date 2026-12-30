"""M991 (rerun-cost step 2): report-only recorder, active only in a process started with XT_IO_TRACE_FILE (tools/run_ingest.py puts this folder on PYTHONPATH of a stage).
Records the repository files the process opens (audit hook) and, with XT_IO_TRACE=keys, the top-level summary_arrays.json keys it reads. It never changes a result and never fails a stage."""
import atexit, json, os, sys


def _install():
    out = os.environ.get("XT_IO_TRACE_FILE")
    if not out:
        return
    root = os.path.normcase(os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
    reads, writes, keys = set(), set(), set()
    skip = (".git", "runs", "__pycache__", "node_modules")

    def hook(event, args):
        try:
            if event != "open" or not isinstance(args[0], (str, os.PathLike)):
                return
            p = os.path.abspath(os.fspath(args[0]))
            if not os.path.normcase(p).startswith(root + os.sep):
                return
            rel = p[len(root) + 1:].replace("\\", "/")
            if rel.split("/")[0] in skip or rel.endswith((".py", ".pyc")):
                return
            mode, flags = args[1] or "", args[2] if len(args) > 2 else 0
            (writes if any(c in mode for c in "wax+") or (not mode and flags & (os.O_WRONLY | os.O_RDWR)) else reads).add(rel)
        except Exception:
            pass

    def dump():
        try:
            with open(out, "a", encoding="utf-8") as f:
                f.write(json.dumps({"reads": sorted(reads), "writes": sorted(writes), "keysRead": sorted(keys)}) + "\n")
        except Exception:
            pass

    sys.addaudithook(hook)
    atexit.register(dump)
    if os.environ.get("XT_IO_TRACE") != "keys":
        return

    class Payload(dict):
        def __getitem__(self, k):
            keys.add(str(k))
            return dict.__getitem__(self, k)

        def get(self, k, d=None):
            keys.add(str(k))
            return dict.get(self, k, d)

        def __contains__(self, k):
            keys.add(str(k))
            return dict.__contains__(self, k)

        def items(self):
            keys.add("*")
            return dict.items(self)

        def values(self):
            keys.add("*")
            return dict.values(self)

    loads0 = json.loads

    def loads(s, *a, **k):
        o = loads0(s, *a, **k)
        return Payload(o) if type(o) is dict and "_artifactStamps" in o else o
    json.loads = loads          # json.load calls loads


_install()
