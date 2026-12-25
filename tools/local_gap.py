"""M961 (audit A3): hours between two Europe/Kyiv local stamps, computed in UTC so that a daylight-saving transition between them is counted (same semantics as the M904 utc_gap_hours for unambiguous times).
A naive stamp is Europe/Kyiv local time; an aware stamp is converted as it is. Rules for the two irregular hours (standard library, fold=0): an ambiguous local time (autumn) takes its first occurrence; a
non-existent local time (spring) takes the offset in force before the jump."""
from datetime import timezone
from zoneinfo import ZoneInfo

KYIV = ZoneInfo("Europe/Kyiv")


def _utc(t):
    if hasattr(t, "to_pydatetime"):
        t = t.to_pydatetime()
    if t.tzinfo is None:
        t = t.replace(tzinfo=KYIV)
    return t.astimezone(timezone.utc)


def gap_hours(start, end):
    """Hours from start to end; NaN when either stamp is a pandas NaT."""
    if start != start or end != end:
        return float("nan")
    return (_utc(end) - _utc(start)).total_seconds() / 3600.0
