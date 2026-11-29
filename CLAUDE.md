# X-Trail T33 e-POWER study — standing rules for Claude Code

Longitudinal OBD-II telemetry study of a Nissan X-Trail T33 e-POWER (FWD). Thesis: the HV battery is a power
buffer, not an energy reservoir. Target venues: Applied Energy / IEEE TVT. Language: technical/scientific, precise.
Owner: Andrii. Detail lives in `docs/` (load on demand, do not read everything at session start).

## First actions each session
1. `python tools/state.py` and read `STATE.md` (CHANGELOG head, drive_master rows/MD5, key counts). Disk is ground
   truth; memory, chat history and earlier summaries are frequently stale.
2. Do NOT read `CHANGELOG.md` (1+ MB), `xtrail_summary.jsx` (~15.4k lines), `compute_summary_arrays.py` (~18.9k lines)
   or any raw CSV in full. Use `grep -n`, `head`, `sed -n 'a,bp'`, or `docs/script_index.md`.
3. Deterministic work is done by scripts. Never re-type a number that a script can write; never quote a figure from
   memory. Every reported figure comes from a JSON/CSV written by a script this session, with its provenance.

## Layout
Flat working tree (scripts assume it): scripts, `drive_master.csv`, `summary_*.json`, `xtrail_summary.jsx`,
`build_html.js` at repo root. Raw drive CSVs in `raw/` (set `export XT_RAW_DIR=$PWD/raw`; see `project_paths.py`).
New tooling only under `tools/`. Do not reorganise the tree before the reproduction test in `MIGRATION.md` passes.

## Integrity rules (do not violate)
- Raw CSVs are read-only. `drive_master.csv` is written only by pipeline scripts, never by hand or by an LLM edit.
  Its MD5 is the corpus anchor: verify before and after every milestone. A hook blocks Edit/Write on these files.
- ML16 freeze/restore is mandatory on every ingestion (16 ML/domain columns restored byte-exact, 0/16 diffs).
- Never call `run_pipeline()` / `compute_drive_summary_v6.py` CLI for routine ingestion or arrays-only updates: it
  reprocesses every raw file (~440 s measured at the 410-drive basis, not re-measured since; it grows with the corpus) and refits ML columns (drifts vs the published master; see
  `masterRefitAudit.json`). Use it only for the clean-room audit (`master_refit_audit.py`).
  Arrays-only updates use the additive-splice pattern: compute only the changed key, deep-diff, leaf-level splice.
- `recompute_m119v2=False` by default (~11 min); `recompute_energy_mc=True` every ingestion.
- Seasonal data (`compute_seasonal.py`, `cohort_arrays.py`, `refresh_seasonal_kpis.py`, `speed_split.py`,
  `battery_temp_extremes.py`, `refresh_gtr_headline.py`) is recomputed on every ingestion.
- All displayed dashboard figures bind to pipeline-computed `S.*` keys; hardcoded literals are an anti-pattern.
- Canonical exclusion is `ens_outlier_v2` (== `ens_invalid`). Energy rates use canonical-clean eligibility.
- Statistics: calendar day is the resampling cluster; day-clustered percentile bootstrap (seed 42, 4000 draws),
  TOST/MDE, day-blocked cross-validation. Every reported estimate carries a CI and n (drives, days).
- Use appropriate ML/statistical methods to prevent false-negative and false-optimistic results; report method
  disagreement (e.g. Path A vs Path B) instead of tuning to agree.

## Python file encoding (standing, M777, owner request 2026-11-25)
Every Python `open()`, `read_text()` and `write_text()` in repo code, tests and sub-agent scratch scripts passes `encoding="utf-8"` (the Windows default is cp1251; 
CI fails on `tests/synthetic/test_encoding_guard.py` otherwise). Run `python tests/synthetic/test_encoding_guard.py` before pushing; the tracked pre-push hook 
(`python tools/install_git_hooks.py` once per clone) runs it for you. Briefs to sub-agents that write scripts repeat this rule. Setting `PYTHONUTF8=1` on the machine is recommended.

## Language discipline
- Generator/traction quantities are estimated / reconstructed / model-derived, never "measured".
- TOST "not established" is not "no degradation" (window too short). `CAP_KWH=2.1` and the 20,000 GTC threshold are
  `verified:false`. Three distinct "EFC" quantities exist (FCE / standard EFC / Rainflow-EFC): never conflate.
- The Ukrainian-language companion article is authored manually and is out of scope for code changes.

## CHANGELOG (standing rule)
Every applied change is recorded: newest first, `## M###` prefix, prepended by concatenation (never a
boundary-spanning `str_replace` on a heading). Use `python tools/changelog_draft.py ...`; the model writes only the
rationale line. Large function insertions: two-step marker-then-body pattern.

## Session ledgers (standing, owner decision 2026-09-30)
On EVERY ingestion the new drives must appear in the dashboard section "Sessions (grouped by phase)": `summary_config.json`
`sessionGroups` (that section) and `sessions` (the detailed per-day panel) get one row per new calendar day. They are hand-curated
ledgers that nothing else extends, so this is enforced: stage `extend_session_ledgers` (`tools/extend_session_ledgers.py`, numbers
computed from the master, never typed) runs in `tools/ingest_stages.json`, and `release_check.py` fails if the newest drive date is
not covered or a ledger row disagrees with the master (`sessionLedgerAudit`). An ingestion is not complete until the new days show in
that section (verify in the rebuilt dashboard). The historical Sep 04-11 gap was backfilled in M313 (`--from-date` backfills any uncovered window).

## Language gate (standing, M326)
Forbidden/required wording lives in `language_gate.py` (RULES) and is enforced by `semantic_gate.py` check A2 on the rendered tab dumps, payload string values, `summary_config.json` and `xtrail_summary.jsx` strings (comments WARN). Matching is normalised (NFKC, punctuation collapsed, plural-safe, stripped form, context rules). Every wording fix adds the OLD wording as a rule with its ledger id; a wave (spec `analyses/M326_spec.md`) never renames payload keys.

## ODO reading date (standing, owner decision 2026-11-03)
The dash ODO that Andrii gives with an ingestion ("ODO: <km>") is always as of the END of the last ingested drive, i.e. the date of the newest
drive in the batch. Set `summary_config.json` `vehicle.odometerKm` to the value and `vehicle.odometerAsOf` to that newest drive date; do not
infer the date from a parenthetical such as an unlogged-driving window, and do not ask.

## Dashboard change rule (standing)
Whenever `xtrail_dashboard.html` is rebuilt with a content change (new/changed figure, KPI, tab or wording; not a
byte-identical rebuild): (1) present it in the session: `SendUserFile` with `display: "render"` on `xtrail_dashboard.html`,
plus one line stating what changed and which `S.*` keys it binds to; (2) commit it and push it to GitHub on the session's
working branch together with the sources (`xtrail_summary.jsx`, `summary_arrays.json`, `cohort_arrays.json`) in the same
commit, so the repo dashboard always matches its sources. The agent opens the PR itself (see Version control); Andrii does not.

## Version control (standing)
- `main` = last validated state only: `release_check.py` green, CHANGELOG `M###` entry present, commit tagged `M###`.
- One short-lived branch per milestone (ingestion batch, method change, tooling change). The session's assigned branch
  (`claude/...`) is that branch; push only there, never to another branch without Andrii's permission.
- Only one ingestion branch open at a time: `drive_master.csv`/`summary_*.json` conflict across parallel ingestions.
  Merge before starting the next.
- The agent opens the pull request itself (owner decision 2026-09-30: Andrii neither opens PRs nor merges; do not hand him a compare
  link or ask him to click) when the milestone is complete, the release gate is green, the CHANGELOG entry is written and any required
  audit/Director decision is done. Never for work in progress or a red gate. If no tool can open the PR (no `gh`, no GitHub connector,
  Chrome extension not connected), say so and name what is missing; do not stop at a compare URL, and do not use stored credentials or
  tokens to call the API. Use a merge commit (not squash) so `M###` history survives. PR body follows the repo template if one exists.
- Merging is done by the agent, not by Andrii (owner decision 2026-09-30). Merge only when ALL hold on the PR's current head: every CI
  check green (no pending/red; `release-gate` included), the PR is not a draft and has no merge conflict, no open review thread
  waiting on the agent, the CHANGELOG `M###` entry exists and any required blind audit / Director decision is recorded. Use
  `merge_method: merge` with `expectedHeadSha`. Never merge on red or pending CI, never force-push or bypass a gate; if a condition
  fails, fix it or tell Andrii what blocks. After the merge, restart the branch from `main` and push (see the rule below).
- After a PR is merged, restart the branch from the latest `main` (`git fetch origin main && git checkout -B <branch> origin/main`);
  never stack new commits on merged history.

## Workflow entry points
- Routine ingestion: skill `ingest-drive` (runs `python tools/run_ingest.py`; stops on any failed gate). Automatic trigger (M508, owner 2026-10-25): the SessionStart hook `.claude/hooks/new-drives-check.sh` (`tools/new_raw_files.py`) reports raw CSVs in `raw/` that are not in `raw_manifest.json`; when it does, start the `ingest-drive` skill before any other work (it needs the driver-recorded ambients first; ask Andrii if they are missing). The hook is silent when nothing is new and never blocks a session.
- New analysis / method change: skill `new-analysis` (pre-registered spec, blind audit, Director decision).
- Article claims: no register (retired M301). A figure entering the article needs an Opus audit and Andrii's explicit sign-off, recorded in the CHANGELOG entry.
- Release gate (authoritative, clean environment): `python release_check.py`.
- CI (M368, Actions-minutes budget): `.github/workflows/ci.yml` runs on `pull_request` and manual `workflow_dispatch` only, as parallel jobs `python-tests` (a 3-shard matrix over the python test list, round-robin by line: add a new python test as one line in the list, M563), `js-tests` and `release-check` plus the aggregator `release-gate` (needs all three; M562, owner 2026-11-02: repository public, minutes no longer critical), cancelled per ref when a newer push arrives. There is no push trigger: a branch without a PR is not checked by CI, so run `python release_check.py` locally before pushing. A PR run took about 25 minutes serial and about 10 minutes with the M562 split (measure from `gh run list`; the old "~7 minutes" figure was stale). The merge condition below applies to the PR run's checks; `release-gate` is green only if all three jobs are.
- jsdom validation needs `node_modules` (`npm ci`); wait a full 300 ms per tab before targeting content.

## Models and agents (token discipline)
Default main session: Sonnet. Subagents (`.claude/agents/`): `data-worker` (Haiku: run scripts, inventory, route
failures; NO code edits, NO gate bypass), `analytical-auditor` (Sonnet: blind reproduction, method review),
`research-director` (Opus: methodology, interpretation, go/no-go on figures). Subagents cannot spawn subagents;
the main session dispatches all of them. Agents exchange JSON briefs (<2 KB), never prose summaries of numbers.
Escalate: any new headline figure or method change -> blind audit; any figure entering the article -> Opus audit
plus Andrii's sign-off recorded in the CHANGELOG entry.

### Effort by role and task type (set per dispatch, escalate on a trigger, not a hunch)
| Work | Model / effort | Notes |
|---|---|---|
| Run scripts, inventory, MD5/row-count checks, log triage | `data-worker` Haiku, low | Deterministic; no interpretation, no code edits. |
| Tooling, tests, ingestion code, routine fixes | Sonnet main, medium | Read real signatures with grep first; known-answer test for new estimators. |
| Blind reproduction and method review | `analytical-auditor` Sonnet, high (Opus for article-bound/thesis-level) | Independence matters more than speed; give claim + data path only. |
| Methodology, go/no-go on a figure, article claims | `research-director` Opus, high | Compact JSON briefs only; needs Andrii sign-off for article figures. |

Escalation triggers: a flag in `delta_report.json`, a new headline figure, a method change, a KPI outside its previous CI,
or a failed gate that is not a plain environment error. No trigger -> stay at the cheap tier. Effort never replaces the
gates (script-written numbers, blind reproduction, Director decision). Each dispatch states scope and a stop condition
(e.g. "resampling unit and leakage only" vs "full method review") and returns a JSON brief (<2 KB).

## Owner decisions
- 2026-09-29 (Andrii), superseding the earlier same-day decision "raw/ treated as original": open integrity item **F03
  (raw content provenance)**, linked to F02. 335/457 files in `raw/` (at that time; 333/489 on the current corpus) fail `raw_manifest.json` sha256 AND normHash (row counts
  match); a stratified re-analysis showed hash-matching files reproduce the published master exactly (0 cells) while
  hash-failing files do not (442 cells in 15 sampled). (The same-day statement "no other originals exist" is superseded by the
  2026-10-02 entry below.)
  Reference of record for published figures = the published master/arrays (`drive_master.csv` MD5 `0bcfc400...`);
  a fresh rebuild from today's `raw/` is a **provenance-sensitivity analysis**, not a correction. Do not switch silently.
- Wording (Director, 2026-09-29; counts and originals clause revised 2026-10-02): never "reproducible from raw data" for
  raw-pass keys. Disclose: "published values derived from the M299 corpus; 333/489 archived raw copies in `raw/` do not match
  recorded hashes (lower-precision re-exports); sha256-verified originals exist and are consistent with the published per-drive
  raw-derived values (see 2026-10-02 entry)". Never "proven", never "corrections". Call fresh-rebuild deltas "provenance sensitivity", never "corrections"/"errors". No new article figure from
  raw-pass keys until F03 is resolved or Andrii signs off a disclosed dual report. A delta that moves a figure outside its CI or
  flips a TOST/decision outcome escalates to the Director.
- 2026-10-02 (Andrii, after Director ruling "revise" and a blind audit): **originals recovered**. A read-only sweep of the
  Investigation folder (loose CSVs + 43 ZIPs; `analyses/audit_v3_triage/zip_sweep_report.json`) found a byte-identical original
  (sha256 = `raw_manifest.json`) for all 333 hash-failing canonical files; copies are in `<Investigation>/originals_recovered/`
  (outside the repo, produced by `tools/originals_recover.py`; do not place them in `raw/`; inventory in `originals_manifest.json`, `archiveOfRecord:false`, generated by `tools/originals_manifest.py`, not a re-anchoring). The `raw/` copies of these files are
  lower-precision re-exports (e.g. HV current -2.5999 -> -3). Evidence (`analyses/F03_originals/`, spec pre-registered): rebuild
  from the originals gives 161/186 identical columns vs 69/186 from `raw/`; 0 raw-derived non-ML columns drift on the 333 swapped
  drives; the 25 remaining drifted columns are ML/refit outputs and drift identically on the 43 hash-verified new drives, are
  deterministic run to run and identical under Python 3.11.15 and 3.12 (ML16 frozen historic fit; not raw content). Blind audit:
  0 mismatches original-vs-published (41 drives, vs both current master and 0bcfc400); `raw/` copies mismatch on 36/41 (the 5
  matches differ only in GPS cells, i.e. ~12% of the 333 may be value-neutral). Allowed wording: "consistent with the published
  raw-derived per-drive values deriving from the sha256-verified originals; the archived `raw/` copies of 333 files are
  lower-precision re-exports". NOT yet decided and NOT to be done silently: re-anchoring (originals as a second sha256-manifested
  archive is the preferred path; swapping `raw/` only by Andrii's separate decision after a no-new-drive arrays control build with
  deltas inside CI). Until then F03 stays open; the dashboard F03 disclosure uses the allowed wording from M325 (generated from `f03_provenance.json`, canonical counts 333/489); article wording stays unchanged (the Ukrainian companion is out of scope); and no new article figure from
  raw-derived keys without the Opus audit and Andrii's sign-off. F03 ledger rows (F01, F01.r2, C3.18, C14.9, C14.12, E-N1, p1.6)
  are re-ruled by the Director per row.
- 2026-10-03 (Andrii): **F03 option 2 approved**: the sha256-verified originals are REGISTERED as a second sha256-manifested archive (`originals_manifest.json`: status "registered as a second sha256-manifested archive", `registeredAs`, `ownerDecision`, `backup`; still `archiveOfRecord:false`; `raw/` and `raw_manifest.json` unchanged; the published figures and the pipeline basis stay `raw/`). Andrii states backups of all raw CSVs exist on his side (recorded, not verifiable from the repo). Option 3 (replacing `raw/` by the originals) is NOT decided: it needs a no-new-drive arrays control build with every delta inside its CI, Director review and Andrii's separate decision; until then every raw-derived figure keeps the "raw/ basis, provenance-sensitive (F03)" label and the article restriction above. The read-only raw-vs-originals comparison of the speed and HV current/voltage columns was approved the same day (nothing copied into `raw/`).
- 2026-10-04 (Andrii, in chat, quoted verbatim): "F03 - you decide if we need to replace /raw dependent on data quality. We should keep the CSVs with the more correct data only." and "Overwrite  raw/ files, I allow". **F03 option 3 executed (M366)** after a no-new-drive control build (13/13 CI-checkable builder estimates inside their CI), a blind audit, a Director ruling and a post-swap headline gate: `raw/` holds the sha256-verified originals (489/489 canonical files match `raw_manifest.json`; the two `comparison_only` files keep their pre-existing mismatch); the 333 lower-precision re-exports are archived outside the repo (`<Investigation>/raw_reexports_archived_2026-10-04/`, sha256 list `analyses/F03_originals/archived_reexports_sha256.json`). Label for raw-derived figures: "raw/ = sha256-verified originals (M366)" (replaces "raw/ basis, provenance-sensitive (F03)"). Headline gate: 1,480 of 1,485 CI-checkable estimates stay inside their previous CI; the 5 outside are FUEL-12 (rate integral vs counter; disclosed in the Fuel tab: the re-exports had raised the rate-integral totals by about 0.23 %). The five GTR blocks written once by one-off tools (gtrClosure, sensitivity, simultaneity, crossval, speedSplit) are NOT refreshed and are labelled as computed on the former re-exports (follow-up milestone). Never "corrected", "errors", "proven" or "fully reproducible from raw data" (ML columns still drift on a refit; the clean-room rebuild stays open); the article restriction stays (Opus audit + Andrii's sign-off). Details: `analyses/M366_spec.md`.
- 2026-10-03 (Andrii, in chat; reverses the 2026-10-02 hide decision): the GTR flow diagram (Sankey) is shown BY DEFAULT in every mode (M360), drawn from the unconstrained point allocation with explicit hatched unallocated-residual branches (generator node and battery node) and the non-closure note beside it; nothing is rescaled to close (alpha* stays a labelled closure parameter in the closure block, never drawn). Wording: "represented with an explicit residual", never "repaired"/"closed" for F04. Director ruling in `analyses/M360_spec.md`.
- 2026-10-01/02 (Andrii), external audit v3 triage (`analyses/audit_v3_triage/`; ledger of 1,214 rows, not committed): single
  top-level Fuel tab holds all fuel charts (the code's host tab is named "charts"); retire UNUSED files only (`soc_patterns.json`,
  `f01_perdrive_correction.csv`, `highspeed_130_runlength_check.csv` are kept); fuel cost (FUEL-13) rejected; GateA2 (M308
  plausibility gate: per-channel resolution check + `signal_representation.json`, flag-only, never repairs) is GO after M320-M322
  and before the next ingestion, needs spec + Sonnet audit. The logger is Car Scanner ELM OBD2: fuel rate/counter are
  app-calculated, so say "logged/app-calculated", never "measured". The OEM Article-10 rated capacity (5 Ah) vs `CAP_KWH=2.1`
  is a lead only: do not change `CAP_KWH` silently. Audit figures are known-answer targets, never typed into the repo.
- Ingesting new drives (new phone exports) is allowed under: sha256/normHash of each new file recorded at ingestion and an
  off-chat backup kept; 0/16 ML diffs and 0 pre-existing-row diffs gates; arrays step attributed via a no-new-drive control build
  (or splice) so provenance drift is not mixed into new-data changes; post-ingest arrays labelled "not M299-reproducible".
- Do not modify raw files or `raw_manifest.json` records; `tools/verify_import.py` (full mode) keeps reporting the mismatch.
- 2026-10-14 (Andrii, in chat, answers a-g to the regeneration-programme assessment of `regen_pack_temperature_soc_implementation_prompt.md`): (a) the legacy regen bars are REPLACED by the new estimator, staged: only after stages MB (M440), MC (M441) and MD and after the Director's decision on the legacy-versus-v2 differences (ME); (b) SOC edges [40, 50, 55, 60, 63, 66, 69, 72, 100] with an explicit "below 40 %" outside-band row (display/analysis bands, not identified BMS thresholds); (c) the SOC-standardization reference is ONE fixed all-cohort KE-weighted SOC mix, never per cohort or per bar (MD); (d) support floors: legacy n >= 200 plus >= 10 drives on >= 5 days, with a precision field; (e) the cold view is built, the full observed temperature-bin range is always drawn and cold winter data is displayed when collected; (f) a per-drive, content-hash-keyed cache of compact sufficient statistics is allowed: `regen_cache/` (git-ignored; tools/regen_v2_cache.py) keyed by the raw-file SHA-256, the loader/despike/speed-priority versions, the policy hash, the extractor source hash and the variant; the offset charge sits in a separate file keyed by `i_off`; aggregation never rereads raw CSVs; (g) the 300 rpm engine-off proxy is kept. Stage MC is M441 (`tools/regen_v2*.py`, ingestion stage `regen_v2`, payload keys `regenCaptureV2` and, on demand, `regenCaptureV2Study`; no dashboard change); MD/ME/MF follow; the stage sequence and the cadence-invariance gate (ME is blocked if a supported decision cell fails) are in `analyses/M441_spec.md`.
- 2026-10-19 (Andrii, in chat; stage ME, M446-M451): **decision (a) is departed from, with sign-off.** The displayed regeneration bars are the cadence-stratified NATIVE v2 apparent KE recovery (`regenDisplayV2`; fast-polled and slow-polled drives separately, slow-polled default, no pooled bar, per-stratum resolution bracket `b_nat`, SOC selector, Observed / SOC-standardized basis with the one fixed reference mix), not a single replacing estimator and not the harmonized 3 s level. Basis: PCL-1 was not run and M442 G2 is not testable (`analyses/PCL1_sizing.json`); the route lifts the M442 Rev 1.3 E2/E4 blocks as a recorded deviation (Director review of `analyses/M446_spec.md` Rev 1.1, ruling Rev 1.3, two blind audits `analyses/M446_audit.json` / `M446_audit2.json`, merged as PR 140, tag M451). Sign-off: Andrii's reply 'Go ahead' to the binding question (verbatim in the CHANGELOG entry M451). The B6 cadence-invariance check stays FAILED and is shown beside the chart; `b_nat` is a sensitivity on data already seen, never a gate; the two strata are not comparable and no contrast is drawn; cold (2 days per stratum at the time) was exploratory with no interval (superseded for the interval by the 2026-11-10 entry below). Language: 'cadence-stratified native apparent KE recovery (assumed mass)'; never true / more accurate level, cadence-corrected / -adjusted, G2 passed, total accuracy interval, optimal / peak temperature, fast vs slow (rule `M446-stratified-display` in `language_gate.py`). The legacy payload keys stay unchanged; the legacy views render only without `regenDisplayV2` and in compare mode (labelled).
- 2026-11-10 (Andrii, in chat, answer "Show, labelled exploratory"; M608, record `analyses/M608_owner_decision_cold_intervals.json`): once the cold cohort reached the pre-registered 5-day floor per stratum (fast 40 drives / 9 days, slow 15 drives / 5 days; blind audit reproduced both exactly), the cold regeneration day intervals ARE shown, labelled exploratory. Still no fast-versus-slow and no cold-versus-warm contrast; the B6 cadence-invariance check stays FAILED and shown; the article restriction is unchanged. This supersedes only the "no interval" wording for cold in the 2026-10-19 entry.
- 2026-11-14 (Andrii, in chat, verbatim: "I think I misunderstood last time and I want that cold-warm contrast back"; scope answer "Compare charts only"; on the article: "Article is my own responsibility."; M646, spec `analyses/M646_spec.md` Rev 1, Director review R1-R9): the Compare charts show the Cold / Shoulder minus Warm difference (gross kWh/100 km, engine-on share, EV distance share) raw and route-mix standardised (urban/non-urban only), day-clustered bootstrap interval, `S.cohortContrast`, labelled a difference between thermal classes (season, route, load and period move together), never a temperature effect; Cold is exploratory (fewer than 10 effective days: no verdict wording) and its route-standardised version is not estimable at the current support. This supersedes ONLY the clause "no cold-versus-warm contrast" of the 2026-11-10 entry, and only for the Compare charts: the regeneration view keeps its per-stratum bars, fast-versus-slow stays undrawn, the B6 check stays FAILED and shown. The article rule above (Opus audit and Andrii's sign-off) is not edited by this entry; each contrast row says so.
- 2026-11-14 (Andrii, in chat, M653; answer to the open question of M652): "Yes, mileage pace can be shown." `officialDisclosureCorrelation.usageRate.yearsToOfficialLifeKm` = disclosed mileage / logged km per year is shown as plain arithmetic, labelled not a battery-life estimate; every modelled year output stays retracted (M114). Spec `analyses/M653_spec.md`.
- 2026-11-29 (Andrii, in chat, verbatim): "I think we can discountinue second E4ORCE vehicle and its tab, isnce we do not have new drives for analysis and 9 existing drives are not giving enough data." M805 (spec `analyses/M805_spec.md` Rev 2, Director review): the Cross-vehicle tab and the second-vehicle wording are removed from the dashboard. The payload block `crossVehicle`, its builder scripts and the `crosscheck` ingestion stage stay DORMANT (not rendered); retiring them needs a tooling milestone with the owner's consent and an isolation diff. `raw/` e-4ORCE files and `raw_manifest.json` are untouched.

- 2026-11-29 (Andrii, in chat, verbatim): "\"What this tab answers\" is a useless part and should be removed and not be added. I do not need \"Jump to\" sections an any tab. This is not a simplification of the narratives." M807 (spec `analyses/M807_spec.md` Rev 2): the M806 reader guide is removed from Charts, Distribution and Highway vs city; no tab gets an intro box or jump list. Same day (verbatim): "\"What this study found\" section should be moved to the end of the Overview tab." (M807). Navigation aids do not count as narrative simplification.

## Open items (verify against CHANGELOG/disk before acting)
- Backlog follow-ups and the next-ingestion checklist (owner decision 2026-11-16: the remaining items continue with the next ingestion): `docs/open_items.md`; read it when starting an ingestion or when asked what is still open.
- Clean-room raw->master rebuild is an OPEN item (published master differs from a fresh rebuild in ML columns).
- F03 (raw content provenance): resolved at the raw-file level by M366 (see Owner decisions 2026-10-04). Of the five GTR blocks that M366 left carried, four are refreshed on the live corpus and re-run at every ingestion (`gtrClosure` M372/M377c, `sensitivity` / `simultaneity` / `speedSplit` M373/M377b, last re-run at M426); only `crossval` stays a labelled carried block (`generatorTractionRecon.staleBlocks`: pre-M366 basis, 82 drives, Path A coefficients unpreserved, not recomputable, not a validation of the current headline). Remaining: a new cross-validation would be a new analysis (spec, blind audit, Director) and the clean-room rebuild.
- F02 (raw-archive byte identity): the originals for the 333 hash-failing files now exist outside `raw/` (see Owner decisions
  2026-10-02), so F02 is no longer blocked for those; the 156 hash-passing files already match. F03 (raw content provenance) was
  resolved at the raw-file level by M366 (see the F03 bullet above); what remains open is the clean-room rebuild and a new cross-validation. Audit v3 follow-up plan: `analyses/audit_v3_triage/HANDOFF.md` (milestone numbers there
  are proposals, renumber from the CHANGELOG head).
- `recon_engine.py` battery-current sign convention: confirm resolution in CHANGELOG (M258+); GTR headline must
  match `fuel_recon_master.csv` regenerated by `fuel_recon.py --all`.
- Bring-forward items closed (verified on disk 2026-10-19): `corpus_manifest._classify` classifies `e4orce_master.csv` / `e4orce_ambient.csv` as `derived` (fixed in M207; probed with five filenames); the `assemble()` methodology text in `m119v2_model.py` is correct at source with an import-time guard (`_METHODOLOGY_FORBIDDEN_PHRASES`, M285). Neither is an open item any more.
- Regeneration programme (M439-M451): stage ME is DONE (M446-M451, merged as PR 140): the dashboard binds to `regenDisplayV2` (see Owner decisions 2026-10-19); every ingestion refreshes it through the `regen_v2` stage (about 320-350 s (runs/20261110T232013Z: 316 s; runs/20261105T173024Z: 353 s); the decimated variants d2p0 d2p1 d3p0 d3p1 d3p2 are extended for new drives). Open: stage MF (BMS charge-limit channel, corroboration only); the displayed rows change with new drives, so check `analyses/regen_std_state.json` flags and escalate to the Director if a displayed cell changes support status, if S* changes in a displayed view or if a point leaves its previous day interval (M446 Rev 1.1 O7). PCL-1 (`analyses/PCL1_spec.md`, `tools/pcl_*.py`) is NOT RUN: Andrii delegated the decision (chat, 2026-10-15) and the agent decided not to start it (`analyses/PCL1_sizing.json`: resolves about +-2.6 pp at 100 paired days against a cadence effect of about 1 pp; G2 pass probability 0; about five months of switching the logger polling setting); Andrii can start it by choosing a START DATE (spec hashes in the CHANGELOG before the first trip).
- Parked on purpose (2026-10-19, Andrii in chat): (1) the road-load (Path A) versus fuel (Path B) cross-validation, spec `analyses/M456_spec.md`: Andrii has NO vehicle road-load data (CoC / WLTP F0 F1 F2, Cd x A, mass in running order) and cannot provide it; the carried `generatorTractionRecon.crossval` block stays labelled historic; resume only if such data appear. (2) stage MF (BMS possible input power), spec `analyses/M457_spec.md` Rev 1.1: shelved, not frozen, not built. (3) the M119 refit waits for the next ingestions; the clean-room raw -> master rebuild follows it.
- Article: three-way EFC disambiguation; the stationary-vs-high-speed start ratio is the SoC-standardised, day-clustered M497 estimate (`socHysteresis.startRatioClustered`: counts, days, intervals and wording ladder are script-written there; the former "7 events" referred to one SoC-60 cell and is stale). No article figure from it without the Opus audit and Andrii's sign-off.
