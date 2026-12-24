"""M952: a per-drive read error is recorded and fails the build; no handler around a raw read may drop a drive without recording it."""
import ast, os, sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, ROOT)
import compute_summary_arrays as C

LOADS = {"raw_loader", "frame_loader", "grid_fn", "_csg_grid", "read_csv", "resample"}


def silent(tree):
    """handlers that only continue/pass around a try body which reads or grids a drive."""
    bad = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Try):
            calls = {getattr(c.func, "attr", getattr(c.func, "id", None)) for b in n.body for c in ast.walk(b) if isinstance(c, ast.Call)}
            if calls & LOADS:
                bad += [h.lineno for h in n.handlers if all(isinstance(s, (ast.Continue, ast.Pass)) for s in h.body)]
    return bad


def main():
    assert silent(ast.parse("for f in x:\n    try:\n        g = raw_loader(f)\n    except Exception:\n        continue\n")) == [4]
    src = open(os.path.join(ROOT, "compute_summary_arrays.py"), encoding="utf-8").read()
    assert silent(ast.parse(src)) == [], "silent per-drive handlers at lines %s" % silent(ast.parse(src))
    C._raise_drive_errors()
    C._drive_err("where", "d.csv", ValueError("boom"))
    try:
        C._raise_drive_errors()
    except C.DriveReadError as ex:
        assert "d.csv" in str(ex) and "boom" in str(ex)
    else:
        raise AssertionError("recorded errors did not raise")
    del C._DRIVE_ERRORS[:]
    print("OK test_m952_drive_errors")


if __name__ == "__main__":
    main()
