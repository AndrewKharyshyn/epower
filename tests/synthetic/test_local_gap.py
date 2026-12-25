"""M961 (audit A3): DST-aware gap hours on the two Europe/Kyiv transitions (2026-10-25 back, 2027-03-28 forward), and the parking bound that uses them."""
import os, sys
from datetime import datetime
from zoneinfo import ZoneInfo
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
from local_gap import gap_hours
import seasonal_core as sc

K = ZoneInfo("Europe/Kyiv")
assert gap_hours(datetime(2026, 10, 24, 22), datetime(2026, 10, 25, 8)) == 11.0
assert gap_hours(datetime(2027, 3, 27, 22), datetime(2027, 3, 28, 8)) == 9.0
assert gap_hours(datetime(2026, 11, 1, 22), datetime(2026, 11, 2, 8)) == 10.0
assert gap_hours(datetime(2027, 3, 27, 22, tzinfo=K), datetime(2027, 3, 28, 8, tzinfo=K)) == 9.0
assert gap_hours(datetime.fromisoformat("2027-03-27T22:00+02:00"), datetime.fromisoformat("2027-03-28T08:00+03:00")) == 9.0
try:
    import pandas as pd
    assert gap_hours(pd.Timestamp("2027-03-27 22:00"), pd.Timestamp("2027-03-28 08:00")) == 9.0
    assert gap_hours(pd.Timestamp("2027-03-27 22:00"), pd.NaT) != gap_hours(pd.Timestamp("2027-03-27 22:00"), pd.NaT)
except ImportError:
    pass
r = sc.parking_continuity(datetime(2027, 3, 27, 22, tzinfo=K), 100.0, datetime(2027, 3, 28, 8, tzinfo=K), 100.0)
assert 9.0 in r.values(), r
print("OK test_local_gap")
