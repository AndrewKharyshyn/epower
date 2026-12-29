# X-Trail T33 e-POWER study — standing rules for Claude Code

Longitudinal OBD-II telemetry study of a Nissan X-Trail T33 e-POWER (FWD). Thesis: the HV battery is a power
buffer, not an energy reservoir. Target venues: Applied Energy / IEEE TVT. Language: technical/scientific, precise.
Owner: Andrii. Detail lives in `docs/` and in the skills (load on demand, do not read everything at session start).

**This file is the always-loaded core (M945): the rules whose violation is irreversible or silent, one operative line per owner decision, and the map "Where the rest lives". Nothing was deleted: the complete previous file is `docs/rules/CLAUDE_md_before_M945.md` and every moved paragraph is repeated verbatim in the skill named in the map (`docs/rules/README.md`).**

## First actions each session
1. `python tools/state.py` and read `STATE.md` (CHANGELOG head, drive_master rows/MD5, key counts). Disk is ground
   truth; memory, chat history and earlier summaries are frequently stale.
2. Do NOT read `xtrail_summary.jsx` (~16.5k lines), `compute_summary_arrays.py` (~19.3k lines), `CHANGELOG.md` (recent entries only, about 0.5 MB; closed months
   are byte-exact under `docs/history/changelog/`) or any raw CSV in full. Use `grep -n`, `head`, `sed -n 'a,bp'`, or `docs/script_index.md`.
3. Deterministic work is done by scripts. Never re-type a number that a script can write; never quote a figure from
   memory. Every reported figure comes from a JSON/CSV written by a script this session, with its provenance.
4. Before a kind of work, open its skill (table at the end). A sub-agent cannot invoke skills: its brief names the skill file and the rules it needs.

## Layout
Flat working tree (scripts assume it): scripts, `drive_master.csv`, `summary_*.json`, `xtrail_summary.jsx`,
`build_html.js` at repo root. Raw drive CSVs in `raw/` (set `export XT_RAW_DIR=$PWD/raw`; see `project_paths.py`).
New tooling only under `tools/`. Do not reorganise the tree without a tooling milestone (`docs/history/MIGRATION.md` records the original import).

## Integrity rules (do not violate)
- Raw CSVs are read-only. `drive_master.csv` is written only by pipeline scripts, never by hand or by an LLM edit. Its MD5 is the corpus anchor: verify before and after every milestone. A hook (`tools/guard_paths.py`, wired to Edit, Write, MultiEdit, Bash and PowerShell since M947) blocks Edit/Write and the obvious shell writes to these files; it reads the command text and does not see a write done inside a script it runs: never write them from a shell or a script either.
- ML16 freeze/restore is mandatory on every ingestion (16 ML/domain columns restored byte-exact, 0/16 diffs).
- Never call `run_pipeline()` / `compute_drive_summary_v6.py` CLI for routine ingestion or arrays-only updates: it reprocesses every raw file (hours at 878 drives) and refits ML columns (drifts vs the published master; `masterRefitAudit.json`). Clean-room audit only (`master_refit_audit.py`). Arrays-only updates use the additive-splice pattern: compute only the changed key, deep-diff, leaf-level splice.
- All displayed dashboard figures bind to pipeline-computed `S.*` keys; hardcoded literals are an anti-pattern.
- Canonical exclusion is `ens_outlier_v2` (== `ens_invalid`). Energy rates use canonical-clean eligibility.
- Implausible samples (owner 2026-12-18, M919; done for all channels as M939): an out-of-range PID value isolates only that SAMPLE (set to missing at the source through `sample_bounds.py` / `soc_spike.py`, reason code and counts in `data_health.json`), never the whole drive; raw files untouched; add every new channel to the table. Wording: "quarantined at the source as an out-of-range sample", never "corrected". Full rule: skill `new-analysis`.
- Statistics: calendar day is the resampling cluster; day-clustered percentile bootstrap (seed 42, 4000 draws), TOST/MDE, day-blocked cross-validation. Every reported estimate carries a CI and n (drives, days). Use methods that prevent false-negative and false-optimistic results; report method disagreement (e.g. Path A vs Path B) instead of tuning to agree.
- Recompute flags (`recompute_m119v2`, `recompute_energy_mc`) and the seasonal recompute list: skill `ingest-drive`.

## Python file encoding (standing, M777, owner request 2026-11-25)
Every Python `open()`, `read_text()` and `write_text()` in repo code, tests and sub-agent scratch scripts passes `encoding="utf-8"` (the Windows default is cp1251; CI fails on `tests/synthetic/test_encoding_guard.py` otherwise). Run it before pushing; the tracked pre-push hook (`python tools/install_git_hooks.py` once per clone) runs it for you. Briefs to sub-agents that write scripts repeat this rule.

## Language discipline
- Generator/traction quantities are estimated / reconstructed / model-derived, never "measured". The fuel rate and counter are logged / app-calculated.
- TOST "not established" is not "no degradation" (window too short). `CAP_KWH=2.1` and the 20,000 GTC threshold are `verified:false`; do not change `CAP_KWH` silently. Three distinct "EFC" quantities exist (FCE / standard EFC / Rainflow-EFC): never conflate.
- Forbidden/required wording lives in `language_gate.py` (RULES), enforced by `semantic_gate.py`; every wording fix adds the OLD wording as a rule with its ledger id (skill `dashboard-change`).
- The Ukrainian-language companion article is authored manually and is out of scope for code changes.

## CHANGELOG (standing rule)
Every applied change is recorded: newest first, `## M###` prefix, prepended by concatenation (never a boundary-spanning `str_replace` on a heading). Use `python tools/changelog_draft.py ...`; the model writes only the rationale line. `CHANGELOG.md` holds the recent entries; closed months are byte-exact parts under `docs/history/changelog/` (roll with `python tools/changelog_roll.py --write` at the start of a month, clean tree, no run live; parts are never edited); code that searches old entries calls `tools/changelog_io.py` `read_all`, never `open("CHANGELOG.md")`.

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

## Models and agents (token discipline)
Default main session: Sonnet. Subagents (`.claude/agents/`): `data-worker` (Haiku: run scripts, inventory, route failures; NO code edits, NO gate bypass), `analytical-auditor` (Sonnet: blind reproduction, method review; claim + data path only), `research-director` (Opus: methodology, interpretation, go/no-go on figures). Subagents cannot spawn subagents; the main session dispatches all of them. Agents exchange JSON briefs (<2 KB), never prose summaries of numbers. Escalate: any new headline figure or method change -> blind audit; any figure entering the article -> Opus audit plus Andrii's explicit sign-off recorded in the CHANGELOG entry (no article-claims register since M301). Triggers: a flag in `delta_report.json`, a KPI outside its previous CI, a method change, or a failed gate that is not a plain environment error; no trigger -> stay at the cheap tier. Effort never replaces the gates (script-written numbers, blind reproduction, Director decision). Effort table and dispatch rules: skill `new-analysis`.

## Owner decisions (one operative line each; full text in the skill named at the end of the line)
- F03 / raw provenance (2026-09/10, M366): `raw/` = sha256-verified originals (`python tools/verify_import.py`). Label raw-derived figures "raw/ = sha256-verified originals (M366)"; never "corrected", "errors", "proven" or "fully reproducible from raw data"; fresh-rebuild deltas are "provenance sensitivity"; a delta outside its CI or flipping a TOST/decision outcome -> Director; no new article figure from raw-derived keys without the Opus audit and Andrii's sign-off. (`dashboard-change`)
- Do not modify raw files or `raw_manifest.json` records. New drives are ingested only with sha256/normHash recorded, an off-chat backup, 0/16 ML diffs and 0 pre-existing-row diffs, the arrays step attributed via a no-new-drive control build or splice, and post-ingest arrays labelled "not M299-reproducible". (`ingest-drive`)
- External audit v3 (2026-10): one top-level Fuel tab; fuel cost rejected; retire UNUSED files only; audit figures are known-answer targets, never typed into the repo; GateA2 is flag-only. (`docs/owner_decisions.md`)
- GTR Sankey shown BY DEFAULT in every mode (2026-10-03, M360) with explicit residual branches; nothing rescaled to close; "represented with an explicit residual", never "repaired"/"closed" for F04. (`dashboard-change`)
- Regeneration (2026-10-14 a-g; 2026-10-19 M446-M451): the bars are the cadence-stratified NATIVE v2 apparent KE recovery (`regenDisplayV2`), no pooled bar, no contrast between strata, B6 check stays FAILED and shown; never "true / more accurate level", "cadence-corrected", "G2 passed", "optimal / peak temperature", "fast vs slow". (`dashboard-change`)
- Cold regeneration day intervals shown, labelled exploratory (2026-11-10, M608); Compare charts show the Cold/Shoulder minus Warm difference as a thermal-class difference, never a temperature effect, Cold exploratory below 10 effective days (2026-11-14, M646); the article rule above is unchanged. (`dashboard-change`)
- Mileage pace (`yearsToOfficialLifeKm`) is shown as plain arithmetic, not a battery-life estimate; no modelled years-of-life output (M114, M653). (`dashboard-change`)
- Second vehicle (E4ORCE) and its tab discontinued (2026-11-29, M805): `crossVehicle` and its stage stay DORMANT. No tab gets an intro box, "What this tab answers" or "Jump to" list (M807); "What this study found" is last on the Overview tab. (`dashboard-change`)
- ONE engine On/Off threshold everywhere: rpm > 400 strict, `tools/engine_on_rule.py` (2026-12-06, M845); former thresholds only in labelled sensitivities; M119-v2 hysteresis, 800, 1400, 2000 are different constructs. (`dashboard-change`)
- All-year model (2026-12-08, M852): "estimated mix", never average / typical driver / representative / typical year; MyNISSAN factors for it only; waits for the winter ingestion. (`dashboard-change`)
- Compiled column only (2026-12-08, M856): regen "Both (compiled)", packets and window "Both cadences (compiled)", BMS composite in kW (no hp); never the default, not in Compare mode, labelled a mixture of two logger cadences, B6 FAILED note kept. (`dashboard-change`)
- A failed value or gate is never an automatic full rerun (owner 2026-12-29, M983): diagnose, fix it, trace what references it, and resume from the point of failure; a full rerun only when the fix really changes an earlier stage's output, stated with the reason first. (`ingest-drive`)
- ODO: the dash ODO given with an ingestion is as of the END of the last ingested drive; set `vehicle.odometerKm` and `odometerAsOf` to the newest drive date, never infer, never ask. MyNISSAN cloud data are auxiliary (days without rows are standstill days, never "reporting gaps"; the grade shares and the two heat-soak blocks are refreshed when a cloud export is available at an ingestion, else carried and labelled with their corpus basis: owner 2026-11-24 and 2026-12-22); session ledgers must cover every new calendar day. (`ingest-drive`)

## Where the rest lives (open the skill before that kind of work)
| Work | Open |
|---|---|
| Ingestion of new drives; `run_ingest.py`; ledgers, ODO, seasonal and recompute flags, cloud and grade shares, CI list and release gate, jsdom | skill `ingest-drive` (section "Standing rules moved from CLAUDE.md") |
| New analysis, method change, new channel or bound; effort table; implausible-samples rule in full | skill `new-analysis` |
| Any change to `xtrail_summary.jsx`, `build_html.js`, `xtrail_dashboard.html`, wording, `language_gate.py`, or a displayed figure; display decisions in full | skill `dashboard-change` |
| Pending work and the ordered queue | `docs/open_items.md` (section 0, queue 0.0c; each line OPEN / WAITS / CLOSED / CHECK; re-verify against the CHANGELOG head before acting) |
| Verbatim owner statements; the complete previous CLAUDE.md; the old-section map | `docs/owner_decisions.md`; `docs/rules/CLAUDE_md_before_M945.md`; `docs/rules/README.md` |

Standing open items: the clean-room raw->master rebuild is OPEN (the published master differs from a fresh rebuild in ML columns); PCL-1 is NOT RUN (dropped by the owner; do not propose it again); the road-load versus fuel cross-validation is parked (no road-load data); no article figure from `socHysteresis.startRatioClustered` without the Opus audit and Andrii's sign-off.
