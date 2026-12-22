<!-- The complete CLAUDE.md as it stood at M944 (HEAD 0268d3c4), kept verbatim when CLAUDE.md became a core plus skills (M945, 2026-12-22). Read-only history. -->

# X-Trail T33 e-POWER study — standing rules for Claude Code

Longitudinal OBD-II telemetry study of a Nissan X-Trail T33 e-POWER (FWD). Thesis: the HV battery is a power
buffer, not an energy reservoir. Target venues: Applied Energy / IEEE TVT. Language: technical/scientific, precise.
Owner: Andrii. Detail lives in `docs/` (load on demand, do not read everything at session start).

## First actions each session
1. `python tools/state.py` and read `STATE.md` (CHANGELOG head, drive_master rows/MD5, key counts). Disk is ground
   truth; memory, chat history and earlier summaries are frequently stale.
2. Do NOT read `xtrail_summary.jsx` (~16.5k lines), `compute_summary_arrays.py` (~19.3k lines), `CHANGELOG.md` (recent entries only, about 0.5 MB; closed months
   are byte-exact under `docs/history/changelog/`) or any raw CSV in full. Use `grep -n`, `head`, `sed -n 'a,bp'`, or `docs/script_index.md`.
3. Deterministic work is done by scripts. Never re-type a number that a script can write; never quote a figure from
   memory. Every reported figure comes from a JSON/CSV written by a script this session, with its provenance.

## Layout
Flat working tree (scripts assume it): scripts, `drive_master.csv`, `summary_*.json`, `xtrail_summary.jsx`,
`build_html.js` at repo root. Raw drive CSVs in `raw/` (set `export XT_RAW_DIR=$PWD/raw`; see `project_paths.py`).
New tooling only under `tools/`. Do not reorganise the tree without a tooling milestone (`docs/history/MIGRATION.md` records the original import).

## Integrity rules (do not violate)
- Raw CSVs are read-only. `drive_master.csv` is written only by pipeline scripts, never by hand or by an LLM edit.
  Its MD5 is the corpus anchor: verify before and after every milestone. A hook blocks Edit/Write on these files.
- ML16 freeze/restore is mandatory on every ingestion (16 ML/domain columns restored byte-exact, 0/16 diffs).
- Never call `run_pipeline()` / `compute_drive_summary_v6.py` CLI for routine ingestion or arrays-only updates: it
  reprocesses every raw file (several minutes, not re-measured since the 410-drive basis, the corpus is 878 drives now; it grows with the corpus) and refits ML columns (drifts vs the published master; see
  `masterRefitAudit.json`). Use it only for the clean-room audit (`master_refit_audit.py`).
  Arrays-only updates use the additive-splice pattern: compute only the changed key, deep-diff, leaf-level splice.
- `recompute_m119v2=False` by default (~11 min); `recompute_energy_mc=True` every ingestion.
- Seasonal data (`compute_seasonal.py`, `cohort_arrays.py`, `refresh_seasonal_kpis.py`, `speed_split.py`,
  `battery_temp_extremes.py`, `refresh_gtr_headline.py`) is recomputed on every ingestion.
- All displayed dashboard figures bind to pipeline-computed `S.*` keys; hardcoded literals are an anti-pattern.
- Canonical exclusion is `ens_outlier_v2` (== `ens_invalid`). Energy rates use canonical-clean eligibility.
- Implausible samples (standing, owner decision 2026-12-18, M919): when any PID value falls outside its plausible range (any channel, now and for every drive added later), isolate only that SAMPLE (set it to missing at the source through one shared entry point, with a reason code, file, timestamp and value written to `data_health.json`), never the whole drive: dropping a drive removes its valid samples from every count and distorts the dashboard. The drive stays in the corpus; its per-drive extrema, cycle counts and records are recomputed from the remaining samples; raw files stay untouched. Reference implementation: `soc_spike.py` (`soc_quarantine_mask`, range first, then the spike rule). New ingestions and new channels follow it. Done as M939 (`docs/roadmap_m916_audit.md` section 5c): ONE shared table `sample_bounds.py` (plausible range per channel, reason codes, table hash in the CHANGELOG) is read by the builder, the intake-air sidecar and the data-health scan, and the six legacy whole-drive caps of the Records are retired; add every new channel to the table. The 44 other raw readers keep their own filters (open follow-up, `docs/open_items.md` 0.0c item 4). This rule does not touch the canonical energy-balance exclusion above (`ens_outlier_v2`), which is a different test. Wording: "quarantined at the source as an out-of-range sample", never "corrected".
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
rationale line. Large function insertions: two-step marker-then-body pattern. Closed months leave `CHANGELOG.md` with `python tools/changelog_roll.py --write` (M942; clean tree, no run live; history parts are never edited, sha256 in `docs/history/changelog/MANIFEST.json`); code that searches old entries calls `tools/changelog_io.py` `read_all`, never `open("CHANGELOG.md")`.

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
byte-identical rebuild): (1) present it in the session: the session's file-display tool (`SendUserFile` with `display: "render"` where available) on `xtrail_dashboard.html`,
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
- Ingestion standing facts: run with `PYTHONUTF8=1 XT_RAW_DIR=$PWD/raw XT_INGEST_LABEL=M### XT_ALLOW_STALE_CARRY=1` (M119-v2 is recomputed on demand only, so its carried block lags the corpus at every ingestion: never ask about the waiver, disclose the carry in the CHANGELOG/report, recompute only when Andrii asks; owner 2026-11-20). MyNISSAN cloud data are auxiliary and complementary: days without cloud rows are standstill days, never "reporting gaps" (owner 2026-11-25); the M767 grade-class shares are refreshed when a cloud export is available at the ingestion, otherwise they stay carried and labelled with their corpus basis (owner 2026-11-24).
- Routine ingestion: skill `ingest-drive` (runs `python tools/run_ingest.py`; stops on any failed gate). Automatic trigger (M508, owner 2026-10-25): the SessionStart hook `.claude/hooks/new-drives-check.sh` (`tools/new_raw_files.py`) reports raw CSVs in `raw/` that are not in `raw_manifest.json`; when it does, start the `ingest-drive` skill before any other work (it needs the driver-recorded ambients first; ask Andrii if they are missing). The hook is silent when nothing is new and never blocks a session.
- New analysis / method change: skill `new-analysis` (pre-registered spec, blind audit, Director decision).
- Article claims: no register (retired M301). A figure entering the article needs an Opus audit and Andrii's explicit sign-off, recorded in the CHANGELOG entry.
- Release gate (authoritative, clean environment): `python release_check.py`.
- CI (M368, Actions-minutes budget): `.github/workflows/ci.yml` runs on `pull_request` and manual `workflow_dispatch` only, as parallel jobs `python-tests` (a 3-shard matrix over the python test list, round-robin by line: add a new python test as one line in the list, M563), `js-tests` and `release-check` plus the aggregator `release-gate` (needs all three; M562, owner 2026-11-02: repository public, minutes no longer critical), cancelled per ref when a newer push arrives. There is no push trigger: a branch without a PR is not checked by CI, so run `python tools/ci_local.py` (local mirror of the CI list; runs in a temporary copy so tests cannot clobber tracked files, M628) and `python release_check.py` (which does not run the unit list) locally before pushing. A PR run took about 25 minutes serial and about 10 minutes with the M562 split (measure from `gh run list`; the old "~7 minutes" figure was stale). The merge condition below applies to the PR run's checks; `release-gate` is green only if all three jobs are.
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
- F03 / raw provenance (owner decisions 2026-09-29 to 2026-10-04, executed as M366; verbatim text and evidence in `docs/owner_decisions.md`, `analyses/M366_spec.md`): `raw/` holds the sha256-verified originals (`python tools/verify_import.py`: 889 of the 891 manifest entries match at 878 drives; the two `comparison_only` files keep their pre-existing mismatch; 489/489 was the count at M366); the 333 lower-precision re-exports are archived outside the repo; the originals are also registered as a second sha256-manifested archive (`originals_manifest.json`, `archiveOfRecord:false`). Label raw-derived figures "raw/ = sha256-verified originals (M366)". Never "corrected", "errors", "proven" or "fully reproducible from raw data" (ML columns still drift on a refit; the clean-room rebuild is open); call fresh-rebuild deltas "provenance sensitivity". A delta outside its CI or flipping a TOST/decision outcome escalates to the Director; no new article figure from raw-derived keys without the Opus audit and Andrii's sign-off.
- 2026-10-03 (Andrii, in chat; reverses the 2026-10-02 hide decision): the GTR flow diagram (Sankey) is shown BY DEFAULT in every mode (M360), drawn from the unconstrained point allocation with explicit hatched unallocated-residual branches (generator node and battery node) and the non-closure note beside it; nothing is rescaled to close (alpha* stays a labelled closure parameter in the closure block, never drawn). Wording: "represented with an explicit residual", never "repaired"/"closed" for F04. Director ruling in `analyses/M360_spec.md`.
- External audit v3 triage (owner 2026-10-01/02; ledger and details in `docs/owner_decisions.md`, `analyses/audit_v3_triage/`): one top-level Fuel tab holds all fuel charts; fuel cost (FUEL-13) rejected; retire UNUSED files only; the logger is Car Scanner ELM OBD2 and the fuel rate/counter are app-calculated, so say "logged/app-calculated", never "measured"; the OEM Article-10 rated capacity (5 Ah) vs `CAP_KWH=2.1` is a lead only: do not change `CAP_KWH` silently; audit figures are known-answer targets, never typed into the repo; GateA2 (M308 plausibility gate) is flag-only and never repairs.
- Ingesting new drives (new phone exports) is allowed under: sha256/normHash of each new file recorded at ingestion and an
  off-chat backup kept; 0/16 ML diffs and 0 pre-existing-row diffs gates; arrays step attributed via a no-new-drive control build
  (or splice) so provenance drift is not mixed into new-data changes; post-ingest arrays labelled "not M299-reproducible".
- Do not modify raw files or `raw_manifest.json` records; `tools/verify_import.py` (full mode) keeps reporting the mismatch.
- Regeneration programme decisions a-g (owner 2026-10-14; verbatim in `docs/owner_decisions.md`): SOC display bands [40, 50, 55, 60, 63, 66, 69, 72, 100] with an explicit "below 40 %" row; ONE fixed all-cohort KE-weighted SOC reference mix; support floors n >= 200 and >= 10 drives on >= 5 days; the cold view is built and the full observed temperature range is drawn; `regen_cache/` (git-ignored, keyed by raw SHA-256 and code hashes) is allowed; the 300 rpm engine-off proxy is kept (clause (g) REVERSED 2026-12-06, see the M845 entry below). Decision (a) was departed from on 2026-10-19 (next entry).
- 2026-10-19 (Andrii, in chat; stage ME, M446-M451): **decision (a) is departed from, with sign-off.** The displayed regeneration bars are the cadence-stratified NATIVE v2 apparent KE recovery (`regenDisplayV2`; fast-polled and slow-polled drives separately, slow-polled default, no pooled bar, per-stratum resolution bracket `b_nat`, SOC selector, Observed / SOC-standardized basis with the one fixed reference mix), not a single replacing estimator and not the harmonized 3 s level. Basis: PCL-1 was not run and M442 G2 is not testable (`analyses/PCL1_sizing.json`); the route lifts the M442 Rev 1.3 E2/E4 blocks as a recorded deviation (Director review of `analyses/M446_spec.md` Rev 1.1, ruling Rev 1.3, two blind audits `analyses/M446_audit.json` / `M446_audit2.json`, merged as PR 140, tag M451). Sign-off: Andrii's reply 'Go ahead' to the binding question (verbatim in the CHANGELOG entry M451). The B6 cadence-invariance check stays FAILED and is shown beside the chart; `b_nat` is a sensitivity on data already seen, never a gate; the two strata are not comparable and no contrast is drawn; cold (2 days per stratum at the time) was exploratory with no interval (superseded for the interval by the 2026-11-10 entry below). Language: 'cadence-stratified native apparent KE recovery (assumed mass)'; never true / more accurate level, cadence-corrected / -adjusted, G2 passed, total accuracy interval, optimal / peak temperature, fast vs slow (rule `M446-stratified-display` in `language_gate.py`). The legacy payload keys stay unchanged; the legacy views render only without `regenDisplayV2` and in compare mode (labelled).
- 2026-11-10 (Andrii, in chat, answer "Show, labelled exploratory"; M608, record `analyses/M608_owner_decision_cold_intervals.json`): once the cold cohort reached the pre-registered 5-day floor per stratum (fast 40 drives / 9 days, slow 15 drives / 5 days; blind audit reproduced both exactly), the cold regeneration day intervals ARE shown, labelled exploratory. Still no fast-versus-slow and no cold-versus-warm contrast; the B6 cadence-invariance check stays FAILED and shown; the article restriction is unchanged. This supersedes only the "no interval" wording for cold in the 2026-10-19 entry.
- 2026-11-14 (Andrii, in chat, verbatim: "I think I misunderstood last time and I want that cold-warm contrast back"; scope answer "Compare charts only"; on the article: "Article is my own responsibility."; M646, spec `analyses/M646_spec.md` Rev 1, Director review R1-R9): the Compare charts show the Cold / Shoulder minus Warm difference (gross kWh/100 km, engine-on share, EV distance share) raw and route-mix standardised (urban/non-urban only), day-clustered bootstrap interval, `S.cohortContrast`, labelled a difference between thermal classes (season, route, load and period move together), never a temperature effect; Cold is exploratory (fewer than 10 effective days: no verdict wording) and its route-standardised version is not estimable at the current support. This supersedes ONLY the clause "no cold-versus-warm contrast" of the 2026-11-10 entry, and only for the Compare charts: the regeneration view keeps its per-stratum bars, fast-versus-slow stays undrawn, the B6 check stays FAILED and shown. The article rule above (Opus audit and Andrii's sign-off) is not edited by this entry; each contrast row says so.
- 2026-11-14 (Andrii, in chat, M653; answer to the open question of M652): "Yes, mileage pace can be shown." `officialDisclosureCorrelation.usageRate.yearsToOfficialLifeKm` = disclosed mileage / logged km per year is shown as plain arithmetic, labelled not a battery-life estimate; every modelled year output stays retracted (M114). Spec `analyses/M653_spec.md`.
- 2026-11-29 (Andrii, in chat, verbatim): "I think we can discountinue second E4ORCE vehicle and its tab, isnce we do not have new drives for analysis and 9 existing drives are not giving enough data." M805 (spec `analyses/M805_spec.md` Rev 2, Director review): the Cross-vehicle tab and the second-vehicle wording are removed from the dashboard. The payload block `crossVehicle`, its builder scripts and the `crosscheck` ingestion stage stay DORMANT (not rendered); retiring them needs a tooling milestone with the owner's consent and an isolation diff. `raw/` e-4ORCE files and `raw_manifest.json` are untouched.

- 2026-11-29 (Andrii, in chat, verbatim): "\"What this tab answers\" is a useless part and should be removed and not be added. I do not need \"Jump to\" sections an any tab. This is not a simplification of the narratives." M807 (spec `analyses/M807_spec.md` Rev 2): the M806 reader guide is removed from Charts, Distribution and Highway vs city; no tab gets an intro box or jump list. Same day (verbatim): "\"What this study found\" section should be moved to the end of the Overview tab." (M807). Navigation aids do not count as narrative simplification.

- 2026-12-06 (Andrii, in chat, verbatim: "Yes, all RPMs for engine On/Off definition across dashboard should be 400."; M845, spec `analyses/M845_spec.md` Rev 2, classification `analyses/M845_site_classification.json`): ONE engine On/Off threshold everywhere, `tools/engine_on_rule.py` (rpm > 400 strict; engine-off proxy rpm <= 400). Reverses the clause of decision (g) (2026-10-14: the 300 rpm engine-off proxy is kept) and supersedes Director Q3 of M539 (the onset detector keeps > 300). The onset detector, start hazard code, stored engine-on blocks and the regen proxy (regenDisplayV2 and the legacy regen keys) read the one constant; former 300 results live only in labelled sensitivities (`onsetSensitivity300`, `regenSensitivity300`, `engineRpmUnification.former300`). M119-v2 hysteresis, trigger 800, fuelled 1400, motored 2000 and the ramp detectors are different constructs and stay. The B6 check stays FAILED and shown.

- 2026-12-08 (Andrii, in chat; M852, spec `analyses/M852_spec.md`, signed off as Rev 8): the displayed all-year model is rebuilt from logged real-use data and called "All-year model" (no M28 tag). Usage mix = per-calendar-month drive-class distance mix, equal weight per month, averaged by season (cold / shoulder / warm from the 1991-2025 Kyiv monthly means, script-computed from `analyses/M852_kyiv_monthly_1991_2025.csv`), rounded by the script; wording "estimated mix", never average / typical driver, representative, typical year. No holiday-season or day-type design. MyNISSAN cloud data may supply factors for this model only (widens the auxiliary rule for it; never replaces logged values; days without cloud rows stay standstill days). Factors are tested and kept only by the pre-registered rule. No years-of-life output (M114 / M653). Build waits for the winter ingestion; first result read only after the month support table is fixed.
- 2026-12-08 (Andrii, in chat, verbatim: "Item 7 A1: Yes, compiled column needed." / "Item 21 A2: yes, I want that." / "Item 33 A2: I need polled composite data, converted into kW (no hp here)"; M856, spec `analyses/M856_spec.md` Rev 3, CHANGELOG M872): ONLY the compiled column (regen "Both (compiled)", the packets and window "Both cadences (compiled)", the BMS composite in kW without horsepower wording) lifts, for that column only, the "no pooled bar" clause of 2026-10-19 and the no-pooled-value sentences of M551 / M553 / M781. The entries of 2026-11-10 and 2026-11-14 are unchanged. The compiled column is never the default, is not in Compare mode, is labelled a mixture of two logger cadences (never pooled, corrected or more accurate), keeps the B6 FAILED note, and its window-use verdict stays payload-only. Cells supported only after combining stay held until a Director ruling (`analyses/M856_director_F2.json`). Rule `M856-compiled-wording` in `language_gate.py`.

## Open items (verify against CHANGELOG/disk before acting; history in `docs/owner_decisions.md`)
- Backlog follow-ups and the next-ingestion checklist (owner decision 2026-11-16: the remaining items continue with the next ingestion): `docs/open_items.md`; read it when starting an ingestion or when asked what is still open. Start from its section 0, the hand-over index of ALL pending items (M905, owner request 2026-12-14; each line tagged OPEN / WAITS / CLOSED / CHECK); re-verify a line against the CHANGELOG head before acting and update the section when an item closes.
- Clean-room raw->master rebuild is an OPEN item (published master differs from a fresh rebuild in ML columns).
- F03 is resolved at the raw-file level (M366). Four of the five GTR blocks left carried are re-run at every ingestion (`gtrClosure`, `sensitivity`, `simultaneity`, `speedSplit`); only `crossval` stays a labelled carried block (`generatorTractionRecon.staleBlocks`: pre-M366 basis, 82 drives, not recomputable, not a validation of the current headline). Remaining: a new cross-validation (new analysis: spec, blind audit, Director) and the clean-room rebuild. F02: the originals of the 333 re-exported files exist outside `raw/`; the 156 hash-passing files already match. Audit v3 follow-up plan: `analyses/audit_v3_triage/HANDOFF.md` (milestone numbers there are proposals).
- `recon_engine.py` battery-current sign convention: confirm resolution in CHANGELOG (M258+); GTR headline must
  match `fuel_recon_master.csv` regenerated by `fuel_recon.py --all`.
- Regeneration programme (M439-M451): stage ME is DONE (M446-M451, merged as PR 140): the dashboard binds to `regenDisplayV2` (see Owner decisions 2026-10-19); every ingestion refreshes it through the `regen_v2` stage (about 320-350 s (runs/20261110T232013Z: 316 s; runs/20261105T173024Z: 353 s); the decimated variants d2p0 d2p1 d3p0 d3p1 d3p2 are extended for new drives). Open: stage MF (BMS charge-limit channel, corroboration only); the displayed rows change with new drives, so check `analyses/regen_std_state.json` flags and escalate to the Director if a displayed cell changes support status, if S* changes in a displayed view or if a point leaves its previous day interval (M446 Rev 1.1 O7). PCL-1 (`analyses/PCL1_spec.md`, `tools/pcl_*.py`) is NOT RUN: Andrii delegated the decision (chat, 2026-10-15) and the agent decided not to start it (`analyses/PCL1_sizing.json`: resolves about +-2.6 pp at 100 paired days against a cadence effect of about 1 pp; G2 pass probability 0; about five months of switching the logger polling setting); Andrii can start it by choosing a START DATE (spec hashes in the CHANGELOG before the first trip).
- Parked on purpose (2026-10-19, Andrii in chat): (1) the road-load (Path A) versus fuel (Path B) cross-validation, spec `analyses/M456_spec.md`: Andrii has NO vehicle road-load data (CoC / WLTP F0 F1 F2, Cd x A, mass in running order) and cannot provide it; the carried `generatorTractionRecon.crossval` block stays labelled historic; resume only if such data appear. (2) stage MF (BMS possible input power), spec `analyses/M457_spec.md` Rev 1.1: shelved, not frozen, not built. (3) the M119 refit waits for the next ingestions; the clean-room raw -> master rebuild follows it.
- Article: three-way EFC disambiguation; the stationary-vs-high-speed start ratio is the SoC-standardised, day-clustered M497 estimate (`socHysteresis.startRatioClustered`: counts, days, intervals and wording ladder are script-written there; the former "7 events" referred to one SoC-60 cell and is stale). No article figure from it without the Opus audit and Andrii's sign-off.
