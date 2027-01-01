# M1028 (audit 2026-12-31, item A5 / M998-17): drive hours by pack temperature, second by second, with an unknown row

Rev 0, 2027-01-01, before any time-resolved value. Descriptive; no dashboard or payload change. Seen (disclosed): the All-year model's band hours (`analyses/M852_allyear_exposure.json`), which put each whole drive into one band by its average pack temperature, and `S.exposureVector` (hours by T1 bin).

## Question
How different are the drive hours per pack-temperature band (< 10, 10 to 25, 25 to 35, >= 35 C; the M852 bands) when each second is placed by the temperature at that time, and how much driving time has no temperature reading?

## Time-resolved hours per drive
Raw file through the master's own readers (`compute_drive_summary_v6`: `_prep_bytes`, `_series` for T1 to T4 within -40 to 90 C, `_asof` 3 s merge, pack value = mean of the probes present in the row), as for `T_pack_mean_avg`. Each reading holds until the next one, at most 60 s. Unknown = the drive's `duration_s` minus the seconds assigned (before the first reading, gaps beyond 60 s, drives without the channel). Sensitivity: hold 10 s and 300 s.

## Estimates
Same drive set, calendar window, month supports, seasons, equal-month composition and calendar-day bootstrap (seed 42, 4000 draws) as M852 (`tools/allyear_exposure.py`, imported, not edited):
1. Logged-window hours per band, both ways (drive average; time-resolved), plus unknown. Not annualised.
2. The composed annual drive hours per band, both ways, with unknown; intervals, and the paired interval of the difference (same draws).
3. Share of drives (and of hours) whose readings span two or more bands.
Check: the drive-average composition reproduces the M852 file if its master MD5 equals the current one; otherwise both values are printed.

## Reading
No test. The time-resolved row is a second row beside the M852 row, not a replacement; replacing or displaying it is a separate decision (M852 amendment). Still the probe-mean temperature during logged driving only: no parked hours, no cell temperature, no ageing statement.

## Checks
Known-answer test (hold rule, unknown remainder, band edges). Blind audit; Director decision.

## Rev 1 (2027-01-01, before any time-resolved value): Director review applied
1. A reading at time t holds min(next - t, 60 s, drive end - t); the rest of a longer gap is unknown. Bands plus unknown equal `duration_s` within 0.1 s; no negative unknown.
2. Unknown is split by cause: before the first reading, gap remainder, channel absent, raw file missing. The drive-average row has its own unknown (`T_pack_mean_avg` missing). Unknown is never redistributed.
3. **Primary comparison:** time-resolved against the same assigned seconds placed by the drive average (matched), paired difference with an interval. The raw difference (against the full drive-average row) is secondary: it mixes the band shift with the unknown.
4. Same day indices per month for all ways; the M852 bracket and `headlineRangeOnly` are carried.
5. A drive spans two bands when each holds at least 60 s; at least one reading is the sensitivity.
6. Check: per-drive mean of the readings equals `T_pack_mean_avg` within 0.05 C; mismatches listed.
7. The 10 s and 300 s holds give points only. No stress index. Wording: "held-reading hours", never measured hours. Intervals cover day sampling only.
