# M992 spec: "Combined cadences" view of the two power-demand sections (pre-registered before computing)

Owner request (2026-12-30, verbatim): "A1: Add \"Combined cadences\" button (slow+fast-polled). Button active by default and shows combined data."
Sections: "Observed Power Demand by Window Length" (`powerDuration`) and "... Without a Change of Direction" (`powerDurationUninterrupted`).
This request lifts, for these two views only, the "no pooled headline" clause of M552 / M561 and the "compiled column is never the default" clause of M856.

Estimand: the existing per-stratum estimand applied to the union of the fast-polled and slow-polled drives of the existing eligible population
(canonical-clean, not null / anomaly). Unknown-cadence drives stay out. Same per-drive records, same `stratum_block` functions, same percentile
(per-drive weighted), same day-clustered percentile bootstrap (seed 42, 4000 draws; a calendar day is ONE cluster even when it holds drives of both
cadences), same support and display rules. Nothing is re-extracted differently; no existing leaf changes.

Payload: additive leaf `combined` beside `strata` in both blocks (not inside `strata`).
Gates: (1) deep diff of summary_arrays.json shows only the two `combined` leaves, stamps and the limit / rule wording; (2) nDrives(combined) = fast + slow.

Wording: "combined (both cadences): a mixture of two logger cadences, not a correction and not comparable with a single-cadence value".
A slower logger misses short peaks, so the combined value depends on the cadence mix, most at short windows. Descriptive; no trend, rating or contrast.
