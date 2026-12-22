# Where each part of the old CLAUDE.md went (M945, 2026-12-22)

CLAUDE.md is now the always-loaded core (about 14 KB): the rules whose violation is irreversible or silent, one line per owner decision, and a map of where the rest lives. Nothing was deleted: `docs/rules/CLAUDE_md_before_M945.md` is the complete previous file, and every moved paragraph is repeated verbatim in the skill named below (the Opus Director's design D3: select the core by enforcement, not recency; a sub-agent cannot invoke skills, so a brief names the skill file).

| Old section or bullet | Now |
|---|---|
| First actions, Layout, Language discipline, Python file encoding, CHANGELOG, Version control | core (CLAUDE.md), Version control unchanged |
| Integrity rules (raw and master read-only, ML16, no routine pipeline, S.* binding, ens_outlier_v2, implausible samples, statistics) | core, condensed; the full implausible-samples paragraph is in skill `new-analysis`; the m119v2 / energy_mc / seasonal recompute flags are in skill `ingest-drive` |
| Session ledgers, ODO reading date, Workflow entry points | skill `ingest-drive`, section "Standing rules moved from CLAUDE.md" |
| Dashboard change rule, Language gate (M326) | skill `dashboard-change` |
| Models and agents (effort table, escalation) | core (roles and escalation triggers, condensed); the full table in skill `new-analysis` |
| Owner decisions 1 (F03), 2 (Sankey), 3 (audit v3), 5 (raw not modified) | core, one operative line each; 1, 2 and 3 also in full in skill `dashboard-change` |
| Owner decision 4 (ingestion conditions) | core line; full text in skill `ingest-drive` |
| Owner decisions 6 to 15 (regeneration a-g, regeneration display, cold intervals, Compare contrast, mileage pace, E4ORCE, no intro boxes, rpm 400, all-year model, compiled column) | core, one operative line each; full text in skill `dashboard-change` |
| Open items section | core pointer to `docs/open_items.md` and the standing open items; the full old text (GTR blocks, regeneration flag check, parked items) is in skill `ingest-drive` and `docs/rules/CLAUDE_md_before_M945.md` |
