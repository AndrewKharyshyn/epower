# M940 spec Rev 1: the 14 flagged engine-coolant / oil readings (pre-registered, no result exists yet)

Origin: M939 `data_health.json` -> `sample_quarantine.implausibleContextFlags` (14 samples in 12 drives; rule: engine-coolant or oil reading inside the range, more than 8 C below the mean driver-recorded ambient of the drive and more than 20 C from an adjacent valid sample of the same sensor). Owner answer to the M939 question (2026-12-21): leave these in range and compare with the season, the ambient temperature and adjacent values of the same sensor. Director follow-up C3 of M939: a separate context analysis. Type: new analysis, descriptive and diagnostic. Nothing in the master, the payload or the dashboard changes in this milestone unless Section 6 says so.

## 1. Questions (fixed before any result)

Q1 Shape. What raw values do the 14 flagged samples take, and is the set consistent with a decoding or framing fault (a small set of repeated raw codes) rather than a physical reading?
Q2 Co-occurrence. Do the flagged samples sit close in time to the other single-channel artefacts of the same file (the M939 out-of-range samples of current, voltage, temperature, cell voltage), more often than chance?
Q3 Specificity. The flags are all in 2026-05 to 2026-07. Is that a property of the data (a logger or phone change in that window) or of the rule (fewer ambient-based cuts possible in other months)?
Q4 Impact. If the 14 samples were quarantined, which per-drive extrema, cycle counts, warm-up start values or records would change? Computed as a sensitivity; the master is not edited.

## 2. Population

The 878 canonical drives of master MD5 `9a77e3e105f98f5d389be104f2c580a1` (the M939 master) and their raw files in `raw/` (read-only). Flagged set = the 14 samples already written by `tools/sample_quarantine_scan.py`; the analysis does not redefine it. Channels T_eng_coolant and T_oil only.

## 3. Methods

Q1: tabulate value, implied raw byte (value + 40, the PID offset), file, month, drive. Descriptive only. Fault-consistent if at least 12 of 14 flagged values have an implied raw byte at or below 17 and at least one raw byte repeats three times or more.

Q2: for each flagged sample take the timestamp distance to the nearest M939 event window of any other channel in the same file (`eventWindowsByFile`). Null: the same number of flagged positions placed uniformly at random among the valid timestamps of the same file, 4000 draws, seed 42. Statistic: share of flagged samples within 120 s of another artefact. Resampling cluster: calendar day (the 12 drives fall on at most 12 days; report the day count). Report observed share, null mean and day-clustered percentile interval, n samples, n drives, n days. Read: supported if the observed share is above the 97.5th percentile of the null; not supported if inside it; with 12 drives a "not supported" is not "no association".

Q3: for every month of the corpus report drives, samples of T_eng_coolant and T_oil, samples that are testable by the ambient rule (driver-recorded ambient available), and flags. A month is testable if it has at least 10 drives. Report the flag rate per 1000 testable samples with an exact binomial interval. Also list any logger, phone or app settings change dates recorded in `docs` (read-only lookup, no inference).

Q4: recompute the per-drive minimum, the warm-up start value and the records that read the two channels with the 14 samples set to missing, in a scratch copy, and list every output that changes by more than its rounding. No write to the master or payload. The M939 note that coolant -36 C of 2026-06-25 12:28:50 is the third valid sample of its drive is checked explicitly.

## 4. Thresholds and what would falsify

- Q1 fault-consistent and Q2 supported: the flags are classified "artefact-consistent, flag-only". A proposal to add a rule to `sample_bounds.py` is then raised to the owner as a separate decision with the Q4 list. It is not applied here.
- Q1 holds and Q2 not supported: "unexplained, flag-only", no proposal.
- Q1 fails (values spread, no repeated codes): the fault reading is dropped; the flags stay a context flag.
- Q4 shows a record or a headline figure changing: escalate to the Director before anything else.

## 5. Provenance and gates

Script `tools/m940_flag_context.py` writes `analyses/M940_result.json` with master MD5, script sha, bounds table hash, n drives, n days, estimates and intervals. A known-answer test under `tests/synthetic/` covers the Q2 null on a synthetic file. Python I/O passes `encoding="utf-8"`. Blind audit (claim and raw path only) reproduces Q1, Q2, Q4 counts. Director reads spec, result, audit and `data_health.json`.

## 6. Out of scope

Editing `drive_master.csv`, the payload or the dashboard; any new bound; any article figure. A dashboard line about the flags would be a separate wording milestone. Wording: "flagged, kept in range, not quarantined", never "corrected" or "error".

## 7. Order of work

Implementation starts on its own branch after M939 is merged (one milestone branch at a time; the M939 master MD5 is the basis). The spec is copied to `analyses/M940_spec.md` and its sha recorded in the CHANGELOG before the script runs.

## 8. Rev 2 (Director: go-with-changes; these amendments override Sections 3 and 4 where they differ)

R1 Q1 is NOT blind: the 14 values are already listed in `analyses/M939_conditions.json` (C3). The "raw byte at or below 17" cut equals the maximum seen value, so it would pass by construction. Q1 is therefore descriptive only and is not a test; Section 4 does not read it as a pass/fail.
R2 The A-40 decoding for T_oil and T_eng_coolant is an ASSUMPTION until confirmed against the logger's PID definitions (open owner question below); implied raw byte is labelled so. Rule-independent Q1: count the exact candidate codes (-36, -28, -40 and the other flagged values) among ALL valid samples of both channels in all months, and report the time step and slope to the neighbouring samples. Falsifier: the same codes sitting inside smooth trajectories (for example winter cold starts), which would make them physical readings.
R3 Q2 null: stratified by time since logging start (flags sit early: positions 2-48 in 10 of 14), or circular shifts of the other-channel event windows within the file. Exclude the 14 flags themselves and same-sensor events. Distance is edge-to-edge. The 120 s window is the primary, justified as the typical burst spacing seen in M939; 30, 60 and 300 s are sensitivities only. Monte Carlo p = (k+1)/(N+1). Adjacent flagged samples (positions 45-48, 40-41) count as one event.
R4 Q2 reports how many flagged files have at least one other-channel event; below 5 such files Q2 is declared not estimable. With at most 12 days the day-clustered interval is labelled descriptive.
R5 Q3: the unit is the drive with a flag per testable drive, day-clustered (not sample-level binomial). Add per month the header presence of T_oil and T_eng_coolant (`tools/pid_epoch.py`) and the cadence stratum. These are data-derived.
R6 Q4 covers every reader of the two channels listed in M939 C2 (recon_engine, engine_context_fields, m902_warmup_factors, restart_census, scenario_frame, thermal_provenance, raw_temp_pass), not only records and per-drive minima. "Headline figure" = any displayed S.* value or record that moves outside its rounding.
R7 Section 4 gains the cell "Q1 descriptive pattern present, Q2 supported": still flag-only. Any later bound rule is post hoc: it needs its own spec, out-of-sample confirmation on the winter ingestion and owner consent.

Open owner questions: (a) is the T_oil formula in Car Scanner A-40 (standard 0x5C) or a custom Nissan formula; (b) was there a phone, app-version or adapter change between 2026-05 and 2026-07; (c) is a future bound proposal still welcome, or should M940 end at a context flag.

## 9. Rev 3 (owner answers, 2026-12-22)

(a) The owner does not know the formula behind the app PID and says to go with the value as-is: the A-40 decoding stays an unconfirmed assumption and "implied raw byte" is reported labelled so; no claim about the formula is made. (b) A phone or app-version change between 2026-05 and 2026-07 is possible but not remembered: it is neither assumed nor excluded; Q3 reports the data-derived header and cadence epochs instead. (c) Decision delegated to the agent: M940 ends at a context classification and a flag-only recommendation. A bound-rule proposal is raised only if the Section 4 cell calls for it, and it then goes to the owner as a separate decision after out-of-sample confirmation on the winter ingestion (R7).
## 10. Rev 4 (implementation parameters fixed before the first run, 2026-12-22)

These parameters were not numbers in Rev 2/3 and are fixed here, before any result exists. The Director decision reviews them as clarifications.
- Flag location: each of the 14 flags of `data_health.json` `sample_quarantine.implausibleContextFlags` is located in its raw file by (channel, value, previous and next valid sample of the same sensor); all 14 must be found exactly once or the run stops.
- Q1 codes: the distinct flagged values plus -40 (the lower bound of the range) form the candidate code set; they are counted among ALL valid samples of both channels in all 878 drives. Neighbour step = absolute difference to the previous and next valid sample of the same channel. A code sample is "isolated" if its larger neighbour step exceeds 20 C and "smooth" if it is at most 5 C. The fault reading is dropped (physical reading not excluded) if at least 25 % of the code samples outside the 14 flags are smooth; winter months (Nov-Mar) are reported separately.
- Q2 events: an other-channel event is any sample outside the range of the shared table (`sample_bounds.py`) on a channel other than the flagged one, excluding the not-available code of intake air (a logger code, 29,034 samples, reported as a sensitivity). Samples of the same file closer than 10 s form one event (an interval); flagged samples closer than 10 s on the same sensor form one flagged event. Distance is edge to edge. Primary window 120 s (typical burst spacing in M939); 30, 60 and 300 s are sensitivities. Null: the other-channel events of each file shifted circularly by one uniform random offset within the file duration, 4000 draws, seed 42; p = (k + 1) / (N + 1), one-sided (observed share at or above the null). Informative file = the file has at least one other-channel event; fewer than 5 informative files = not estimable. The day-clustered interval of the observed share (resampling the days of the flagged events, seed 42, 4000 draws) is descriptive.
- Q3: testable drive = a driver-recorded ambient exists (`ambient_samples.json`); month testable = at least 10 testable drives; unit = drive with at least one flag per testable drive, exact (Clopper-Pearson) interval, reported beside the day-level rate (days with a flagged drive per testable days). Header presence and the median sample interval come from the raw header and time column.
- Q4: sensitivity at the level of the statistics the readers consume (minimum, first valid sample, mean of the first three valid samples, mean, maximum, count), per flagged drive and channel, with and without the flagged samples; a change counts above 0.05 C. The master columns of the two channels are maxima. The seven readers named in R6 are listed from `analyses/M939_conditions.json` C2 with the channels they read; their code is not re-run with the 14 samples removed (stated limit; a rerun belongs to any later bound-rule milestone).
- Classification (Section 4): "artefact-consistent, flag-only" needs Q2 estimable and supported and the smooth share below 25 %; "unexplained, flag-only" is Q2 not supported or not estimable with the smooth share below 25 %; "physical reading not excluded" is the smooth share at or above 25 %. A changed displayed figure in Q4 escalates to the Director in every case.
- Provenance: `ambient_samples.json` is an untracked generated file at the repository root (878 drives); its sha256 is recorded in the result.
