# M930c spec Rev 2: `distance_source` for the 468 master rows without it (audit item 7)

Status: written before any result exists. Branch `claude/m930c-distance-source` (own branch: this milestone writes `drive_master.csv`). Parent: `analyses/M930_spec.md` Rev 2 section 5 (Director ruling: split M930a/b/c).

## 1. Estimand and scope
A provenance label, not an estimate. `distance_source` records how `distance_km` was obtained: `odo_endpoint` (odometer end minus start), `trip_meter` (one historic repaired drive, 2026-09-06), `odo_monotonic` (historic label, none in the master now). 468 of 878 rows (every drive from 2026-09-17 on) have it empty because the builder `compute_drive_summary_v6.py` never emitted the historic M286 provenance columns (`distance_source`, `distance_reset_repaired`, `distance_endpoint_raw_km`); only the 410 drives published before carried it.
No value of `distance_km`, `odo_start`, `odo_end` or any other column changes. `distance_reset_repaired` and `distance_endpoint_raw_km` are out of scope (left as they are).

## 2. Rule (per row, from the row's own fields, never typed)
`distance_source = "odo_endpoint"` when `odo_start` and `odo_end` are present, `odo_end >= odo_start` and `|distance_km - round(odo_end - odo_start, 2)| <= 0.005`. Otherwise the row is UNRESOLVED: `distance_source` stays empty, the row is listed in `analyses/M930c_distance_source.json` (`unresolved`), and nothing is invented. Rows that already carry a value are never touched.
Known-answer check on the 409 rows that already carry `odo_endpoint`: the rule reproduces the published label on all 409 (`trip_meter` row: the rule must NOT label it `odo_endpoint`; it is outside the rule: `odo_end < odo_start`).

## 3. Implementation
- `tools/distance_source.py`: pure `derive(row)` (shared) and the one-off backfill `python tools/distance_source.py --apply` (atomic write through the csv module, CRLF, byte-identical elsewhere; a backup is kept in `runs/`). Gates before the write: row count unchanged, header unchanged, every cell outside `distance_source` byte-identical on every row (text compare), the 16 ML/domain columns 0/16 diffs, `distance_source` changes limited to rows that were empty (intended rows only). Nothing is written on any gate failure.
- `tools/ingest_core.py` `step1_master`: new rows get `distance_source` from the same `derive` (only for NEW rows; pre-existing rows stay under the existing 0 pre-existing-row-diffs gate).
- Test `tests/synthetic/test_distance_source.py` (CI list): known answers (endpoint row, reversed row, rounding edge, already-labelled row untouched, unresolved row flagged) and the real-master check above.

## 4. Master re-anchor and downstream
The master MD5 changes (old anchor `91c147b1...`, new anchor `eb7eeecf...`, both recorded in the CHANGELOG; `ci.yml` anchor by `tools/ci_anchor.py`). The change is a text label in one column. Consumers of `distance_source`: `tools/driving_mix.py` (`distanceSources` counts in its sidecar/payload), `tools/drive_odometer.py` (reads it). Both are expected to change counts only; any other payload leaf change is OTHER and stops the milestone. Stamps and `release_identity.json` are re-derived by the tail stages. No registered cloud result is re-run (they pin their own basis).

## 5. Acceptance and falsifiers
- Accepted when: 468 rows labelled (or listed as unresolved with the reason), 0 other cells changed, ML16 0/16, rule reproduces the 409 published labels, tail stages and `release_check.py` green, payload footprint limited to `drivingMix`-type leaves that read the column plus stamps (classified effect / bookkeeping; OTHER empty).
- Falsified (STOP, no merge) if: the rule disagrees with any of the 409 published labels; any unresolved row exists without a stated reason; any cell outside `distance_source` changes; a displayed figure other than the distance-source counts changes.

## 6. Language
"derived from the row's own odometer endpoints", never "corrected" or "repaired". The Records legacy whole-drive caps are untouched (M919 sample-level work is separate).

## 7. Rev 2 (Director review: revise, folded in)
- R2: primary agreement test is |distance_km - (odo_end - odo_start)| <= 1e-6 on the parsed floats (largest residual on disk 1.5e-12, recorded in the result); 0.005 is a reported sensitivity only (fills the same 468 rows).
- R3: the ingest hook runs after the Huber adjustment and before the text-compare gate, for NEW rows with an empty label only; a new row that cannot be resolved stays in the corpus (M919) and is listed in the ingest report (`distance_source_unresolved`), not a gate failure.
- R4: report-only continuity look in the result (odo_start below the previous drive's odo_end, odo_start == 0, distance 0); no label depends on it. The label records where the number came from; it does not certify the odometer reading. `distance_reset_repaired` stays empty for these rows, meaning not evaluated (driving_mix reads empty as False): disclosed here.
- R1 / R6: equivalence certificate `analyses/M930c_equivalence.json` (old and new MD5, md5 of the master with `distance_source` dropped, identical on both). Pinned tools may accept old-or-equivalent for results that do not read the column; nothing is re-pinned silently. The ci.yml anchor is updated with `tools/ci_anchor.py`; STATE.md, state.json and the driving_mix sidecar meta are regenerated; the CHANGELOG records old and new MD5 and points to the certificate. Registered cloud results stay "computed on master 91c147b1".
- R5: blind audit (claim and paths only): independent derivation of the 468 labels, 409 known answers and the trip_meter row, cell-by-cell text diff of the backup against the new master with the column dropped (0 diffs), header, row order, CRLF, BOM, EOF byte-exact, ML16 0/16, payload leaf diff limited to drivingMix.distanceSources and the sidecar meta, stamps, release_identity.
- Follow-up (not in M930c): whether master_refit_audit applies `derive()` or leaves `distance_source` out of its comparison; the clean-room builder still does not emit the column.

## 8. Rev 2 addendum: acknowledgements and stamps (Director rulings recorded in analyses/M930c_ack_director_ruling.json and the 2026-12-20 equivalence-restamp ruling)

- Recurring MD5-bound acknowledgements (reading flip, urban week block) are re-bound by `tools/rebind_acks.py` only when the certificate is recomputed, the predecessor is bound to the old MD5 and every content binding is identical; no closure or lost-leaf re-bind was needed (their stages did not stop).
- With no new drives `ingest_core` does not rebuild the arrays, so ~150 undeclared blocks keep stamps at the old MD5. `tools/restamp_ingest.py` kind `equivalent` re-points exactly those stamps (corpusHash only; computedAt, computationStatus and basisNDrives kept; prior identity appended to stampLineage with the certificate sha256) when the certificate is valid (`tools/master_equivalence.py` recomputes it from the old-master backup, kept in runs/ and outside the repo), the block equals git HEAD, the drive count equals HEAD and the key is not a distance_source consumer (script-derived; drivingMix comes from its stage). Wording: "stamp re-pointed to the M930c master (content unchanged; equivalent per M930c_equivalence)", never recomputed. The item 7 blind audit also covers the stamps (set equals the STOP list; stamp-only differences listed).
- `restamp_ingest._previous_basis` accepts the committed basisNDrives of a carried block when a payload stage re-stamped it with its registered corpus and the block equals the committed one (gradeClassShares, heatSoakGapSensitivity).
- The thermal / cloud stages skip in the pipeline environment (no cloud store set), so the cloud notes keep their basis; a run with a store would switch the cloudCrossChecks basis to a mixed-basis label (disclosed, not a stop).
