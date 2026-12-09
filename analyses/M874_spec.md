# M874 spec, Rev 2 (2026-12-09; Director wording review of Rev 1: accept with changes, rulings Q1-Q4 and required changes applied; Rev 1 was a draft): four stale state-machine clauses in the cohort payload copies and two cosmetic layout leftovers; wording- and layout-only milestone

Class: wording/structure only (new-analysis skill: spec and Director wording review; no new estimator, no new figure, no blind audit). `needs_andrii_signoff: false` (no article figure).

## Rev 1 -> Rev 2 changes (Director wording review)

- Q1 accepted: verbatim reuse of `_ESM_OFF_CLAUSE` on the four non-strict cohort leaves; the splice asserts `count(FORMER) == 1` per leaf and that the stored header is the non-strict one; the `strict_off` sentence is never used.
- Q2: the `off rpm<400; low 400-1400` header is out of scope; recorded as a follow-up in `docs/open_items.md` (own milestone; first check `analyses/M845_site_classification.json` whether the state machine is a separate construct).
- Q3: rule `M874-esm-off-clause-former` is added regardless (the "not added if already covered" branch is dropped); the M858 rule (`language_gate.py` line 420) targets RPM-distribution wording; exemption only for strings that literally contain "former" or "sensitivity".
- Q4: B1 order fixed: (i) alternating offsets; (ii) hide the smaller-n label only if (i) fails the minimum-distance check on real data, deterministic rule; (iii) last resort. Non-default-view check that every value stays in DOM text added.
- 2.1: the claim that semantic gate A2 does not see the copies is dropped (A2 scans payload string values; the miss happened because no rule covered the former clause).
- 5.7: CHANGELOG rationale says "replaced with the M858 clause", never "corrected" or "error".

## 1. Owner request (verbatim, chat 2026-12-09)

- "Four stale state-machine clauses -- Do this"
- "Two cosmetic leftovers from the browser pass -- Do this"

## 2. Part A: four stale copies of the former state-machine clause

### 2.1 Finding (grep and a python walk of `summary_arrays.json`, 2026-12-09)

The OLD clause `Pooled "off" matches rpmDistribution.pooledPct[0] and evTraction.evPctTime (independent pooled computations over the same classified seconds). ` (`_ESM_OFF_CLAUSE_FORMER`, `compute_summary_arrays.py` line 11678) is still present exactly four times, one per season cohort, in the `methodology` string of:

1. `seasonalCharts.charts.EngineStateMachine.data.all.methodology`
2. `seasonalCharts.charts.EngineStateMachine.data.warm.methodology`
3. `seasonalCharts.charts.EngineStateMachine.data.shoulder.methodology`
4. `seasonalCharts.charts.EngineStateMachine.data.cold.methodology`

M858 (spec `analyses/M858_spec.md` Rev 3, deviation 1, gate A6) rewrote only the top-level `engineStateMachine.methodology` (`tools/m858_rpm_dist_refresh.py` line 268-269). The four cohort copies are not rendered in any tab dump (the semantic gate A2 does not see them), so the miss was silent: no language rule covered the former clause (the semantic gate A2 scans payload string values, but only for rules that exist). The clause is false on the current basis (the gap versus `rpmDistribution.pooledPct[0]` exceeds the pre-registered 0.1 pp; the occupancy chart is on the engine-off proxy rpm <= 400, 1 Hz pipeline grid, the state machine on its own state grid).

### 2.2 Change (verbatim, no new wording)

In each of the four strings the substring `_ESM_OFF_CLAUSE_FORMER` is replaced by `_ESM_OFF_CLAUSE` (the Director-ratified M858 text, read from `compute_summary_arrays.py` at run time, never retyped):

> Pooled "off" is the share of classified state-grid time (1 s mean resample, hold 3 s), not the engine-off proxy of rpmDistribution.pooledPct[0] (rpm <= 400 on the pipeline 1 Hz grid): the two use different grids and are not compared as one quantity (M858).

Exactly four payload leaves change (the four paths of 2.1), each by one substring replacement (`count(FORMER) == 1` asserted per leaf, else stop). Nothing else in those strings changes. In particular the leading state-definition text of the same strings (`off rpm<400; low 400-1400; ...`) is NOT touched here: it is a different clause, outside this request, and is raised as Director question Q2.

### 2.3 Method: additive splice, no pipeline run

- No `run_pipeline()`, no ingestion, no cohort recompute (CLAUDE.md integrity rules). A small tool `tools/m874_esm_clause_splice.py` (UTF-8 on every open/read/write; known-answer assertions) loads `summary_arrays.json`, replaces the four leaves, writes it back through the repo's canonical JSON writer used by the M858 splice, and re-stamps `_artifactStamps` for the touched artefact keys only.
- Isolation diff (script-written `analyses/M874_isolation_diff.json`): a recursive deep-diff of the payload before and after must list exactly the four paths of 2.1 plus the `_artifactStamps` entries that the stamping pass changes for the touched artefact(s) (expected: the stamp entry of `seasonalCharts` and, if the repo stamps per chart, that of `EngineStateMachine`; the script lists the actual set and the Director sees it). Any other differing leaf stops the splice. `drive_master.csv` MD5 `ce842f32...` unchanged before and after (read from `STATE.md` at run time); `cohort_arrays.json` unchanged unless the same clause is found there (the walk of 2.1 is repeated on it and on `summary_*.json`; any further copy is reported, not silently spliced).

### 2.4 Builder code path: is a code change needed?

The cohort copies are produced by `_engine_state_machine()` (`compute_summary_arrays.py`, called per cohort from `tools/regen_seasonal_raw.py` line 87 and `refresh_raw_seasonal`; `cohort_arrays.py` / `compute_seasonal.py` at refresh). Lines 11833 and 11839 show that this function already writes `_ESM_OFF_CLAUSE` into `methodology` (the `% (..., _ESM_OFF_CLAUSE)` argument), so the NEXT cohort refresh will emit the new text. Expected outcome: payload re-splice only, no code change. This is checked by a script step, not assumed: call `_engine_state_machine` on a small fixed synthetic drive set (or read the unit test) and assert that the produced `methodology` contains `_ESM_OFF_CLAUSE` and not `_ESM_OFF_CLAUSE_FORMER`. If the assertion fails, the code change is limited to the builder string (no payload key renamed) and is reported to the Director before use. One more point checked: the `strict_off=True` branch (M546, lines 11837-11842) replaces `_ESM_OFF_CLAUSE` with a different sentence; the four stored copies carry the non-strict header (`off rpm<400`), so they are non-strict builds and the verbatim text of 2.2 is correct for them; the script asserts that the stored header equals the non-strict one before splicing (Q2 covers the header itself).

A regression test `tests/synthetic/test_m874_esm_clause.py` (one line in the CI python list, M563) asserts: no payload string anywhere contains the former clause (regex on the normalised form); the four cohort leaves contain the M858 clause verbatim; the builder constant is the single source.

### 2.5 Language gate (Director ruling Q3)

Add rule `M874-esm-off-clause-former` to `language_gate.py` unconditionally (scope: payload string values, dom, jsx; OLD normalised forms: "pooled off matches rpmdistribution pooledpct 0 and evtraction evpcttime", "independent pooled computations over the same classified seconds"; ledger id M874). The M858 rule at line 420 targets RPM-distribution wording and is not relied on. Context exemption only for strings that literally contain "former" or "sensitivity". The rule must report 0 hits on the rewritten payload and on the rebuilt dashboard.

## 3. Part B: layout-only display tweaks in `xtrail_summary.jsx`

No new content, no `S.*` key change, no payload change, default-view text unchanged. Both edits are small and located by `grep -n` (no whole-file reads).

### 3.1 B1: RegenV2Panel, "Both (side by side)" value labels at the right end

`RegenV2Panel` (line 3600). In the side-by-side view the value labels of the two strata collide for the last speed bins (110-120 and 120-130 km/h). Fixed order (Director ruling Q4): (i) alternating label offsets (slow-polled label above, fast-polled below the point), side-by-side view only; (ii) only if (i) fails the minimum-distance check on real data: hide the label of the stratum with the smaller n, a fixed deterministic rule (smaller n hidden; ties: fast-polled hidden), the value stays in the `<title>` tooltip and the table, no new caption, both strata stay drawn, no contrast implied; (iii) smaller font as a last resort, not below the smallest size already used in the panel. Single-stratum and compiled views are unchanged. Non-default-view check (script): in the side-by-side view every value label's number is present in DOM text (visible `<text>`, `<title>` or table) for both strata and all bins.

### 3.2 B2: AmbientSequenceLines, clipped last x label

`AmbientSequenceLines` (line 464). The month tick labels are drawn with `x = xS(month + "-01")` and left-anchored, so the last label (`2026-12`) starts near the right edge (`W - PR`, PR = 10) and is cut ("20.."). Fix: end-anchored text (`textAnchor="end"`) for any label whose start x plus an estimated label width (7 characters at fontSize 8) exceeds `W - PR`; other labels keep their current left anchor. Fallback: raise `PR`. No new label is added and the axis range is unchanged.

## 4. Tests and pins expected to change

Re-verify by grep before coding (no list is final):

- Expected NO change: default-view tab dumps (`validate_jsdom.js`), `test_m810_methods_tab_view.js`, `test_m811_evidence_links_view.js` text pins, `tests/synthetic/test_regen_display.py`, `test_m856_regen_compiled.py`, `test_m440_regen_sens.py`, `test_ambient_provenance.py`, `test_ambient_reader.py`.
- Possible change, layout pins only: any jsdom test that asserts label count, label x or anchor in the regen side-by-side view or in `data-ambient-sequence` (found by `grep -rn "data-ambient-sequence\|data-regen-stratum" tests/`). If such a pin changes, the diff states which attribute moved (label y offset, `text-anchor`, a hidden-label count) and the pin is updated in the same commit; a pin on rendered TEXT must not change, and if one does the tweak is wrong and is revised.
- Payload-text pins touching the clause: any pin quoting the former clause is re-pointed (a test that expects the former text is a defect of that test, to be reported).
- New: `test_m874_esm_clause.py` (2.4). A jsdom check (new or extended) asserting that with the regen side-by-side view the minimum distance between the shown labels of the two strata is not below the constant in 3.1 for the last two bins, and that the Ambient chart's last tick label has `text-anchor="end"` or a start x inside the viewBox with its estimated end <= W.

## 5. Acceptance criteria (script-checked where possible)

1. Part A walk: former clause count 0 in `summary_arrays.json`, `cohort_arrays.json`, `summary_*.json`, `summary_config.json`; the new clause present at the four paths (script).
2. Isolation diff: exactly the four leaves plus the named `_artifactStamps` entries differ (script, JSON result); `drive_master.csv` MD5 unchanged.
3. Builder assertion of 2.4 passes (no code change) or the code change is reported and approved.
4. Language gate: new or covering rule reports 0 hits on the rewritten payload and on the rebuilt dashboard; `semantic_gate.py` A2 green.
5. `node build_html.js` succeeds; `node validate_jsdom.js` (300 ms per tab) green; default-view tab dumps byte-identical to the pre-change dumps for every tab (script diff). Regen side-by-side and Ambient label checks of section 4 pass.
6. `python tests/synthetic/test_encoding_guard.py`, `python tools/ci_local.py`, `python release_check.py` green; CHANGELOG `M874` entry via `tools/changelog_draft.py` (the model writes only the rationale line; the rationale says "replaced with the M858 clause", never "corrected" or "error").
7. Dashboard change rule (CLAUDE.md): the rebuilt `xtrail_dashboard.html` is presented (one line: layout-only, no `S.*` binding changed; the two charts named) and committed with `xtrail_summary.jsx`, `summary_arrays.json`, `cohort_arrays.json` on the branch; the agent opens and merges the PR on a green `release-gate`.

## 6. What cannot be known before running

- The exact set of `_artifactStamps` entries the stamping pass touches (the script lists them; the Director sees the list).
- Whether further copies of the former clause exist outside the four found (the walk covers every payload file; a further copy is reported, not spliced).
- Which label strategy (3.1 i, ii or iii) clears the overlap on the real data: needs a rendered check of the actual dashboard in the browser pane; the pre-existing M856 compiled view is not affected.
- Whether the cohort-refresh path regenerates the four leaves to byte-identical text (2.4 tests the builder, but only the next refresh confirms it on the live path).
- Visual quality in a real browser; jsdom checks geometry attributes only.

## 7. Director questions (wording only)

- Q1: Is applying `_ESM_OFF_CLAUSE` verbatim to the four cohort copies (no cohort-specific rewording) accepted as within the M858 ratification, so that no new Director wording decision is needed beyond this review?
- Q2 (RULED out of scope, follow-up line in `docs/open_items.md`): The same four strings still open with the state definition `off rpm<400; low 400-1400; ...` (non-strict `<`), while the project rule is engine-off proxy rpm <= 400 (M845). Is this header in scope of the "stale clause" request (then a follow-up milestone, since it concerns the strict_off wording of M546), or deliberately left as the state-grid definition? Rev 1 leaves it unchanged and lists it as an open finding.
- Q3: Is a separate language rule `M874-esm-off-clause-former` wanted if the M858 rule's normalised forms already catch the former clause, or is one rule per ledger id preferred regardless?
- Q4: For B1, is hiding the smaller stratum's label (value kept in tooltip and table) acceptable wording-wise, or must both labels always be visible (then alternating offsets only)?

## 8. Risk register

| Risk | Guard | Action if it fires |
|---|---|---|
| Splice touches more than four leaves | isolation diff stops on any other path | revert, report |
| Builder still writes the former clause | builder assertion of 2.4 | code change limited to the builder string, Director informed |
| Label fix hides a number from the default text dump | tooltip retention, default-view dump byte-diff | revise the tweak |
| Pin on layout fails | pin diff states the moved attribute | update the pin only for layout attributes |
