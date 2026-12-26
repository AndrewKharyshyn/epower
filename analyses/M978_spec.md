# M978 spec Rev 1: one battery capacity reference, groundwork (stage S1), and the pre-stated plan for S2-S4

Owner 2026-12-26 (verbatim): "Need to use the single figure for all computations across the dashboard." and "Start it now".
Inventory: audit/tmp/capacity_inventory.md (local). What-if figures there are not audited and are not quoted here.

## Basis to be adopted (S2-S4; NOT changed by M978)
Reference 5.0 Ah rated (Nissan Europe Article 10 sheet), verified:false. Energy equivalent = 5.0 Ah x the drive's logged median pack voltage.
The generic 20,000 GTC threshold stays an unscaled count with no %-of-life reading (supersedes M413 Q1).

## S1 = M978: plumbing only, zero figure change
- One module (tools/capacity_ref.py) holds: the legacy 2.1 kWh, the rated 5.0 Ah, and the two conversions (SoC points to kWh; Ah to turnover count), each with a source note.
- Every pipeline reader of a duplicate constant or literal (CAP_KWH and its aliases, the 5.0 Ah literals) imports from it. Default basis = legacy: each call site keeps the value it uses today.
- A test fails on a new hard-coded capacity literal in pipeline code (explicit allow-list with a reason per entry).
- Not edited: any file hash-pinned by a frozen winter prediction or freeze record (M948, M949, other *_freeze.json), vendored/frozen copies under analyses/, and the displayed text.
- Raw files and the master are not written.
Accept: rebuilding the payload with the changed code gives 0 differing leaves against the current payload (all blocks that the changed code writes), the master functions give identical values on the same input, the dashboard HTML is unchanged apart from the release identity, gates green.
Stop: any differing leaf or value; or a pinned file would need editing.
Schedule condition: merged before the winter drives are ingested; otherwise M978 waits until after their scoring.

## Order after M978
Winter ingestion on the current basis and scoring of the frozen predictions (never delayed by this work) -> M951 stage 2 -> S2 -> S3 -> S4 -> S5.

## S2 (turnover): pre-stated
Change: remove the legacy pin from the turnover blocks; promote all-year variant V4 by a dated amendment; energy Monte-Carlo interval shown in kWh only until an Ah version exists.
Expected direction: turnover counts rise (about 1/6 in aggregate, varying by drive with voltage). Accept: blind audit reproduces the counts; no non-capacity leaf changes. Stop: a canonical exclusion flips or a non-capacity leaf changes.
## S3 (SoC points to energy): pre-stated
Change: the direct SoC-to-energy figures use 5.0 Ah x V; intervals recomputed.
Expected: energies fall by about 1/7; the buffer budget fraction rises and may exceed 100 %. It must not be worded as "energy-limited" (claim withdrawn in M77). Accept: blind audit; Director wording. Stop: an eligibility or exclusion change.
## S4 (current offset and dependants): pre-stated
Change: the current offset is re-estimated on the new scale (a method change: it may fall outside its published interval); raw re-runs of the dependent stages.
Accept: day-blocked held-out residual, refitted per fold, no worse than on the 2.1 basis; offset sensitivity across scale terciles reported; blind audit; Director. Stop: held-out residual worse.
## S5: text, gates, language rules, docs.
Until S4 is merged the dashboard says that two bases remain.
No article use of any changed figure without the Opus audit and the owner's sign-off.

## Rev 1 (Director review of Rev 0: revise). These replace or tighten the lines above.
S1 pins: excluded and allow-listed = every file hashed in any freeze or registry JSON (including analyses/M832/freeze.json: scenario_engine, scenario_frame, exposure_state; analyses/M7xx_extractor_registry.json: tools/winter_p6.py) and everything those files import. Their hashes are identical before and after.
S1 accept: old-code and new-code builds on the same inputs are exactly equal. Each changed writer is listed as "rebuilt" or "function equivalence only" (raw stages). Invalidated code-hash caches and stamps are listed; no silent raw re-run. The literal test has a planted-literal negative control. No global basis switch.
Before winter ingestion: write the V4 amendment (execution later); otherwise it is labelled post hoc.
S2 and S3: the list of allowed changing leaves is committed before each build; any other change stops. S2: per drive, new/old count = 2.1 kWh x Ah / (5.0 Ah x kWh) within rounding. S3: each energy = SoC points / 100 x 5.0 x V within rounding.
S4: paired day-blocked held-out residual difference (5 Ah basis minus 2.1), day-clustered 95 % interval, seed 42, 4000 draws; accept only if the upper bound is <= 0. Metric: held-out residual SD in kWh of the energy balance per drive on canonical-clean drives; folds: calendar days, 10 folds, seed 42; offset refitted on the training days per fold; exclusion limit 0.35 kWh unchanged; the lowest-draw pool limit expressed in SoC points = 0.05 kWh on the 2.1 basis (2.38 points). The tercile-scale sensitivity is descriptive only. The full-corpus what-if (residual SD 0.0564 to 0.0429 kWh) has already been seen, so S4 is not a blind test. On stop: keep the old offset, label two bases, return to the Director.
Limits to carry: the measured-scale interval excludes 5.0 Ah (only the method range includes it); displayed 0-100 % = rated capacity is an assumption; the residual shares the current sensor and SoC, so it is not independent proof. Director recheck before S2.
