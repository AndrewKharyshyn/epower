#!/usr/bin/env python3
"""M1010 (audit E2, E4): a read or parse error of one drive must reach the build as an error, never drop the drive silently."""
import os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import compute_summary_arrays as C  # noqa: E402
import compute_drive_summary_v6 as V  # noqa: E402

BAD = b"\xff\xfe\x00 not a csv \x00\x81"


def main():
    for name in ("_hf_perdrive", "_vgt_drive", "_bc_aligned", "_fcs_snapshot", "_of_grid"):
        del C._DRIVE_ERRORS[:]
        assert getattr(C, name)("x.csv", lambda f: BAD, None) is None
        assert [e[0] for e in C._DRIVE_ERRORS] == [name], (name, C._DRIVE_ERRORS)
    del C._DRIVE_ERRORS[:]
    for target in ("_vsag_metrics", "_ev_metrics"):
        keep = {k: getattr(V, k) for k in ("_prep_bytes", "_v5_analyze_bytes", "_vsag_metrics", "_ev_metrics")}
        V._prep_bytes = lambda b: (_Frame(), _Frame())
        V._v5_analyze_bytes = lambda *a, **k: {}
        V._vsag_metrics = V._ev_metrics = lambda *a, **k: {}

        def boom(*a, **k):
            raise MemoryError("boom")
        setattr(V, target, boom)
        try:
            V.analyze_bytes(b"", "20260101_000000.csv")
        except MemoryError:
            pass
        else:
            raise AssertionError(target + " failure was swallowed")
        finally:
            for k, v in keep.items():
                setattr(V, k, v)


class _Frame:
    def copy(self):
        return self


if __name__ == "__main__":
    main()
    print("OK test_reader_errors_stop")
