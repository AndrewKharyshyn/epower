# Plan for the next steps (2026-12-26)

Owner 2026-12-26 (verbatim): "Is that possible to group few similar milestones into groups to reduce the number of CI cycles?" and "Prepare the plan for all next steps and follow it".
Detail of each item: `docs/open_items.md`. One group = one milestone = one PR and CI run. Numbers are provisional.
Routine: spec, review where numbers or wording change, fast local checks, CI as the full gate, merge when green.

## Rule that overrides the order
When winter drive files arrive, the ingestion goes first (stage C). A milestone in progress is finished only if it takes less than a few hours; otherwise it is set aside.
Until the frozen predictions are scored, no milestone edits a file pinned by a freeze or registry record.

## Stage A / B: before the winter drives are loaded
| Milestone | Content | Gate |
|---|---|---|
| M978 | One source for the battery capacity figure; no value changes; all-year amendment (analyses/M978_spec.md) | equality proof, CI |
| M979 Bad readings | -36 C and -40 C sentinel-like values; 14 flagged oil/coolant readings; the 44 raw readers still using their own filters | spec, blind audit, Director (values may change) |
| M980 Calculation fixes | engine starts shown as 0 for missing data; battery-charge statistic treating drives as independent; high-speed run across a logging gap; missing rpm counted as engine off | spec, blind audit, Director |
| M981 Text and display | plainer wording on other tabs; codes and hashes out of reader text; "about 38% engine load" bound to the data; out-of-range counts on cohort charts; engine-stop sentence | Director wording review |
| M982 Speed and upkeep | faster loading (cache exclusions, scenario step); keep-newest-N pruning of checkpoints, journals, backups | tests: results identical |

## Stage C: winter ingestion
Skill `ingest-drive`, `docs/open_items.md` 0.1. Needs from the owner: the files, the dash odometer at the end of the newest drive, driver-recorded temperatures, a MyNISSAN export if available.
Then score the frozen predictions once (M948, M949, P1-P7), redo the winter wording, the warm-up factors and the M928 / M931 / M936 re-checks, and cold heating at standstill (M848).

## Stage D: after winter
1. M951 stage 2 (turnover correction). 2. Capacity S2 (turnover), S3 (energy), S4 (current offset), S5 (text). 3. Summaries M962 (buffer), M963 (health), M964 (energy). 4. Fuel-format comparability study.

## Optional, each only with its own plan (asked before starting)
Logging-speed uncertainty brackets on screen; all-year model refinements; day-type null test; reverse detection; parked temperature and cloud-data studies.

## Parked (not proposed)
`docs/open_items.md` 0.4, and the clean-room raw -> master rebuild (open).

## Dates
2027-02-11 first look; about March 2027 no new estimators; May 2027 final look.
