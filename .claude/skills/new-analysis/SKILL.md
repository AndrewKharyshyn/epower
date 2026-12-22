---
name: new-analysis
description: Add or change an analysis/method (new dashboard figure, new estimator, changed eligibility). Enforces a pre-registered spec, a blind audit and a Director decision before anything is published.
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
7. Dashboard: if `xtrail_dashboard.html` changed in content, follow the "Dashboard change rule" in `CLAUDE.md`: show it here
   (the session's file-display tool, `SendUserFile` with `display: "render"` where available) with a one-line list of what changed (which `S.*` keys), and commit + push it to GitHub
   with its sources in the same commit.
