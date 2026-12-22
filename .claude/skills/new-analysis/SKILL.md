---
name: new-analysis
description: Add or change an analysis/method (new dashboard figure, new estimator, changed eligibility, a new channel or plausibility bound). Enforces a pre-registered spec, a blind audit and a Director decision before anything is published; holds the effort-by-role table and the implausible-samples rule in full.
---

1. Write `analyses/M###_spec.md` BEFORE any result exists (dispatch `research-director` for review): estimand,
   population and eligibility, method, CI type, resampling unit (calendar day), primary vs sensitivity analyses,
   accept/reject thresholds, what would falsify the claim. Commit the spec; results reference its hash.
2. Implement as a script (Sonnet), emitting JSON: n_drives, n_days, estimate, ci95, method flags, provenance
   (master MD5, script sha). Add a known-answer test under `tests/synthetic/` when the estimator is new.
3. Run the validation chain: py_compile, JSON round-trip, `node build_html.js`, `node validate_jsdom.js`, isolation diff
   (only intended keys changed), `python release_check.py` and `python tools/ci_local.py` (release_check does not run the CI unit list, and ci_local copies only git-tracked files: `git add` new files first; add a new python test as one line in the CI list; a new shared module that a post-step script imports must be added to the staged list of `release_check.py`, which `static_preflight` checks). Every Python `open()`/`read_text()`/`write_text()` passes `encoding="utf-8"` (`python tests/synthetic/test_encoding_guard.py`).
   Wording: every wording change adds the OLD wording as a rule in `language_gate.py` with the milestone id (`semantic_gate.py` check A2 enforces it); payload keys are never renamed by a wording wave. No tab gets an intro box, "What this tab answers" or "Jump to" list (owner 2026-11-29). Wording-only and structure-only milestones need a spec and a Director wording review, no blind audit.
4. Dispatch `analytical-auditor` with claim + data path only (blind). Article-bound or thesis-level: use an Opus audit.
5. Dispatch `research-director` with spec + result JSON + audit JSON + `data_health.json`. Record deviations from the spec.
6. Update the dashboard/CHANGELOG (`tools/changelog_draft.py`) and commit on the milestone branch. Open the PR yourself, merge with a merge commit only when every CI check (`release-gate` included) is green on the PR head and the CHANGELOG `M###` entry exists, then tag `M###` on `main` and restart the branch from `origin/main`.
7. Dashboard: if `xtrail_dashboard.html` changed in content, follow the Dashboard change rule in the `dashboard-change` skill: show it here
   (the session's file-display tool, `SendUserFile` with `display: "render"` where available) with a one-line list of what changed (which `S.*` keys), and commit + push it to GitHub
   with its sources in the same commit.

## Standing rules moved from CLAUDE.md

Moved verbatim from `CLAUDE.md` (M945, 2026-12-22; the complete previous file is `docs/rules/CLAUDE_md_before_M945.md`).

- Implausible samples (standing, owner decision 2026-12-18, M919): when any PID value falls outside its plausible range (any channel, now and for every drive added later), isolate only that SAMPLE (set it to missing at the source through one shared entry point, with a reason code, file, timestamp and value written to `data_health.json`), never the whole drive: dropping a drive removes its valid samples from every count and distorts the dashboard. The drive stays in the corpus; its per-drive extrema, cycle counts and records are recomputed from the remaining samples; raw files stay untouched. Reference implementation: `soc_spike.py` (`soc_quarantine_mask`, range first, then the spike rule). New ingestions and new channels follow it. Done as M939 (`docs/roadmap_m916_audit.md` section 5c): ONE shared table `sample_bounds.py` (plausible range per channel, reason codes, table hash in the CHANGELOG) is read by the builder, the intake-air sidecar and the data-health scan, and the six legacy whole-drive caps of the Records are retired; add every new channel to the table. The 44 other raw readers keep their own filters (open follow-up, `docs/open_items.md` 0.0c item 4). This rule does not touch the canonical energy-balance exclusion above (`ens_outlier_v2`), which is a different test. Wording: "quarantined at the source as an out-of-range sample", never "corrected".

### Models and agents (token discipline)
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
