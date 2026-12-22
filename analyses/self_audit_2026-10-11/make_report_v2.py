"""Consolidated self-audit report v2: patches the v1 generator source (make_report.py) where later work superseded it and appends the
capacity study, M399 status, corrections log and implementation backlog. Every number is quoted from files listed in section 12."""
import os, re

HERE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(HERE, "make_report.py"), encoding="utf-8").read().split("\n")


def set_line(prefix, new, count=1):
    n = 0
    for i, l in enumerate(src):
        if l.startswith(prefix):
            src[i] = new
            n += 1
            if n == count:
                return
    raise AssertionError("prefix not found: " + prefix)


set_line('OUT = ', 'OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "XTrail_self_audit_2026-10-11_v2_consolidated.pdf")')
set_line('P("X-Trail T33 e-POWER study: project self-audit", TT)', 'P("X-Trail T33 e-POWER study: consolidated project self-audit (v2)", TT)')
set_line('P("Audit date 2026-10-11', 'P("Audit date 2026-10-11 · repo state: branch claude/next-milestone, HEAD 4a43360 (M398), drive_master.csv 554 rows × 190 cols, MD5 64dfd0cb… (verified unchanged) · Auditor: Claude (Sonnet 5.5) with Opus 5.5 subagents (capacity study, blind audit, Director ruling, spec review). Supersedes the first version of this report; section 2 lists what changed.", small)')
src[:] = [l for l in src if not l.startswith('  "Auditor: Claude (Sonnet 5.5), single-session')]
set_line(' "<b>Capacity constant looks about 20 % too high.</b>',
         ' "<b>Capacity: 2.1 kWh is not supported as the scale of the BMS SoC; the data say about 4.9 Ah ≈ 1.75–1.80 kWh per 100 SoC points.</b> Three analyses (own Opus study, a blind audit by a separate agent, an external review) agree: blind audit 4.89 Ah (95 % CI 4.78–5.00), method range 4.58–5.43 Ah. This matches the OEM rated 5 Ah (Nissan Article-10 sheet) and is NOT the same thing as a measured full or usable capacity: a hidden BMS buffer of up to ~15 % (2.1 kWh gross) cannot be tested from BMS data. FCE/EFC/GTC/C-rate shift by ~17–20 % if normalised on 5.0 Ah instead of 2.1 kWh. My first estimate (1.69 kWh) was biased low and is withdrawn (section 2).",')
set_line(' ["Usable energy per 100 % SoC"', ' ["Apparent energy per 100 % SoC", "2.1 kWh (verified:false); cap_ah_est 5.85 Ah ≈ 2.07 kWh", "Opus study: segment legs 4.88–4.97 Ah, 1.80 kWh; blind audit 4.89 Ah [4.78, 5.00], 1.80 kWh (4.89 × 358.9 V = 1.755); external review 4.91–4.96 Ah", "<b>Discrepancy confirmed by 3 analyses</b> (same corpus, not independent observations). My first drive-level joint fit (1.69 kWh) is biased low by SoC noise and is superseded"],')
set_line(' ["Constant current offset"', ' ["Constant current offset", "−0.382 A (defined by zero mean residual at 2.1 kWh)", "+0.02 A [−0.02, 0.07] once R ≈ 128 mΩ is modelled (Opus study)", "Most of the project offset is resistive loss, not sensor bias; a sensor offset shared with the BMS is unobservable"],')
set_line(' ["FCE (clean drives', ' ["FCE (clean drives, throughput 1,568.8 kWh)", "373.5 (÷4.2)", "≈ 437 on 5.0 Ah at 358.9 V (÷2×1.795 kWh)", "+17–20 % depending on the voltage used; declared a method change in M399"],')
set_line(' ["D1", "High"', ' ["D1", "High", "CAP_KWH = 2.1 inconsistent with data; offset fit circular with it; canonical-clean eligibility (f_domain, RESIDUAL_MAX_KWH = 0.35 = 2.1/6) is itself defined on the legacy basis", "capacity study, blind audit; compute_drive_summary_v6.py:245, :273, :1194", "M399 (spec v3): CAP_AH_RATED = 5.0 for throughput quantities; apparent scale from estimator B with method range; window-fraction scenario; shadow eligibility flip count; dual report"],')
set_line(' ["D2", "High"', ' ["D2", "High", "Residual closure cannot fail (offset defined to make it zero) ", "energy_residual_kwh_corr mean −0.0001 kWh by construction", "Report as closure under an assumed scale; day-blocked held-out validation of offset vs I2R (M399 test b)"],')
set_line(' ["1", "Blind audit (analytical-auditor', ' ["1", "Implement M399 per spec v3 after Andrii sign-off (see section 11, WP1)", "Science", "Spec, tests, blind audit of pipeline numbers, Director, Andrii"],')
set_line(' ["2", "Held-out-day residual validation', ' ["2", "Hz/s fix and cadence binding (WP2)", "Dashboard", "language_gate + semantic_gate"],')

# drop continuation lines of the replaced multi-line capacity bullet
for _i, _l in enumerate(src):
    if _l.startswith(' "<b>Capacity: 2.1 kWh is not supported'):
        _j = _i + 1
        while not src[_j].startswith(' "<b>'):
            _j += 1
        del src[_i + 1:_j]
        break

body = "\n".join(src)
cut = body.index("doc = SimpleDocTemplate")
head, tail = body[:cut], body[cut:]

new = r'''
# ================================================================== NEW SECTIONS
S.append(PageBreak())
P("2. What changed since the first version of this report", H1)
T([
 ["Item in v1", "Status now", "Why"],
 ["Joint fit gives 1.69 kWh per 100 % SoC [1.64, 1.74] (D1 headline)", "<b>Withdrawn.</b> Best estimate ~4.9 Ah ≈ 1.75–1.80 kWh", "Drive-level regression on noisy SoC (key-on reset, flicker, 0.5-point steps) is attenuated; the segment-level estimators and a separate blind audit agree on ~4.9 Ah. 4.62 Ah at drive level corrects to ~5.1 Ah for the attenuation (Opus study)"],
 ["'2.1 kWh is not rated Ah × nominal voltage' / implied unpublished", "<b>Qualified.</b> 2.1 kWh is a Nissan-published marketing figure (Nissan Australia press release, X-Trail e-POWER with e-4ORCE, 'a high-output 2.1kWh battery'); gross/usable/net undefined; not confirmed for the FWD pack", "Page fetched this session; some secondary sources give 2.1 gross / 1.8–1.97 net"],
 ["'Offset −0.382 A may be sensor bias'", "<b>Mostly resistive loss.</b> +0.02 A [−0.02, 0.07] with R ≈ 128 mΩ", "Opus study; shared-sensor offset cancels like a gain error and is unobservable"],
 ["BMS 'does not allow SoC 85 %' (my protocol draft)", "<b>Wrong as a corpus fact.</b> Raw SoC extremes 42.5–88.0 %; three clean drives reach 85.0, 85.5, 88.0 %; dash gauge 85 % ≈ BMS 78 %", "Auditor review; Andrii's statement may refer to deliberate/stationary operation"],
 ["Parked discharge 'one step per 30–90 s'", "<b>Wrong.</b> 0.5 point ≈ 88 A·s ⇒ 6–11 s at 3–5 kW", "Auditor review"],
 ["'45–81.5 % over 554 drives'", "540 drives", "Auditor review"],
 ["Spec v1 tests (±3 % self-reproduction, 'offset CI contains 0', 'gain > 0')", "Replaced: tests that could not fail were removed; MDE rule, 2×2 in-fold design, shadow eligibility", "Auditor reviews 1 and 2"],
], [58, 62, 54])

P("3. Capacity study: results, definitions and reconciliation", H1)
P("<b>Three analyses on the same 540-drive / 108-day corpus</b> (they are not independent observations): (i) the Opus study (<code>analyses/capacity_study_2026-10-11/</code>); (ii) a blind audit by a separate agent that saw only the claim and the raw path (<code>analyses/capacity_blind_audit_2026-10-11/</code>, verdict 'supported'); (iii) an external review pasted by Andrii. Current channel = '[BMS] HV Battery Current (A)' (the 'Low' channel holds a −1600 A fill in 28.7 % of samples); pack = 96 series cells; sign: negative = discharge.")
T([
 ["Estimator", "Ah per 100 BMS-SoC points", "kWh per 100"],
 ["Blind audit, B: charge at 0.5-pt transitions, segment FE + drift (primary)", "4.89 [4.78, 5.00]", "1.797 terminal [1.749, 1.846]; 1.788 I²R-removed (R = 0.123 Ω)"],
 ["Opus study: one-way segment legs; fast legs |I| ≥ 30 A", "4.97 [4.93, 5.00]; 5.07–5.10", "1.80 [1.78, 1.81]; pooled fast legs 1.84"],
 ["Drive-level fits (attenuated / swapped)", "4.62 [4.49, 4.74] / 5.15 [4.87, 5.53]", "bracket only"],
 ["Blind audit forward/reverse; 5-min windows (post-hoc)", "4.89–5.43; 5.00 [4.96, 5.03]", "-"],
 ["External review (windows ≥ 5/10/15 SoC points)", "4.914 / 4.936 / 4.955", "1.789 / 1.800 / 1.806; ±2 s boundary shift: 1.70–1.89"],
], [88, 42, 44])
P("<b>Honest uncertainty:</b> the bootstrap CI is ±2 %, the method range is 4.58–5.43 Ah (about ±9 %); report them side by side. Level dependence is unresolved (4.47 / 4.84 / 5.10 Ah for SoC <55 / 55–65 / ≥65 %, disjoint CIs; confounded with current, temperature, engine state). Sensitivities that move the answer ≤ 1.5 %: gap cap 3 vs 10 s, trapezoid vs ZOH. No odometer-stratum trend (<3k / 3–6.5k / ≥6.5k km: 4.91 / 4.92 / 4.84 Ah); fade below ~3 % is not resolvable.")
P("<b>Definitions to keep apart</b> (reconciled with the external review): (1) reference full capacity: Ah/Wh between manufacturer-defined endpoints, not measured here; (2) BMS-accessible capacity: energy between controller limits, boundaries unverified; (3) observed operating buffer: energy over the SoC range actually used (typical drive band median 18.5 points); (4) remaining capacity / SOH: not established. The telemetry result belongs to (2)/(3). Nissan's Article-10 sheet gives 5 Ah (Wh / nominal voltage) and 0.210 Ω at 80 % SoC; 5 Ah × 96 × 3.6–3.7 V = 1.73–1.78 kWh. If 2.1 kWh were gross and the BMS scale spanned ~84–86 % of it, the data would look exactly like this; that cannot be tested from BMS data.")
P("<b>What it means for EFC / FCE / turnover</b> (answer to Andrii's question): every series cell carries the same Ah throughput, so the Ah throughput is not in dispute; what is disputed is the denominator. Charge passes only through the accessible window, which excludes the most stressful extremes, so a narrower window means less stress per Ah, not equal stress. Primary basis: Ah throughput / (2 × 5.0 Ah); scenario band for the window fraction f = Q_SOC/Q_full from ~0.84 to 1 (reference = Q_SOC/f; rainflow DoD × f); kWh turnover is avoided because it depends on the voltage chosen. Pack-level FCE/EFC is a lower bound for the weakest cell only if that cell's capacity is at or below the reference.")
P("<b>Director ruling</b> (<code>analyses/capacity_director_ruling_2026-10-11.md</code>): 'revise' = option B-prime. A (keep 2.1) no-go; C (level-dependent curve) deferred; rated 5.0 Ah as documentary normaliser; apparent scale labelled estimated; offset replaced by an I²R model only if it passes held-out validation; 5.0 Ah / 1.80 kWh may NOT enter the article yet (Opus audit + Andrii's CHANGELOG sign-off). Wording: 'rated capacity 5 Ah (Nissan Article-10)'; 'apparent capacity of the BMS SoC scale, estimated (SoC 44–83 %)'; never 'measured/usable/true/actual', never SoH/degradation, 2.1 kWh 'not supported by the data' (scoped to the SoC scale), never 'wrong/error/corrected'.")

P("4. M399 spec and experiment protocol: status", H1)
P("Files: <code>analyses/M399_spec.md</code> (v3), <code>analyses/M399_experiment_protocol.md</code> (v3), reviews in <code>analyses/M399_spec_review_2026-10-11/</code>. Reviews: v1 'revise' (4 blocking: eligibility circular, CV leakage, constant inconsistent with estimator, undefined control-build gate); v2 'approve_with_changes' (3 must-fix: MDE default rule, control-build trace breadth, adjustment bias in the level test) — all three applied in v3. <b>v3 has not been re-reviewed.</b> M399 is only a proposed number (next after M398); eligibility is deliberately NOT changed (flip count reported only).")
B([
 "<b>Spec essentials:</b> estimator B primary (day-cluster bootstrap, seed 42, 4000 draws); method range separate from the CI; 2×2 {offset, I²R} × {2.1, estimated} design with scale and R fitted inside whole-day folds; TOST margins (±0.10 A; ±0.10 Ah per 10 SoC points; odd/even-week ±0.25 Ah) with MDE and conservative defaults; key-on reset test (h); control build = two fresh builds (HEAD code vs M399 code) diffed against a traced expected-changed set (seeds exclude ens_* and net_draw_kwh_corr); known-answer harness that must be able to fail.",
 "<b>Protocol essentials:</b> Part A stationary legs are descriptive (5 PIDs: current, voltage, SoC, engine RPM, battery temperature 1; they cannot identify R: 8–15 A ⇒ 8–28 W vs a 3–5 kW load); Part B driving legs (6 PIDs, adds speed) for the level test; Part C rest/key-on sessions (current, voltage, SoC, max/min cell voltage, temperature). Legs defined by engine state, not SoC excursion. Unverified: achievable polling interval, PIDs answering in ACC mode, stationary engine stop level.",
 "<b>Cannot be answered even after M399:</b> sensor gain; a gross 2.1 kWh with a ≤15 % hidden buffer; state of health; SoC outside ~42–88 %.",
])

P("5. Remaining findings of the first audit (unchanged, see v1 text below)", H1)
P("The following sections reproduce the original audit (independent energy recomputation, defects D1–D12 with D1/D2 updated, methodology, dashboard, code, performance). Added defects:", base)
T([
 ["ID", "Sev.", "Finding", "Evidence", "Fix direction"],
 ["D13", "Medium", "Eligibility (ens_outlier_v2) is defined on the legacy capacity via f_domain/RESIDUAL_MAX_KWH = 0.35 = 2.1/6, so the 0/16 ML gate passes by restore and cannot detect basis changes", "compute_drive_summary_v6.py:273, :1194; auditor", "Shadow flags + flip count in M399; treat 0/16 as informational"],
 ["D14", "Medium", "Dependency fan-out: I_offset_A_applied feeds recon_engine (GTR headline, M398 re-pin); fuel_recon.py:55 _CS_CAP_KWH = 2.1; _HF_CAP_KWH = 2.1 in the arrays module", "grep; auditor", "Step-0 inventory with transitive trace; decide per key"],
 ["D15", "Low", "Defects of documentation wording about 2.1 kWh (see section 2)", "-", "Regenerate strings from capacityBasis leaves"],
], [9, 12, 66, 44, 43], sev_col=1)
S.append(PageBreak())
'''

backlog = r'''
S.append(PageBreak())
P("11. Implementation backlog for the next session (work packages, dependencies, gates)", H1)
P("Rules that bind every package (CLAUDE.md): disk is ground truth (run <code>python tools/state.py</code> first); raw CSVs and <code>drive_master.csv</code> are written only by pipeline scripts (MD5 before/after); no hand-typed figures; CHANGELOG entry per change via <code>tools/changelog_draft.py</code>; branch per milestone from latest <code>main</code>; method changes need spec + blind audit + Director + Andrii; run <code>release_check.py</code> before pushing. Effort is my estimate (S ≈ under half a day, M ≈ 1–2 days, L ≈ several days of agent time).", base)
T([
 ["WP", "Work", "Effort", "Depends on", "Agent / model (CLAUDE.md table)", "Acceptance"],
 ["WP1", "M399 capacity basis: re-review v3 (optional), Andrii sign-off, then implement additive capacityBasis, inventory, shadow eligibility, known-answer harness, dual report; second commit switches headline bases after acceptance", "L", "Andrii sign-off; v3 re-review", "Sonnet main (medium) for code; analytical-auditor (Opus) blind audit of pipeline numbers; research-director (Opus) decision", "Spec tests (a)–(i) as written; control build diff within expected set; MD5 recorded; release_check green"],
 ["WP2", "Hz/s fix: bind ~1.3/1.26 Hz passages (JSX 7385, 7440, 7500, 8468, 9041, 9290, 8882) to loggerCadence; add language-gate rule", "S", "-", "Sonnet low", "semantic_gate A2 green; dashboard render"],
 ["WP3", "Odometer anomaly: record 2026-08-16 drives (odo 0→63.8→172.2) and 20260813_144601; continuity check in tools/data_health.py; decide logged-share KPI treatment (101.1 % → 99.1 % excluding resets)", "S", "-", "data-worker Haiku (inventory) + Sonnet", "Anomaly in data_health; KPI definition recorded"],
 ["WP4", "UTF-8 hardening (128 open() calls; PYTHONUTF8=1 in run_ingest and CI)", "S", "-", "Sonnet low", "Loads under cp1251 default; tests green"],
 ["WP5", "Canonical file id (14-char) + ISO timestamps (time_start/time_end with date) + mapping column; both naming forms exist (367 vs 187)", "M", "Reproduction test in MIGRATION.md; touches every join", "Sonnet medium; auditor for key-join audit", "0 row/cell diffs apart from the new columns; all stages find their files"],
 ["WP6", "Performance: (1) one raw scan to a columnar per-drive cache keyed by sha256, (2) per-drive memoisation keyed by (sha256, function-version), (3) process pool, (4) DAG for independent stages, (5) two-tier bootstrap draws", "L (staged)", "WP5 helpful; profile with tools/perf_baseline.py first", "Sonnet medium; data-worker for timings", "Identical outputs (0 cell diffs, MD5 unchanged); ingestion ≈ 8–10 min target (estimate) from 37–39 min"],
 ["WP7", "Dashboard literal gate: add digit-bearing-prose check to semantic_gate; bind or delete ~91 approximate claims (JSX 4081, 4334, 8650–8651, 7046–7047, 6908–6909, 7289, 3944–3945, 3435, 11414)", "M", "WP1 for capacity text", "Sonnet medium", "Gate green; binding to S.* keys; render presented per Dashboard change rule"],
 ["WP8", "Hygiene: archive ~60 one-shot m3xx/f03 scripts and ~70 logs, delete stale baseline/published arrays (untracked), split CHANGELOG (keep head), fold derived CSVs into runs/", "S–M", "WP6 stage list stable", "Sonnet low", "Import-graph check; ingest_stages.json unchanged; tests green"],
 ["WP9", "Replace broad except in compute_summary_arrays.py (316) by narrow exceptions + collected failure list that release_check treats as red", "M", "-", "Sonnet medium", "No new failures hidden; known-failure list empty or justified"],
 ["WP10", "Stale GTR blocks (gtrClosure, sensitivity, simultaneity, crossval, speedSplit): refresh or retire; show GTR as intervals", "M", "WP1 (capacity affects GTR inputs)", "Sonnet + auditor", "Spec per CLAUDE.md; labels updated"],
 ["WP11", "Statistics sensitivity rows: block bootstrap / CR2 beside day-cluster CI; MDE next to every 'not established'", "M", "-", "Sonnet + auditor", "Spec; known-answer tests"],
 ["WP12", "Split compute_summary_arrays.py into a registry package (one module per block family)", "L", "WP6, WP9; reproduction test", "Sonnet medium", "Byte-identical payload (deep-diff gate)"],
 ["WP13", "raw/ out of git (sha256 manifest in git; CSVs in LFS/object storage) — repo-hygiene decision", "M", "Andrii decision", "Sonnet", "Clone size; CI still has data"],
 ["A1", "Run the capacity experiment (M399 protocol v3) — Andrii", "user task", "Profiles built; dry run", "-", "Files outside raw/, sha256 list, notes"],
], [10, 62, 14, 28, 34, 36])
P("Suggested order: WP2, WP3, WP4 (quick, independent) → WP1 (spec sign-off in parallel with A1 data collection) → WP5 → WP6 stage by stage → WP7/WP10/WP11 → WP8/WP9 → WP12 → WP13. Do not start WP12 or WP13 before the reproduction test in MIGRATION.md passes.", base)

P("12. Open decisions for Andrii and artefact index", H1)
B([
 "Sign off M399 spec v3 (and the number M399), or request changes; v3 has not been re-reviewed by the auditor.",
 "Eligibility rule: stays on the legacy basis in M399 (flip count only); a later Director decision is needed if the flip count is non-zero.",
 "Accept 5.0 Ah as the documentary normaliser for FCE/EFC/GTC/C-rate with the window-fraction band; nothing enters the article before an Opus audit and your CHANGELOG sign-off.",
 "Decide whether raw/ should leave git (WP13) and whether to archive the one-shot scripts (WP8).",
 "Run the experiment: first the dry run (polling interval, ACC-mode answer, skew), then Parts A–C.",
])
P("<b>Files created this session (all under analyses/, untracked, none of the project's protected files touched; drive_master.csv MD5 unchanged):</b> self_audit_2026-10-11/ (indep_energy.py, cap.py, joint.py, make_report*.py, both PDFs); capacity_study_2026-10-11/ (capacity_report.md, fit*.json, explore.json, keyon_ocv.csv, legs_full.csv; ts_cache.pkl 123 MB and transitions.pkl are scratch, not for commit); capacity_blind_audit_2026-10-11/ (prereg.md, extract.py, analyse*.py, results*.json, audit_brief.json, audit_notes.md); capacity_director_brief_2026-10-11.json and capacity_director_ruling_2026-10-11.md; M399_spec.md; M399_experiment_protocol.md; M399_spec_review_2026-10-11/ (review.md, review_brief.json, re_review.md, re_review_brief.json). STATE.md and state.json show as modified because tools/state.py regenerates them.", small)
P("<b>Caveats of this report:</b> single-session audit; no pipeline or release-gate rerun; the arrays module was reviewed by grep and size only; literature pointers are from memory (verify before citing); external-review numbers (22 vs 38 Wh chronological validation, ±2 s sensitivity) are quoted from the pasted answer and were not recomputed; performance targets are estimates.", small)
'''

# insert section 2-5 right after the executive summary (before section 2 heading of v1 'Scope, method and limits'), backlog before doc build
marker = 'P("2. Scope, method and limits", H1)'
assert marker in head
head = head.replace(marker, new + '\nP("6. Scope, method and limits (first audit)", H1)', 1)
# renumber v1 headings that follow
for a, b in [("\"5.1 Concepts", "\"9.1 Concepts"), ("\"5.2 Alternative", "\"9.2 Alternative"), ("\"5.3 Scientific", "\"9.3 Scientific"), ('"3. Independent recomputation: results and discrepancies"', '"7. Independent recomputation: results and discrepancies"'),
             ('"4. Bugs and data defects (ranked)"', '"8. Bugs and data defects (ranked)"'),
             ('"5. Methodology review: keep, correct, retire, and alternatives"', '"9. Methodology review: keep, correct, retire, and alternatives"'),
             ('"6. Dashboard (xtrail_dashboard.html / xtrail_summary.jsx) review"', '"10. Dashboard (xtrail_dashboard.html / xtrail_summary.jsx) review"'),
             ('"7. Codebase: simplification, redundancy and removal"', '"10b. Codebase: simplification, redundancy and removal"'),
             ('"8. Speed and resource plan"', '"10c. Speed and resource plan"'),
             ('"9. Prioritised action list"', '"10d. Prioritised action list (v1, superseded by section 11)"')]:
    assert a in head, a
    head = head.replace(a, b, 1)
exec_code = head + backlog + tail
open(os.path.join(HERE, "_report_v2_generated.py"), "w", encoding="utf-8").write(exec_code)
exec(compile(exec_code, "report_v2", "exec"))
