#!/usr/bin/env python3
"""M1010 known answers: clock-change localisation (E10) and the computation time of carried stamps (E12)."""
import datetime as dt, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import mynissan_clock_offset as CO  # noqa: E402
import stamp_basis as SB  # noqa: E402


def clock():
    utc = lambda *a: dt.datetime(*a, tzinfo=dt.timezone.utc).timestamp()
    # Kyiv: +2 before 2027-03-28 03:00 local, +3 after.
    got = CO.local_epochs("2027-03-28", [2 * 3600, 12 * 3600])
    assert list(got) == [utc(2027, 3, 28, 0, 0), utc(2027, 3, 28, 9, 0)], got
    assert list(CO.local_epochs("2026-11-04", [43200])) == [utc(2026, 11, 4, 10, 0)]
    assert list(CO.local_epochs("2026-11-04", [86400 + 3600])) == [utc(2026, 11, 4, 23, 0)]


def stamps():
    early, late = "2026-12-01T00:00:00+00:00", "2026-12-30T00:00:00+00:00"
    carried = {"computationStatus": "carriedForward", "carriedForward": True, "basisNDrives": 5, "corpusHash": "new", "generatedAt": late, "computedAt": early}
    A = {"meta": {"totalDrives": 9}, "k": {"masterMd5": "old"}, "_artifactStamps": {"k": dict(carried)}}
    s = SB.derive(A)["k"]
    assert s["computedAt"] == early and s["restampedAt"] == late and s["includedInReleaseAt"] == late, s
    A["_artifactStamps"]["k"] = s
    assert SB.derive(A)["k"] == s                                  # idempotent
    fresh = dict(s, computationStatus="computed", generatedAt=late)
    fresh.pop("carriedForward"), fresh.pop("basisNDrives")
    A["_artifactStamps"]["k"] = fresh
    out = SB.derive(A)["k"]
    assert out["computedAt"] == late and "restampedAt" not in out, out


if __name__ == "__main__":
    clock()
    stamps()
    print("OK test_m1010_ingest_safety")
