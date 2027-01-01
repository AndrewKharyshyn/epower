# M1025 spec: labels and disclosures (audit 2026-12-31: Low a, b, c, h, Dist, Torque)

Wording and labels only. No new figure, no recomputation, no typed number. Every number shown stays bound to its S.* key. Out of scope: Precision (current offset; the owner set the current offset aside), any new sensitivity computation, renaming payload keys or data columns.

## Low c: five engine-start counts (different definitions, read from the code)
One sentence added to each card, naming what counts as a start there. Counts below are the current values, shown from S.*.
- Onset detector (`S.engineStartRate`, 10,257): above 400 rpm for at least 2 s on a 1 s grid. Card already says so; add "Other cards count starts by other definitions, so the totals differ."
- Shared start trigger (`S.startEventReconcile`, 8,498; `compute_summary_arrays._engine_start_scan`): one sample step from 100 rpm or less to above 800 rpm, with every sample of the preceding 3 s at 100 rpm or less.
- Timing around start (`S.handoffSequence`, 8,365): those triggers for which the timing sequence is computed.
- Charge-level start and stop probabilities (`S.socHysteresis`, 10,416): any step of the 1 s grid from off (400 rpm or less) to on, no minimum duration, seconds with a charge-level reading.
- Start and stop hazard model (`S.socHysteresisV2`, 8,067 in the fitted model): at least 3 s at 100 rpm or less followed by at least 2 s above 800 rpm, counted where all predictors are available.

## Low a: distance-per-year and turnover bases
Where a distance per year or a turnover per year is shown, the same sentence names its basis (logged distance only, or including cloud movement outside the logs; rated 5 Ah or the legacy 2.1 kWh reference). The list of sites is written to the result file before editing; a site whose basis is already named is left unchanged.

## Low b: capacity and resistance names
Methods & Glossary only: one entry listing the three capacity quantities (2.1 kWh assumed energy reference; 5 Ah rated reference for turnover and C-rate; the apparent scale of the logged charge level) and what each is used for, and one listing the resistance quantities (the voltage-sag proxy slope, the excitation-gated record) as proxies that are not a pack internal resistance. No existing definition is changed.

## Low h: `throughput_c1.csv`
The `gtc` and `fce` columns are described, with their basis, in the header comment of `throughput_c1.py`. The file and its columns are not renamed (readers depend on them).

## Dist: limitation line (Methods & Glossary)
"Distance is integrated from the logged speed signal. Its scale has not been established against an independent reference in this study; every per-kilometre rate scales with it." No number: the audit's GPS comparison is post hoc and not for the dashboard.

## Torque: line beside the charge-sources split
"The split uses motor torque and current sampled at different times; how much the shares move with the time alignment is not shown here." No number.

## Checks
Rendered text differs from `main` only by the added sentences; semantic gate; jsdom tests with text guards re-pinned after reproducing the old pins; post-step idempotence test. Any figure named in an added sentence is read from S.*.

## Review
Director wording review before editing (definitions and claims). No blind audit (no new figure).

## Rev 2: Director wording review (go-with-changes, all applied; these replace the wording above)
- Onset card: "Other cards use other start definitions and slightly different drive sets, so the totals differ." No count is called the true number of starts.
- Shared trigger: "one step between consecutive logged engine-speed samples from 100 rpm or less to above 800 rpm, after at least 3 s at 100 rpm or less; a start with a logged reading between 100 and 800 rpm is not counted."
- Timing card: "the shared start triggers that have enough battery current and voltage data around the start"; both counts from the same cohort, or the corpus count labelled as all drives.
- Charge-level card: "from off to on between consecutive usable seconds (engine speed and charge level both present)."
- Hazard model: "at least 3 s at or below 100 rpm, later followed by at least 2 s above 800 rpm; the ramp between them is allowed; starts without a confirmed earlier off period are left out; counted where all predictors are available."
- Distance: "Trip distance is the change in the distance counter recorded by the logger app, not a surveyed distance. The comparisons with the cloud-reported and dash odometers shown elsewhere do not establish its absolute scale. An error in that scale changes every per-kilometre rate in inverse proportion."
- Charge split: "The split pairs each battery-current sample with the nearest target-torque sample within a short tolerance; the two are logged at different times. A current sample with no torque value in that window is counted as not braking. How much the shares move with this pairing has not been evaluated for this split."
- Low h: the script is `tools/throughput_c1.py`.
