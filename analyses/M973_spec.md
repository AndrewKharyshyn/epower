# M973 spec: cold-start callout wording (left over from M954)

Wording only; no number changes. Source wording: the Director's text in the M954 record (docs/open_items.md), applied as written.
- `ThermalFuelPenalty` callout: "At matched road speed (20-40 km/h) the engine-on share during warm-up is {ratio}x the warm-engine share (CI {ci})", plus "; the interval includes 1, so a difference is not established for this selection" when it does.
- "the larger of the two associations" deleted (callout and the payload methodology string).
- language_gate rules for the old wording; the stale code comment on the Shoulder support is replaced.
- Not changed: `attenuationDistance.ci95Km` (its day-mean bootstrap does not match the sample-pooled point): a method change, stays open.
