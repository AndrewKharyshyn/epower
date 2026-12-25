# M961 spec (Rev 1, after Director review "revise"): remaining code defects from the self-audit

Source: audit/self_audit_2026-12-22/code/findings.md A3, A4, A7, A8, A9. Code and additive payload fields only. drive_master.csv is not written; no master column definition changes; no displayed number is expected to change.

## Changes
1. A3 (due before 2027-03-28). The production `parking_continuity` call passes fixed-offset datetimes (compute_seasonal.py) and already subtracts in UTC; only ZoneInfo inputs fail. One helper (same semantics as the M904 `utc_gap_hours`) returns hours between naive Europe/Kyiv or aware timestamps via UTC; rule: an ambiguous local time takes the first occurrence (fold=0), a non-existent one is shifted by the standard-library rule; both stated in the helper. Used by `parking_continuity` and the naive gap sites in compute_summary_arrays.py (about lines 7275, 7430, 8512, 12255). NOT changed: the heat-soak fit sites (about 7963 and 15643), where M904 deliberately keeps the naive gap; changing them is a method change. Known-answer test on 2026-10-25 and 2027-03-28. Expected: no value change on the current corpus; any changed value stops for review.
2. A4: `cohort_arrays.histogram` returns `nAbove` and `nBelow` (additive; `counts`, `n` unchanged). Splice of those leaves only.
3. A9: `tools/stamp_basis.derive` adds `computedOnMasterMd5` to carried stamps from the block's own recorded md5 only; when the block has none, write null plus a reason, never the live master. The field is removed when a stamp becomes computed; `check()` enforces this. `corpusHash` keeps its meaning.
4. A7: `fuel_recon.py --all` writes exactly the computed set of fuel_recon_master.csv and prints every excluded drive with its reason. Allowed exclusions: no fuel PID, no result, flagged NaN offset. It fails closed (file untouched) on a missing raw file, a read error or an empty result, and writes atomically. A run with file arguments keeps the upsert. Each case has a test.
5. Moved to M970: daily-profile stability (bootstrap duplicates enter the adjusted Rand index; method change, needs a blind audit; old and new values are reported whatever the verdict).
6. The master drives without battery energy: classify each by reason (read-only), record in open_items.
7. `test_crate_axes.js`: fix or retire with the reason stated.
8. A8 docstring "rpm > 300" in tools/highway_states.py: correct to the unified threshold (text only).

## Not changed here (recorded as open items)
- Longest high-speed discharge run not ended by a logging gap, and missing engine rpm counted as engine off (master column and compute_summary_arrays.py about line 4405): need their own spec, blind audit and rebuild.
- Heat-soak naive gap (M904 decision); `time_end` without a midnight wrap at about line 8512.
- Isolated speed spikes.

## Accept / reject
Deep-diff of summary_arrays.json and cohort_arrays.json: added keys only (including the new stamp fields). seasonal_drive_master.csv and fuel_recon_master.csv: no diff on the current corpus. A changed displayed number stops the milestone for review. No blind audit unless a value changes.
