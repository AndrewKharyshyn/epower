import csv
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from xml.sax.saxutils import escape as E

ss = getSampleStyleSheet()
B = ParagraphStyle('b', parent=ss['BodyText'], fontSize=9, leading=12)
S = ParagraphStyle('s', parent=B, fontSize=7.5, leading=9.2)
H1 = ss['Heading1']
H2 = ss['Heading2']


def P(t, st=B):
    return Paragraph(t, st)


def rd(p):
    return list(csv.DictReader(open(p, encoding='utf-8-sig')))


F = rd('findings_register.csv')


def tbl(rows, widths, head):
    d = [[P('<b>%s</b>' % h, S) for h in head]] + [[P(E(str(c)), S) for c in r] for r in rows]
    t = Table(d, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([('GRID', (0, 0), (-1, -1), .25, colors.grey),
                           ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#dde6f0')),
                           ('VALIGN', (0, 0), (-1, -1), 'TOP')]))
    return t


cnt = {s: sum(1 for r in F if r['severity'] == s) for s in ('High', 'Medium', 'Low', 'Info')}
el = []
el += [
    P('Independent audit report: X-Trail T33 e-POWER observational study', H1),
    P('Audit date 2026-10-23/24. Basis: repository HEAD c9173f4 (branch claude/next-milestone), drive_master.csv MD5 5556a0c6c8bcde0f6c64b8b9655208ed, 606 canonical drives, 121 dates, 10,460.8 km (Warm 423, Shoulder 170, Cold 13). Python 3.12.10, numpy 2.4.4, pandas 3.0.2, Node 24.14.1, jsdom 30.1.0, Windows 11. All executions ran in an isolated copy at HEAD. Canonical check afterwards: 617/617 raw files match the baseline hashes; the only tracked files that differ from HEAD are STATE.md and state.json, which tools/state.py rewrote when it was run at session start as the project instructions require.'),
    P('Verification levels used throughout: independently recomputed; reproduced through production code; structurally checked; visually checked; source-only review; not verified. Coverage is incomplete in places and this is stated where it applies; nothing here claims "all verified".'),
    P('1. Executive assessment', H2),
    P('<b>Reproduction.</b> Per-drive duration, energy, charge split, SoC, rainflow cycles and the aggregate totals reproduce independently from the raw files across all 606 drives, to rounding (energy within 5e-5 kWh on 592 drives with an I/V energy integral). The powerFade, cell-spread and generator-share (f_gen) confidence intervals reproduce exactly with an independent day-clustered implementation. All 43 dashboard headline values recomputed from the master match the displayed values. All 606 raw files match their recorded sha256. This establishes that the code does what its definitions say; it does not validate the underlying physical assumptions.'),
    P('<b>What the results support.</b> A descriptive in-use duty profile of one vehicle (SoC occupancy, throughput, engine-on discharge share, controller set-points) is well supported. The degradation-style claims are not: the cell-spread and resistance trends are conditional associations aliased with season and logger cadence, not state-of-health evidence. The generator-to-traction energy split does not close, rests on app-calculated fuel, and has no interval.'),
    P('<b>The "CI lower bound above zero" (cell spread, 0.524 mV/month, CI [0.267, 0.781], 576 drives, 117 days).</b> Classified as an <b>unresolved mixture</b>. The coefficient is <i>months</i> in a cluster-robust OLS with pack temperature and peak discharge current. An October level step fits better than a linear trend (SSE 7610.8 vs 7900.2); with the step the slope is 0.157 [-0.129, 0.443]. Removing October gives 0.159 [-0.130, 0.449]; the only homogeneous instrument era gives -0.309 [-0.923, 0.305]. The lower bound stays above zero up to about one week of assumed dependence (moving block 7 days [0.056, 0.888]) and is lost at about two weeks (block 14 days [-0.066, 0.915]; HAC L14 [-0.035, 1.008]). Timing perturbations (synchronous pairing, decimation, quantisation, tolerance, gaps) leave the lower bound above zero, so these mechanisms do not produce the slope. It supports neither a persistent physical change nor an artefact; no SOH interpretation is justified.'),
    P('<b>Findings.</b> %d findings in the register: %d High, %d Medium, %d Low, %d Info; 0 Critical. Ten are demonstrated current errors.' % (len(F), cnt['High'], cnt['Medium'], cnt['Low'], cnt['Info'])),
]
sev = {'High': 0, 'Medium': 1, 'Low': 2, 'Info': 3}
imp = [r for r in F if r['severity'] in ('High', 'Medium')]
imp.sort(key=lambda r: (sev[r['severity']], r['id']))
rows = [(r['id'], r['severity'], r['category'], r['title'], r['verification_level']) for r in imp]
el += [P('2. Critical and major findings', H2),
       P('All High and Medium findings (full text, evidence, acceptance checks: findings_register.csv).'),
       tbl(rows, [16 * mm, 14 * mm, 28 * mm, 100 * mm, 26 * mm], ['ID', 'Sev', 'Category', 'Title', 'Verification'])]
el += [PageBreak(), P('3. Independent recomputations', H2),
       P('Independent implementation (own time parser, midnight unwrap, SoC spike rule, I/V pairing, piecewise-linear zero-crossing integrator, three-point rainflow equal to the rainflow package on 200 random series). Only pandas.read_csv is shared with production. Full corpus 606 drives plus a seeded (42) stratified sample of 62 and 57 special cases.'),
       P('Results: duration, sample counts, energy (592 drives), Ah (592), charge partitions, SoC and rainflow are within tolerance everywhere; exceptions are 9 distance rounding ties, 1 registered reset repair, and 2 alignment ties of about 1.5 Wh. Aggregates (gross throughput 1790.1 kWh; GTC 987.4; FCE 493.7; standard EFC 487.3; Rainflow-EFC 453.1) agree at published precision. The three EFC notions stay distinct; GTC/FCE use the rated 5 Ah basis in the payload while drive_master.gtc sums to 852.41 on the legacy 2.1 kWh basis (RC-07). Alternative integrators change corpus throughput by -2.31% (pre-M229 split), +4.42% (left hold), +0.33% (no gap cap), -0.92% (2 s cap), -0.08% (1 Hz grid): different estimands, not errors. Synthetic known-answer and invariance tests (subdivision, timestamp shift incl. midnight, unit scaling, redundant knots) pass for production and the independent code; row-shuffle across midnight breaks the production unwrap (RC-03, latent: the corpus has no midnight crossings).'),
       P('Statistics: powerFade S1 0.6564 [-0.4262, 1.8374]; cell spread 0.5239 [0.2665, 0.7814]; f_gen 0.518 [0.425, 0.58]; urban Warm-Shoulder -1.666 [-3.91, 1.113] (seed 42; published uses seed 20260925); corpus energy intensity 17.493 [15.991, 19.703]. Drive-level intervals are 0.61-0.65 times as wide as day-clustered ones. Fuel: counter and rate-integral totals agree to 5e-5 L but both come from the same logger app, so this is an internal consistency check only.'),
       P('Not independently recomputed: ML16 columns, resistance proxy beyond the cadence stream, regenDisplayV2, fuelStates allocation, GTR reconstruction, M119-v2 refit.'),
       P('4. PID cadence, timing and resistance/spread', H2),
       P('Raw logs carry millisecond timestamps with 0 backward steps and 0 midnight crossings; one BMS PID per row, so current, voltage, extrema and SoC are always asynchronous. Median I-to-nearest-V offset is 60 ms (fast) and 132 ms (slow). The per-drive median current interval is bimodal (fast 0.7-0.95 s, slow 1.1-5 s); 16 of 583 drives cross the regime threshold inside the drive. Frequency fluctuation is handled only partly: nearest pairing on native timestamps with tolerances that rarely bind, and a per-drive dichotomy; eligibility is counted in samples (CD-06: halving the polling removes 91 of 274 resistance-proxy drives). An undisclosed instrument window (2026-08-29 to 09-30; 199 drives) logs current in 1 A or 0.1 A steps (CD-07). Resistance proxy: nearest versus synchronous pairing biases R by +2.1 mOhm (slow) and +0.7 mOhm (fast), and the S0 trend changes from 0.884 [-0.182, 1.950] to 1.145 [0.046, 2.243] (CD-05). The M393 emulation induces I-V asynchrony (share beyond 300 ms from 0.0002 to 0.374) so the displayed -1.5 to -1.7 mOhm cadence attribution is unsupported (CD-04).'),
       P('5. Statistical inference and validation', H2),
       P('Simulation (AR(1) day effects, stylised): day-percentile coverage of a ratio-of-sums is 0.946/0.909/0.808/0.529 at phi = 0/0.3/0.6/0.9 versus week-block 0.938/0.934/0.894/0.732; trend CR1 coverage 0.933/0.914/0.828/0.554; TOST size at the bound 0.053/0.074/0.131/0.221. With 5/7/10/20 clusters percentile coverage is 0.835/0.863/0.884/0.917. Consequences: trends and season contrasts need a co-primary week-block or HAC interval; percentile intervals at 5-10 days (regen minDays, Cold, M495 folds) are too optimistic (ST-05, ST-06). Cell-spread TOST lies wholly above +0.2318 with day/drive SEs but straddles it with week or HAC SEs, and the bound derives from the mean spread rather than the tested p95 outcome (0.1607 on its own scale; ST-04). M495 rolling-origin shows no leakage (day-disjoint folds, embargo) but flags degradation at origin 2, while the evidence ledger still says "confirmed" (ST-01, PB-10). The Warm-Shoulder contrast is confounded (standardised mean differences: day-of-year 0.997, SoC 0.628, pack temperature -0.94; ST-09). Path A vs B r = 0.997 is a trip-size artefact (per-km traction r = 0.11; ST-07).'),
       P('6. Dashboard coverage', H2),
       P('Rebuild reproduces the committed HTML except the build timestamp; validate_jsdom passes (10 tabs, 0 console errors); semantic_gate 1,471 pass, 0 fail (needs PYTHONIOENCODING=utf-8 on this console). 50 tab x cohort states and 138 control clicks walked; coverage_matrix.csv has 309 rows (243 structurally checked, 49 independently recomputed, 3 production-reproduced, 3 visually checked, 3 source-only, 8 not verified). Not covered: hover tooltips, full compare-toggle combinations, phone width and print layout, section-level value recomputation for most sections. Demonstrated errors: DB-01 (misaligned secondary regen curve in Shoulder/Cold, 3 points outside the viewBox), DB-09 (corpus-wide section P untagged in cohort modes), plus stale narrative literals (DB-05, DB-06) and "about null C" in Cold (DB-02). Literal inventory: 578 rendered literals classified (338 legitimate constants, 150 candidate duplicated computed values, 61 external references, 22 dated snapshots, 5 stale narratives, 2 suspected errors); the duplicate class is a heuristic and marks binding candidates only.'),
       P('7. Performance and code', H2),
       P('CI unit list in the isolated copy: 136/139 pass (1,375.5 s); the 3 failures are Windows/env artefacts (CRLF, symlink privilege, exported XT_RAW_DIR). release_check.py PASSED (376.4 s) with standing WARNs. 564 tracked .py files; 345 reachable from automated entry points; 205 non-test files unreachable (mostly past-milestone splices and audit scripts, kept as provenance). Warm arrays build: 1,424 s wall, single core, peak 710 MiB; Sen-slope bootstrap 280 s (profiled) and 7.2 CSV parses per drive are the main costs. Micro-benchmarks with bitwise-equal output: Sen-slope 4.0x, day-bootstrap 6.6x; end-to-end gains are estimates only (not re-timed on Python 3.11). Cache tests: 8 of 14 show gaps - raw_cache, capacity_cache and sidecar rows are not invalidated by edits to the code that built them (PF-01, PF-02). Running the CI unit list overwrites two tracked evidence files (PF-05).'),
       P('8. Scientific value and publication', H2),
       P('Reproduces known results (cite): series topology with a fixed engine operating point (Nissan Technical Review 89, 217 g/kWh at about 2000 rpm), battery transient smoothing, narrow SoC windows. Plausible contributions: a provenance-anchored pack-terminal energy ledger of a production e-POWER car from consumer OBD data; the empirical SoC x speed engine start/stop hazard surface; per-km throughput by drive class. Insufficiently identified: capacity basis, generator branch, resistance and spread trends, regeneration level, start ratio. Narrower wording: "consistent with the OEM fixed-point strategy" instead of "discoveries"; start ratio "4.5x to 262.9x across SoC bins" with a day-clustered interval; f_gen "roughly half". A longer period can add winter, a full annual cycle, prospective hazard validation and cadence-controlled trends (if polling is fixed); it cannot identify capacity/SOH without reference tests, close the generator balance, supply road-load data, or generalise beyond one vehicle.'),
       P('Suggested main study: duty cycle with CIs; control behaviour (hazard surface, set-points vs OEM); bounded energy accounting with fuel-scale sensitivity; discussion vs OEM ratings. Supplement: provenance, cadence and B6, regeneration, degradation baseline with TOST/MDE and window caveat, thermal soak, e-4ORCE rail, capacity-basis table, sensitivity ladders. Defer: all degradation and equivalence claims, cold-season contrasts, predictive hazard use. Remove from main text: 20,000-GTC scenarios and damage indices, calendar-ageing scenarios, historic road-load cross-check.'),
       P('Citations (opened vs metadata-only status per entry in pub/citations.csv; Sciarretta and Guzzella 2007 could not be opened and is not to be cited until verified):')]
C = rd('pub/citations.csv')
el.append(tbl([(c['id'], c['citation'][:170], c['doi_or_url'][:45], c['opened'][:30]) for c in C],
              [10 * mm, 100 * mm, 42 * mm, 32 * mm], ['ID', 'Citation', 'DOI/URL', 'Opened']))
el += [PageBreak(), P('9. Prioritized action plan', H2),
       P('<b>A. Correct before relying on the results</b>'),
       P('1. Remove or condition the "cannot yet distinguish" sentence (ST-02) and the "confirmed" M119-v2 ledger row (ST-01). 2. Fix DB-01 (bin-keyed secondary curve) and tag section P as All-data (DB-09). 3. Replace the engine-start headline with a bin-specified, day-clustered estimate (PB-01) and update the stale "7 events" figure. 4. Do not present the cell-spread or resistance slopes as degradation; report them with week-block/HAC intervals beside day-clustered ones, and show the October-step and instrument-era sensitivity (CD-01, CD-02, ST-05). 5. Withdraw or recompute the displayed -1.5 to -1.7 mOhm cadence attribution (CD-04). 6. Restate the resistance TOST bound as an assumption-laden scale transfer (PB-04) and the cell-spread bound on its own statistic (ST-04). 7. Label the f_gen figure as conditional on the app-calculated fuel and the assumed fuel-consumption surface, with its non-closing balance (PB-07; the interval and the 23-variant range already exist). The offset capacity range (RC-01) is already shown as assumed-capacity scenarios since M421.'),
       P('<b>B. Improve before publication</b>'),
       P('Cluster-aware interval for the start ratio and wild-cluster or t-based intervals at small cluster counts (ST-06, ST-08); balance table and date-matched sensitivity for Warm vs Shoulder (ST-09); per-km Path A/B agreement instead of r on trip totals (ST-07); fuel-scale sensitivity for f_gen; document the 2026-08-29 to 09-30 resolution window and add it to signal_representation (CD-07); fix cache keys (PF-01, PF-02) ; regenerate stale docs (PB-02); compute stale narrative literals from the payload (DB-05, DB-06); precision-weighted distance for short trips (RC-02); machine-readable primary/exploratory flags (ST-14).'),
       P('<b>C. Reasonable documented limitations</b>'),
       P('Single vehicle and season (PB-13); capacity/SOH not identifiable without reference tests (PB-14); no road-load data; app-calculated fuel; retrospective non-separability of cadence and calendar time (PB-08); regeneration level is resolution-conditional (PB-09); hazard model flagged out of time (PB-10) - keep as descriptive.'),
       P('<b>D. Optional efficiency work</b>: Sen-slope and day-bootstrap vectorisation (bitwise-equal), single parse per raw file, parallel section builders - all with a deep-diff gate; do not quote end-to-end speedups before re-timing on Python 3.11.'),
       P('Appendix A. Confirmed closures of prior findings: 32 of 50 regression checks closed-confirmed, 18 open, 0 regressed (pub/regression_status.csv, pub/closures_appendix.csv).'),
       tbl([(c['id'], c['prior_id'], c['item'][:100], c['verification_level']) for c in rd('pub/closures_appendix.csv')],
           [10 * mm, 28 * mm, 110 * mm, 36 * mm], ['ID', 'Prior', 'Item', 'Level']),
       P('Appendix B. Deliverable index: findings_register.csv (%d findings); dash/coverage_matrix.csv; dash/literal_inventory.csv; recompute/, cadence/, stats/, perf/ (scripts, JSON/CSV results, environment and seeds); perf/evidence (CI, release gate, cache tests, profiling); pub/ (citations, regression status). Known gaps: Python 3.11 not available; full ingestion stage timing not run; refit of M119-v2 and the clean-room rebuild not run; stream REPORT.md files could not be written by subagents and are condensed into this PDF.' % len(F))]
SimpleDocTemplate('X-Trail_Independent_Audit_2026-10-23.pdf', pagesize=A4, leftMargin=14 * mm, rightMargin=14 * mm,
                  topMargin=14 * mm, bottomMargin=14 * mm, title='Independent audit report').build(el)
