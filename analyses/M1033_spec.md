# M1033: two audited results shown on the dashboard (display only)

Owner, 2027-01-01, in chat: "show both the buffer and temperature-hours results on the dashboard". This replaces the "No dashboard change" line of M1023 and M1028 for these two cards. No estimator, rule or eligibility changes; no new value.

## Payload

`tools/m1033_cards.py` splices two additive blocks, copied field for field from the audited result files: `S.bufferTimescale` (from `analyses/M1023_result.json`) and `S.temperatureHours` (from `analyses/M1028_result.json`). At an ingestion the same tool first reruns `tools/buffer_timescale.py` and `tools/m1028_temp_hours.py` (frozen rules), so the cards follow the corpus and the verdict text follows the rule's output. A refreshed value is not blind-audited; each card names the drive count it was computed on.

## Card A: "Battery power against traction demand, by time scale" (beside the battery current spectrum)

- Verdict line, from `reading.verdict`: "Buffering by time scale: {verdict} under the rule fixed before the result" and, when not established for support, "because one logger-cadence group has too few long segments; this is not evidence against buffering."
- Table: band, slope relative to the 15-30 s band, 95 % day interval. 5-15 s marked "alignment-limited".
- Text: "Slope of battery power on model-derived traction demand, relative to 15-30 s. These are ratios, not shares of demand (the drivetrain scale constant is unknown). Long drives only: {nDrives} of {counts.drives} drives, {nDays} days."
- Second table: time scale tau, median and 95th percentile of the largest buffer swing per drive faster than tau, Wh, with intervals. Text: "Observed battery energy swing faster than tau: largest value over each drive's segments of 30 min or more."
- Footnote: "A small store would give this shape anyway: it describes the buffering and does not independently test it. Auxiliary load is in battery power and not in demand."

## Card B: "Logged driving hours by pack temperature, second by second" (with the pack temperature curve)

- Table: band, hours in the logged window timed second by second, hours when each drive is put in one band by its average. No intervals on window hours (none computed).
- Line: "Of {nDrives} drives, {spanningTwoBands.atLeast60s.drivesShare} spent at least 60 s in two or more bands."
- Line: "Per year, only a range is given because {unsupported months} of 12 calendar months are not supported by the data:" then each band's `annualHours.time.bracket` only. No annual point value, no interval, no difference.
- Footnote: "Hours of logged driving with the last reading held (up to {hold} s); not measured or parked hours. Unknown time ({unknown} h) is not redistributed. A 10 s hold raises unknown time from {a} to {b} h."
