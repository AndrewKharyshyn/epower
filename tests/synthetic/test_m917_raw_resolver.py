"""M917 known-answer test: project_paths.resolve_raw_any finds a raw file for a compact master key (YYYYMMDD_HHMMSS.csv) stored on disk as
'YYYY-MM-DD HH-MM-SS.csv' (resolve_raw alone returns None for it, which silently dropped the possible-power channel and the logger era of 367 drives
from the socCeilingView tally before M917), keeps the resolve_raw result for the other forms, and returns None for an absent file."""
import os, sys, tempfile
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, REPO)
import project_paths as PP

with tempfile.TemporaryDirectory() as d:
    for n in ("2026-08-13 14-46-01.csv", "20260514_080426.csv", "2026-05-12 11-16-17.csv"):
        open(os.path.join(d, n), "w", encoding="utf-8").write("time\n")
    assert PP.resolve_raw("20260813_144601.csv", d) is None                                   # the gap
    assert PP.resolve_raw_any("20260813_144601.csv", d) == os.path.join(d, "2026-08-13 14-46-01.csv")
    assert PP.resolve_raw_any("20260514_080426.csv", d) == os.path.join(d, "20260514_080426.csv")   # exact name unchanged
    assert PP.resolve_raw_any("2026-05-12_11-16-17.csv", d) == os.path.join(d, "2026-05-12 11-16-17.csv")  # separator variant unchanged
    assert PP.resolve_raw_any("20260101_000000.csv", d) is None
    assert PP.resolve_raw_any("notastamp.csv", d) is None
print("ok")