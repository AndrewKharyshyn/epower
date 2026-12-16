"""M585 (spec analyses/M585_spec.md Rev 1; M582b): the ONE source of the logger fast / slow rule on the HV-current sampling period I_sample_period_s (seconds).
fast iff period < THRESHOLD_S (strict), slow iff period >= THRESHOLD_S, None for a missing period; a period inside the guard zone [GUARD_ZONE[0], GUARD_ZONE[1]) STOPs for the Director.
Threshold 1.10 s and the guard zone are the owner decision of M578 (analyses/M379_rev4_addendum.md), chosen post hoc; historical assignments are unchanged. Pure, no I/O.
The window-median crossing test of tools/timing_support.py uses THRESHOLD_S only (window medians are not drive periods)."""
THRESHOLD_S = 1.10
# M827 (owner, Andrii chat 2026-12-01: every drive is fast or slow, no 'unclassified'; new guard zone left to the agent): three new periods (1.072, 1.087, 1.092 s) filled the
# former zone [1.06, 1.135); the largest empty gap is now 1.092-1.137 s, so the 1.10 s threshold stays (no historical assignment changes) and the zone narrows to [1.095, 1.135).
# Post hoc by construction (chosen after seeing the periods); the three drives are 'fast' by the unchanged strict rule.
# M908 (spec analyses/M379_rev5_addendum.md; Director ruling analyses/M908_cadence_director_ruling.json; owner sign-off Andrii chat 2026-12-14 'Yes, approve'): two periods (1.105 and 1.112 s) fell
# inside the M827 guard zone, so the bimodal separation is eroding. The STOP is replaced by a FROZEN flag band at the M578 limits (never narrowed again, post hoc, disclosed): a drive inside it is
# assigned by the unchanged strict 1.10 s rule (no historical assignment changes) and reported as a boundary-band drive; the run STOPs for the Director only when the band holds more than BAND_CAP
# drives (check_band_cap) or when the both-ways sensitivity (tools/boundary_band_sensitivity.py) changes a displayed cell. GUARD_ZONE stays as an alias so existing importers keep working.
BOUNDARY_BAND = (1.06, 1.135)
GUARD_ZONE = BOUNDARY_BAND
BAND_CAP = 10


def in_boundary_band(period):
    """True for a non-missing period in [BOUNDARY_BAND[0], BOUNDARY_BAND[1])."""
    if period is None or period != period:
        return False
    return BOUNDARY_BAND[0] <= float(period) < BOUNDARY_BAND[1]


def check_band_cap(periods, cap=BAND_CAP):
    """-> number of boundary-band drives; STOP (SystemExit) when it exceeds the cap (Director; next step: the M578 follow-up epoch covariate from the raw PID header)."""
    n = sum(1 for p in periods if in_boundary_band(p))
    if n > cap:
        raise SystemExit("STOP: %d drives lie inside the boundary band [%.3f, %.3f) s (cap %d): the bimodal assumption no longer holds (Director)" % (n, BOUNDARY_BAND[0], BOUNDARY_BAND[1], cap))
    return n


def regime_of(period):
    """'fast' / 'slow' / None (missing). The strict threshold rule everywhere, including inside the boundary band (flag only since M908)."""
    if period is None or period != period:
        return None
    return "fast" if float(period) < THRESHOLD_S else "slow"


def slow_flag(period, missing=float("nan")):
    """1.0 for slow, 0.0 for fast, `missing` for a missing period (the caller keeps its own old missing-value behaviour)."""
    r = regime_of(period)
    return missing if r is None else (1.0 if r == "slow" else 0.0)
