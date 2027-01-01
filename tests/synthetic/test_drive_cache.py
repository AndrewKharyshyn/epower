"""M1010 (audit Opt 5 and the section 6 acceptance tests): an unchanged drive is not recomputed, an edited drive is, a changed parameter is, a failed compute is never cached."""
import os
import sys
import tempfile

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import drive_cache as DC  # noqa: E402

with tempfile.TemporaryDirectory() as td:
    os.environ["XT_DRIVE_CACHE"] = os.path.join(td, "cache")
    raw = os.path.join(td, "d.csv")
    with open(raw, "w", encoding="utf-8") as fh:
        fh.write("a\n1\n")
    calls = []

    def run(params="p", value=1):
        return DC.cached("t", raw, ["tools/drive_cache.py"], lambda: calls.append(1) or {"v": value, "x": float("nan")}, params=params)

    assert run()["v"] == 1 and run(value=2)["v"] == 1 and len(calls) == 1
    assert run(params="q", value=3)["v"] == 3 and len(calls) == 2
    with open(raw, "a", encoding="utf-8") as fh:
        fh.write("2\n")
    assert run(value=4)["v"] == 4 and len(calls) == 3

    def boom():
        raise OSError("read failed")

    for _ in range(2):
        try:
            DC.cached("e", raw, [], boom)
        except OSError:
            pass
        else:
            raise AssertionError("a failed compute was cached")
    os.environ["XT_DRIVE_CACHE"] = "off"
    assert run(value=5)["v"] == 5 and run(value=6)["v"] == 6
print("PASS test_drive_cache")
