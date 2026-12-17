# M918 findings: audit of every `project_paths.resolve_raw` caller (spec `analyses/M918_spec.md` Rev 2)

Sources: `analyses/M918_resolver_audit.json` (script `tools/m918_resolver_audit.py`), `analyses/M918_s5_checks.json` (`tools/m918_s5_checks.py`). Master MD5 `68d1189870cf86c8155ce248af29a465`, 878 keys. "old" = `resolve_raw` only, "new" = `resolve_raw_any`. M886basis = master of git 2ff7f4a9 (MD5 ce842f32..., 796 drives), tool guards untouched; "current" = current master (the fuel_states master guard bypassed in the audit script only).

| Caller | Lookup used | Unresolved of 878 | Silent? | Feeds | Result |
|---|---|---|---|---|---|
| `tools/fuel_states_decimation.py` `cadence()` | `resolve_raw` | 367 | yes (`continue`, no count) | `analyses/M888_premechanism.json` (descriptive pre-run file; sha256 only is recorded by the M888 bracket) | no payload key; M888 bracket leaves come from the digits index (0 unresolved) |
| `tools/fuel_warmup_decimation.py` `cadence()` | `resolve_raw` | 367 | yes | `analyses/M886_premechanism.json` (same) | same |
| `tools/interdrive_carryover_decimation.py` `frame_vs_raw_rpm()` | `resolve_raw` | 367 | yes (gate passed on the rest) | payload leaf `/interDriveCarryover/decimationBracket/gates/frameVsRawRpm` (`nChecked` 429 of the 796-drive basis) | gate passes old and new; current master 511 examined old vs 878 new |
| `tools/start_hazard_feasibility.py` | local digits fallback | 0 | n/a | M701 feasibility | no drop |
| `tools/heatsoak_delta_decimation._raw_paths` (digits index; used by every thinned bracket run) | digits index | 0 | n/a | all M868-M888 brackets | no drop |
| `tools/m883_frame_check_all.py`, `tools/m917_hp_tally_reconcile.py`, `analyses/M847_audit/audit_extract.py` | documentation / audit scripts | n/a | n/a | none | allow-listed |
| `tools/m847_soc_ceiling.py`, `tools/soc_ceiling_decimation.py` | `resolve_raw_any` (M917) | 0 | stop-guard since M917 | socCeilingView | fixed in M917 |

`resolve_raw_any`: 0 unresolved, 0 ambiguous digit matches, 0 resolved files outside the 878 canonical manifest entries.

## Before / after (descriptive, M886basis, tool guards intact)
- fuel-flow gap measurement (`M886_premechanism`): slow gaps 105 470 -> 116 423 (f1); share of gaps over 5 s, slow f2 0.0059 -> 0.0089, slow f3 0.0631 -> 0.0668; fast f1 median gap 0.916 -> 0.875 s, fast f3 median 2.803 -> 2.669 s (fast gaps 225 931 -> 376 985).
- speed-attachment shares (`M888_premechanism`): slow f2 0.99896 -> 0.99594, slow f3 0.97866 -> 0.97702, fast f3 0.99702 -> 0.99743; flow samples slow 105 642 -> 116 633, fast 226 188 -> 377 343.
- The M886basis `frame_vs_raw_rpm` run returned nChecked 0 for old and new (the frame loader returned no frames inside the basis directory), so that gate is not measurable on the basis; the 796/796 check is `analyses/M883_frame_check_all.json`.
- The corrected measurements add an `unknown` cadence stratum (24 gaps, never thinned), descriptive only.

## Rulings (Director, `analyses/M918_director_decision.json`)
Q1 no re-issue: the premechanism files are descriptive inputs; the only design use is the M888 pre-stated cap-2 flip (2 s below the thinned fast f3 median), corrected 2.669 s is still above 2 s; the F sets (fast {2, 3}, slow {2}) are unaffected -> "historic, choice unaffected" (files byte-unchanged). Q2 the payload leaf `nChecked` 429 is not overwritten (it records what that run examined; 796 comes from another run): labelled note only. Q3 no status, verdict word or interval changes. Q4 wording: "lookup defect, population restored", never "corrected results".

## S5 checks (script-written)
Isolation diff against origin/main empty for `summary_arrays.json`, `cohort_arrays.json`, `summary_config.json`, `drive_master.csv`, `raw_manifest.json` and both premechanism files; no `tools/ingest_stages.json` stage invokes an affected tool; the stored M883/M886/M888 bracket files carry masterMd5 ce842f... and population 796 (the digits index resolves all keys).

## Fix
`project_paths.raw_lookup_report` / `assert_raw_lookup` (nExamined, nRawUnresolved, nAmbiguous, nNonCanonical; stop when any of the last three is not 0); the three callers use `resolve_raw_any`, call the guard and write `rawLookup` (with `nSkippedMissingChannel` / `nSkippedNoFrame`) into their next output. Test `tests/synthetic/test_m918_raw_lookup_guard.py` (known answers, stop fires, all 878 keys, allow-list of bare `resolve_raw` callers).