#!/usr/bin/env python3
"""M1010: tools/fast_parse.mixed_time equals the mixed parse it replaces, value for value."""
import os, sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "tools"))
from fast_parse import mixed_time  # noqa: E402

CASES = [["23:59:59.900", "00:00:00.100"], ["12:00:00.000", None, "12:00:01.500"], ["12:00:00", "12:00:01"], ["12:00:00.000", "bad"],
         ["2026-05-11 12:00:00.5", "2026-05-11 12:00:01.5"], [np.nan, np.nan]]


def main():
    for c in CASES:
        s = pd.Series(c, dtype=object)
        a, b = pd.to_datetime(s, format="mixed", errors="coerce"), mixed_time(s)
        assert list(a.isna()) == list(b.isna()) and (a.dropna().values == b.dropna().values).all(), (c, list(a), list(b))
    assert len(mixed_time(pd.Series([], dtype=object))) == 0


if __name__ == "__main__":
    main()
    print("OK test_fast_parse")
