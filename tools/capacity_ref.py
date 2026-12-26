#!/usr/bin/env python3
"""M978 (analyses/M978_spec.md, stage S1): the ONE place for the battery capacity references and the two conversions that use them.
Plumbing only: every call site keeps the reference it used before (default = legacy for SoC bookkeeping, rated for charge counts); there is no global switch of the basis.
  CAP_KWH_LEGACY  2.1 kWh  assumed (verified:false): Nissan Australia, 13 Oct 2022, X-Trail e-POWER with e-4ORCE; gross or usable energy is not defined and the figure is not confirmed for this FWD pack.
  CAP_AH_RATED    5.0 Ah   documentary (verified:false for this vehicle): Nissan Europe, X-Trail e-POWER (T33), Article 10 sheet of Regulation (EU) 2023/1542.
The full provenance texts stay in constantProvenance (compute_summary_arrays.CONSTANT_PROVENANCE, summary_config.json).
Files that keep their own literal because their hash is pinned by a frozen prediction are listed, with the reason, in tests/synthetic/test_m978_capacity_ref.py.
Pure module: no imports, no I/O."""

CAP_KWH_LEGACY = 2.1      # kWh, assumed, verified:false
CAP_AH_RATED = 5.0        # Ah, documentary, verified:false


def soc_points_to_kwh(points, reference_kwh=CAP_KWH_LEGACY):
    """Energy (kWh) of a change of `points` SoC percentage points when 100 displayed points equal reference_kwh (an assumption, not a measurement)."""
    return points / 100.0 * reference_kwh


def ah_to_turnover(ah, reference_ah=CAP_AH_RATED):
    """Turnover count of a charge throughput `ah` (charge + discharge, Ah) on reference_ah: GTC; divide by 2 for FCE."""
    return ah / reference_ah
