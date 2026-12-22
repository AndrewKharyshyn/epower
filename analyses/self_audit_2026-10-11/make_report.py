"""Builds the self-audit PDF (analyses/self_audit_2026-10-11/XTrail_self_audit_2026-10-11.pdf). Text is authored here; every number comes from the
scripts in this folder or from tools/state.py, runs/*/status.json and static scans run in the audit session (provenance in section 1)."""
import os
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, KeepTogether

F = r"C:\Windows\Fonts"
pdfmetrics.registerFont(TTFont("A", f"{F}\\arial.ttf")); pdfmetrics.registerFont(TTFont("AB", f"{F}\\arialbd.ttf"))
pdfmetrics.registerFont(TTFont("AI", f"{F}\\ariali.ttf")); pdfmetrics.registerFontFamily("A", normal="A", bold="AB", italic="AI", boldItalic="AB")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "XTrail_self_audit_2026-10-11.pdf")

base = ParagraphStyle("b", fontName="A", fontSize=9, leading=12.2, spaceAfter=3.5)
H1 = ParagraphStyle("h1", parent=base, fontName="AB", fontSize=14, leading=17, spaceBefore=10, spaceAfter=6, textColor=colors.HexColor("#12355b"))
H2 = ParagraphStyle("h2", parent=base, fontName="AB", fontSize=10.5, leading=13, spaceBefore=7, spaceAfter=3, textColor=colors.HexColor("#12355b"))
TT = ParagraphStyle("t", parent=base, fontName="AB", fontSize=21, leading=25, spaceAfter=4, textColor=colors.HexColor("#12355b"))
cell = ParagraphStyle("c", parent=base, fontSize=7.8, leading=9.8, spaceAfter=0)
cellb = ParagraphStyle("cb", parent=cell, fontName="AB")
bul = ParagraphStyle("bu", parent=base, leftIndent=11, bulletIndent=2, spaceAfter=2.2)
small = ParagraphStyle("s", parent=base, fontSize=7.6, leading=9.6, textColor=colors.HexColor("#444444"))

S = []
def P(t, st=base): S.append(Paragraph(t, st))
def B(items):
    for t in items: S.append(Paragraph(t, bul, bulletText="•"))
def T(rows, widths, head=True, sev_col=None):
    data = [[Paragraph(str(c), cellb if (head and i == 0) else cell) for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=[w * mm for w in widths], repeatRows=1 if head else 0)
    st = [("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#b7c0cc")), ("VALIGN", (0, 0), (-1, -1), "TOP"),
          ("LEFTPADDING", (0, 0), (-1, -1), 3), ("RIGHTPADDING", (0, 0), (-1, -1), 3), ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]
    if head: st.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dfe7f1")))
    if sev_col is not None:
        col = {"High": "#f8d7d7", "Medium": "#fdecc8", "Low": "#e6f0e0"}
        for i, r in enumerate(rows[1:], 1):
            if r[sev_col] in col: st.append(("BACKGROUND", (sev_col, i), (sev_col, i), colors.HexColor(col[r[sev_col]])))
    t.setStyle(TableStyle(st)); S.append(t); S.append(Spacer(1, 5))

# ------------------------------------------------------------------ title
P("X-Trail T33 e-POWER study: project self-audit", TT)
P("Audit date 2026-10-11 · repo state: branch claude/next-milestone, HEAD 4a43360 (M398), drive_master.csv 554 rows × 190 cols, MD5 64dfd0cb… (verified unchanged after the audit) · "
  "Auditor: Claude (Sonnet 5.5), single-session, read-only on pipeline outputs.", small)

P("1. Executive summary", H1)
P("The pipeline is internally consistent and unusually well gated: energy integration reproduces from raw samples to about 1.5 % per drive, the cell-spread trend reproduces, "
  "and the covariate-adjusted resistance trend reproduces the project's own conclusion that the naive trend is a confound. The weak points are not arithmetic but "
  "<b>identifiability, constants and process weight</b>:")
B([
 "<b>Capacity constant looks about 20 % too high.</b> A joint regression of per-drive terminal net energy on ΔSoC and a constant current offset gives <b>1.69 kWh per 100 % SoC "
 "(day-clustered 95 % CI 1.64–1.74)</b>, stable across seven subsets (1.58–1.78), versus the pipeline's <code>CAP_KWH = 2.1</code> (<i>verified:false</i>). 1.69 kWh ≈ 4.8 Ah at 353 V, close to the OEM rated 5 Ah the project already treats as 'a lead only'. "
 "FCE/GTC/EFC would be ~24 % higher than published (FCE 373 → 464 on the 538 clean drives) and C-rates higher by the same factor.",
 "<b>The 'energy-residual closure' is circular.</b> The global current offset (−0.382 A) is defined so that the mean residual against ΔSoC×2.1 kWh is zero "
 "(<code>_v5_postprocess_master</code>), so residual ≈ 0 (−0.0001 kWh mean) is true by construction and cannot validate either the offset or the capacity. "
 "Net draw per 100 km (−0.262 kWh/100 km, CI −0.357…−0.196) is therefore SoC-anchored, not independently measured.",
 "<b>Sampling-rate unit error in the dashboard.</b> The logged PIDs update every ~1.26–1.29 s (median over 540 drives = 1.285 s, i.e. <b>≈ 0.78 Hz</b>), but at least 10 narrative passages say '~1.3 Hz' / '~1.26 Hz'. The Nyquist-type conclusions still hold, more strongly.",
 "<b>Odometer ledger inconsistency.</b> Logged distance (8,976.8 km) exceeds the odometer span (8,881.1 km): 101.1 % 'logged share'. Cause: two 2026-08-16 drives (172 km) carry odometer 0→63.8→172.2 while the next drive resumes at 6,736.0; plus 20260813_144601 repeats a stale odometer. Not recorded as an anomaly in the CHANGELOG (only their missing SoC PID is).",
 "<b>Process weight.</b> A full ingestion takes 2,217–2,315 s (37–39 min) on a 12-core machine that the main pipeline uses single-threaded; 42 % of it is one stage. 139 Python modules are imported by nothing, ~60 of them one-shot <code>m3xx</code> splice/audit scripts; the CHANGELOG is 1.49 MB for 398 milestones; 316 <code>except Exception</code> blocks sit in the 18,301-line arrays module.",
])
P("Overall: <b>science mostly sound and honest in its language gates; two quantitative foundations (capacity and offset) are weaker than the dashboard's precision implies; engineering cost is 3–5× higher than necessary.</b>", base)

# ------------------------------------------------------------------ method
P("2. Scope, method and limits", H1)
P("Done this session: (a) <code>tools/state.py</code> and STATE.md; (b) consistency checks on <code>drive_master.csv</code>; (c) <b>independent re-integration of HV power from the raw CSVs</b> "
  "(own code, <code>indep_energy.py</code>: time-paired I and V, trapezoid rule, gap caps 3 s and 10 s; 540 drives with BMS channels; 11 early files have no BMS columns, 3 further drives have no integrable pairs); "
  "(d) independent capacity/offset regressions with day-clustered percentile bootstrap (seed 42; 2,000 draws here versus the project's 4,000; <code>cap.py</code>, <code>joint.py</code>); (e) independent cell-spread and resistance trend regressions; "
  "(f) static scans of the 288 tracked Python files, the 11,538-line JSX, <code>tools/ingest_stages.json</code> and the last three <code>runs/*/status.json</code>.")
P("Not done: re-running the pipeline or release gate (forbidden by project rules for routine use); line-by-line review of the 18 k-line arrays module (sampled by function size and grep only); "
  "blind reproduction of ML columns (ML16 frozen fit); any web literature search (references in section 6 are from memory and must be verified before citation). "
  "I read the pipeline's offset code before regressing, so the capacity check is <i>independent in data handling, not blind in design</i>; an <code>analytical-auditor</code> blind run of claim C1 is recommended before any figure changes.", base)

# ------------------------------------------------------------------ recompute table
P("3. Independent recomputation: results and discrepancies", H1)
T([
 ["Quantity", "Project", "Independent (this session)", "Verdict"],
 ["Gross discharge per drive (540)", "gross_discharge_kwh", "10 s gap cap: median ratio 0.985 (range 0.90–1.07); 3 s cap: 0.982, tail to 0.02 on sparse drives", "Reproduced within ~1.5 %; gap-bridging policy is a ±2–4 % sensitivity worth a reported band"],
 ["Gross charge per drive", "gross_charge_kwh", "median ratio 0.985 (10 s cap)", "Reproduced"],
 ["Net draw, corpus total", "−49.61 kWh (uncorrected)", "−50.99 kWh (10 s), −50.45 (3 s)", "Reproduced; both are sign-negative: a 50 kWh net <i>gain</i> over 5 months is physically impossible → offset/ΔSoC anchoring is essential, not cosmetic"],
 ["Arithmetic identities", "throughput = dis+chg; net = dis−chg; dur = end−start", "max abs diff 3.6e-15 / 1.5e-15 / ≤0.05 s", "Pass"],
 ["Usable energy per 100 % SoC", "2.1 kWh (verified:false); cap_ah_est 5.85 Ah ≈ 2.07 kWh", "SoC-origin regression 1.87 [1.78, 1.99]; joint with offset <b>1.69 [1.64, 1.74]</b>", "<b>Discrepancy.</b> Subsets: |ΔSoC|≥3 pts 1.68; ≥6 pts 1.69; slow regime 1.71; fast 1.64; first half 1.64; second half 1.72; T&lt;20 °C 1.78; 20–30 °C 1.58; ≥30 °C 1.71"],
 ["Constant current offset", "−0.382 A (defined by zero mean residual at 2.1 kWh)", "−0.49 A [−0.54, −0.44] jointly estimated", "Offset and capacity are not separately identified by the pipeline's one-parameter fit"],
 ["FCE (clean drives, throughput 1,568.8 kWh)", "373.5 (÷4.2)", "464 (÷3.38 at 1.69 kWh)", "+24 % if the independent capacity is right"],
 ["Net draw per 100 km (corr.)", "−0.262 (cluster CI −0.357…−0.196) [n=538, 108 days]", "Same by construction (offset-anchored)", "Not an independent check"],
 ["Cell-spread trend (mV/month)", "+0.263 [0.016, 0.510]", "+0.32 [0.056, 0.57] (T and peak-I adjusted, day-clustered)", "Reproduced; lag-1 residual autocorrelation 0.25 means CI is slightly optimistic"],
 ["Pack-resistance trend (mΩ/month, vsag)", "adjusted: ~0 (M395 cadence study)", "naive +4.6; adjusted for T and cadence regime −0.09 [−2.1, 1.7]; vreg adj. +0.48 [−0.89, 1.94]", "Reproduced: the naive positive trend is a seasonal/cadence confound (corr(T, day) = −0.31…−0.37)"],
 ["Logged share of odometer", "KPI = Σ distance / ODO span", "8,976.8 / 8,881.1 = 101.1 %; excluding the two odometer-reset drives: 8,804.6 / 8,881.1 = 99.1 %", "Defect in data or ledger (finding D4)"],
 ["Current-channel update rate", "'~1.3 Hz' (dashboard text)", "median interval 1.285 s (IQR 0.90–1.45 s) → 0.78 Hz; speed 1.244 s; accel 1.264 s", "Dashboard unit error (finding D3)"],
], [34, 38, 52, 56], sev_col=None)
P("Caveats on the capacity result. (1) Displayed SoC is a BMS scale, possibly non-linear with hysteresis; the estimate is the <i>apparent</i> terminal-energy capacity of that scale. "
  "(2) Resistive loss (I²R, order 1–2 % of throughput ≈ 15–30 kWh over the corpus) biases terminal net energy toward 'discharge' and is not of the same functional form as a constant-current offset; "
  "a loss-aware model (section 5) would shift the estimate by an amount I did not quantify. (3) SoC quantisation (0.5-point steps) is negligible against the 9-point SD of ΔSoC. "
  "None of these plausibly closes a 20 % gap, but the claim should enter the record as <b>'apparent capacity 1.6–1.8 kWh, 2.1 not supported by this data set'</b> only after a blind audit.", small)

# ------------------------------------------------------------------ defects
P("4. Bugs and data defects (ranked)", H1)
T([
 ["ID", "Sev.", "Finding", "Evidence / where", "Fix direction"],
 ["D1", "High", "CAP_KWH = 2.1 inconsistent with data; offset fit circular with it", "joint.py; compute_drive_summary_v6.py:245 and _v5_postprocess_master (offset = Σresidual / (Σh·V))", "Estimate capacity and offset jointly with CI; carry capacity as a bounded parameter (1.6–2.1) through FCE/GTC/EFC/C-rate; stop quoting residual≈0 as validation"],
 ["D2", "High", "Residual 'validation' cannot fail", "energy_residual_kwh_corr mean −0.0001 kWh by construction", "Validate on held-out days: fit offset on odd weeks, test residual on even weeks (day-blocked, as already done for CV)"],
 ["D3", "Medium", "Hz vs seconds: '~1.3 Hz', '~1.26 Hz' for PIDs updated every ~1.28 s", "xtrail_summary.jsx lines 7385, 7440, 7500, 8468, 9041, 9290, 8882 (same family)", "Bind to S.loggerCadence median interval and print both s and Hz; add a language-gate rule for 'Hz' next to cadence"],
 ["D4", "Medium", "Odometer: two 2026-08-16 drives start at 0.0 (63.8 and 108.4 km) while neighbours sit near 6,736; 20260813_144601 repeats odo_start 6,648.6 of the previous drive", "drive_master rows 232, 241–242; Σ consecutive gaps = −97.5 km", "Record as data anomaly; set distance_source for those rows explicitly; exclude from logged-share KPI or reconstruct from speed integral; add continuity check to data_health"],
 ["D5", "Medium", "Mixed key format: 367 files 'YYYYMMDD_HHMMSS.csv', 187 files 'YYYY-MM-DD_HH-MM-SS.csv'; raw files on disk use a space ('2026-09-11 07-42-27.csv'); manifest raw_name agrees with neither for early files", "drive_master.file vs raw/ vs raw_manifest.json (my loader needed three name candidates)", "Single canonical id (the 14-char form) + a mapping column; this is the join key for every stage"],
 ["D6", "Medium", "time_start/time_end hold clock time only (no date); any sort or overlap test on them is wrong across days (mine initially reported 542 false overlaps)", "drive_master.csv columns time_start, time_end", "Store ISO-8601 timestamps; keep 'date' only as derived"],
 ["D7", "Medium", "Windows default text encoding: 128 <code>open()</code> calls without encoding= ; summary_arrays.json fails to load under cp1251 (it did in this session)", "grep over *.py, tools/*.py", "Set PYTHONUTF8=1 in tools/run_ingest.py and CI; or add encoding='utf-8' (mechanical)"],
 ["D8", "Medium", "316 <code>except Exception</code> in compute_summary_arrays.py (one per ~58 lines): failures degrade silently to missing blocks", "grep", "Replace by narrow exceptions + a collected failure list that release_check treats as red"],
 ["D9", "Low", "FCE/GTC ratio 0.556 (should be 0.5) on a 0.0019 kWh drive: rounding to 4 decimals before dividing", "20260513_182950.csv", "Compute ratios from unrounded values; round on output only"],
 ["D10", "Low", "12 drives with NaN eligibility flags and 14 with no energy (no integrable I–V pairs); eligibility is NaN-propagating, so 'ens_outlier_v2 == ens_invalid' compares False for those rows (equal counts: 2 and 2)", "drive_master", "Use a tri-state column with explicit reason; test equality with NaN-safe comparison"],
 ["D11", "Low", "Untracked stale artefacts in root: baseline_arrays.json (0.9 MB), published_arrays.json (2.6 MB), ~70 *.log, signal_representation.json (1.5 MB, regenerated)", "git status", "Delete or move to runs/; add *.log to .gitignore"],
 ["D12", "Low", "raw/ (1.18 GB, 565 files) is tracked in git, inflating clones; CI 'release-gate' must fetch it", ".git 280 MB on disk", "Keep sha256 manifest in git; hold CSVs in LFS / release asset / object storage"],
], [9, 12, 52, 54, 53], sev_col=1)

# ------------------------------------------------------------------ methodology
P("5. Methodology review: keep, correct, retire, and alternatives", H1)
P("5.1 Concepts and narratives to correct or retire", H2)
B([
 "<b>Retire</b> 'residual ≈ 0 after offset' as evidence of energy closure; replace by held-out-day residual and the joint (capacity, offset) interval.",
 "<b>Retire / reword</b> every use of a single capacity number in headline derived quantities (FCE, GTC, EFC, C-rate, 'equals the half-width after ~ months'). The caveat sentences exist; the headline numbers do not carry the interval.",
 "<b>Correct</b> the Hz statements (D3). Also revisit the 'non-resolvable relaxation' argument using the actual 0.78 Hz Nyquist limit (0.64 s) and the bimodal fast/slow regime (149 fast / 393 slow drives; fast = period &lt;1.05 s).",
 "<b>Remove from reader-facing text</b> milestone archaeology: e.g. JSX 3435 ('M58 (2026-07-27): this paragraph previously quoted…'), 11414 ('previously hand-typed figure'), and 'M174/M205' pointers. Such notes belong in the CHANGELOG.",
 "<b>Re-examine</b> 'seasonal' inference: 112 days, late spring to early autumn (May 11–Oct 8), temperature and day are correlated (r = −0.31…−0.37), and one vehicle. Any seasonal contrast is confounded with calendar drift and the logger-regime switches (runs: slow→fast→slow→fast). Report as 'within-season association', not seasonal effect.",
 "<b>Autocorrelation across days</b>: day-clustering fixes within-day dependence only; residual lag-1 autocorrelation is 0.25 (cell spread). Use a week-block or moving-block bootstrap as a sensitivity row beside the day-cluster CI.",
])
P("5.2 Alternative or complementary methods", H2)
T([
 ["Topic", "Current", "Alternative (literature-based; verify citations before use)", "Why"],
 ["Capacity / SoC / offset", "One-parameter global offset, fixed 2.1 kWh", "Joint errors-in-variables regression (Deming/TLS) of terminal energy on ΔSoC with drive-level offset; or an EKF/UKF with current-bias state (Plett, J. Power Sources 2004, series on EKF SoC)", "Separates bias from scale; gives a CI; handles SoC noise"],
 ["Resistance", "Voltage-sag and regulation proxies, covariate adjustment", "Recursive least squares of a 1-RC equivalent circuit with forgetting factor and temperature Arrhenius term, evaluated at fixed (T, SoC, I) reference", "Standard in field data; avoids cadence-dependent proxies"],
 ["Throughput ageing", "FCE/EFC/Rainflow-EFC", "Keep rainflow (Downing &amp; Socie 1982; ASTM E1049); report stress-weighted throughput with DoD, C-rate and temperature factors (Schmalstieg et al., J. Power Sources 2014 style semi-empirical model) as a scenario, never as measured life", "Throughput alone ignores C-rate and T, which dominate here (median peak 33.5 kW, p95 63 kW)"],
 ["Inference", "Day-clustered percentile bootstrap, TOST", "Add wild cluster bootstrap / CR2 small-cluster correction (Cameron, Gelbach &amp; Miller 2008) and block bootstrap; for equivalence keep TOST (Schuirmann 1987) but state power/MDE next to every 'not established'", "Few effective clusters in the fast regime (31 days)"],
 ["Energy integration", "Pairing + gap-bridging, MC uncertainty", "Report ZOH vs trapezoid vs Gaussian-process interpolation as a sensitivity band; my 3 s vs 10 s cap moved net by 1 %", "Sparse sampling (≈0.8 Hz) is the dominant integration error"],
 ["Generator / traction split", "Reconstruction with model-derived allocation (GTR), closure parameter α*", "Willans-line / BSFC-map identification for the genset (Guzzella &amp; Sciarretta, Vehicle Propulsion Systems) with fuel counter as the constraint; report allocation as an interval, not a point", "Allocation is not observable from PIDs; an interval is more honest than a Sankey point"],
 ["Outliers", "Isolation Forest + LOF + MAD ensemble", "Robust Mahalanobis (MCD) on physically meaningful features plus rule-based sensor-validity gates; the ensemble ends with only 2 of 554 drives invalid (43 flagged at the first stage), so the cost/benefit of three models is worth reviewing", "Simpler, explainable"],
 ["Sensitivity", "Many one-off studies", "A single declared-analysis-plan table (multiverse/specification curve): capacity, offset, gap cap, outlier rule, regime handling → the headline range", "Replaces dozens of M3xx studies by one reusable grid"],
], [26, 38, 74, 42])

P("5.3 Scientific novelty assessment", H2)
P("<b>Good:</b> (i) a 554-drive, 112-day OBD-II panel on a recent series-hybrid whose HV pack is rarely documented in the open literature; (ii) the 'power buffer, not energy reservoir' framing is supported quantitatively "
  "by data I recomputed: median SoC band per drive is 18.5 points, |net| is only 4.4 % of gross throughput per drive and 1.5 % corpus-wide, median peak discharge 33.5 kW against a ~2 kWh pack; "
  "(iii) the evidence discipline (language gate, provenance, originals restored, blind audits, honest 'not established' wording) is above typical field-data papers; (iv) the cadence-regime finding and the demonstration that a naive resistance trend is a confound are genuinely useful, publishable methodology notes.")
P("<b>Weak:</b> single vehicle, single climate, ≤5 months, no ground-truth capacity test (no reference-performance test), no cell-level or impedance measurement; degradation conclusions can only be equivalence-bounds with wide windows. "
  "The novelty is in <i>operational characterisation and measurement-limits methodology</i>, not in ageing results. The article should lead with the buffer-behaviour characterisation and the identifiability analysis, and treat ageing and generator/traction allocation as bounded secondary results.")
P("<b>Enhance:</b> joint capacity/offset estimate with CI (D1); a falsification section stating what data would refute the buffer thesis; a second vehicle or an external reference (OEM service data, dealer SoH read) to anchor capacity. "
  "<b>Remove or demote:</b> point-valued GTR Sankey allocations, life/EOL language (already retracted), and the many single-use studies that do not feed a headline.")

# ------------------------------------------------------------------ dashboard
P("6. Dashboard (xtrail_dashboard.html / xtrail_summary.jsx) review", H1)
P("Good: 4,082 <code>S.*</code> bindings; constants in the JSX are almost entirely SVG geometry (W, H, PL…) and validity gates (e.g. MIN_N = 200, COHORT_MIN_SUPPORT_DRIVES = 10, GTR_CLOSE_TOL = 0.05). "
  "Static scan (heuristic: prose lines with a literal number+unit after stripping {…} bindings) flags 377 lines / 612 literals; ~91 of those are approximate data-derived claims that should be bound or removed. Highest-value items:")
T([
 ["JSX line(s)", "Literal text (abridged)", "Issue", "Action"],
 ["4081, 4334", "'engine 38%, heat ~62%, generator 97%, battery 95%… 78/22 direct-vs-buffered'", "Model-derived allocation numbers typed in prose; depend on GTR block that is partly stale (five GTR blocks computed on former re-exports, M366)", "Bind to generatorTractionRecon; show interval; drop if block is stale"],
 ["8650–8651", "'≈28% each … a further ~33% driven by SoC-band maintenance'", "Engine-start cause shares typed", "Bind to engineStartContext / startEventChain"],
 ["7046–7047", "'~1% at creep … ~98% at high speed'", "Engine-on fraction endpoints typed", "Bind to engineOnBySpeed bins"],
 ["6908–6909", "'~1.0 kW (15–20°C) to ~1.9 kW (30–40°C)'", "Climate-load numbers typed", "Bind to auxLoadAmbient"],
 ["7289", "'~0.4% directional hysteresis'", "Typed effect size", "Bind to socHysteresisV2"],
 ["3944–3945", "'a ~9°C intake offset (actual ~11°C), an 89% S1-dominance figure superseded by'", "Rendered text carries a superseded value", "Delete (history belongs in CHANGELOG)"],
 ["7385, 7440, 7500, 8468, 9041, 9290", "'~1.3 Hz', '~1.26 Hz'", "Unit error (D3)", "Bind to loggerCadence; print seconds and Hz"],
 ["8788–8831", "'~2000 rpm', '~1500 rpm', '~1 geartrain'", "Set-points typed; may drift with ingestions", "Bind to engineRpmClusters / rpmSpeedSync outputs"],
 ["3435, 11414", "'M58 (2026-07-27)… previously quoted…', 'prior hand-typed figure'", "Change-log text in the UI", "Move to CHANGELOG"],
 ["8315, 7283", "'≈0 → confound', 'stoichiometric ≈14.7'", "Fine as physical constants, but '≈0' should be a computed pass/fail", "Bind verdict"],
 ["Data side", "ambient_samples.json, seasonal_drive_master.csv, raw_temperature_triplets.csv, cadence_regime.csv, fuel_recon_master.csv regenerated each ingestion", "Derived tables tracked in git and also embedded in summary_arrays.json", "Track only the generator and a hash; keep CSV copies in runs/"],
], [22, 50, 55, 43])
P("Recommended structural fix: add a dashboard check to <code>semantic_gate.py</code> that fails on any digit-bearing prose literal in the JSX outside an allow-list (physical constants, thresholds tagged in <code>summary_config.json</code>). "
  "This converts the present heuristic into a standing gate, consistent with the 'no hardcoded literals' rule in CLAUDE.md.", base)

# ------------------------------------------------------------------ code
P("7. Codebase: simplification, redundancy and removal", H1)
T([
 ["Observation (measured)", "Proposal", "Risk"],
 ["compute_summary_arrays.py: 18,301 lines, 166 functions; <code>build_summary_arrays</code> 1,362 lines; 9 functions &gt;300 lines hold 4,295 lines; 316 broad excepts", "Split into a package <code>arrays/</code> with one module per block family and a registry (key → function, inputs, outputs). The additive-splice pattern then becomes 'run one registry entry'. Output must be byte-identical (deep-diff gate already exists)", "Medium; mechanical, gated by existing diff tooling"],
 ["compute_drive_summary_v6.py still documents itself as v5/v6; docstrings in arrays module refer to compute_drive_summary_v5", "Rename to pipeline_drive.py after the reproduction test; update docs", "Low"],
 ["139 Python files imported by no other module; ~60 are single-use m3xx/f03 splice, audit or diagnostic scripts (e.g. tools/m3*_splice.py, m349_*, m348_*, f03_*)", "Move to <code>archive/</code> (or rely on git history) and delete from the ingest tree; keep only scripts named in ingest_stages.json, release_check.py, CI or docs", "Low; verify with the import graph used here"],
 ["Duplicated pairs: fuel_analytics.py / fuel_analytics2.py; tests/synthetic/reference/energy_uncertainty_mc_pre_m383.py vs energy_uncertainty_mc.py; m320_ladder.py / m321_ladder_monitor.py / m321_validate.py; four one-off GTR scripts (crossval, sensitivity, simultaneity, closure) flagged as 'not refreshed'", "Merge into one module each with a shared loader; for the five stale GTR blocks decide: refresh or retire", "Low–medium"],
 ["Root holds 217 entries (130 tracked files, ~70 logs); 109 Markdown files; CHANGELOG.md 1.49 MB (398 entries); three HANDOFF files at root", "Layout: src/, tools/, analyses/, docs/, runs/, data/. Split CHANGELOG into per-era files (keep head 30 entries); delete handoffs once absorbed in STATE.md", "Low, but do after MIGRATION.md reproduction test as per CLAUDE.md"],
 ["34 ingestion stages launched via <code>python3</code>/<code>bash</code>/<code>node</code>; 'python3' does not exist on stock Windows (M397 patched the launcher)", "Express the stage list as a DAG with declared inputs/outputs in one YAML; drop <code>apply_m284_post.sh</code>", "Low"],
 ["jsx/html: 11,538-line single component file; build_html.js + jsdom validation 47 s", "Split by tab into modules; build with a bundler; tab text dumps for the language gate come from the same pipeline", "Medium"],
], [74, 80, 22])

# ------------------------------------------------------------------ perf
P("8. Speed and resource plan", H1)
P("Measured baseline (runs/20261009T224535Z, 32 stages, 2,217 s; the 20261009T164507Z run took 2,315 s). Cumulative share by stage:", base)
T([
 ["Stage", "s", "Share", "Observation / lever"],
 ["refresh_raw_seasonal (tools/regen_seasonal_raw.py)", "930", "42 %", "Recomputes all drives every time; reads bytes with its own raw_loader. Per-drive result cache keyed by (sha256, code version) makes it O(new drives); parallelise the rest over 12 cores"],
 ["release_check", "280", "55 % cum.", "Runs again in CI (~7 min). Split into fast static tier (language/semantic gates, hashes) and slow reproduction tier run only on PR"],
 ["refresh_master_seasonal", "206", "64 %", "Per-drive loop; same cache"],
 ["record_spread_fit", "190", "72 %", "One regression fit but 190 s ⇒ dominated by raw reads or bootstrap; share the slim cache, vectorise bootstrap"],
 ["gtr_family_refresh + gtr_closure_refresh", "96 + 79", "81 % cum.", "Corpus-level but bootstrap-heavy; cap draws in dev mode, 4,000 only in release"],
 ["fuel_analytics + fuel_analytics2", "57 + 88", "90 % cum.", "Merge into one pass"],
 ["raw_temp_pass, jsdom, engine_start_rate, others", "77 + 47 + 41 + …", "100 %", "Fold raw_temp_pass into the single raw scan"],
], [58, 14, 18, 86])
P("Evidence that raw parsing, not arithmetic, is the cost: my own pass over all 554 raw files reading only the 3 needed columns (<code>usecols</code>), single-threaded, took <b>48 s</b>; the full-width parse used elsewhere is several times slower. "
  "<code>drive_raw_cache.py</code> (M44) already implements a slim per-drive cache and 17 modules import it, but the 930 s stage and several other raw-reading stages still call their own loaders (more than 50 modules reference the raw directory).")
P("Recommended order (expected effect is my estimate, to be confirmed by profiling with <code>tools/perf_baseline.py</code>):", base)
B([
 "<b>1. One raw scan, many consumers.</b> Single pass producing a columnar (Parquet/Arrow) slim table per drive, keyed by sha256; every raw stage reads from it. Removes the 5–9 repeated full CSV parses. Expected: raw-bound stages ≈ −60 %.",
 "<b>2. Per-drive memoisation.</b> Cache each per-drive result by (file sha256, function version hash). Ingesting 30 new drives then recomputes 30, not 554. Corpus-level fits (regime cut-points, ML16 frozen, bootstrap) remain full but cheap. Expected: seasonal/raw stages ≈ −85 %.",
 "<b>3. Use the cores.</b> <code>ProcessPoolExecutor</code> over drives (already used in cadence_sensitivity and master_refit_audit) and run independent stages concurrently from the DAG. Expected: 4–8× on what remains.",
 "<b>4. Two-tier bootstraps.</b> 400 draws for development iterations, 4,000 (seed 42) for release; vectorised cluster resampling by index arrays instead of DataFrame concatenation (my own bootstrap used index arrays) .",
 "<b>5. Gate economy.</b> Fast gate (&lt;30 s) on every commit; full release_check once per milestone; avoid double execution locally + CI.",
 "<b>Target:</b> routine ingestion ≈ 8–10 min (from 37–39) with identical outputs (0 cell diffs, MD5 gate unchanged). Precision is preserved because only scheduling and caching change, not estimators.",
])
P("File-count reduction: archive ~60 one-shot scripts and ~70 logs; fold 6 derived CSVs into <code>runs/</code>; one CHANGELOG head + archive; resulting tracked source ≈ 130 Python files instead of 288, root ≈ 40 entries instead of 217 (estimates from the lists above).")

# ------------------------------------------------------------------ roadmap
P("9. Prioritised action list", H1)
T([
 ["#", "Action", "Type", "Gate"],
 ["1", "Blind audit (analytical-auditor, Opus review) of the capacity/offset claim; decide treatment of CAP_KWH (bounded parameter vs re-estimate)", "Science", "Director decision; no figure change before it"],
 ["2", "Held-out-day residual validation; remove 'residual ≈ 0' as evidence", "Method", "Spec + audit"],
 ["3", "Fix Hz/s statements and bind cadence text to loggerCadence", "Dashboard", "language_gate rule + semantic_gate"],
 ["4", "Odometer anomaly record (2026-08-16, 20260813_144601) and continuity check in data_health", "Data", "release_check"],
 ["5", "Canonical file id + ISO timestamps (D5, D6) as one migration milestone", "Data model", "reproduction test"],
 ["6", "Per-drive cache + single raw scan + process pool", "Performance", "0 cell diffs; MD5 unchanged"],
 ["7", "Digit-literal gate for the JSX; bind or delete the ~91 approximations", "Dashboard", "semantic_gate"],
 ["8", "Archive dead scripts/logs; split CHANGELOG; UTF-8 everywhere; replace broad excepts", "Hygiene", "Import-graph check"],
 ["9", "Refresh or retire the five stale GTR blocks; show GTR as intervals", "Science", "Spec"],
 ["10", "Add block-bootstrap and CR2/wild-cluster sensitivity rows; report MDE next to each 'not established'", "Statistics", "Spec"],
], [8, 108, 24, 36])

P("Reproducibility of this audit: scripts in <code>analyses/self_audit_2026-10-11/</code> (<code>indep_energy.py</code>, <code>cap.py</code>, <code>joint.py</code>, this report generator). They read drive_master.csv and raw/ only; "
  "nothing under the project's protected files was modified (MD5 re-verified). Figures quoted from the project (e.g. −0.262 kWh/100 km CI, trend slopes) come from its JSON/CSV outputs; figures marked 'independent' were computed in this session. "
  "Literature pointers are from memory and unverified.", small)

doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm, topMargin=14 * mm, bottomMargin=14 * mm,
                        title="X-Trail T33 e-POWER study: project self-audit", author="Claude (Sonnet 5.5)")
def foot(c, d):
    c.saveState(); c.setFont("A", 7.5); c.setFillColor(colors.HexColor("#666666"))
    c.drawString(14 * mm, 8 * mm, "X-Trail self-audit · 2026-10-11 · HEAD 4a43360 / M398"); c.drawRightString(196 * mm, 8 * mm, f"{d.page}"); c.restoreState()
doc.build(S, onFirstPage=foot, onLaterPages=foot)
print(OUT)
