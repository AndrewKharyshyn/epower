#!/usr/bin/env python3
"""M1010 (audit optimisation 4): drop-in for pd.to_datetime(s, format="mixed", errors="coerce") on a raw `time` column, about 10x faster on HH:MM:SS.fraction.
Same values: the time-only form is dated today, as the mixed parse dates it; any other form or a malformed row parses the whole column the old way.
No midnight unwrapping here (callers keep their own rule); drive_raw_cache.fast_time is the variant that unwraps."""
import pandas as pd


def mixed_time(s):
    try:
        if len(s) and (s.dtype == object or str(s.dtype).startswith("str")):
            t = pd.to_datetime(s, format="%H:%M:%S.%f", errors="raise")
            return t + (pd.Timestamp.now().normalize() - pd.Timestamp("1900-01-01"))
    except (ValueError, TypeError):
        pass
    return pd.to_datetime(s, format="mixed", errors="coerce")
