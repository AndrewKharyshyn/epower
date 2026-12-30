# M990 spec: per-drive estimated car mass from cloud seat-belt data, replacing the class mass

Rev 0. Written before any tool is written or run. Author: main session (Sonnet). Number: M987 is taken by open PR 651.

## 0. Why
Owner, 2026-12-29: "I want you to use cloud data to define car mass per drive instead of the hardcoded assumed mass."
Owner, 2026-12-30: "Pure car mass is about 1750, without load, passengers and a driver."
Today `_mass_for_drive` gives 2000 kg (highway, mixed_highway), 1890 kg (urban, mixed; range 1860 to 1920) and 1950 kg (unknown), all unverified assumptions. M753 measured the belt-based load as a report-only sensitivity and the Director then allowed only a labelled sensitivity beside the published bars. The owner instruction replaces that framing: the per-drive estimate becomes the mass used.

## 1. Definition
For drive i: m_i = B + D + P_i + L_i.
- B, unladen car: 1750 kg (owner, "about"). Bracket 1730 / 1750 / 1770 (the spread is this spec's own assumption). B is taken to include operating fluids and fuel (assumption; fuel level is not observed).
- D, driver: 82 / 83.5 / 85 (M753 spec, owner-estimated).
- P_i, passengers from the belt pattern: M753 spec weights (front passenger 52 / 55.075 / 90, rear left 30 / 35 / 40, rear centre 20 / 27.5 / 35, rear right child seat 8 / 17.25 / 27).
- L_i, luggage by drive class (M753 spec 10.1 and 11.1): highway 40 / 52.5 / 65; mixed_highway 20 / 39.375 / 65; urban and mixed 5 / 10 / 15; unknown 0.
- Pattern rule (M753 spec 12.1): modal state of each seat over moving rows (displayed speed above 20 km/h) of the drive window padded by 60 s that carry all four seat readings, at least 3 rows.
- Drive without a pattern: the mean P of the drives with a pattern in the same class group (highway, mixed_highway, mixed, urban; unknown uses all drives), then B + D + P + L. Flagged `source = class-mean` and counted.
- Low and high: all terms at their low or high value together (a worst-case bracket, not an interval).

## 2. Storage and pipeline
- `tools/drive_mass.py` writes the tracked sidecar `drive_mass.csv` (file, drive_type, pattern, source, mass_low, mass_kg, mass_high) from the cloud store and the master. Pipeline code never reads the cloud store for mass.
- `_mass_for_drive(drive_type, file_label)` returns the sidecar mass for the file. A master file missing from the sidecar STOPS the run (no silent class default).
- Ingestion gets a stage that runs the tool before the arrays build. Without a cloud export, new drives take the class-mean rule and are listed.
- Range outputs that used the 1860 to 1920 bracket (`massRange`, `*MassUncertainty`) use the per-drive low and high arrays instead.

## 3. What changes
Mass enters only the kinetic and potential energy terms: apparent kinetic-energy recovery (regenDisplayV2 and compiled view, the legacy regen keys, standardized basis) and the mountain descent budget. Charge and counts are mass-free, so support counts and cell status must not change.
Out of scope, stated: `tools/dem_step_grade.py` (frozen fit at 1950 kg, read relative to its own mass), the scenario model's `occupantMassKg`, M769 and other report-only analyses.

## 4. Gates
- G1 (control): with the old class masses, the new code reproduces every published mass-scaled leaf exactly; else STOP.
- G2: support counts, days, drives and cell status identical before and after.
- G3: every other payload leaf unchanged (deep diff; only the mass-scaled keys and their stamps).
- G4: known-answer tests for the mass table (all seats, none, rear right only, class-mean fallback, missing file stops).
- G5: blind audit reproduces the mass table from the cloud store and master (given sections 1 and this rule list only) and one regeneration cell.
- G6: Director decision before the dashboard is rebuilt for release.

## 5. Expected size (stated before computing, from M753 loads)
Mean urban mass about 1912 kg (+1.2 % against 1890), highway about 1996 kg (-0.2 % against 2000). Apparent recovery is proportional to 1 / m, so urban-heavy cells move down by about 1 % relative. A displayed point moving by more than 3 % relative, or leaving its previous day interval, goes to the Director.

## 6. Wording
"estimated per-drive mass (1750 kg unladen car plus driver, belt-state passengers and class luggage; owner-estimated)". Never measured, validated or corrected mass. The descent budget and regeneration notes name it. Old "assumed class mass" wording stays only where the class mass is still used (section 3, out of scope). No article figure from the new values without an Opus audit and the owner's sign-off.

## 7. Questions for the Director
(a) Is the class-mean fallback right, against using the old class mass? (b) Are the B bracket and the all-terms-together low and high acceptable as the displayed mass range? (c) Luggage is assigned by class, not observed: keep it in the central value? (d) Any gate missing?

## 8. Rev 1: Director review of Rev 0 (decision: revise; these override sections 1 to 7)
8.1 Class-mean fallback accepted. The class-mean P values (low, central, high) are frozen in the sidecar header at first build and reused for later drives without a pattern.
8.2 B bracket 1710 / 1750 / 1790 kg, to cover unobserved fuel (0 to 40 kg, M753 9.6). The low / high pair is named a "worst-case assumed-mass bracket", never an interval. Luggage stays in the central value, labelled class-assigned; mixed = 10 kg and f = 0.75 are spec assumptions.
8.3 Descent: the pe > 1 kW mask depends on mass. The headline uses the new-mass mask; the held-mask variant and the change in n are reported. G2 (identical counts) applies to regeneration cells; for descent counts, flagAbove100, nDrivesAbove100, KE shares and the SOC reference mix, changes are reported, not failures.
8.4 Where massRange also drives a rule (B6 half-width, contrast sign, convention flag) the rule keeps the old 1860 to 1920 kg range; B6 stays FAILED. Flips that the new range would give are reported.
8.5 Ranges are computed from kinetic energy accumulated at each drive's low, central and high mass (no 1890 / 2000 ratios). G1 also covers the old ranges.
8.6 Every other mass consumer (net energy, BMS regen state, common-resolution and study blocks, m440 and engine-rpm sensitivities) is listed in the result as recomputed or labelled old-mass.
8.7 Existing sidecar rows are frozen; ingestion only appends. Gate: 0 changed old rows. The sidecar sha256 goes into the stamps and cache keys.
8.8 The class-mass rule stays as _class_mass_for_drive for G1 and the M753 tool.
8.9 G4 adds frozen-row and range tests; G5 adds one descent value and one range.
8.10 Constant provenance, the assumptions registry and the dashboard mass text are updated; old wording goes to language_gate.
8.11 The sidecar has no seat-pattern column (family occupancy): file, drive_type, source, mass_low, mass_kg, mass_high. Selection is reported by class and month.
8.12 Risks recorded: the level shift is a re-basing, not a finding about regeneration; thin fallback groups; modal belt state, cloud matching, owner-estimated weights.

## 9. Rev 2: owner input on luggage (2026-12-30, before any payload figure is computed; overrides the luggage values of sections 1 and 8.2)
Owner, verbatim: "I assume that every mixed-highway or highway drive has average 60-70 kg of luggage, while urban and mixed - about 10 kg luggage".
Luggage low / central / high: highway and mixed_highway 60 / 65 / 70 kg on every drive (the share f of section 1 is dropped); urban and mixed 5 / 10 / 15 (unchanged; the spread is this spec's own); unknown 0. The mass table built under Rev 1 is rebuilt before any use. Expected: highway means rise by about 13 kg and mixed_highway by about 26 kg against Rev 1.
