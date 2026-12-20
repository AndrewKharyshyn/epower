# M924 spec Rev 1: cell-spread support floors, timing diagnostics and denominators (pre-registered; no result exists at the time of writing)

Source: audit `epower_M916_integrated_audit.md` section C, roadmap `docs/roadmap_m916_audit.md` track B row M924. Dependency: M919 merged. New analysis: spec, Director review, blind audit, Director decision, CHANGELOG. Owner decision 2026-12-17: calendar day is the only clustering unit (no week clustering, neither primary nor sensitivity). Language: "estimated / reconstructed"; an extremum is a sampled extremum; `|I| < 5 A` is a low-current condition, not electrochemical rest.

## 1. Defects on the current tree
- The Records row "Cell spread under load (per-drive p95)" is the maximum over drives of the per-drive p95 of loaded spread (`compute_summary_arrays.py` `_records`, column `cell_spread_loaded_p95_mv`), with no minimum support: 159 mV on Dec 02 D1, whose loaded pairs number three (35, 31 and 173 mV, linear-interpolated p95).
- The single-sample row has no support, event or timing context.
- Vmax and Vmin are polled asynchronously: a pair is formed by `merge_asof(nearest, 300 ms)` and the current by `merge_asof(nearest, 1500 ms)`. A pair where Vmax < Vmin (an inverted extremum, spread < 0) is a timing artefact; nothing counts or reports them.
- The Health sentence cites "95,700 paired samples, 865 drives": 865 is the union of drives with loaded OR low-current pairs (`eolBaselines.nSpreadFiles`), not the number of drives that contribute the loaded pairs.

## 2. Estimands (declared before any result is read)
Pairs. As the producer: per drive, Vmax series (range [2.0, 5.0] V) and Vmin series; pair = each Vmax sample with the nearest Vmin sample within 300 ms (ties as `pd.merge_asof`), spread = (Vmax - Vmin) x 1000 mV; current = the nearest HV-current sample within 1500 ms (artifact gate |I| < 900 A); LOADED = |I| > 50 A. Per pair also: the Vmax-Vmin time skew and the current time skew (ms).
Per-drive diagnostics (loaded pairs): n pairs; p95 (linear interpolation, as the master); max, its clock time; n inverted (spread < 0); p95 and n after removing inverted pairs; n distinct load events (consecutive loaded pairs belong to one event while the gap between consecutive loaded pair times is at most 5 s); maximum Vmax-Vmin skew and maximum current skew; support class: thin (< 20 pairs), limited (20-49), supported (>= 50).
Support floors (declared in advance, both reported): 20 and 50 loaded pairs.
Ranked per-drive p95 record: the maximum of the per-drive p95 over drives with n >= floor, for floor 20 and 50 (the unfloored legacy row stays and is labelled with its n); per record: drive, day, clock of the drive maximum, n pairs, n events, max skew, runner-up on another day and margin. The single-sample maximum stays as an inspectable transient with the same support columns.
Pooled loaded distribution: p95 and median of all loaded pairs (legacy), after removing inverted pairs (S1), and on a tight subset (S2: Vmax-Vmin skew <= 100 ms, current skew <= 500 ms, and the two adjacent current samples within 5 A of each other). Intervals: day-clustered percentile bootstrap (seed 42, 4000 draws) of the pooled statistic using per-day histograms (0.1 mV bins); n pairs, n drives, n days beside each.
Inversion rate: share of loaded pairs with spread < 0 (pooled, day-clustered interval) and by cadence stratum (fast / slow polled).
Denominators: n drives with at least one loaded pair, n drives with at least one low-current pair, their union (865) and n loaded pairs, as payload keys so the text can name each population.

## 3. Primary and sensitivity
Primary: the pairing rule of the producer (300 ms / 1500 ms), floors 20 and 50, inverted pairs kept in the legacy statistics and reported separately. Sensitivities: S1 inverted pairs removed, S2 tight subset. Disagreements between the three pooled p95 values are reported, not tuned.

## 4. Reproduction layer R (internal)
The extractor must reproduce, from the raw frames: per drive `n_loaded_spread_samples`, `cell_spread_loaded_p95_mv` (0.1 mV), `cell_spread_loaded_max_mv` of the master; and the pooled n and p95 of `eolBaselines.loaded`. A mismatch on more than 1 % of drives with loaded pairs, or a pooled n different from the payload, stops the milestone for the Director (provenance sensitivity, not an extractor defect until shown).

## 5. Known-answer targets for the blind audit only (never typed into the repo)
Dec 02 D1 has three loaded pairs and cannot win a ranked record at either floor; with floor 20 the largest per-drive p95 is 43.0 mV (Nov 28 15:25:13, 51 pairs) and the same at floor 50; the pooled loaded p95 stays 28 mV after removing inversions; the audit found 1,843 inverted of 95,700 loaded pairs and 196 of 827 loaded-pair drives below 20 pairs; the published slope (+1.4626 mV/month [1.1333, 1.7919]) is not touched here and must stay unchanged in the payload (isolation diff).

## 6. Display (beside, never replacing)
Additive payload block `cellSpreadSupport`. Records tab: a note block under the two cell-spread rows with the floor-20 and floor-50 ranked records, the support columns of both legacy rows' winners and the support class. Health tab: one sentence on the inversion rate and the pooled p95 with and without inversions; the Health sentence "95,700 paired samples, 865 drives" is rewritten to name the loaded-pair drives from the block (the old wording enters `language_gate.py`). The slope sentences are not edited. No intro box, no navigation aid, no week clustering (owner 2026-11-29, 2026-12-17).

## 7. Implementation and gates
`tools/cell_spread_support.py`: per-drive extraction through the project frame loader (the producer's preprocessing), sufficient statistics cached by raw sha256 and extractor hash (git-ignored `probe_cache/`), `--check` (writes `analyses/M924_result.json`) and `--splice`. Known-answer unit tests on toy series (pairing within 300 ms, an inverted pair, event splitting at the 5 s gap, support classes, tolerance edges). Stage after `temp_complete_set`, STAMP_POLICY regen. Validation chain: py_compile, JSON round trip, `node build_html.js`, jsdom, semantic gate, isolation diff (only the new key, its stamp and the listed sentences change), `release_check.py`, CI, encoding guard.

## 8. Falsifiers
- R fails (more than 1 % of drives, or pooled n differs).
- A drive with fewer pairs than the floor wins a floored record.
- The pooled p95 with inversions removed differs from the legacy pooled p95 by more than the day-clustered half-width without being reported as a disagreement.
- A changed master column, a changed `degradationTrends` leaf, or any payload leaf other than the new block and its stamp.

## 9. Rev 2 (Director review of 2026-12-20: go-with-changes; all applied before any result was read)
- C1 Two reproduction targets: R1 = the master (v6 `_series` / `_asof`) per-drive columns `n_loaded_spread_samples`, `cell_spread_loaded_p95_mv`, `cell_spread_loaded_max_mv`; R2 = the pooled arrays path (`_pidser`, float32, `np.percentile`): pooled n, p95 and median against `eolBaselines.loaded`; the master loaded-drive count is compared with the extracted loaded-drive count and the gap is reported.
- C2 Pairing: left-keyed on Vmax; a Vmin sample may be reused; tolerance inclusive; an exact tie takes the backward sample (pandas nearest); a pair without a current is not loaded; the matched Vmin and current timestamps are carried for the skews; the pandas version is recorded in the result.
- C3 S2 ("tight"): adjacent current = the last gated I sample at or before the pair time and the first after it; either missing leaves S2; S2 n per cadence stratum is reported.
- C4 Events: the median pair interval is reported beside the event count; a 10 s gap sensitivity (`nEvents10`) is added; events are a diagnostic only, never a floor.
- C5 Intervals: the point estimate of the pooled p95 is the payload / np.percentile value; bins from rint(x*10), negatives included; exact linear order-statistic interpolation from the histogram; day = `_day_key`; a degenerate interval (PID quantisation) is reported as degenerate.
- C6 Stated deviation: no interval on per-drive extrema or records (sampled extrema); ties by the earliest file; record eligibility is the legacy row's (every drive with a loaded p95); the winner's `ens_outlier_v2` validity flag is shown.
- C7 Cell-voltage samples outside [2.0, 5.0] V are dropped by the producers without a data_health record: disclosed, flag-only, migration is roadmap 5c.
- C8 Both `nSpreadFiles` sites (jsx pooled-baseline sentence and the loaded-spread reference) are rewritten; the OLD rules match the template wording, not the literal 865; the key `nSpreadFiles` stays.
- C9 The Records leaves are unchanged; the legacy rows are labelled with their support from `cellSpreadSupport` only. The notes "the defensible statistic" and "collapses back to the ~10 mV resting baseline" go to a separate wording-only follow-up (they live in a payload leaf outside this spec).
- C10 The cadence stratum is read from `cadence_regime.csv` (the per-drive regime key used by M923); per-stratum rates only, no contrast.
- C11 The blind auditor receives the claim and the data paths only, never section 5.

## 10. Result, blind audit and Director decision (2026-12-20)
- Result (`analyses/M924_result.json`, first read after Rev 2 was frozen): R1 0 of 827 mismatches; R2 n 95,700 equals the payload, p95 28.0 and median 16.0 equal; denominators: any pair 865, loaded 827, low-current 865, union 865, loaded pairs 95,700. Unfloored record 159.2 mV (3 loaded pairs, thin); floors 20 and 50 give the same drive, 43.0 mV (51 pairs, 11 events at the 5 s gap, 9 at 10 s, Vmax-Vmin skew up to 107 ms), margins to the runner-up on another day 0.2 mV (floor 20) and 1.0 mV (floor 50). Support: 196 thin, 299 limited, 332 supported. Pooled p95 28.0 [27, 29] (159 days); without inversions 28.0 [27, 29]; tight subset 27.0 [26, 28] on 26,748 pairs, 787 drives, 158 days. Inversion rate 1.93 % [1.73, 2.12] (1,843 pairs, 354 drives); fast-polled 1.83 %, slow-polled 1.98 % (per-stratum rates, no contrast).
- Blind audit (analytical-auditor, claim and data path only): ACCEPT; all four claims reproduced; notes taken: a Vmin sample may be reused (now in the block limits), pairs are serially correlated, a per-drive p95 of three pairs is not a stable statistic, the 43.0 mV drive is not "worst".
- Director decision: ACCEPT as a labelled addition beside the unchanged legacy rows. Conditions applied: the near-tie (0.2 mV, below the resolution of the readings) is stated beside "same drive at both floors"; every quoted pooled p95 carries its day-clustered interval with n pairs, drives and days; "consistent with a timing artefact of asynchronous polling" instead of an unqualified cause; "inspectable transient" for the single-sample row; no "worst", "degraded", "error", "corrected", "divergence", "rest"; delta_report flags added (a changed floored winner, a floored winner within 1 mV of its runner-up, the pooled loaded p95 and the inverted share as KPIs with their intervals); the stage stops on R1 above 1 % or R2 n different from the payload.
- Follow-up (separate wording-only milestone after merge): the two Records notes of the legacy cell-spread rows; confirm that the Vmin range gate goes through the M919 shared entry point or cover it in roadmap 5c; optional pre-registered sensitivity: the floored record on the tight subset.
