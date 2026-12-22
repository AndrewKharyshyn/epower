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
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "XTrail_self_audit_2026-10-11_v2_consolidated.pdf")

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
P("X-Trail T33 e-POWER study: consolidated project self-audit (v2)", TT)
P("Audit date 2026-10-11 · repo state: branch claude/next-milestone, HEAD 4a43360 (M398), drive_master.csv 554 rows × 190 cols, MD5 64dfd0cb… (verified unchanged) · Auditor: Claude (Sonnet 5.5) with Opus 5.5 subagents (capacity study, blind audit, Director ruling, spec review). Supersedes the first version of this report; section 2 lists what changed.", small)

P("1. Executive summary", H1)
P("The pipeline is internally consistent and unusually well gated: energy integration reproduces from raw samples to about 1.5 % per drive, the cell-spread trend reproduces, "
  "and the covariate-adjusted resistance trend reproduces the project's own conclusion that the naive trend is a confound. The weak points are not arithmetic but "
  "<b>identifiability, constants and process weight</b>:")
B([
 "<b>Capacity: 2.1 kWh is not supported as the scale of the BMS SoC; the data say about 4.9 Ah ≈ 1.75–1.80 kWh per 100 SoC points.</b> Three analyses (own Opus study, a blind audit by a separate agent, an external review) agree: blind audit 4.89 Ah (95 % CI 4.78–5.00), method range 4.58–5.43 Ah. This matches the OEM rated 5 Ah (Nissan Article-10 sheet) and is NOT the same thing as a measured full or usable capacity: a hidden BMS buffer of up to ~15 % (2.1 kWh gross) cannot be tested from BMS data. FCE/EFC/GTC/C-rate shift by ~17–20 % if normalised on 5.0 Ah instead of 2.1 kWh. My first estimate (1.69 kWh) was biased low and is withdrawn (section 2).",
 "<b>The 'energy-residual closure' is circular.</b> The global current offset (−0.382 A) is defined so that the mean residual against ΔSoC×2.1 kWh is zero "
 "(<code>_v5_postprocess_master</code>), so residual ≈ 0 (−0.0001 kWh mean) is true by construction and cannot validate either the offset or the capacity. "
 "Net draw per 100 km (−0.262 kWh/100 km, CI −0.357…−0.196) is therefore SoC-anchored, not independently measured.",
 "<b>Sampling-rate unit error in the dashboard.</b> The logged PIDs update every ~1.26–1.29 s (median over 540 drives = 1.285 s, i.e. <b>≈ 0.78 Hz</b>), but at least 10 narrative passages say '~1.3 Hz' / '~1.26 Hz'. The Nyquist-type conclusions still hold, more strongly.",
 "<b>Odometer ledger inconsistency.</b> Logged distance (8,976.8 km) exceeds the odometer span (8,881.1 km): 101.1 % 'logged share'. Cause: two 2026-08-16 drives (172 km) carry odometer 0→63.8→172.2 while the next drive resumes at 6,736.0; plus 20260813_144601 repeats a stale odometer. Not recorded as an anomaly in the CHANGELOG (only their missing SoC PID is).",
 "<b>Process weight.</b> A full ingestion takes 2,217–2,315 s (37–39 min) on a 12-core machine that the main pipeline uses single-threaded; 42 % of it is one stage. 139 Python modules are imported by nothing, ~60 of them one-shot <code>m3xx</code> splice/audit scripts; the CHANGELOG is 1.49 MB for 398 milestones; 316 <code>except Exception</code> blocks sit in the 18,301-line arrays module.",
])
P("Overall: <b>science mostly sound and honest in its language gates; two quantitative foundations (capacity and offset) are weaker than the dashboard's precision implies; engineering cost is 3–5× higher than necessary.</b>", base)

# ------------------------------------------------------------------ method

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

P("6. Scope, method and limits (first audit)", H1)
P("Done this session: (a) <code>tools/state.py</code> and STATE.md; (b) consistency checks on <code>drive_master.csv</code>; (c) <b>independent re-integration of HV power from the raw CSVs</b> "
  "(own code, <code>indep_energy.py</code>: time-paired I and V, trapezoid rule, gap caps 3 s and 10 s; 540 drives with BMS channels; 11 early files have no BMS columns, 3 further drives have no integrable pairs); "
  "(d) independent capacity/offset regressions with day-clustered percentile bootstrap (seed 42; 2,000 draws here versus the project's 4,000; <code>cap.py</code>, <code>joint.py</code>); (e) independent cell-spread and resistance trend regressions; "
  "(f) static scans of the 288 tracked Python files, the 11,538-line JSX, <code>tools/ingest_stages.json</code> and the last three <code>runs/*/status.json</code>.")
P("Not done: re-running the pipeline or release gate (forbidden by project rules for routine use); line-by-line review of the 18 k-line arrays module (sampled by function size and grep only); "
  "blind reproduction of ML columns (ML16 frozen fit); any web literature search (references in section 6 are from memory and must be verified before citation). "
  "I read the pipeline's offset code before regressing, so the capacity check is <i>independent in data handling, not blind in design</i>; an <code>analytical-auditor</code> blind run of claim C1 is recommended before any figure changes.", base)

# ------------------------------------------------------------------ recompute table
P("7. Independent recomputation: results and discrepancies", H1)
T([
 ["Quantity", "Project", "Independent (this session)", "Verdict"],
 ["Gross discharge per drive (540)", "gross_discharge_kwh", "10 s gap cap: median ratio 0.985 (range 0.90–1.07); 3 s cap: 0.982, tail to 0.02 on sparse drives", "Reproduced within ~1.5 %; gap-bridging policy is a ±2–4 % sensitivity worth a reported band"],
 ["Gross charge per drive", "gross_charge_kwh", "median ratio 0.985 (10 s cap)", "Reproduced"],
 ["Net draw, corpus total", "−49.61 kWh (uncorrected)", "−50.99 kWh (10 s), −50.45 (3 s)", "Reproduced; both are sign-negative: a 50 kWh net <i>gain</i> over 5 months is physically impossible → offset/ΔSoC anchoring is essential, not cosmetic"],
 ["Arithmetic identities", "throughput = dis+chg; net = dis−chg; dur = end−start", "max abs diff 3.6e-15 / 1.5e-15 / ≤0.05 s", "Pass"],
 ["Apparent energy per 100 % SoC", "2.1 kWh (verified:false); cap_ah_est 5.85 Ah ≈ 2.07 kWh", "Opus study: segment legs 4.88–4.97 Ah, 1.80 kWh; blind audit 4.89 Ah [4.78, 5.00], 1.80 kWh (4.89 × 358.9 V = 1.755); external review 4.91–4.96 Ah", "<b>Discrepancy confirmed by 3 analyses</b> (same corpus, not independent observations). My first drive-level joint fit (1.69 kWh) is biased low by SoC noise and is superseded"],
 ["Constant current offset", "−0.382 A (defined by zero mean residual at 2.1 kWh)", "+0.02 A [−0.02, 0.07] once R ≈ 128 mΩ is modelled (Opus study)", "Most of the project offset is resistive loss, not sensor bias; a sensor offset shared with the BMS is unobservable"],
 ["FCE (clean drives, throughput 1,568.8 kWh)", "373.5 (÷4.2)", "≈ 437 on 5.0 Ah at 358.9 V (÷2×1.795 kWh)", "+17–20 % depending on the voltage used; declared a method change in M399"],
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
P("8. Bugs and data defects (ranked)", H1)
T([
 ["ID", "Sev.", "Finding", "Evidence / where", "Fix direction"],
 ["D1", "High", "CAP_KWH = 2.1 inconsistent with data; offset fit circular with it; canonical-clean eligibility (f_domain, RESIDUAL_MAX_KWH = 0.35 = 2.1/6) is itself defined on the legacy basis", "capacity study, blind audit; compute_drive_summary_v6.py:245, :273, :1194", "M399 (spec v3): CAP_AH_RATED = 5.0 for throughput quantities; apparent scale from estimator B with method range; window-fraction scenario; shadow eligibility flip count; dual report"],
 ["D2", "High", "Residual closure cannot fail (offset defined to make it zero) ", "energy_residual_kwh_corr mean −0.0001 kWh by construction", "Report as closure under an assumed scale; day-blocked held-out validation of offset vs I2R (M399 test b)"],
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
P("9. Methodology review: keep, correct, retire, and alternatives", H1)
P("9.1 Concepts and narratives to correct or retire", H2)
B([
 "<b>Retire</b> 'residual ≈ 0 after offset' as evidence of energy closure; replace by held-out-day residual and the joint (capacity, offset) interval.",
 "<b>Retire / reword</b> every use of a single capacity number in headline derived quantities (FCE, GTC, EFC, C-rate, 'equals the half-width after ~ months'). The caveat sentences exist; the headline numbers do not carry the interval.",
 "<b>Correct</b> the Hz statements (D3). Also revisit the 'non-resolvable relaxation' argument using the actual 0.78 Hz Nyquist limit (0.64 s) and the bimodal fast/slow regime (149 fast / 393 slow drives; fast = period &lt;1.05 s).",
 "<b>Remove from reader-facing text</b> milestone archaeology: e.g. JSX 3435 ('M58 (2026-07-27): this paragraph previously quoted…'), 11414 ('previously hand-typed figure'), and 'M174/M205' pointers. Such notes belong in the CHANGELOG.",
 "<b>Re-examine</b> 'seasonal' inference: 112 days, late spring to early autumn (May 11–Oct 8), temperature and day are correlated (r = −0.31…−0.37), and one vehicle. Any seasonal contrast is confounded with calendar drift and the logger-regime switches (runs: slow→fast→slow→fast). Report as 'within-season association', not seasonal effect.",
 "<b>Autocorrelation across days</b>: day-clustering fixes within-day dependence only; residual lag-1 autocorrelation is 0.25 (cell spread). Use a week-block or moving-block bootstrap as a sensitivity row beside the day-cluster CI.",
])
P("9.2 Alternative or complementary methods", H2)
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

P("9.3 Scientific novelty assessment", H2)
P("<b>Good:</b> (i) a 554-drive, 112-day OBD-II panel on a recent series-hybrid whose HV pack is rarely documented in the open literature; (ii) the 'power buffer, not energy reservoir' framing is supported quantitatively "
  "by data I recomputed: median SoC band per drive is 18.5 points, |net| is only 4.4 % of gross throughput per drive and 1.5 % corpus-wide, median peak discharge 33.5 kW against a ~2 kWh pack; "
  "(iii) the evidence discipline (language gate, provenance, originals restored, blind audits, honest 'not established' wording) is above typical field-data papers; (iv) the cadence-regime finding and the demonstration that a naive resistance trend is a confound are genuinely useful, publishable methodology notes.")
P("<b>Weak:</b> single vehicle, single climate, ≤5 months, no ground-truth capacity test (no reference-performance test), no cell-level or impedance measurement; degradation conclusions can only be equivalence-bounds with wide windows. "
  "The novelty is in <i>operational characterisation and measurement-limits methodology</i>, not in ageing results. The article should lead with the buffer-behaviour characterisation and the identifiability analysis, and treat ageing and generator/traction allocation as bounded secondary results.")
P("<b>Enhance:</b> joint capacity/offset estimate with CI (D1); a falsification section stating what data would refute the buffer thesis; a second vehicle or an external reference (OEM service data, dealer SoH read) to anchor capacity. "
  "<b>Remove or demote:</b> point-valued GTR Sankey allocations, life/EOL language (already retracted), and the many single-use studies that do not feed a headline.")

# ------------------------------------------------------------------ dashboard
P("10. Dashboard (xtrail_dashboard.html / xtrail_summary.jsx) review", H1)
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
P("10b. Codebase: simplification, redundancy and removal", H1)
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
P("10c. Speed and resource plan", H1)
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
P("10d. Prioritised action list (v1, superseded by section 11)", H1)
T([
 ["#", "Action", "Type", "Gate"],
 ["1", "Implement M399 per spec v3 after Andrii sign-off (see section 11, WP1)", "Science", "Spec, tests, blind audit of pipeline numbers, Director, Andrii"],
 ["2", "Hz/s fix and cadence binding (WP2)", "Dashboard", "language_gate + semantic_gate"],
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
doc = SimpleDocTemplate(OUT, pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm, topMargin=14 * mm, bottomMargin=14 * mm,
                        title="X-Trail T33 e-POWER study: project self-audit", author="Claude (Sonnet 5.5)")
def foot(c, d):
    c.saveState(); c.setFont("A", 7.5); c.setFillColor(colors.HexColor("#666666"))
    c.drawString(14 * mm, 8 * mm, "X-Trail self-audit · 2026-10-11 · HEAD 4a43360 / M398"); c.drawRightString(196 * mm, 8 * mm, f"{d.page}"); c.restoreState()
doc.build(S, onFirstPage=foot, onLaterPages=foot)
print(OUT)
