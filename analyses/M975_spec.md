# M975 spec Rev 0: three small follow-ups

1. attenuationDistance.ci95Km (thermalFuelPenalty). The point fits sample-pooled bin means (bins with >= 20 samples, baseline = last such bin, excess > 0.01, at least 3 bins, slope < 0); the interval resamples days but averages per-day bin means with equal day weight, so it is the interval of a different estimator. Change: each replicate resamples calendar days (seed 42, 2000 draws, as now), pools the samples (per-day sums and counts) and applies exactly the point's rules. Point, bins and every other value unchanged. Same change in every cohort block that carries it. Report old and new interval and the number of valid replicates; no accept threshold on width.
2. Evidence ledger: rows whose quantity is computed from logged signals (energy throughput by integration; any other row of the same kind) are labelled 'derived', not 'measured'. Old wording goes to language_gate only where it is a phrase that can be matched without catching valid uses.
3. compute_seasonal.py: pack_spread_max_c no longer falls back to cell_spread_max_mv (mV into a degC column); missing stays missing; a true 0 stays 0. The committed seasonal table is corrected by script for the affected rows only, listed in the result.

Audit: blind reproduction of the new interval (item 1). Director decision.

## Rev 1 (Director)
The attenuation distance is not estimable (point and interval null) in all populations, so no blind audit now: deferred until the first non-null attenuationKm (the test fails if one appears without analyses/M975_audit.json; the audit must review the floor of 30 valid replicates). Stamps re-pointed, not recomputed: the rebuilt seasonal table differs only in pack_spread_max_c (3 rows).
