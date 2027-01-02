# M1037: engine start rate per hour of engine-off time, and calendar-confounding checks (audit 2026-12-31; frozen before any result)

Nothing in this file has been computed. Director review 2027-01-02: revise; the changes are incorporated.

## A. Starts per engine-off hour
- Onsets: the released detector of `tools/engine_start_rate.py` (same drives and classes as `S.engineStartRate`).
- Supported off-second (M1005 rule): a second of the 1 s grid with a raw rpm sample at most 2 s old at its end and no raw sample above the `engine_on_rule` threshold. No forward fill for this rule.
- An onset counts if its preceding second is a supported off-second.
- Estimate: ratio of sums (onsets per supported off-hour), overall and warm / shoulder / cold; day-clustered percentile bootstrap (seed 42, 4000 draws); interval only with >= 7 distinct days (5-6 low-cluster, < 5 points only).
- Reported with it: share of onsets and hours of off-time kept, overall and by logger cadence.
- Sensitivity: off-time taken from the detector's 15 s filled grid instead.
- Display: "RPM onsets per hour of supported engine-off time; logged driving only, not fuel-on starts". No contrast between classes, no cause.

## B. Calendar-confounding check (a partial negative control)
- Control outcome: per-drive mean of the logged absolute atmospheric pressure, samples in 80-110 kPa; the number of samples per drive is reported. Pressure cannot age; season, weather and route can still move it. It skips the current-voltage fit and the load, so it is a partial control.
- Resistance: the published linear-temperature specification of the trend (same covariates, day-clustered bootstrap, seed), refitted on the drives that have pressure, for both outcomes. Fewer than 80 % of the published drives with pressure -> "not available".
- Cell spread: the published cell-spread trend's own drives and model (month terms, mean pack temperature, peak discharge current; no logging-density terms), with the outcome replaced by pressure.
- Report per model: control slope per month, 95 % interval, whether it includes zero; |slope| / half-width for the control and for the trend (descriptive).
- Reading rule (fixed now). Includes zero: "Pressure shows no resolved trend in this model; this does not validate the resistance (cell-spread) trend." Excludes zero: "Pressure, which cannot age, also trends in this model: calendar-linked conditions remain in it, and the slope cannot be read as ageing alone." Neither result changes any published figure.
- Blind audit before display.
