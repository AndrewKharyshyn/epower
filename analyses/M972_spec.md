# M972 spec Rev 0: net battery energy over the same decelerations (split from M969, Part B)

Computed to the payload, NOT displayed until the owner answers (regeneration display is an owner-decided area). No bar, KPI or existing key changes. Corpus: 878 drives, master MD5 9a77e3e105f98f5d389be104f2c580a1.
Known before the run: self-audit pooled net values 59.8 % [57.0, 62.2] and 57.9 % [55.6, 59.8].

## 1. Estimand and method: net battery energy over the same decelerations
- Estimand per cell: 100 x sum(charge - discharge) / sum(KE lost), over exactly the intervals of the displayed bars.
- Discharge = the unchanged extractor run on the negated current, in a sidecar with its own cache.
- Strata and cells: fast and slow separately; stratum totals, speed and temperature views, All SOC, observed basis. No pooled value and no contrast between strata.
- Support: >= 200 strict intervals, >= 10 drives, >= 5 days (the M441 floors, unchanged).
- Interval: calendar-day percentile bootstrap, seed 42, 4000 draws, using the same draws as the bars. Also the assumed-mass range and a resolution bracket from the decimated variants, kept separate.
- Values are never clipped; a negative cell is shown as negative.
- Sensitivity: trimmed plateaus included.
- Wording: "net battery energy over the same decelerations (charge minus discharge)". Say that pack current already includes cabin and auxiliary load. Not "true", "corrected", "more accurate", "efficiency" or "simultaneous draw". The B6 FAILED note stays; it was not tested for the net figure.
- Display: one added column in the cell table and one sentence. Bars unchanged.

## 2. Director changes from the M969 review (they override the text above)
- Charge-only minus net equals discharge / KE and is >= 0 by construction: no overlap test and no "interval excludes 0" test. Report that share with its day-bootstrap interval, as a magnitude.
- No compiled column and no Compare view; keep "apparent".
- Display line above is deferred: nothing is rendered in M972. A sentence that the bars count charging only is a separate wording change.

## 3. Known-answer tests
Constant discharge gives a negative net; a sign change inside an interval matches the exact integral; intervals and charge equal the base cache.

## 4. Stop
Stop if intervals differ from the bars' in any drive, charge differs by more than rounding, any existing payload leaf changes, or the master MD5 changes.
