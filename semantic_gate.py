#!/usr/bin/env python3
"""semantic_gate.py (M299, 2026-09-25) — semantic release gate: rendered prose vs ONE canonical payload.

Implements audit 2026-09-24 implementation step 6. Requires tabtext/ (written by `node dump_tabs.js`, which
renders xtrail_dashboard.html in jsdom and dumps the visible text of every tab in All / Warm / Shoulder /
Compare mode). Checks:
  A. forbidden wording  — phrases the audit showed to be false or unsupported must not render in any tab/mode
                          nor appear in the payload strings.
  B. prose == payload   — headline numbers rendered in prose are recomputed from summary_arrays.json /
                          drive_master.csv and must appear verbatim (same rounding).
  C. mode behaviour     — the typed Comparison cube follows the cohort selector; Cold is never rendered as
                          data; 'not observed' strata are present where the payload says so.
  D. payload integrity  — no record won by a canonically invalid drive; clean-vs-published sensitivity
                          present; no malformed ISO dates; seasonal _meta stamped with the live master MD5.
Exit 0 = pass. Run: node build_html.js && node dump_tabs.js && python3 semantic_gate.py
"""
import glob, hashlib, json, os, re, sys

# M502 (audit DB-11): rule texts contain non-ASCII characters; a default Windows console (cp1251) would crash before any summary
for _st in (sys.stdout, sys.stderr):
    try:
        _st.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

W = os.path.dirname(os.path.abspath(__file__)); P = lambda n: os.path.join(W, n)
A = json.load(open(P("summary_arrays.json"), encoding="utf-8"))
T = {os.path.basename(f)[:-4]: open(f, encoding="utf-8").read() for f in glob.glob(P("tabtext/*.txt"))}
fails, passes = [], []
def ok(name, cond, detail=""):
    (passes if cond else fails).append(name + (f" — {detail}" if detail and not cond else ""))
    print(("PASS " if cond else "FAIL ") + name + (f" — {detail}" if detail and not cond else ""))

ok("tab dumps present (10 tabs x modes)", len(T) >= 30, f"{len(T)} files")

# ---------- A. forbidden wording ----------
FORBIDDEN = [
    ("× the net SoC change", "wrong comparator (charge/discharge vs net SoC)"),
    ("Every throughput figure scales with", "pack-terminal kWh does not depend on capacity"),
    ("Generator charging dominates", "operating-state bins are not metered sources"),
    ("indistinguishable by ~12 h", "SoC-reset timing not supported"),
    ("shallow against a ~25", "unverified spec-cycle comparator"),
    ("~25-30% DoD of a spec cycle", "unverified spec-cycle comparator"),
    ("Regen capture efficiency", "apparent KE recovery proxy, not measured efficiency"),
    ("NOT YET MEASURABLE", "cool-charging exposure IS measured"),
    ("5.86 Ah measured", "assumed Ah denominator"),
    ("10 → 16 points", "stale provenance counter"),
    ("originates at this one sensor", "modelled energies elsewhere"),
    ("where the", None),  # placeholder removed below
    ("of charge involved regen", "operating-state label"),
    ("of charge from engine-on", "operating-state label"),
    ("round-trip + sensor-offset residual", "imbalance is not round-trip inefficiency"),
    ("HV-bus energy accounting", "only the pack terminal is observed"),
    ("CAP-invariant", "GTC rows are capacity-normalised"),
    ("the BMS allowed", "max SoC does not establish BMS intent"),
    ("equilibrates against passive dissipation", "finite maximum is not equilibrium"),
    ("before the SoC floor forces", "no event-level counterfactual"),
    ("cools ~", "negative-R² soak fit"),
    ("× slower than it heats", "negative-R² soak fit"),
    ("May–Jul", "stale date range"), ("May–Aug", "stale date range"), ("one warm season", "Shoulder observed"),
    ("the only degradation axis this dataset can observe", "power proxy yes, capacity SOH no"),
    ("the mechanical driver of resistance growth", "causal claim"),
    ("this dataset's peaks all occur warm", "40 sub-20 °C peaks exist"),
]
FORBIDDEN = [f for f in FORBIDDEN if f[1]]
payload_txt = json.dumps(A, ensure_ascii=False)
for phrase, why in FORBIDDEN:
    hits = [k for k, t in T.items() if phrase in t]
    ok(f"A forbidden '{phrase}' absent from rendered DOM", not hits, f"{why}; in {hits[:3]}")
    ok(f"A forbidden '{phrase}' absent from payload", phrase not in payload_txt, why)

# ---------- A2. language gate (M326): robust matching (language_gate.py: NFKC, collapsed punctuation, plural-safe, stripped form, context rules) ----------
import language_gate as LG
conc = T.get("conclusions__all", "")
_cfg = json.load(open(P("summary_config.json"), encoding="utf-8"))
_jsx_code, _jsx_comm = LG.scan_jsx(open(P("xtrail_summary.jsx"), encoding="utf-8").read())
_pay, _cfgh = LG.scan_payload(A), LG.scan_payload(_cfg)
_dom = {k: LG.scan_text(t) for k, t in T.items()}
for r in LG.RULES:
    d = [k for k, v in _dom.items() if r.rid in v]
    if "dom" in r.scope:
        ok(f"A2 [{r.rid}] absent from rendered DOM", not d, f"{r.why}; in {d[:3]}")
    if "payload" in r.scope:
        ok(f"A2 [{r.rid}] absent from payload string values", r.rid not in _pay, f"{r.why}; e.g. {_pay.get(r.rid, [''])[0]}")
    if "config" in r.scope:
        ok(f"A2 [{r.rid}] absent from summary_config.json string values", r.rid not in _cfgh, r.why)
    if "jsx" in r.scope:
        ok(f"A2 [{r.rid}] absent from xtrail_summary.jsx strings/JSX text", r.rid not in _jsx_code, r.why)
    if len(r.scope) < 4:
        print(f"NOTE A2 [{r.rid}] enforced only in {r.scope} (documented exemption)")
    if r.rid in _jsx_comm:
        print(f"WARN A2 [{r.rid}] appears only in a jsx comment: {r.why}")
# M856: SCOPED wording rule of the compiled blocks (payload) and the scope-leak check on the rendered tab dumps (captions identified by their payload source)
_m856_p = LG.scan_compiled_payload(A)
ok("A2 [M856-compiled-wording] SCOPED rule absent from the four compiled payload blocks", not _m856_p, "; ".join(x[0] for x in _m856_p.get("M856-compiled-wording", [])[:2]))
_m856_l = LG.scan_compiled_leaks(A, T)
ok("A2 [M856-compiled-wording] no compiled caption violating the SCOPED rule renders in any tab dump", not _m856_l, str(_m856_l[:2]))
# REQUIRED (W0): replacement text present and bound to payload values
_rf = A["rfDodHistogram"]
_all_dom = " ".join(T.values())
ok("A2 REQUIRED rainflow floor stated as a cycle range with the payload floor and trace count",
   f"a range below {_rf['floorPct']:g} pp are dropped" in conc and f"{_rf['nFilesUsed']} SoC traces" in conc, f"{_rf['floorPct']} / {_rf['nFilesUsed']}")
ok("A2 REQUIRED fuel text names the logger app and the subset of drives", "logger app" in _all_dom and "subset of drives" in _all_dom)
ok("A2 REQUIRED non-integrable drives are excluded from GTC, not counted as zero", "not counted as zero" in conc)
# M428 (analyses/M428_spec.md Rev 2, Director ruling): the out-of-time panel renders the script-written block verbatim (outcome sentence per side, O/E, windows) and nothing like 'validated' or 'adequate'
_oot = A["socHysteresisV2"].get("outOfTimeEvaluation")
if _oot:
    _hv = {k: t for k, t in T.items() if k.startswith("highway_vs_city__") and not k.endswith("__compare")}
    ok("A2 REQUIRED M428 out-of-time panel rendered in the hazard-model tab dumps (all / warm / shoulder)", len(_hv) >= 3 and all("Out-of-time evaluation of the frozen design." in t for t in _hv.values()))
    ok("A2 REQUIRED M428 each side's outcome sentence equals the payload's and the O/E point and window match",
       all((_oot[s]["outcome"] in t) and ("%.3f" % _oot[s]["OE"]["point"]) in t and ("%d / %d / %d" % (_oot[s]["later"]["nDrives"], _oot[s]["later"]["nDays"], _oot[s]["later"]["events"])) in t for t in _hv.values() for s in ("start", "stop")))
    ok("A2 REQUIRED M428 planning-threshold and conditional-on-the-fitted-basis-model disclosures are rendered", all(("declared planning choices, not validated" in t) and ("conditional on the fitted basis model" in t) and ("not equivalence" in t) for t in _hv.values()))
    ok("A2 REQUIRED M428 the STOP absent-table drives are described as having no engine-on second (counts from the payload)",
       all(("The STOP table lacks %d basis and %d later drives that have no engine-on second" % (_oot["stop"]["absentFromTable"]["basis"], _oot["stop"]["absentFromTable"]["later"])) in t for t in _hv.values()))
# M512 (analyses/M512_spec.md Rev 2): the engine-hours panel renders the payload's supported / unsupported / elapsed hours and the labelled imputed figure
_er = A.get("engineRuntime")
if _er:
    _erd = {k: t for k, t in T.items() if "Engine-on time on a declared time base." in t}
    _tt = _er["totals"]
    ok("A2 REQUIRED M512 engine-runtime panel rendered in the dumps that carry the RPM table", len(_erd) >= 3, f"{sorted(_erd)}")
    ok("A2 REQUIRED M512 the panel states the payload hours (supported on-time, supported, elapsed, unsupported, imputed) and the 'imputed' label",
       all(("%.1f h" % _tt["supportedOnHours"]).replace(" ", " ") in " ".join(t.split()).replace(" ", " ") and "imputed" in t for t in _erd.values()))
# M429 (analyses/M429_spec.md Rev 2, Director ruling): the soak-interval text renders the payload (pack interval, pair funnel, method rows, post-hoc gap split) and labels the split as not pre-registered
_hsc = A.get("heatSoakCarryover") or {}
if _hsc.get("soakTauGapSplit"):
    _sk = {k: t for k, t in T.items() if "How the soak interval was built" in t}
    _lo, _hi = _hsc["soakTauCI"]
    ok("A2 REQUIRED M429 soak-interval text rendered in the thermal dumps (all / warm / shoulder)", len(_sk) >= 3, f"{sorted(_sk)}")
    ok("A2 REQUIRED M429 the pack headline interval, the pair funnel and the cluster count equal the payload",
       all((("[%s, %s] h" % (_lo, "unbounded" if _hi is None else _hi)) in t) and ("Pairs: %d consecutive drive pairs, %d with a recorded ambient, %d in the fit" % (_hsc["nPairs"], _hsc["nPairsAmbient"], _hsc["tauFitN"])) in t
           and ("arrival-day clusters (headline) [%s, %s] (%d clusters)" % (_lo, "unbounded" if _hi is None else _hi, _hsc["soakTauCiMethod"]["nClusters"])) in t for t in _sk.values()))
    ok("A2 REQUIRED M429 the gap split is labelled post-hoc and not pre-registered, and the method-agreement sentence reads 'weak ... not absent'",
       all(("Post-hoc, not pre-registered (found in the blind audit)" in t) and ("between-day dependence is weak in these data, not absent" in t) and ("single-exponential model, not model error" in t) for t in _sk.values()))
# M430 (analyses/M430_spec.md Rev 2): the held-out fit-quality block renders the payload (in-sample R2 per fit, the statements per cell, the exclusion counts) and no longer dismisses R2
_fq0 = (A.get("heatSoakCarryover") or {}).get("soakFitQuality")
if _fq0:
    _g3 = lambda v: ("%.3g" % v).rstrip("0").rstrip(".") if "." in ("%.3g" % v) else ("%.3g" % v)
    _fqd = {k: t for k, t in T.items() if "How well the single exponential predicts held-out pairs" in t}
    _td = A["interDriveCarryover"]["thermalDecay"]
    _fits = [("Pack", _fq0), ("Coolant", _td["coolant"]["fitQuality"]), ("Oil", _td["oil"]["fitQuality"])]
    ok("A2 REQUIRED M430 fit-quality block rendered in the thermal dumps (all / warm / shoulder)", len(_fqd) >= 3, f"{sorted(_fqd)}")
    ok("A2 REQUIRED M430 each fit prints its in-sample R2 and the number of pairs excluded by the residual filter, equal to the payload",
       all(("%s (R² %s; %d of %d pairs excluded)" % (n, _g3(q["inSample"]["rSquared"]), q["selection"]["nRemovedByResidualFilter"], q["selection"]["nBeforeResidualFilter"])) in t for t in _fqd.values() for n, q in _fits))
    ok("A2 REQUIRED M430 the pooled statements of every fit equal the payload's (persistence / constant level / gap bins)",
       all(all((c.get("statements") or {}).get(k, {}).get("statement") in t for k in ("S1", "S2", "S3") if (c.get("statements") or {}).get(k, {}).get("statement")) for t in _fqd.values() for n, q in _fits for c in [q["cells"]["pooled"]]))
    ok("A2 REQUIRED M430 the text states the held-out design, the selection on the outcome and that tau stays a gap-mix-dependent summary",
       all(("blocked cross-validation" in t) and ("selection on the outcome" in t) and ("model-derived summary that depends on the mix of gaps" in t) and ("not adjusted for multiplicity" in t) for t in _fqd.values()))
# M432 (analyses/M432_spec.md Rev 2.1): the detector-sensitivity block is additive; its range is the min-max of the comparable CORE settings (stress rows never enter), the rendered text equals the payload and states what the range is not
_ds = (A.get("evTraction") or {}).get("detectorSensitivity")
if _ds:
    _core = [r for r in _ds["oneAtATime"] if r["role"] in ("core", "released") and r["comparable"]]
    _s0 = _ds["released"]["sharePct"]
    _ax_ok = all(max(abs(_ds["axisRanges"][k]["sharePct"][0] - (_s0 + min(r["detectorPp"] for r in _core if r["axis"] in (k, "released")))), abs(_ds["axisRanges"][k]["sharePct"][1] - (_s0 + max(r["detectorPp"] for r in _core if r["axis"] in (k, "released"))))) < 0.011 for k in ("T", "A", "D", "B"))
    ok("M432 per-axis share range equals the released share plus the min-max paired effect of the comparable core rows (stress rows excluded)", _ax_ok)
    ok("M432 factorial share range is the released share plus the paired effect range, and the comparable count is stated", abs(_ds["factorial"]["sharePctRange"][0] - (_s0 + _ds["factorial"]["deltaPpRange"][0])) < 0.011 and abs(_ds["factorial"]["sharePctRange"][1] - (_s0 + _ds["factorial"]["deltaPpRange"][1])) < 0.011 and _ds["factorial"]["nComparable"] + _ds["factorial"]["nNotComparable"] == _ds["factorial"]["nCells"])
    ok("M432 released block equals the carried evPctDistance (rounded to 1 dp) and the interval contains the point", round(_ds["released"]["sharePct"], 1) == A["evTraction"]["evPctDistance"] and _ds["released"]["samplingCi95"][0] <= _s0 <= _ds["released"]["samplingCi95"][1])
    _dd = {k: t for k, t in T.items() if "Detector-sensitivity range of the engine-off distance share" in t}
    ok("M432 detector-sensitivity panel rendered in the EV tab dump", len(_dd) >= 1, f"{sorted(_dd)}")
    ok("M432 rendered range, released share and sampling interval equal the payload and the text says it is not a confidence interval and not a bound on the true share",
       all(("%.1f to %.1f%%" % tuple(_ds["factorial"]["sharePctRange"])) in t and ("is %.1f%% of distance" % _s0) in t and ("%.1f to %.1f%%" % tuple(_ds["released"]["samplingCi95"])) in t
           and ("not confidence intervals and not a bound on the true share" in t) and ("definition choice" in t) and ("Joint outer envelope (secondary)" in t) and ("partly coverage loss" in t) for t in _dd.values()))
    ok("M432 a stress row that repeats a factorial convention is flagged in the payload (duplicateOf) and shown as such", all(("same convention as %s" % r["duplicateOf"]) in t for r in _ds["oneAtATime"] if r.get("duplicateOf") for t in _dd.values()) and any(r.get("duplicateOf") for r in _ds["oneAtATime"]))
# M435 (analyses/M435_spec.md Rev 2.1/2.2, Director rulings): censoring-aware time-to-threshold block, regenerated by the ledger stage; payload invariants, rendered required sentences, class placement
_tt = ((A.get("thermalSupportLedger") or {}).get("timeToThreshold"))
if _tt:
    _ttc = _tt["cohorts"]
    ok("M435 G1 reconciliation with the M418 ledger passes in the payload (counts by reason, days, curve grid)", _tt["reconciliation"]["allEqual"] and _tt["reconciliation"]["nChecks"] >= 30)
    _inv = True
    for _coh_, _fls in _ttc.items():
        for _fl_, _ts in _fls.items():
            for _t_, _c in _ts.items():
                _inv = _inv and _c["reached"] + _c["censoredTripEnd"] + _c["censoredChannelLoss"] == _c["n"] and (_c["median"]["shown"] == _c["median"]["text"].startswith("Kaplan-Meier (product-limit) estimate"))
                for _h in _c["horizons"]:
                    if _h["supported"]:
                        _inv = _inv and _h["E1"]["point"] == _h["bounds"]["low"]["point"] and _h["bounds"]["low"]["point"] - 1e-9 <= _h["E2"]["point"] <= _h["bounds"]["high"]["point"] + 1e-9                             and _h["bounds"]["outerInterval"] == [_h["bounds"]["low"]["ci95"][0], _h["bounds"]["high"]["ci95"][1]] and _h["atRisk"] >= 10 and _h["atRiskDays"] >= 5                             and [float(_h["tilt"][k]["point"]) for k in ("0.25", "0.5", "1", "2", "4")] == sorted(float(_h["tilt"][k]["point"]) for k in ("0.25", "0.5", "1", "2", "4")) and abs(_h["tilt"]["1"]["point"] - _h["E2"]["point"]) < 2e-4
    ok("M435 payload invariants: counts partition n; E1 is the lower worst-case bound; bounds bracket the Kaplan-Meier estimate; the tilt rows increase with theta and theta = 1 equals it; supported horizons meet the 10 drives / 5 days rule; the median text follows the shown flag", _inv)
    _jsx_src = open(os.path.join(W, "xtrail_summary.jsx"), encoding="utf-8").read()
    _i0 = _jsx_src.find("function TimeToThresholdPanel"); _i1 = _jsx_src.find("function ThermalWarmupLag")
    ok("M435 the reading class ('depends on the censoring assumption' etc.) is rendered only inside the Kaplan-Meier tables, never in a KPI tile or sentence (source check)", _i0 > 0 and _i1 > _i0 and all(_i0 < m_.start() < _i1 for m_ in re.finditer("readingClass", _jsx_src)))
    _Rq = _tt["requiredSentences"]
    for _mode in ("all", "warm", "shoulder"):
        _d = T.get("distribution__" + _mode, "")
        _cells = [(fl_, t_, c_) for fl_, ts_ in _ttc[_mode].items() for t_, c_ in ts_.items()]
        _n = len(_cells)
        _exp_dep = sum(1 for _, _, c_ in _cells for h_ in c_["horizons"] if h_["supported"] and h_["readingClass"] == "depends on the censoring assumption")
        if _mode == "all" and _tt.get("fillSensitivity"):       # M437: the fill table prints both reading classes of every supported setting (tables only)
            _exp_dep += sum(1 for _r_ in [r2_ for row_ in _tt["fillSensitivity"]["settings"].values() for r2_ in row_.values()] if _r_["supported600"] for v_ in _r_["readingClasses"].values() if v_ == "depends on the censoring assumption")
            _exp_dep += sum(st_["text"].count("depends on the censoring assumption") for st_ in _tt["fillSensitivity"]["statement"].values())      # the script-written statement names the class
        if _mode == "all" and _tt.get("startStrata"):            # M438: the class statements of the strata name the class (tables / script-written statements only)
            _exp_dep += sum(s_["classStatement"].count("depends on the censoring assumption") for c_ in _tt["startStrata"]["cells"].values() for s_ in c_["strata"])
        ok("A2 REQUIRED M435 %s: %d Kaplan-Meier tables; R1, R2 and R6 each appear once per table, R4 once per table plus the header" % (_mode, _n),
           _n >= 1 and _d.count(_Rq["R1"]) == _n and len(re.findall(re.escape(_Rq["R2"]).replace(re.escape("c C"), r"\d+ °C"), _d)) == _n and _d.count(_Rq["R6"]) == _n and _d.count(_Rq["R4"]) == _n + 1 and _d.count("Kaplan-Meier (product-limit) estimate of the time to") == _n,
           "%s %s %s %s" % (_d.count(_Rq["R1"]), len(re.findall(re.escape(_Rq["R2"]).replace(re.escape("c C"), r"\d+ °C"), _d)), _d.count(_Rq["R6"]), _d.count(_Rq["R4"])))
        ok("A2 REQUIRED M435 %s: the class 'depends on the censoring assumption' appears exactly as many times as the payload rows with that class (tables only)" % _mode, _d.count("depends on the censoring assumption") == _exp_dep, "%d vs %d" % (_d.count("depends on the censoring assumption"), _exp_dep))
        ok("A2 REQUIRED M435 %s: every supported horizon prints its observed share, Kaplan-Meier estimate and worst-case bounds equal to the payload" % _mode,
           all(("%.3f" % h_["E1"]["point"]) in _d and ("%.3f" % h_["E2"]["point"]) in _d and ("%.3f" % h_["bounds"]["high"]["point"]) in _d for _, _, c_ in _cells for h_ in c_["horizons"] if h_["supported"]))
        _tiles = [("coolant", "80", "coolant 80 °C reached within 10 min (observed)"), ("oil", "70", "oil 70 °C reached within 10 min (observed)")]
        ok("A2 REQUIRED M435 %s: the two headline tiles show the observed share with its interval and carry no class; the reachers-only medians are labelled" % _mode,
           all((lab_ in _d) and (("%.1f" % (100 * _ttc[_mode][fl_][t_]["horizons"][1]["E1"]["point"])) in _d) for fl_, t_, lab_ in _tiles if _ttc[_mode].get(fl_, {}).get(t_) and _ttc[_mode][fl_][t_]["horizons"][1]["supported"])
           and ("Kaplan-Meier (product-limit) estimate of the MEDIAN TIME TO THRESHOLD" in _d) and (_d.count("Median of reachers only") >= 1))      # M624: the headline panel is the Kaplan-Meier median (Director R2); reachers-only medians stay labelled in the time-to-threshold tables
        if _mode == "all":
            ok("A2 REQUIRED M435 all: the post-hoc stopping profile is labelled post-hoc, not a test of independent censoring, and equals the payload", ("post-hoc descriptive, not pre-registered" in _d) and ("not a test of independent censoring" in _d)
               and all(("%.3f" % _tt["postHoc"]["stoppingProfile"]["cells"]["coolant/80"][g_]["shareUnder5km"]) in _d for g_ in ("reached", "censored")))
        _cs_ = _tt["curveSupport"][_mode]
        _cd = T.get("charts__" + _mode, "")
        ok("A2 REQUIRED M435 %s: the distance-grid support states drives / days per grid point and where the support ends" % _mode,
           all((("support ends at %g km" % _cs_[k_]["supportEndsKm"]) in _cd) for k_ in _cs_ if _cs_[k_]["nDrives"] > 0 and _cs_[k_]["supportEndsKm"] is not None) and "beyond this point the curve averages only the drives still running" in _cd)
# M437 (analyses/M437_spec.md Rev 2.1): forward-fill / trip-end-tolerance sensitivity of the headline cells, produced in the ledger stage
_fs = ((_tt or {}).get("fillSensitivity")) if _tt else None
if _fs:
    ok("M437 payload checks pass (G1 equals the M435 block, nesting, equal event times, censoring shift within the fill change) and the statement agrees with the classes by fill",
       all(v is True for v in _fs["checks"].values()) and all(st["sameBothReadings"] == all(len(set(st[r_]["classByFill"].values())) == 1 and "unsupported" not in st[r_]["classByFill"].values() for r_ in ("F<0.5", "F>=0.5")) for st in _fs["statement"].values()))
    _dfs = T.get("distribution__all", "")
    ok("A2 REQUIRED M437 all: the fill table renders the payload (cold starts, observed share, estimate, statement, sample interval) with the label 'range over declared conventions, not a confidence interval'",
       "range over declared conventions, not a confidence interval" in _dfs and all(_fs["statement"][k_]["text"] in _dfs for k_ in _fs["headlineCells"])
       and all(("%.3f" % _fs["settings"][str(F_)][k_]["E1"]["point"]) in _dfs and ("%.3f" % _fs["settings"][str(F_)][k_]["E2"]["point"]) in _dfs for F_ in _fs["fills"] for k_ in _fs["headlineCells"] if _fs["settings"][str(F_)][k_]["supported600"])
       and ("coolant %.2f s" % _fs["sampleIntervalS"]["coolant"]["medianS"]) in _dfs and _dfs.count("Sensitivity to the forward-fill limit and the trip-end tolerance") == 1)
# M580 (analyses/M580_spec.md Rev 1 R5): whenever the M574 confirmatory block is evaluated, its row prints both count pairs, the extrapolation count, the cause sentence and the caveat, all from the payload
_cfm = (A.get("cellSpreadStep") or {}).get("confirmatory")
if _cfm and _cfm.get("status") == "evaluated":
    _K580 = "Pre-registered confirmatory test (step date fixed"
    _rows580 = [(k, t) for k, t in T.items() if _K580 in t]
    _row580 = lambda t: t[t.index(_K580):t.index(_K580) + 2200]
    ok("A2 REQUIRED M580 the confirmatory row prints both count pairs, the extrapolation count, the cause sentence and the neither-established-nor-excluded caveat from the payload (%d dumps)" % len(_rows580),
       len(_rows580) >= 1 and all(
           ("(%d drives, %d days)" % (_cfm["nDrivesAfterCutoff"], _cfm["nDaysAfterCutoff"])) in _row580(t_) and ("(%d drives, %d days)" % (_cfm["postStepSlope"]["n"], _cfm["postStepSlope"]["G"])) in _row580(t_)
           and ("%d of %d drives lie below the temperature range of the pre-step fit" % (_cfm["nBelowPreStepTmin"], _cfm["nDrivesAfterCutoff"])) in _row580(t_)
           and "the cause is unidentified; degradation and imbalance growth are neither established nor excluded" in _row580(t_) and _cfm["lookLabel"] in _row580(t_)
           and ("post hoc; below the floor" in _row580(t_) or _cfm["inRangeSensitivity"]["meetsSupportFloor"]) for k_, t_ in _rows580))
# M582a (analyses/M582_spec.md Rev 1): the PID-set class row prints the class counts, the class B and class A period medians, the post hoc statement and the Q3 readiness from the payload
_pe = A.get("pidEpoch")
if _pe:
    _K582 = "PID-set class:"
    _rows582 = [(k, t) for k, t in T.items() if _K582 in t]
    _row582 = lambda t: t[t.index(_K582):t.index(_K582) + 2500]
    _c582 = _pe["counts"]
    ok("A2 REQUIRED M582 the PID-set class row prints the class counts, the class B and A period medians, the post hoc statement and the Q3 readiness from the payload (%d dumps)" % len(_rows582),
       len(_rows582) >= 1 and all(
           all(("%s %d drives" % (k_, _c582[k_]["drives"])) in _row582(t_) for k_ in "ABCD")
           and ("%.3f s (%d drives, quartiles" % (_c582["B"]["periodS"]["median"], _c582["B"]["periodS"]["n"])) in _row582(t_)
           and ("%.3f s for class A (%d drives)" % (_c582["A"]["periodS"]["median"], _c582["A"]["periodS"]["n"])) in _row582(t_)
           and "assigned after the 2026-11-03 step had been seen (post hoc)" in _row582(t_) and _pe["statement"] in _row582(t_) and _pe["q3Readiness"]["status"] in _row582(t_)
           for k_, t_ in _rows582))
# M438 (analyses/M438_spec.md Rev 2.1): start-temperature strata of the headline cells, produced in the ledger stage
import os as _os, sys as _sys
_sys.path.insert(0, _os.path.join(_os.path.dirname(_os.path.abspath(__file__)), "tools"))
import m438_weights_check as _W438          # M578
_ss = ((_tt or {}).get("startStrata")) if _tt else None
if _ss:
    ok("M438 payload checks pass (strata partition the M435 cells, pooled equals the M435 cell, E1_std = E1 and F_high_std = F_high in every draw) and each weight equals its stratum share n_i/N to payload precision (4 dp)",
       all(v is True for v in _ss["checks"].values()) and all(_W438.weights_match_shares(c_["weights"], [s_["n"] for s_ in c_["strata"]], c_["n"]) for c_ in _ss["cells"].values()))
    _dss = T.get("distribution__all", "")
    ok("A2 REQUIRED M438 all: the strata block renders the cut points, the required sentences, every class statement and the standardized values of the payload",
       _dss.count("Within start-temperature terciles.") == 1 and _ss["required"]["entanglement"] in _dss and _ss["required"]["R1"] in _dss and _ss["required"]["contrasts"] in _dss
       and ("cut points %.1f and %.1f" % tuple(_ss["cutPointsC"])) in _dss and all(s_["classStatement"] in _dss for c_ in _ss["cells"].values() for s_ in c_["strata"])
       and all(("%.3f" % c_["standardized"][str(_ss["headlineH"])]["E2std"]["point"]) in _dss for c_ in _ss["cells"].values() if c_["standardized"][str(_ss["headlineH"])]["available"])
       and all(c_["notes"].get("pattern", "") in _dss and c_["notes"].get("dNote", "") in _dss and all(t_ in _dss for t_ in (c_["notes"].get("thin") or [])) for c_ in _ss["cells"].values())
       and _dss.count("Post hoc, descriptive, not pre-registered (blind-audit finding), not a test") == len(_ss["cells"]))
# M440 (analyses/M440_spec.md Rev 2.1): the legacy-sensitivity block is additive and on demand; the collapsed note under the regeneration speed view renders its numbers and the required statements
_rls = A.get("regenLegacySensitivity")
if _rls:
    ok("M440 reproduction recorded (G1 exact) and the block names its master", _rls["reproduction"]["ok"] is True and len(_rls["masterMd5"]) == 32 and "regenLegacySensitivity" in A["_artifactStamps"])
    def _sg(v):
        return "−" + ("%.2f" % abs(v)) if v < 0 else (("+" if v > 0 else "") + ("%.2f" % abs(v)))
    _LAB = {"V1_rpmKnown": "RPM must be known (legacy: missing = engine off)", "V2_age2": "Samples no older than 2 s", "V2_age5": "Samples no older than 5 s", "V2_age10": "Samples no older than 10 s", "V3_contiguous": "Consecutive 1 s rows only",
            "V4_startSpeedBin": "Speed bins by start speed (legacy: end speed)", "V5_fullProbe": "All four temperature probes present", "V6_offset": "Closure term treated as a constant sensor offset (sensitivity)"}
    for _mode in ("all", "warm", "shoulder"):
        _t = T.get("charts__" + _mode, "")
        _c = _rls["cohorts"].get(_mode)
        if not _c:
            continue
        _rows_ok = True
        for _vn, _lab in _LAB.items():
            _v = _c["variants"].get(_vn)
            if not _v or "speed" not in _v:
                _rows_ok = _rows_ok and not (_v and "speed" in _v)
                continue
            _bins = list(_v["speed"].items())
            _ev = [(b, r) for b, r in _bins if r["decision"] != "notEvaluable" and isinstance(r["delta"], (int, float))]
            _mat = [1 for b, r in _bins if r["decision"] == "material"]
            _big = None
            for b, r in _ev:
                if _big is None or abs(r["delta"]) > abs(_big[1]["delta"]):
                    _big = (b, r)
            _ci = ("%s to %s" % (_sg(_big[1]["deltaCi95"][0]), _sg(_big[1]["deltaCi95"][1]))) if _big and _big[1]["deltaCi95"] else "interval not available"
            _want = "%s%.1f%%%d of %d evaluable%s (%s) at %s km/h" % (_lab, 100 * _v["retained"]["ke"], len(_mat), len(_ev), _sg(_big[1]["delta"]), _ci, _big[0]) if _big else "%s%.1f%%%d of %d evaluablenot evaluable" % (_lab, 100 * _v["retained"]["ke"], len(_mat), len(_ev))
            _rows_ok = _rows_ok and (_want in _t)
        ok("A2 REQUIRED M440 %s: the collapsed note renders every speed-view variant row of the payload (KE retained, material bins, largest difference with its interval)" % _mode, _rows_ok and _t.count("Apparent KE recovery (assumed mass), sensitivity to the extraction rule") == 1)
        ok("A2 REQUIRED M440 %s: the note states that legacy speed bins use the step end speed, that the age rule is a polling-cadence effect, that the start-speed rule moves steps one way only and that the range is not a replacement value" % _mode,
           "Legacy speed bins use the step END speed." in _t and "The age rule is a polling-cadence effect, not long staleness" in _t and "moves steps one way only" in _t and "not a replacement value" in _t and "not evidence of harmlessness" in _t)
# A3 (M427, audit F01): the cell-spread trend wording follows the released interval in every rendered tab/mode (a sentence cannot say "spans zero" or "no resolved trend" beside an interval that excludes zero)
_cs_ci = A["degradationTrends"]["cellSpread"]["clusterRobustOLS"]["ci95"]
_cs_bad = LG.cell_spread_trend_violations(_cs_ci, T)
ok("A3 cell-spread trend wording agrees with the released interval in every rendered tab/mode (%s)" % ("interval includes zero" if _cs_ci[0] <= 0 <= _cs_ci[1] else "interval excludes zero"), not _cs_bad, f"{_cs_bad[:3]}")
# M403 (analyses/M403_spec.md v4): capacityBasis is an additive block; its structure and invariants (no headline depends on it)
_cb = A.get("capacityBasis")
ok("M403 capacityBasis present with the bootstrap CI and the method range as SEPARATE leaves, never merged", bool(_cb) and "bootstrapCI95" in _cb["ahPer100"] and "methodRange" in _cb["ahPer100"] and "never merged" in _cb["ahPer100"]["reporting"])
if _cb:
    _a = _cb["ahPer100"]
    ok("M403 point estimate lies inside its method range and the CI is ordered", _a["methodRange"][0] <= _a["point"] <= _a["methodRange"][1] and _a["bootstrapCI95"][0] <= _a["point"] <= _a["bootstrapCI95"][1])
    ok("M403 method range is the min-max of its entries", _a["methodRange"] == [min(v for v in _a["methodRangeEntries"].values() if v is not None), max(v for v in _a["methodRangeEntries"].values() if v is not None)])
    ok("M403 population: drives and days printed; NaN-flag drives are outside the primary population and test (d) reports them", _cb["population"]["nDrives"] > 0 and _cb["population"]["nDays"] > 0 and _cb["testD_nanFlagDrives"]["nNanFlagDrives"] == _cb["population"]["nNanFlagDrivesExcluded"])
    ok("M403 registry: every entry has a class and no automatic switch", all(e.get("class") in ("documentary", "assumed", "estimated") and e.get("automaticSwitch") is False for e in _cb["registry"]))
    ok("M403 CAP_AH_RATED is documentary, unverified for this vehicle, with a source and applicability", A["constantProvenance"]["CAP_AH_RATED"]["class"] == "documentary" and A["constantProvenance"]["CAP_AH_RATED"]["verified"] is False and "applicability" in A["constantProvenance"]["CAP_AH_RATED"])
    ok("M403 lag scenarios are labelled scenario sensitivity, not a CI", "not a confidence interval" in _cb["lag"]["note"])
    # M404 (spec Rev 1b): the remaining pre-registered pieces
    _sh = _cb["shadowEligibility"]
    ok("M404 shadow eligibility reproduces the master's canonical exclusion at the legacy scale (known answer) and reports both thresholds", _sh["reproducesMasterAtLegacyScale"] and set(_sh["variants"]) == {"thresholdUnchanged_0.35", "thresholdScaleOver6"})
    _ob = _cb["offsetModelTest"]
    ok("M404 offset test: day folds >= 5, scale and R fitted inside folds, acceptance = all four conditions, otherwise dual report only",
       _ob["evaluable"] and _ob["nFolds"] >= 5 and _ob["acceptance"]["acceptI2R"] == all(_ob["acceptance"][k] for k in _ob["acceptance"] if k != "acceptI2R")
       and (("accepted" in _ob["decision"]) == _ob["acceptance"]["acceptI2R"]))
    _lv = _cb["levelTest"]
    ok("M404 level test: unadjusted and adjusted slope with the VIF of the SoC term; equivalence only when adjusted-equivalent, VIF < 5 and powered",
       _lv["evaluable"] and (_lv["outcome"].startswith("equivalent") == bool(_lv["adjustedEquivalent"] and _lv["vifSoCTerm"] < _lv["vifMax"] and _lv["powered"])))
    ok("M404 shadow eligibility: 0 flips under both thresholds while the dual report stands (a flip escalates to the Director; the shadow is rerun on every ingestion)", not _sh["flipsAny"], str({n: v["flips"] for n, v in _sh["variants"].items()}))
    ok("M404 key-on test is labelled a consistency check, not an estimate of the scale", _cb["keyOnTest"]["evaluable"] and "not an estimate of the scale" in _cb["keyOnTest"]["note"])
    _ex = _cb["exposure"]
    ok("M404 exposure: raw Ah and kWh are primary; the legacy normalised counts are inversely proportional to the reference and GTC = 2 x FCE",
       abs(_ex["energyReferences"]["legacy_2.1kWh"]["grossTurnoverGTC"] / (2 * _ex["energyReferences"]["legacy_2.1kWh"]["bidirectionalFCE"]) - 1) < 1e-4
       and abs(_ex["energyReferences"]["apparentSoCScale"]["bidirectionalFCE"] * _ex["energyReferences"]["apparentSoCScale"]["referenceKwh"] / (_ex["energyReferences"]["legacy_2.1kWh"]["bidirectionalFCE"] * 2.1) - 1) < 1e-4)
    ok("M404 zero-current check does not present load as a sensor zero", (not _cb["zeroCurrentCheck"].get("evaluable")) or "interpretation" in _cb["zeroCurrentCheck"])
# M406 (analyses/M406_spec.md): dependence and small-cluster sensitivities are additive; they must reproduce the released estimators and never replace them
_ds = A.get("dependenceSensitivity")
ok("M406 dependenceSensitivity present with the thesis KPIs and both released trend series", bool(_ds) and len(_ds["thesisKpis"]) == 6 and set(_ds["trendSlopes"]) == {"cellSpread", "resistanceVreg"})
if _ds:
    for _k, _t in _ds["trendSlopes"].items():
        _r = A["degradationTrends"][_k]["clusterRobustOLS"]
        ok("M406 %s: the CR1 reimplementation reproduces the released cluster-robust slope, SE and day count" % _k,
           abs(_t["cr1"]["slope"] - _r["slope"]) < 2e-4 and abs(_t["cr1"]["se"] - _r["se"]) < 2e-4 and _t["nDays"] == _r["nDays"] and _t["n"] == _r["nObs"])
        ok("M406 %s: CR2 standard error and df are positive, the wild-bootstrap p-value is a probability, every interval is ordered" % _k,
           _t["cr2"]["se"] > 0 and _t["cr2"]["df"] > 0 and 0 < _t["wildClusterBootstrapT"]["pValueNullImposed"] <= 1
           and all(_t[x]["ci95"][0] < _t[x]["ci95"][1] for x in ("dayClusterPairsBootstrap", "weekBlockPairsBootstrap")) and _t["wildClusterBootstrapT"]["ci95PercentileT"][0] < _t["wildClusterBootstrapT"]["ci95PercentileT"][1])
    for _k, _t in _ds["trendSlopes"].items():
        _rd = A["degradationTrends"][_k]["releasedEquivalence"]["delta"]
        ok("M406 %s: the TOST sensitivity under CR2 uses the released frozen bound and does not replace the released decision" % _k,
           abs(_t["tostSensitivityCR2"]["delta"] - _rd) < 1e-3 and "unchanged" in _t["tostSensitivityCR2"]["note"])
        ok("M406 %s: Monte Carlo seed range reported for the wild p-value and the bounds; week-block intervals with fewer than 10 blocks are flagged" % _k,
           _t["seedSpread"]["wildPValueRange"][0] <= _t["wildClusterBootstrapT"]["pValueNullImposed"] <= _t["seedSpread"]["wildPValueRange"][1] + 1e-9
           and isinstance(_t["weekBlockPairsBootstrap"]["fewBlocks"], bool) and all(isinstance(v["weekBlockPairsBootstrap"]["fewBlocks"], bool) and v["weekBlockPairsBootstrap"]["fewBlocks"] == (v["weekBlockPairsBootstrap"]["nBlocks"] < 10) for v in _t["byLoggingRegime"].values()))
    ok("M406 fixed reporting order and rule: no primary interval, no envelope", len(_ds["reportingOrder"]) == 5 and "no single interval is designated primary" in _ds["reportingRule"])
    ok("M406 KPI intervals bracket their estimates (day-cluster and week-block)", all(v["dayClusterCI95"][0] <= v["estimate"] <= v["dayClusterCI95"][1] and v["weekBlockCI95"][0] <= v["estimate"] <= v["weekBlockCI95"][1] for v in _ds["thesisKpis"].values()))
    ok("M406 the block states that the released estimators are unchanged and that confounding is not removed", "do not change the released estimators" in _ds["reading"] and "do not remove season" in _ds["reading"])
import re as _re407
def _tl(ci, noun="slope"):
    """M427: Python mirror of the dashboard's trendLabel() (xtrail_summary.jsx): the trend status word follows the released interval."""
    if not ci:
        return "unavailable"
    if ci[0] <= 0 <= ci[1]:
        return "trend not resolved (95% interval includes 0)"
    return ("positive " if ci[0] > 0 else "negative ") + noun + " (95% interval excludes 0; conditional on the model, not a capacity or SOH change)"
_ds_m427 = A.get("dependenceSensitivity")
_pfe486 = A.get("powerFadeEquivalence")
# M505 (Director): a carried snapshot must not be mistaken for a current result; WARN (not a failure) when the live powerFade slope no longer equals the block's A0 slope
_vas505 = A.get("vregAlignmentSensitivity")
if _vas505 and _vas505.get("snapshot") and A.get("powerFadeEquivalence") and round(float(A["powerFadeEquivalence"]["s1"]["slope"]), 4) != round(float(_vas505["snapshot"].get("a0S1PublishedSlope", _vas505["snapshot"]["a0S1Slope"])), 4):      # M505 Rev 3: the snapshot stores the published-scale slope
    print("WARN M505 vregAlignmentSensitivity is a dated snapshot of %s drives (master %s): the live powerFade S1 slope %s differs from its A0 slope %s" % (_vas505["snapshot"]["nDrives"], _vas505.get("masterMd5", "")[:8], A["powerFadeEquivalence"]["s1"]["slope"], _vas505["snapshot"]["a0S1Slope"]))
_short486 = ({"notEstablished": "primary design (S1): equivalence not established", "procedureDependent": "primary design (S1): procedure-dependent, equivalence not established",
              "established": "primary design (S1): within the locked bound over this window"}[_pfe486["verdict"]] if _pfe486 else None)
_STAND = [(("%s; equivalence not established on this sensitivity design (S0); " + _short486 + "; no stability or SOH claim") if (k == "resistanceVreg" and _short486) else
           "%s; equivalence not established on this sensitivity design (not computed for the primary design); no stability or SOH claim" if k == "resistanceVreg" else "%s; equivalence not established; no stability or SOH claim") % _tl(_ds_m427["trendSlopes"][k]["cr1"]["ci95T_Gminus1"]) for k in ("cellSpread", "resistanceVreg")] if _ds_m427 else []   # M481 (Director 2026-10-22): the resistance row is the S0 sensitivity design
_cs_m427 = A["degradationTrends"]["cellSpread"]["clusterRobustOLS"]["ci95"]
# M407 (analyses/M407_spec.md): dashboard binding of the M406 sensitivities (reporting-only); text rendered from the payload, Director wording
_h407 = [(k, t) for k, t in T.items() if k.startswith("health__") and not k.endswith("__compare")]
ok("A2 REQUIRED M407 inference-sensitivity panel rendered in the Health dumps (all / warm / shoulder)", len(_h407) >= 3 and all("Inference sensitivities (additive:" in t for k, t in _h407))
def _has407(*objs):
    """M725 (independent audit): the 'fewBlocks' flag must EXIST in the payload (a vanished key would make the conditional check pass silently with the text also absent)."""
    def walk(o):
        if isinstance(o, dict):
            return any((k == "fewBlocks" and isinstance(v, bool)) or walk(v) for k, v in o.items())
        if isinstance(o, list):
            return any(walk(v) for v in o)
        return False
    return any(walk(o) for o in objs)


def _few407(*objs):
    """M721: the 'fewer than 10 blocks' flag is rendered only when the payload says so (any fewBlocks true under the M406 series); the earlier check required the phrase unconditionally, a data-conditioned requirement that went stale once the week-block count reached 10."""
    def walk(o):
        if isinstance(o, dict):
            return any((k == "fewBlocks" and v is True) or walk(v) for k, v in o.items())
        if isinstance(o, list):
            return any(walk(v) for v in o)
        return False
    return any(walk(o) for o in objs)


if _ds:
    for _k, _t in _h407:
        _i = _t.index("Inference sensitivities (additive:") if "Inference sensitivities (additive:" in _t else -1
        _j = _t.index("Limits:", _i) if _i >= 0 and "Limits:" in _t[_i:] else -1
        # M575 (Director): the M407 window ends at the earlier of 'Limits:' and the M410 serial-dependence block, whose classification sentence also says "the lower bound changes sign across procedures"
        _j410 = _t.find("Serial-dependence sensitivity (pre-registered,", _i) if _i >= 0 else -1
        if _j410 > _i and (_j < 0 or _j410 < _j):
            _j = _j410
        _pn = _t[_i:_j] if _i >= 0 and _j > _i else ""
        ok("A2 REQUIRED M407 %s: five procedures in the fixed order with the dependence-conservative label, for both series" % _k,
           # M572: each procedure label is rendered twice per series, once in the interval plot and once in the table beneath it (both carry the full label)
           _pn.count("CR1 (released interval, the reference)") == 4 and all(_pn.count(x) == 4 for x in ("CR2 (Satterthwaite t)", "Wild cluster bootstrap-t", "Day-cluster pairs bootstrap", "Week-block pairs bootstrap (dependence-conservative)")))
        _cs = _ds["trendSlopes"]["cellSpread"]
        _lows = [_cs["cr1"]["ci95T_Gminus1"][0], _cs["cr2"]["ci95T"][0], _cs["wildClusterBootstrapT"]["ci95PercentileT"][0], _cs["dayClusterPairsBootstrap"]["ci95"][0], _cs["weekBlockPairsBootstrap"]["ci95"][0]]
        _mixed = any(x <= 0 for x in _lows) and any(x > 0 for x in _lows)
        # M575 (Director): the panel renders a sign sentence for BOTH series (DependencePanel.signSentence); the expected count is the number of series whose five lower bounds change sign
        _rvm = _ds["trendSlopes"]["resistanceVreg"]
        _lows_rv = [_rvm["cr1"]["ci95T_Gminus1"][0], _rvm["cr2"]["ci95T"][0], _rvm["wildClusterBootstrapT"]["ci95PercentileT"][0], _rvm["dayClusterPairsBootstrap"]["ci95"][0], _rvm["weekBlockPairsBootstrap"]["ci95"][0]]
        _mixed_rv = any(x <= 0 for x in _lows_rv) and any(x > 0 for x in _lows_rv)
        _sp = _cs["seedSpread"]["wildPValueRange"]
        ok("A2 REQUIRED M407 %s: sign sentence follows the payload (lower bound sign change computed from the five lower bounds) and the wild p is shown with its seed range" % _k,
           (_pn.count("lower bound changes sign across procedures; upper bound") == int(_mixed) + int(_mixed_rv)) and (("null-imposed p < 0.001 (every seed)" if _cs["wildClusterBootstrapT"]["pValueNullImposed"] < 0.001 and _sp[1] < 0.001 else "null-imposed p about %.2f (seed range %.3f-%.3f)" % (_cs["wildClusterBootstrapT"]["pValueNullImposed"], _sp[0], _sp[1])) in _pn))
        ok("A2 REQUIRED M407 %s: the minimum-effect label (Director wording, CR2 value bound) stands beside the zero-slope statement and not in the equivalence sentence" % _k,
           _pn.count("slope a two-sided 5 % test flags with 80 % probability at the observed SE (design-conditional)") == 2
           and len(_re407.findall(r"Zero-slope test \((?:trend not resolved|interval excludes 0)\): slope a two-sided 5 % test flags with 80 % probability at the observed SE \(design-conditional\): [\d.]+ \S+ \(CR2\)", _pn)) == 2
           and all("flags with 80 %" not in seg.split("(sensitivity only")[0] for seg in _pn.split("Equivalence sensitivity:")[1:]))
        ok("A2 REQUIRED M407 %s: the equivalence sentence is the CR2 TOST sensitivity (same frozen bound, released decision unchanged) and standing statements are repeated" % _k,
           _pn.count("the released decision is unchanged") == 2 and all(_pn.count(x_) == _STAND.count(x_) for x_ in set(_STAND)))
        ok("A2 REQUIRED M407 %s: regimes labelled imprecise / not a regime comparison; fewer-than-10-blocks flag shown for the fast regime" % _k,
           _pn.count("imprecise; not a regime comparison") == 2 and ("fewer than 10" in _pn) == _few407(_cs, _rvm) and _has407(_cs, _rvm))
        ok("A2 REQUIRED M407 %s: KPI table has K2 corrected and raw, throughput 'integrated from logged current, estimated', the M366 raw label and the width-ratio sentence bound to the payload" % _k,
           "Net share of throughput, closure term subtracted" in _pn and "Net share of throughput, closure term not subtracted" in _pn and "integrated from logged current, estimated" in _pn
           and "raw/ = sha256-verified originals (M366)" in _pn and ("%.2f-%.2f times wider" % tuple(_ds["kpiWidthRatioWeekOverDay"]["driveMedians"])) in _pn
           and ("%.2f-%.2f times" % tuple(_ds["kpiWidthRatioWeekOverDay"]["corpusRatios"])) in _pn)
        ok("A2 REQUIRED M407 %s: none of the forbidden inference words in the panel" % _k,
           not _re407.search(r"\b(significant(?:ly)?|confirmed|stable|robust|detected|detectable|MDE|rules? out|demonstrates|measured)\b|observed power|post hoc power|powered to detect", _pn))
# M410 (analyses/M409_spec.md Rev 1-3a): serial-dependence sensitivity; additive, must reproduce the released slope and keep the pre-registered rule consistent with its own numbers
_sd = A.get("serialDependence")
ok("M410 serialDependence present for both released trend series with its harness table and artifact stamp", bool(_sd) and set(_sd["trendSlopes"]) == {"cellSpread", "resistanceVreg"} and bool(_sd.get("harnessCoverage")) and "serialDependence" in A["_artifactStamps"])
if _sd:
    for _k, _t in _sd["trendSlopes"].items():
        _r = A["degradationTrends"][_k]["clusterRobustOLS"]
        _ac = _t["residualAutocorr"]
        ok("M410 %s: HAC reproduces the released slope and day count; L=0 limit is the released CR1 order of magnitude (HAC SEs positive)" % _k,
           all(abs(h["slope"] - _r["slope"]) < 2e-4 and h["se"] > 0 for h in _t["hac"].values()) and _t["nDays"] == _r["nDays"] and _t["n"] == _r["nObs"])
        ok("M410 %s: autocorrelations are correlations, pair counts positive, every interval ordered" % _k,
           all(-1 <= _ac[g]["rho"] <= 1 and _ac[g]["nPairs"] > 0 for g in ("1", "2", "3", "pooled")) and _ac["1"]["ci95"][0] < _ac["1"]["ci95"][1]
           and all(m["ci95"][0] < m["ci95"][1] for m in _t["movingBlock"].values()))
        ok("M410 %s: the pre-registered rule is consistent with its numbers (supported iff the lower bound of the rho_1 interval is above 0; the original pooled statistic is reported beside; disagreement stated)" % _k,
           _ac["supported"] == (_ac["1"]["ci95"][0] > 0) and _ac["supportedOriginalPooledStatistic"] == (_ac["pooled"]["ci95"][0] > 0)
           and ((_ac["disagreementWithOriginalStatistic"] is None) == (_ac["supported"] == _ac["supportedOriginalPooledStatistic"])))
        ok("M410 %s: a 'not supported' result carries the harness power, says it is not evidence of absence and that moderate dependence is not excluded" % _k,
           _ac["supported"] or ("not evidence of absence" in _ac["statement"] and "not excluded" in _ac["powerDisclosure"] and "fails at phi = 0.3" in _ac["powerDisclosure"]))
        _inc = set(_t["rowsRule"]["rowsIncludingZero"]); _exc = set(_t["rowsRule"]["rowsExcludingZero"])
        ok("M410 %s: the any-row classification follows from the row lists (procedure-dependent iff some row includes and some excludes zero); GLS and the control take no part" % _k,
           (_t["rowsRule"]["classification"] == "procedure-dependent") == bool(_inc and _exc) and not any("gls" in x.lower() for x in _inc | _exc))
        ok("M410 %s: GLS is a separate estimator and not described as a correction; the control reading is the fixed descriptive sentence" % _k,
           "separate estimator" in _t["gls"]["note"] and "never described as a correction" in _t["gls"]["note"]
           and (_t["misspecControl"]["reading"].startswith("the control does not separate") or _t["misspecControl"]["reading"].startswith("positive residual autocorrelation remains")))
    ok("M410 the block discloses the forking path (statistic switched after simulation power was seen) and the season-collinearity limit", all("switched from rho_{1-3} to rho_1" in v["residualAutocorr"]["forkingPathNote"] for v in _sd["trendSlopes"].values()) and "season" in " ".join(_sd["limits"]))
# M412 (analyses/M412_spec.md): dashboard binding of the M410 serial-dependence block (reporting-only); text rendered from the payload, Director ruling analyses/M410_director_ruling_2026-10-12.md
_sdp = A.get("serialDependence")
_h412 = [(k, t) for k, t in T.items() if k.startswith("health__") and not k.endswith("__compare")]
ok("A2 REQUIRED M412 serial-dependence panel rendered in the Health dumps (all / warm / shoulder)", len(_h412) >= 3 and all("Serial-dependence sensitivity (pre-registered," in t for k, t in _h412))
if _sdp:
    for _k, _t in _h412:
        _i = _t.index("Serial-dependence sensitivity (pre-registered,") if "Serial-dependence sensitivity (pre-registered," in _t else -1
        _j = _t.index("Limits:", _i) if _i >= 0 and "Limits:" in _t[_i:] else -1
        _pn = _t[_i:_j] if _i >= 0 and _j > _i else ""
        _cs, _rv = _sdp["trendSlopes"]["cellSpread"], _sdp["trendSlopes"]["resistanceVreg"]
        ok("A2 REQUIRED M412 %s: rule statement, harness power disclosure and the original-statistic label are rendered from the payload for both series" % _k,
           all(_pn.count(x["residualAutocorr"][f_]) == [y["residualAutocorr"][f_] for y in (_cs, _rv)].count(x["residualAutocorr"][f_]) for x in (_cs, _rv) for f_ in ("statement", "powerDisclosure")) and _pn.count("original statistic (Rev 1)") == 2
           and ("(%d day pairs" % _cs["residualAutocorr"]["1"]["nPairs"]) in _pn and ("(%d day pairs" % _rv["residualAutocorr"]["1"]["nPairs"]) in _pn)
        _cl = _cs["rowsRule"]
        _sent = "procedure-dependent: %d of %d OLS-based rows exclude 0; the lower bound changes sign across procedures" % (len(_cl["rowsExcludingZero"]), len(_cl["rowsIncludingZero"]) + len(_cl["rowsExcludingZero"]))
        ok("A2 REQUIRED M412 %s: classification sentences follow the payload row lists (cell spread: counted from rowsExcludingZero; resistance proxy: its classification verbatim)" % _k,
           (_sent in _pn) == (_cl["classification"] == "procedure-dependent") and ("Reading across the OLS-based rows (M406 rows plus the five above; GLS and the control take no part): " + _rv["rowsRule"]["classification"]) in _pn)
        # M575 (Director): the resistance proxy sentence is counted from its own payload row lists, mirroring the cell-spread check above
        _clr = _rv["rowsRule"]
        _sent_rv = "procedure-dependent: %d of %d OLS-based rows exclude 0; the lower bound changes sign across procedures" % (len(_clr["rowsExcludingZero"]), len(_clr["rowsIncludingZero"]) + len(_clr["rowsExcludingZero"]))
        ok("A2 REQUIRED M412 %s: resistance proxy classification sentence counts follow its payload row lists" % _k, (_sent_rv in _pn) == (_clr["classification"] == "procedure-dependent"))
        ok("A2 REQUIRED M412 %s: five new rows in the fixed order plus GLS marked as a separate estimator outside every rule" % _k,
           # M572: each label is rendered twice per series, once in the interval plot and once in the table beneath it (both carry the full label)
           _pn.count("AR(1) GLS on day means (separate estimator, outside every rule)") == 4 and all(_pn.count(x) == 4 for x in ("HAC, 3 days", "HAC, 7 days (weekly-scale truncation)", "HAC, 14 days", "Moving-block bootstrap, 7 days", "Moving-block bootstrap, 14 days")))
        ok("A2 REQUIRED M412 %s: forking-path note, multiplicity note, bootstrap-shift sentence and the descriptive control sentence are rendered" % _k,
           _pn.count(_cs["residualAutocorr"]["forkingPathNote"]) == 2 and _pn.count(_cs["residualAutocorr"]["multiplicityNote"]) == 2 and _pn.count("The percentile interval of rho_1 is shifted") == 2
           and _pn.count("a drop from rho_pre to rho_post is not read as seasonal") == 2)
        ok("A2 REQUIRED M412 %s: harness table rendered for the four scenarios with rates and Monte Carlo errors, and the standing statement is repeated" % _k,
           all(x in _pn for x in ("white day effects (null)", "AR(1), phi 0.3", "AR(1), phi 0.6", "seasonal signal plus noise")) and "Simulation harness on this day grid (%d replications" % _sdp["harnessCoverage"]["R"] in _pn
           and all(_pn.count(x_) == _STAND.count(x_) for x_ in set(_STAND)))
        ok("A2 REQUIRED M412 %s: none of the forbidden readings or inference words in the panel" % _k,
           not _re407.search(r"\b(significant(?:ly)?|confirmed|stable|robust|detected|detectable|MDE|rules? out|demonstrates|measured)\b|observed power|post hoc power|powered to detect|\bno serial dependence\b|\bdays are independent\b|\bcr1 (?:is )?adequate\b|\b(?:hac|gls) (?:is )?(?:the )?(?:corrected|primary)\b", _pn))
# M421 (analyses/M421_spec.md, Director ruling analyses/M421_director_ruling_2026-10-12.md; audit F14 and F12): the two-pass offset is a model-derived residual-balance offset conditional on the SoC/capacity ledger, shown with its
# payload-bound numbers; the generator-closure note states the need for an independent electrical reference
# M477 (external recheck 2026-10-22, Director): the positive conditional spread statement carries the procedure-dependence of its lower bound, from the payload rowsRule
if _sdp:
    _rr477 = _sdp["trendSlopes"]["cellSpread"]["rowsRule"]
    _lo477 = A["degradationTrends"]["cellSpread"]["clusterRobustOLS"]["ci95"][0]
    _pos477 = [(k, t) for k, t in T.items() if (k.startswith("health__") or k.startswith("conclusions__")) and not k.endswith("__compare") and "ositive conditional cell-spread slope at" in t]
    _want477 = _lo477 > 0 and _rr477["classification"] == "procedure-dependent"
    _sent477 = "the lower bound is procedure-dependent (%d of %d serial-dependence interval procedures exclude zero, %d include it" % (len(_rr477["rowsExcludingZero"]), len(_rr477["rowsIncludingZero"]) + len(_rr477["rowsExcludingZero"]), len(_rr477["rowsIncludingZero"]))
    ok("A2 REQUIRED M477 the positive cell-spread headline states the procedure-dependent lower bound with counts from rowsRule (iff positive lower limit and classification procedure-dependent)",
       (len(_pos477) >= 1 or not _want477) and all((_sent477 in t) == _want477 for k, t in _pos477))
# M485 (analyses/M485_spec.md Rev 2): the window caveat. The sentence is generated from the payload block (independent mirror of tools/window_caveat.sentence); every cell-spread headline carries it; the table is rendered; the counts follow the rows
_wc485 = A.get("windowCaveat")
if _wc485:
    _w485, _s485 = _wc485["window"], _wc485["summary"]
    _d485 = _wc485["daily"]
    _lk485 = [r for r in _wc485["leaveLastK"] if r["status"] == "ok"]
    _inc485 = [r["k"] for r in _lk485 if not r["excludesZero"]]
    _cl485 = ("" if not _lk485 else ("the interval includes zero when the last %d days are removed" % min(_inc485) if _inc485 else
              "the interval excludes zero after removal of the last %s days" % (str(_lk485[0]["k"]) if len(_lk485) == 1 else ", ".join(str(r["k"]) for r in _lk485[:-1]) + " and " + str(_lk485[-1]["k"]))))
    _sent485 = "; ".join(["Cell-spread observation window %.1f months (%d drives on %d days). Cumulative refits of the released estimator at month-end cutoffs: the interval excluded zero at %d of %d cutoffs and the point estimate changed sign %d times"
                          % (_w485["spanMonths"], _w485["nDrives"], _w485["nDays"], _s485["nIntervalExcludesZero"], _s485["nEvaluableCutoffs"], _s485["nSignChanges"]),
                          "month-end cutoffs are one fixed grid (at daily cutoffs the interval excluded zero at %d of %d, %d positive, %d negative)"
                          % (_d485["nExcludeZeroPos"] + _d485["nExcludeZeroNeg"], _d485["nEvaluable"], _d485["nExcludeZeroPos"], _d485["nExcludeZeroNeg"])]
                         + ([_cl485] if _cl485 else []) + ["the refits are nested, reuse almost all observations and are not independent replication"]) + "; no claim beyond the released interval."
    _hd485 = [(k, t) for k, t in T.items() if "ositive conditional cell-spread slope at" in t or "ell-spread trend not resolved at" in t]
    ok("A2 REQUIRED M485 every cell-spread headline carries the window sentence generated from windowCaveat (%d dumps)" % len(_hd485), len(_hd485) >= 1 and all(_sent485 in t for k, t in _hd485))
    _h485 = [(k, t) for k, t in T.items() if k.startswith("health__") and not k.endswith("__compare")]
    ok("A2 REQUIRED M485 the window table and sentence are rendered in the Health dumps and list every payload cutoff", len(_h485) >= 3 and all("Observation window and cutoff sensitivity (cell-spread" in t and _sent485 in t and all(r["cutoff"] in t for r in _wc485["cutoffs"]) for k, t in _h485))
    _ok485 = [r for r in _wc485["cutoffs"] if r["status"] == "ok"]
    _sg485 = [r["sign"] for r in _ok485]
    _rel485 = A["degradationTrends"]["cellSpread"]["clusterRobustOLS"]
    ok("A2 REQUIRED M485 the leave-last-k series is exactly k = 8, 12, 16 (all reported) and the Health dumps list each row outside the counts",
       [r["k"] for r in _wc485["leaveLastK"]] == [8, 12, 16] and len(_h485) >= 3 and all(all(("leave the last %d days out" % r["k"]) in t for r in _wc485["leaveLastK"]) for k, t in _h485))
    ok("A2 REQUIRED M485 counts follow the rows (m, k, s), the final row equals the released cell-spread fit, the window facts equal the released n and days",
       _s485["nEvaluableCutoffs"] == len(_ok485) and _s485["nIntervalExcludesZero"] == sum(bool(r["excludesZero"]) for r in _ok485) and _s485["nSignChanges"] == sum(1 for a_, b_ in zip(_sg485, _sg485[1:]) if a_ * b_ < 0)
       and _wc485["cutoffs"][-1]["cutoff"] == _w485["lastDay"] and (_wc485["cutoffs"][-1]["slope"], _wc485["cutoffs"][-1]["ci95"], _wc485["cutoffs"][-1]["nDrives"], _wc485["cutoffs"][-1]["nDays"]) == (_rel485["slope"], _rel485["ci95"], _rel485["nObs"], _rel485["nDays"])
       and (_w485["nDrives"], _w485["nDays"]) == (_rel485["nObs"], _rel485["nDays"]))
# M486 (analyses/M486_spec.md Rev 2.1): the equivalence test on the primary resistance design. pTOST, the 90 % interval and the verdict are recomputed from the stored slope / SE / df and the bound; an established verdict needs a blind audit reference
_pe486 = A.get("powerFadeEquivalence")
if _pe486:
    from scipy import stats as _st486
    _b486, _s1 = _pe486["bound"]["value"], _pe486["s1"]
    _df486 = _s1["df"]
    _crit486 = _st486.t.ppf(0.95, _df486)
    _ci486 = [_s1["slope"] - _crit486 * _s1["se"], _s1["slope"] + _crit486 * _s1["se"]]
    _p486 = max(1 - _st486.t.cdf((_s1["slope"] + _b486) / _s1["se"], _df486), _st486.t.cdf((_s1["slope"] - _b486) / _s1["se"], _df486))
    _in486 = lambda lo_, hi_: lo_ > -_b486 and hi_ < _b486
    _v486 = {2: "established", 1: "procedureDependent", 0: "notEstablished"}[int(_in486(*_ci486) and _p486 < 0.05) + int(_in486(*_pe486["bootstrap"]["ci90"]))]
    ok("A2 REQUIRED M486 pTOST, the 90 % interval and the verdict follow from the stored slope, SE, df, bound and bootstrap interval",
       abs(_p486 - _s1["pTOST"]) < 2e-4 and all(abs(a_ - b_) < 2e-4 for a_, b_ in zip(_ci486, _s1["ci90"])) and _v486 == _pe486["verdict"] and _pe486["bound"]["value"] == A["degradationTrends"]["resistanceVreg"]["releasedEquivalence"]["delta"]
       and _pe486["bootstrap"]["drawsRequested"] == _pe486["bootstrap"]["drawsUsed"] + _pe486["bootstrap"]["drawsDropped"], (_p486, _ci486, _v486))
    _smax486 = _b486 / _st486.t.ppf(0.95, _df486)
    ok("A2 REQUIRED M486 (Rev 3, reporting only) the maximum SE for equivalence = bound / t0.95,df and the attainability flag follow from the stored bound, df and SE; the attainability clause is in the generated sentence",
       abs(_smax486 - _s1["seMaxForEquivalence"]) < 1e-4 and _s1["equivalenceAttainable"] == (_s1["se"] < _smax486))
    ok("A2 REQUIRED M486 an established verdict carries a blind-audit reference; the S0 control equals the released resistanceVreg fit and the S1 slope the published powerFade slope",
       (_pe486["verdict"] != "established" or bool(_pe486.get("blindAuditRef"))) and _pe486["s0Control"]["slope"] == A["degradationTrends"]["resistanceVreg"]["clusterRobustOLS"]["slope"]
       and abs(_s1["slope"] - A["powerFade"]["slopeMohmPerMoTctrl"]) <= 0.002 and _s1["nDrives"] == A["powerFade"]["nClean"])
    _h486 = [(k, t) for k, t in T.items() if k.startswith("health__") and not k.endswith("__compare")]
    ok("A2 REQUIRED M486 the Health dumps state the primary design's verdict in the S0 equivalence lines and no longer say that no test exists",
       len(_h486) >= 3 and all(("equivalence not established on this sensitivity design (S0); " + _short486) in t and "not computed for the primary design" not in t for k, t in _h486))
_ou = A.get("offsetUncertainty") or {}
ok("M421 the offset headline equals the offsetUncertainty point estimate (one source) and the capacity scenarios and the I2R dual report exist in the payload",
   abs(A.get("offset2pA", _ou.get("pointEstimateA")) - _ou["pointEstimateA"]) < 1e-9 and len(_ou["capacitySensitivity"]["rows"]) >= 2 and "offsetModelTest" in A["capacityBasis"] and A["capacityBasis"]["offsetModelTest"]["acceptance"]["acceptI2R"] is False)
_f2 = lambda v: ("%.2f" % v)
_rows = _ou["capacitySensitivity"]["rows"]
_band = "%s A at %s kWh to %s A at %s kWh" % (_f2(_rows[0]["offsetA"]), _rows[0]["capKwh"], _f2(_rows[-1]["offsetA"]), _rows[-1]["capKwh"])
for _mode in ("all", "warm", "shoulder"):
    _t = T.get("conclusions__" + _mode, "")
    _ttl = "Energy-balance closure term (not separated from resistive loss): subtracted in some net-draw and reconstruction figures, not in gross throughput"
    _i = _t.find(_ttl)
    _card = _t[_i:_i + 2600] if _i >= 0 else ""
    ok("A2 REQUIRED M421 %s: the offset card carries the modelled badge (not Measured), the payload-bound offset, fit-variability interval, n, assumed capacity and the capacity scenarios" % _mode,
       _i >= 0 and bool(re.match(re.escape(_ttl) + r".{0,12}Modelled", _t[_i:_i + len(_ttl) + 40], re.S)) and ("two-pass closure term %s A" % _f2(_ou["pointEstimateA"])) in _card
       and ("[%s, %s] A (fit variability; %s drives, %s days)" % (_f2(_ou["ci95A"][0]), _f2(_ou["ci95A"][1]), _ou["nDrives"], _ou["nDays"])) in _card and "CAP_KWH=2.1 kWh assumed, verified:false" in _card and _band in _card)
    ok("A2 REQUIRED M421 %s: the offset card says the interval is fit variability, the I2R variant is not separable from zero (not adopted), the Ready-mode current is not a zero reference, gross throughput is not offset-adjusted, and a zero-current reference is needed" % _mode,
       all(x in _card for x in ("not an uncertainty of a sensor zero", "not a confidence interval", "not separable from zero", "that variant is not adopted", "carries auxiliary load and is not a zero reference",
                                "gross throughput is not offset-adjusted", "It is not identified as a sensor offset", "No new offset is applied", "Calibrating a sensor zero needs a zero-current reference")))
    _pb = _t[_t.find("Energy-balance closure term (not separated from resistive loss), conditional on the SoC/capacity ledger:"):][:2400]
    ok("A2 REQUIRED M421 %s: Provenance B names the model-derived residual-balance offset, its conditionality and that it is not a calibrated sensor zero; the Ready-mode current is not read as corroboration" % _mode,
       _pb.startswith("Energy-balance closure term") and all(x in _pb for x in ("model-derived energy-balance closure term, not a calibrated sensor zero", "not an uncertainty of a sensor zero", _band, "is not a zero reference", "not separable from zero"))
       and "excludes zero" not in _pb and "consistent in sign" not in _pb)
    _fu = T.get("fuel__" + _mode, "")
    ok("A2 REQUIRED M421 %s: the generator-closure note states that physical validation needs an independent electrical reference and that Path A/B agreement and the dual bracket are model consistency" % _mode,
       "Physical validation of the generator split would need an independent electrical reference" in _fu and "the logged channels cannot provide one" in _fu
       and "Agreement between Path A and Path B and the dual bracket are model consistency, not physical validation" in _fu)
# M999 (Director): the integration-rule shift sentence equals the R0 row and never renders as a signed-zero range
_r0row = next((r for r in (A.get("integrationScenarios") or {}).get("scenarios", []) if r["id"] == "R0"), None)
if _r0row:
    _all999 = " ".join(T.values())
    ok("A2 M999 integration-rule shift: the sentence states the R0 row and no '0 to -0' renders",
       "about 0 to -0 %" not in _all999 and ("is about %.1f %% lower under the zero-crossing split (R0)" % (100 * (1 - _r0row["ratioToBaseline"]))) in _all999)
# M420 (analyses/M420_spec.md Rev 1, Director ruling analyses/M420_director_ruling_2026-10-12.md): integration-choice scenarios beside the energy Monte Carlo; additive and reporting-only; the baseline reproduces the master, D1 reproduces
# offsetGrossSensitivity, the drive set is the Monte Carlo set, no row is pooled, and the rendered panel equals the payload
_is = A.get("integrationScenarios")
ok("M420 integrationScenarios present with its artifact stamp, baseline / D1 / drive-set checks passing, no excluded drive and no pooled field",
   bool(_is) and "integrationScenarios" in A["_artifactStamps"] and all(v["pass"] for v in _is["checks"].values()) and not _is["excludedDrives"]
   and not re.search(r'"[^"]*(total|combined|pooled|union)[^"]*":', json.dumps(_is), re.I))
if _is:
    _bl, _mc = _is["baseline"], _is["monteCarlo"]
    ok("M420 baseline total equals the Monte Carlo nominal and the master sum; the scenario rows keep the pre-registered family order and inMonteCarlo flags",
       abs(_bl["grossThroughputKwh"] - _mc["nominalKwh"]) < 0.01 and [r["id"] for r in _is["scenarios"]] == ["A0", "A1", "A2", "A3", "B1", "B2", "C1", "C2", "C3", "C4", "C5", "D1", "D2", "D3", "R0"]   # M999: R0 is a named row beside the C1 baseline
       and [r["inMonteCarlo"] for r in _is["scenarios"]] == [True, True, True, False, False, False, False, "partial", "partial", "partial", "partial", True, True, True, False])
    _rows = {r["id"]: r for r in _is["scenarios"]}
    for _mode in ("all", "warm", "shoulder"):
        _t = T.get("conclusions__" + _mode, "")
        _i = _t.find("Integration-choice scenarios (M420;"); _j = _t.find("Drive & event classification", _i)
        _pn = _t[_i:_j] if _i >= 0 and _j > _i else ""
        _sg = lambda v: ("+" if v > 0 else "−" if v < 0 else "") + ("%.2f" % abs(v))
        ok("A2 REQUIRED M420 %s: the scenario panel renders the baseline, every row (throughput, shift in kWh, per-drive spread) and the gap inventory from the payload" % _mode,
           ("baseline %.2f kWh (discharge %.2f + charge %.2f)" % (_bl["grossThroughputKwh"], _bl["grossDischargeKwh"], _bl["grossChargeKwh"])) in _pn and ("over %d drives on %d days" % (_bl["nDrives"], _bl["nDays"])) in _pn
           and all((("(%s)" % r["id"]) in _pn and ("%.2f" % r["grossThroughputKwh"]) in _pn and (_sg(r["shiftKwh"]) + " (") in _pn and ("(n = %d;" % r["perDriveRatio"]["nDrives"]) in _pn) for r in _is["scenarios"])
           and ("%d intervals longer than 5 s" % _bl["gapInventory"]["n5"]) in _pn and ("%d longer than 30 s" % _bl["gapInventory"]["n30"]) in _pn)
        ok("A2 REQUIRED M420 %s: deterministic offset rows carry no variability interval; the day-variability wording is used and nothing reads as an uncertainty of the total" % _mode,
           _pn.count("not computed (deterministic row at an interval end)") == 2 and "Day-to-day variability of the ratio, 95 % (calendar-day resampling)" in _pn and "not an uncertainty of the total" in _pn and "not an interval" in _pn)
        ok("A2 REQUIRED M420 %s: carried studies and capacity references sit in their own paragraphs (own n; GTC / FCE only; reference scaling; CAP_KWH=2.1 verified:false; not a causal cadence effect)" % _mode,
           "Carried studies (own n; never applied to the drive set above)" in _pn and "not a causal cadence effect" in _pn and "reference scaling; CAP_KWH=2.1 verified:false" in _pn and "rescale GTC and FCE only" in _pn
           and ("scale by %.4f" % [c for c in _is["capacityReferences"] if c["id"] == "G1"][0]["factor"]) in _pn and "not an accepted capacity" in _pn)
        ok("A2 REQUIRED M420 %s: the Monte Carlo is a separate conditional reference (included and omitted components named, centre vs nominal stated, hold shift vs interval width stated, never combined)" % _mode,
           "Monte Carlo reference (separate; conditional)" in _pn and all(x in _pn for x in _mc["included"]) and all(x in _pn for x in _mc["omitted"]) and "its centre is" in _pn
           and "alone understates the sensitivity of the throughput to the integration choices" in _pn and "is not combined with, drawn beside or drawn as whiskers on any scenario row" in _pn)
        ok("A2 REQUIRED M420 %s: none of the forbidden totals / accuracy / error wording in the panel" % _mode,
           bool(_pn) and not re.search(r"total uncertainty|combined uncertainty|overall uncertainty|full uncertainty|error budget|true throughput|measured throughput|worst case|\bbounds?\b|\bbias\b|\bcorrected\b|significant", _pn, re.I))
# M419 (analyses/M419_spec.md, audit F06): stamp schema split; every stamp states when it entered the release, when its block was computed and on which basis; carried blocks state their OWN basis
import importlib.util as _ilu
_sp = _ilu.spec_from_file_location("stamp_basis", P("tools/stamp_basis.py")); _sb = _ilu.module_from_spec(_sp); _sp.loader.exec_module(_sb)
_sbad = _sb.check(A)
ok("M419 every artifact stamp carries includedInReleaseAt / computedAt / inputBasis coherently; carried blocks state their own basis (masterRefitAudit = its own row count); no outdated carry flag (%d stamps)" % len(A["_artifactStamps"]), not _sbad, str(_sbad[:3]))
# M441 (analyses/M441_spec.md Rev 2.1): interval-based extractor v2 of the apparent KE recovery; additive observed cells by pack temperature, speed during braking and SOC band. Payload invariants: stamp present, extractor/policy
# identity, exact reconciliation (SOC bands + below 40 + missing = SOC-free baseline), the declared support rule applied to every cell, and no cell without KE carrying an efficiency
_v2 = A.get("regenCaptureV2")
if _v2:
    ok("M441 regenCaptureV2 present with its artifact stamp, a named extractor version, its policy hash and its code hashes, and the cohorts that have data", "regenCaptureV2" in A["_artifactStamps"] and str(_v2["extractorVersion"]).startswith("regen-v2.")
       and len(_v2["policyHash"]) == 16 and _v2["codeHashes"]["policyHash"] == _v2["policyHash"] and "all" in _v2["cohorts"] and set(_v2["cohorts"]) <= {"all", "warm", "shoulder", "cold"} and len(_v2["masterMd5"]) == 32, str(sorted(_v2["cohorts"])))
    _bad_rec, _bad_sup, _bad_eff, _ncell = [], [], [], 0
    for _c, _cb in _v2["cohorts"].items():
        for _vn, _rr in _cb["reconciliation"].items():
            if _rr["nSoc"] != 0 or _rr["nAll"] != 0 or _rr["keKwh"] > 1e-9 or _rr["chargeKwh"] > 1e-9 or _rr["keAll"] > 1e-9:
                _bad_rec.append((_c, _vn, _rr))
        for _vn, _bysel in _cb["views"].items():
            for _sel, _cells in _bysel.items():
                for _lab, _cell in _cells.items():
                    _ncell += 1
                    _n, _st = _cell["n"], _cell["status"]
                    if _st == "supported" and not (_n >= _v2["support"]["minStrictIntervals"] and _cell["drives"] >= _v2["support"]["minDrives"] and _cell["days"] >= _v2["support"]["minDays"]):
                        _bad_sup.append((_c, _vn, _sel, _lab, _n, _cell["drives"], _cell["days"]))
                    if _st == "empty" and ("eff" in _cell or _n != 0 or _cell.get("nPlateau", 0) != 0):
                        _bad_sup.append((_c, _vn, _sel, _lab, "empty with content"))
                    if _st in ("thin", "supported") and (_cell.get("keKwh", 0) <= 0 and _cell.get("eff") is not None):
                        _bad_eff.append((_c, _vn, _sel, _lab))
    ok("M441 reconciliation is exact in every cohort (SOC bands + below 40 + missing = SOC-free baseline; all-SOC = band sum)", not _bad_rec, str(_bad_rec[:3]))
    ok("M441 the support rule (>= %d strict-drop intervals, >= %d drives, >= %d days) holds for every 'supported' cell and an 'empty' cell carries no estimate (%d cells)" % (
        _v2["support"]["minStrictIntervals"], _v2["support"]["minDrives"], _v2["support"]["minDays"], _ncell), not _bad_sup and not _bad_eff, str((_bad_sup + _bad_eff)[:3]))
    def _study_carried(k):
        """M466 (Director option B, analyses/M463_regen_lock_addendum.md): a run-once study block keeps its OWN provenance master; it is accepted with a different master only when its artifact stamp says carriedForward with a recorded basis."""
        st_ = A["_artifactStamps"].get(k) or {}
        return bool(st_.get("carriedForward")) and st_.get("basisNDrives") is not None
    def _m475_carried_pair(study):
        """M475 (Director ruling): the live blocks use extractor regen-v2.3 (exact piecewise integration) while the run-once study was produced with the slice quadrature (extractor regen-v2.1, numerically identical to regen-v2.2); accepted only for a CARRIED study, against a base block that names regen-v2.3 and carries the disclosure of the quadrature change."""
        return (study.get("extractorVersion") in ("regen-v2.1", "regen-v2.2") and _v2.get("extractorVersion") == "regen-v2.3" and _study_carried("regenCaptureV2Study")
                and any(str(d_).startswith("integration (M475, extractor regen-v2.3)") for d_ in _v2.get("disclosures", [])))
    ok("M441 the study block (if present) names the same master and extractor as the base block and carries its stamp", "regenCaptureV2Study" not in A or ((A["regenCaptureV2Study"]["masterMd5"] == _v2["masterMd5"] or _study_carried("regenCaptureV2Study")) and (A["regenCaptureV2Study"]["policyHash"] == _v2["policyHash"] or _m475_carried_pair(A["regenCaptureV2Study"]))
       and "regenCaptureV2Study" in A["_artifactStamps"]))
# M442 (analyses/M442_spec.md Rev 1.2): harmonized levels, resolution bracket, gates and adjacent-bin contrasts. Payload invariants: both blocks present with stamps and the same master, the gates recorded as computed, every contrast label is
# derived from its four checks (resolved only if all hold), every bracket b is non-negative, and the harmonized levels obey the same support rule as the v2 cells
_h2 = A.get("regenCaptureV2H")
if _h2:
    _hs = A.get("regenCaptureV2HStudy") or {}
    ok("M442 regenCaptureV2H and regenCaptureV2HStudy present with their artifact stamps and the same master and spec", "regenCaptureV2H" in A["_artifactStamps"] and "regenCaptureV2HStudy" in A["_artifactStamps"]
       and (_hs.get("masterMd5") == _h2["masterMd5"] or _study_carried("regenCaptureV2HStudy")) and _hs.get("specSha256") == _h2["specSha256"] and _h2["primary"] == "interp3" and "all" in _h2["cohorts"], str(sorted(_hs)[:6]))
    _bc = []
    for _kind, _rows in (_hs.get("contrasts") or {}).items():
        for _r in _rows:
            if (_r["label"] == "resolved") != all(_r["checks"].values()):
                _bc.append((_kind, _r["a"], _r["b"]))
            if _r["label"] not in ("resolved", "not resolved at this resolution"):
                _bc.append((_kind, _r["a"], _r["b"], "label"))
    ok("M442 every adjacent-bin contrast is labelled resolved exactly when all four checks hold (%d contrasts)" % sum(len(v) for v in (_hs.get("contrasts") or {}).values()), not _bc, str(_bc[:3]))
    _bb = [(k, l) for k, d in ((_hs.get("bracket") or {}).get("b") or {}).items() for l, x in d.items() if not l.startswith("_") and (x is None or x < 0)]
    ok("M442 every resolution bracket b is a non-negative number", not _bb, str(_bb[:3]))
    ok("M442 gates G1-G3 are recorded with a pass flag and the verdict names stage ME", all(k in _hs and "pass" in _hs[k] for k in ("G1", "G2", "G3")) and "stageME" in (_hs.get("verdict") or {}))
    _bad = []
    for _c, _cb in _h2["cohorts"].items():
        for _vn, _bysel in _cb["views"].items():
            for _sel, _cells in _bysel.items():
                for _lab, _cell in _cells.items():
                    if _cell["status"] == "supported" and not (_cell["n"] >= 200 and _cell["drives"] >= 10 and _cell["days"] >= 5):
                        _bad.append((_c, _vn, _sel, _lab))
    ok("M442 the support rule holds for every supported harmonized cell", not _bad, str(_bad[:3]))
# M444 (analyses/M444_spec.md Rev 2): SOC-standardized bars. Payload invariants: stamp and master, one reference weight vector summing to 1, every bar sits on the common-support bands with a coverage at the declared minimum, the standardized value lies inside the range of the
# retained joint-cell values (a weighted mean), unavailable views carry a reason, and the study block (if present) names the same spec
_sd = A.get("regenSocStandardized")
if _sd:
    _w = _sd["reference"]["weights"]
    ok("M444 regenSocStandardized present with its artifact stamp; ONE reference weight vector (sums to 1)", "regenSocStandardized" in A["_artifactStamps"] and abs(sum(_w.values()) - 1.0) < 1e-3 and len(_sd["masterMd5"]) == 32, str(round(sum(_w.values()), 5)))
    _bad = []
    for _c, _cb in _sd["cohorts"].items():
        for _vn in ("temperature", "speed"):
            _v = _cb[_vn]
            if _v["availability"]["available"]:
                if _v["availability"]["coverage"] < 0.8 - 1e-9 or not _v["commonSupportBands"] or len(_v["bars"]) < 2:
                    _bad.append((_c, _vn, "coverage or bars"))
                for _lab, _bar in _v["bars"].items():
                    if _bar["standardized"] is None or _bar["standardized"] < 0 or _bar["standardized"] > 200:
                        _bad.append((_c, _vn, _lab, "range"))
            elif not _v.get("reason"):
                _bad.append((_c, _vn, "unavailable without a reason"))
    ok("M444 every available view has coverage >= 0.80, >= 2 bars and at least one common-support band; every unavailable view states its reason", not _bad, str(_bad[:3]))
    ok("M444 the study block (if present) names the same spec and master and carries its stamp", "regenSocStandardizedStudy" not in A or (A["regenSocStandardizedStudy"]["specSha256"] == _sd["specSha256"] and (A["regenSocStandardizedStudy"]["masterMd5"] == _sd["masterMd5"] or _study_carried("regenSocStandardizedStudy"))
       and "regenSocStandardizedStudy" in A["_artifactStamps"]))
# M446 (analyses/M446_spec.md Rev 1.1): cadence-stratified native display layer. Payload invariants: stamp and master, ONE reference weight vector (sums to 1), only the strata fast / slow, every supported cell meets the support floors, a cell with a value
# carries a status other than empty, the standardized bars of an available view lie on a coverage >= 0.80, the resolution bracket is never negative, the build gates passed
_dv = A.get("regenDisplayV2")
if _dv:
    _w2 = _dv["referenceMix"]["weights"]
    ok("M446 regenDisplayV2 present with its artifact stamp; ONE reference weight vector (sums to 1); the build gates passed", "regenDisplayV2" in A["_artifactStamps"] and abs(sum(_w2.values()) - 1.0) < 1e-3 and len(_dv["masterMd5"]) == 32 and _dv["gates"]["pass"] is True, str(round(sum(_w2.values()), 5)))
    _bad = []
    for _c, _cb in _dv["cohorts"].items():
        if set(_cb["strata"]) - {"fast", "slow"}:
            _bad.append((_c, "stratum names"))
        for _p, _sb in _cb["strata"].items():
            for _vn, _vb in (_sb.get("views") or {}).items():
                for _sel, _sv in _vb["bySoc"].items():
                    for _lab, _cell in _sv["rows"].items():
                        if _cell["status"] == "supported" and not (_cell["n"] >= 200 and _cell["drives"] >= 10 and _cell["days"] >= 5):
                            _bad.append((_c, _p, _vn, _sel, _lab, "support"))
                        if _cell.get("eff") is not None and _cell["status"] == "empty":
                            _bad.append((_c, _p, _vn, _sel, _lab, "empty with a value"))
                        if _cell.get("bNat") is not None and _cell["bNat"] < 0:
                            _bad.append((_c, _p, _vn, _sel, _lab, "negative bracket"))
            for _vn, _sd2 in (_sb.get("standardized") or {}).items():
                if _sd2["availability"]["available"] and (_sd2["availability"]["coverage"] < 0.8 - 1e-9 or len(_sd2["bars"]) < 2):
                    _bad.append((_c, _p, _vn, "coverage or bars"))
                if not _sd2["availability"]["available"] and not _sd2.get("reason"):
                    _bad.append((_c, _p, _vn, "unavailable without a reason"))
    ok("M446 strata are fast / slow only; every supported cell meets the support floors; no empty cell carries a value; no negative resolution bracket; every available standardized view has coverage >= 0.80 and >= 2 bars, every unavailable one a reason", not _bad, str(_bad[:3]))
# M458 (analyses/M458_spec.md Rev 1.1): Car-OFF standby interval. The interval is the whole-cluster (arrival-day) bootstrap, the i.i.d. interval is a reference field, the sensitivities and the disagreement flag are present, the point fields are unchanged in kind
_cs = A.get("carOffStandby")
if _cs and "ciMethod" in _cs:
    ok("M458 carOffStandby: day-clustered interval with its method, cluster counts, reference i.i.d. interval, sensitivities and disagreement flag present", _cs["ciMethod"].startswith("whole-cluster percentile bootstrap") and _cs["nClusters"] >= 20 and len(_cs["ci95WattsIid"]) == 2
       and set(_cs["sensitivities"]) >= {"departureDay", "isoWeek", "leaveOneArrivalDay"} and "flag" in _cs["methodDisagreement"], str(_cs.get("nClusters")))
    ok("M458 carOffStandby: the watts interval contains the point estimate, the slope interval contains the slope, the capacity assumption is stated", _cs["ci95_watts"][0] <= _cs["watts"] <= _cs["ci95_watts"][1] and _cs["ci95_slope_pp_per_h"][0] <= _cs["slope_pp_per_h"] <= _cs["ci95_slope_pp_per_h"][1] and "verified: false" in _cs["capacityAssumption"],
       str(_cs["ci95_watts"]))
# M460 (analyses/M460_spec.md Rev 1.1): zero-logged-fuel versus RPM-defined engine-off share, additive under evTraction. The G1 parity passed, the four states and the unknown-fuel distance reconcile to the P_F distance, the released share is untouched, the label states the logged / app-calculated channel
_zf = (A.get("evTraction") or {}).get("zeroFuelVariant")
if _zf:
    ok("M460 zeroFuelVariant: stamp re-issued, G1 parity passed, spec and master named, population described, label states the logged / app-calculated channel and no physical claim", "evTraction" in A["_artifactStamps"] and _zf["G1"]["pass"] is True and len(_zf["masterMd5"]) == 32 and _zf["population"]["PF_nDrives"] > 0
       and ("app-calculated" in _zf["label"]) and ("no physical claim" in _zf["label"]), str(_zf["G1"]))
    _zf_txt = " ".join([_zf["label"], _zf["reading"], " ".join(_zf["limits"]), str(_zf.get("readingRule", "")), str(_zf.get("pollStrataNote", ""))]).lower()
    ok("M460 the zeroFuelVariant text makes no fuel-cut / injection claim and carries the weak-identification qualifier", ("fuel cut" not in _zf_txt) and ("injection off" not in _zf_txt) and _zf["constructValidity"].get("weaklyIdentified") in (True, False) and "note" in _zf["constructValidity"])
    if _zf["status"] == "computed":
        _d = _zf["decomposition"]; _p = _zf["primary"]
        ok("M460 the four states and the unknown-fuel distance sum to the P_F distance (within 1 km) and diff = motored - inconsistent", abs(_d["A_engineOffNoFuelKm"] + _d["B_engineOnNoFuelKm"] + _d["C_engineOffFuelLoggedKm"] + _d["D_fuelledKm"] + (_p["unknownFuelDistance"]["pct"] / 100.0) * _p["sumDistanceKm"] - _p["sumDistanceKm"]) < 1.0
           + 0.05 * _p["sumDistanceKm"] and abs(_p["diff"]["pct"] - (_p["motored"]["pct"] - _p["inconsistent"]["pct"])) < 0.01, str(_p["diff"]))
        ok("M460 the released engine-off share is unchanged next to the new block (evPctDistance is still the carried master-derived figure)", abs(A["evTraction"]["evPctDistance"] - 100.0 * A["evTraction"]["evKm"] / A["evTraction"]["kmValid"]) < 0.06)
# M418 (analyses/M418_spec.md Rev 1, Director ruling analyses/M418_director_ruling_2026-10-12.md): thermal support ledger; additive and reporting-only; every accepted count reconciles with the published estimator n, every
# candidate sits in exactly one bucket, and the support lines of the thermal sections render the counts of the selected cohort
_tl = A.get("thermalSupportLedger")
_cold_open = A["cohortMeta"]["cold"]["inferenceAvailable"] is True       # M426: Cold opens once it meets the minimum support; the wording / ledger expectations follow the payload
ok("M418 thermalSupportLedger present with its artifact stamp and no estimator keys", bool(_tl) and "thermalSupportLedger" in A["_artifactStamps"] and set(_tl["byCohort"]) == ({"warm", "shoulder", "cold"} if _cold_open else {"warm", "shoulder"}) and _tl["coldCohort"]["inferenceAvailable"] is _cold_open)
if _tl:
    _rc = _tl["reconciliation"]
    ok("M418 every accepted count equals the published estimator n (all, warm, shoulder) and every candidate is in exactly one bucket (%d checks)" % len(_rc["checks"]),
       _rc["allEqual"] and len(_rc["checks"]) >= 70 and all(v["equal"] is not False for v in _rc["checks"].values()) and sum(1 for k in _rc["checks"] if "partition." in k) == 4 * (1 + len(_tl["byCohort"])),
       str({k: v for k, v in _rc["checks"].items() if v["equal"] is False}))        # M426: equal None = a cohort without a published estimator block (stated in the check), not a mismatch
    _deg = "°"
    for _mode in ("all", "warm", "shoulder"):
        _E = _tl["estimators"] if _mode == "all" else _tl["byCohort"][_mode]
        _W, _H, _Cu, _F = _E["warmupLag"], _E["hvcEngine80C"], _E["warmupCurve"], _E["fuelPenalty"]
        _tl_lag = T.get("distribution__" + _mode, ""); _tl_cur = T.get("charts__" + _mode, ""); _tl_fuel = T.get("fuel__" + _mode, "")
        ok("A2 REQUIRED M418 %s: warm-up lag support line renders the cold-start, day, exclusion and per-threshold reached / censored counts of the cohort" % _mode,
           ("%d cold starts on %d days" % (_W["coldStarts"], _W["coldStartDays"])) in _tl_lag and ("of %d candidate drives" % _W["candidates"]) in _tl_lag
           and all(("Coolant %s %sC: %d of %d cold starts reached it; %d right-censored" % (t, _deg, _W["coolant"][t]["reached"], _W["coldStarts"], _W["coolant"][t]["censored"])) in _tl_lag for t in ("60", "70", "80"))
           and all(("Oil %s %sC: %d of %d cold starts with an oil channel reached it" % (t, _deg, _W["oil"][t]["reached"], _W["nWithOil"])) in _tl_lag for t in ("60", "70", "80"))
           and _tl_lag.count("Median of reachers only") >= 6
           and _tl_lag.count("cohort median not identifiable without an assumption on censoring") == sum(1 for t in ("60", "70", "80") if _W["coldStarts"] and _W["coolant"][t]["reached"] / _W["coldStarts"] < 0.5)
           + sum(1 for _fl in _tl["timeToThreshold"]["cohorts"][_mode].values() for _c in _fl.values() if not _c["median"]["shown"]))   # M435 (C8): the same sentence is the R5 sentence of the Kaplan-Meier tables
        ok("A2 REQUIRED M418 %s: the censored sentence says the observation ended before the threshold; risk-set rows are called counts; no survival wording" % _mode,
           "observation ended before the threshold" in _tl_lag and "Risk-set rows are counts, not a time-to-event estimate" in _tl_lag and "key-off" in _tl_lag and not re.search(r"survival|Kaplan|failed to warm up", "".join(_x[_x.find("Support (ledger counts"):_x.find("Single vehicle, one driver", _x.find("Support (ledger counts"))] for _x in (_tl_lag, _tl_cur, _tl_fuel)))
           and all(("Single vehicle, one driver" in _x[_x.find("Support (ledger counts"):]) for _x in (_tl_lag, _tl_cur, _tl_fuel) if "Support (ledger counts" in _x))        # M625: fail closed: the end anchor of the slice must exist after its start
        ok("A2 REQUIRED M418 %s: hvcEngine80C support names the class, counts, days, warm restarts and cold-start split; the curve states its own warm-start rule" % _mode,
           all(("%s: %d of %d drives reached 80 %sC" % (k.replace("_", " ").capitalize(), a["reached"], a["n"], _deg)) in _tl_cur and (" on %d days" % a["nDays"]) in _tl_cur
               and ("cold starts: %d reached, %d did not reach it within the drive" % (a["coldStartAndReached"], a["coldStartNotReached"])) in _tl_cur for k, a in _H["accepted"].items() if a["n"] > 0)
           and ("Warm-up curve drives per class: urban %d, mixed %d, mixed highway %d, highway %d" % tuple(_Cu["accepted"][k] for k in ("urban", "mixed", "mixed_highway", "highway"))) in _tl_cur
           and "warm-start rule of this curve" in _tl_cur)
        ok("A2 REQUIRED M418 %s: fuel support line renders the candidate, accepted, day and every exclusion count (they sum to the candidates), states the selection on the outcome and the logged/app-calculated basis" % _mode,
           _F["candidates"] == sum(e["n"] for e in _F["excluded"]) + _F["accepted"]
           and ("Fuel-accumulator subset: %d candidates; %d cold starts in the fuel comparison on %d days" % (_F["candidates"], _F["accepted"], _F["acceptedDays"])) in _tl_fuel
           and all((str(e["n"]) + " ") in _tl_fuel for e in _F["excluded"]) and "selection on the outcome" in _tl_fuel and "logged/app-calculated" in _tl_fuel)
    ok("A2 REQUIRED M418 no support line in the compare-mode dumps (the lines follow the cohort selector)", all("Support (ledger counts" not in v for k, v in T.items() if k.endswith("__compare")))
# M415 (analyses/M413_spec.md Rev 1-3): exposure basis flip (capacity commit 2). Independent recomputation from the Ah sidecar and the legacy master columns; tags, labels and rendered notes.
import pandas as _pd415
_xb = A.get("exposureBasis")
ok("M415 exposureBasis present with its artifact stamp, basis rated5Ah and the Director's required labels", bool(_xb) and _xb.get("basis") == "rated5Ah" and "exposureBasis" in A["_artifactStamps"]
   and all(k in _xb["labels"] for k in ("rated", "legacy", "scalesInversely", "thresholdScenario", "crate", "ledger"))
   and _xb["labels"]["rated"].startswith("rated capacity 5 Ah (Nissan Article-10), documentary") and "verified:false" in _xb["labels"]["legacy"])
if _xb:
    _sc415r0 = _pd415.read_csv("ah_throughput.csv")   # the released-rule sidecar: cycleBySpeed (a 1 Hz-grid accumulator) depends on neither rule
    _sc415 = _sc415r0
    _dm415 = _pd415.read_csv("drive_master.csv", low_memory=False)
    if (A.get("throughputRule") or {}).get("rule") == "c1":   # M999 (M951): the gate follows the integration rule the payload declares, recomputed from the c1 sidecar
        _sc415 = _pd415.read_csv("throughput_c1.csv", encoding="utf-8")
        for _c415 in ("gross_discharge_kwh", "gross_charge_kwh", "gross_throughput_kwh", "gtc", "fce"):
            _dm415[_c415] = _dm415[_c415].where(_dm415[_c415].isna(), _dm415["file"].map(_sc415.set_index("file")[_c415]))
    _thr, _dis = float(_sc415["ah_throughput"].sum()), float(_sc415["ah_discharge"].sum())
    ok("M415 headline GTC / FCE / standard EFC equal the independent recomputation from the Ah sidecar / 5.0 (meta, metricConvention)",
       abs(A["meta"]["gtcSum"] - _thr / 5.0) < 0.1 and abs(A["meta"]["fceSum"] - _thr / 10.0) < 0.1 and abs(A["metricConvention"]["gtc"] - _thr / 5.0) < 0.1 and abs(A["metricConvention"]["efcStandard"] - _dis / 5.0) < 0.1
       and A["metricConvention"].get("exposureBasis") == "rated5Ah")
    ok("M415 legacy disclosure values equal the legacy master columns and the factor line is their ratio",
       abs(_xb["legacy"]["meta"]["gtcSum"] - float(_dm415["gtc"].sum())) < 0.1 and abs(_xb["legacy"]["meta"]["fceSum"] - float(_dm415["fce"].sum())) < 0.1
       and abs(_xb["factor"]["aggregateRatedOverLegacy"] - A["meta"]["gtcSum"] / _xb["legacy"]["meta"]["gtcSum"]) < 5e-4)
    _tags = _xb["tags"]
    ok("M415/M1007 per-block tags: switched and turnover scenario blocks rated5Ah; dailyFingerprints, energy Monte Carlo and crossVehicle legacy2p1kWh",
       all(_tags[k]["basis"] == "rated5Ah" for k in ("cycleByType", "cycleCumulative", "cycleBySpeed", "metricConvention", "cRatePoints", "cRateAxes", "ledgerCrossCheck", "meta.gtcSum", "cycleLife", "fadeModes", "seasonalLife", "officialDisclosureCorrelation", "observedMix", "kLadderScenarios"))
       and all(_tags[k]["basis"] == "legacy2p1kWh" for k in ("dailyFingerprints", "energyUncertaintyMC", "crossVehicle")))
    ok("M415 C-rate: constant divisor 5 A (cPerA median 0.2) and every plotted C equals |A| / 5 within rounding",
       A["cRateAxes"]["cPerA"]["median"] == 0.2 and all(abs(r[1] - abs(r[3]) / 5.0) <= 0.06 for r in A["cRatePointsAK"] if r[3] is not None))
    ok("M1007 turnover scenario blocks are on the rated basis (observed intensity nearer the rated than the legacy recomputation); the 20,000-GTC figure is unchanged and verified:false",
       A["fadeModes"]["capacity"]["thresholdGtc"] == 20000 and A["constantProvenance"]["SCENARIO_THRESHOLD_GTC"].get("verified") is False
       and abs(A["cycleLife"]["scenarioThresholdGtc"] - 20000) < 1e-9
        and abs(A["observedMix"]["observedGtcPerKm"] - float(_sc415["ah_throughput"].sum()) / 5.0 / float(_dm415["distance_km"].sum()))
            < abs(A["observedMix"]["observedGtcPerKm"] - float(_dm415.loc[_dm415["ens_outlier_v2"].astype("object") == False, "gtc"].sum()) / float(_dm415.loc[_dm415["ens_outlier_v2"].astype("object") == False, "distance_km"].sum())))  # noqa: E712
    _pm = _dm415.merge(_sc415[["file", "ah_throughput"]], on="file", how="left")
    _pm = _pm[~_pm["ens_outlier_v2"].astype(str).str.strip().str.lower().eq("true")]
    _pm = _pm.assign(_c=_pm["drive_type"].map({"urban": "city", "mixed": "mixed", "mixed_highway": "highway", "highway": "highway"})).dropna(subset=["_c"])
    _pp = _pm.dropna(subset=["ah_throughput"])
    _exp = sum((_pp[_pp["_c"] == c]["ah_throughput"].sum() / 5.0 / _pp[_pp["_c"] == c]["distance_km"].sum()) * (_pm[_pm["_c"] == c]["distance_km"].sum() / _pm["distance_km"].sum()) for c in ("city", "mixed", "highway"))
    _olm = next(p for p in A["cycleLife"]["projections"] if p.get("label") == "Observed logged mix")
    ok("M1009 observed turnover per km pairs turnover and distance (drives without a turnover value left out of both), and the three observed-mix figures agree",
       abs(A["observedMix"]["observedGtcPerKm"] - _exp) < 5e-5 and abs(_olm["gtcPerKm"] - _exp) < 5e-5
       and abs(A["seasonalLife"]["observedConstant"]["warmFloorGtcPerKm"] - _exp) < 5e-5
       and A["turnoverPairing"]["unpaired"]["nDrives"] == int(_pm["ah_throughput"].isna().sum()))
    _ti = A["turnoverIntensityCI"]
    ok("M1012 turnover-per-km intervals: points equal the published observedMix figures and the sidecar recomputation, every point lies inside its interval, discarded draws within 1 %",
       _ti["observed"]["point"] == A["observedMix"]["observedGtcPerKm"] and abs(_ti["observed"]["point"] - _exp) < 5e-5
       and _ti["selected"]["point"] == A["observedMix"]["selectedGtcPerKm"] and _ti["inflationPct"]["point"] == A["observedMix"]["intensityInflationPct"]
       and all(_ti[k]["lo"] <= _ti[k]["point"] <= _ti[k]["hi"] and _ti[k]["pointInside"] for k in ("city", "mixed", "highway", "observed", "selected", "inflationPct") if _ti[k]["supported"])
       and max(_ti["discarded"], _ti["discardedWeek"]) <= 0.01 * _ti["nb"]
       and abs(_ti["selected"]["point"] - sum((__import__("capacity_ref").ah_to_turnover(_pp[_pp["_c"] == c]["ah_throughput"].sum()) / _pp[_pp["_c"] == c]["distance_km"].sum()) * w for c, w in (("city", .4), ("mixed", .1), ("highway", .5)))) < 5e-5
       and abs(_ti["inflationPct"]["point"] - (_ti["selected"]["point"] / _ti["observed"]["point"] - 1) * 100) < 0.15)
    _charts415 = {k: t for k, t in T.items() if k.startswith("charts__") and not k.endswith("__compare")}
    ok("A2 REQUIRED M415 Charts dumps (All / Warm / Shoulder): the exposure-basis note with the rated label, the factor line, the legacy values and the threshold-scenario label",
       len(_charts415) >= 3 and all(("Exposure basis (M415)" in t and _xb["labels"]["rated"] in t and _xb["factor"]["line"] in t and _xb["labels"]["thresholdScenario"] in t
                                     and ("%.1f GTC, %.1f FCE" % (_xb["legacy"]["meta"]["gtcSum"], _xb["legacy"]["meta"]["fceSum"])) in t) for t in _charts415.values()))
    ok("A2 REQUIRED M415 session-ledger section header carries the legacy-basis tag (Methods dumps)", all(_xb["labels"]["ledger"] in t for k, t in T.items() if k.startswith("methods__") and not k.endswith("__compare")))
    ok("A2 REQUIRED M415 C-rate map shows the rated C-rate label and no assumed-capacity wording is paired with the rated values (Charts All dump)",
       _xb["labels"]["crate"] in T.get("charts__all", "") and "C-rate scales with the unverified CAP_KWH" not in T.get("charts__all", ""))
    ok("M415 cycleBySpeed Ah accumulator is consistent with the kWh accumulator (same 1 Hz-grid definition: the zone Ah / sidecar Ah ratio equals the zone kWh / sidecar kWh ratio within 0.5 %)",
       abs((sum(d["ah"] for d in A["cycleBySpeed"]) / float(_sc415r0["ah_throughput"].sum())) / (sum(d["kwh"] for d in A["cycleBySpeed"]) / float((_sc415r0["kwh_discharge"] + _sc415r0["kwh_charge"].abs()).sum())) - 1) < 0.005)
    ok("A2 REQUIRED M415 ledgerCrossCheck text is generated (sign and size of rainflow vs FCE follow the leaves; not a finding about the pack)",
       ("%.1f%% %s coulometric FCE" % (abs(A["ledgerCrossCheck"]["matchedAll"]["excessPct"]), "above" if A["ledgerCrossCheck"]["matchedAll"]["excessPct"] > 0 else "below")) in A["ledgerCrossCheck"]["note"]
       and "not a finding about the pack" in A["ledgerCrossCheck"]["note"])
# M399 (audits 2026-10-11, analyses/M399_wording_spec.md): fact-aware text checks (each fails on the pre-fix state)
import re as _re399
_pr399 = A["provenanceSensitivity"]["raw"]
ok("M399 REQUIRED raw footer states the canonical files matching raw_manifest.json from provenanceSensitivity.raw (N09)",
   f"{_pr399['nCanonical'] - _pr399['nCanonicalHashFailing']} of {_pr399['nCanonical']} canonical files in raw/ match their recorded sha256" in _all_dom)
_med399 = A["eligibility"]["dataCoverage"]["currentPid"]["updateIntervalS"]["median"]
ok("M399 REQUIRED logged-cadence statements give the update interval in seconds from eligibility.dataCoverage, Hz second (D3)",
   f"median update interval {_med399:.2f} s" in _all_dom, f"{_med399:.2f}")
_cp399 = A["constantProvenance"]["CAP_KWH"]
ok("M399 REQUIRED CAP_KWH provenance: Nissan Australia qualification, FWD applicability unverified, inverse scaling (F16)",
   "Nissan Australia publishes 2.1 kWh" in _cp399["note"] and "scales inversely" in _cp399["note"] and "front-wheel-drive" in _cp399["source"])
ok("M399 JSX has no numeric fallback for the capacity constant (silent 2.1)",
   not _re399.search(r"CAP_KWH\?\.value\s*\?\?\s*[0-9.]+|cap\.value\s*\?\?\s*[0-9.]+", open(P("xtrail_summary.jsx"), encoding="utf-8").read()))
_sc399 = json.load(open(P("energy_uncertainty_mc.json"), encoding="utf-8"))
ok("M399 standalone MC sidecar equals the live payload (F25)",
   _sc399["grossThroughputMC"]["nominalReleasedThroughputKwh"] == A["energyUncertaintyMC"]["grossThroughputMC"]["nominalReleasedThroughputKwh"]
   and _sc399["capacityNote"] == A["energyUncertaintyMC"]["capacityNote"])
# W2a (M327): Cold is shown as OBSERVED counts from the payload (cohortMeta.cold.nObserved + cold rows of ambientTable), the selector says Thermal cohort
_cm = (A.get("cohortMeta") or {}).get("cold") or {}
_crow = [r for r in (A.get("ambientTable") or {}).get("rows", []) if r.get("c") == "cold"]
_cd = sorted({r["d"] for r in _crow})
_cn = _cm.get("nObserved", len(_crow))
# M804: when the Cold class meets the count rule (inferenceAvailable) the note is "N observed drives on D days (from to to); exploratory (M608)" (no date list); below the rule it keeps the M327 wording with the date list
if _cm.get("inferenceAvailable"):
    _cexp = f"Cold: {_cm.get('observed', _cn)} observed {'drive' if _cm.get('observed', _cn) == 1 else 'drives'} on {_cm.get('nDaysObserved')} {'day' if _cm.get('nDaysObserved') == 1 else 'days'} ({_cm.get('dateFrom')} to {_cm.get('dateTo')}); exploratory (M608)"
else:
    _cexp = f"Cold: {_cn} observed {'drive' if _cn == 1 else 'drives'} on {len(_cd)} {'date' if len(_cd) == 1 else 'dates'} ({', '.join(_cd)}), below the minimum support"
ok("A2 REQUIRED Cold observed count and date shown from the payload", any(_cexp in t for t in T.values()), _cexp)
# W3a (M328): precision wording bound to the payload value; the cell-spread conclusion says 'not resolved'
def _jsn(x):
    """M827: number as the dashboard (JavaScript) prints it: a whole float has no trailing .0 (13.0 -> 13), so prose bound to a payload value is compared in that form."""
    return str(int(x)) if isinstance(x, float) and x == x and x not in (float("inf"), float("-inf")) and x == int(x) else str(x)

_mde = A.get("powerFade", {}).get("mdeRisePctPerYr")
ok("A2 REQUIRED power-fade precision stated as a CI half-width with the payload value",
   any(f"95% CI half-width ±{_jsn(_mde)}%/yr" in t for t in T.values()), str(_mde))
_cs95 = (A.get("powerFade") or {}).get("cadenceSensitivity") or {}
ok("A2 REQUIRED M395 powerFade cadence statement rendered from the payload (partial density adjustment, specification range, every interval spans zero, no fade rate claimed)",
   _cs95.get("status") == "ok" and any(f"across {_cs95['nSpecs']} cadence-handling specifications the slope ranges from {_cs95['slopeMin']} to {_cs95['slopeMax']} m\u03A9/month" in t and "no fade rate is claimed" in t for t in T.values()),
   str(_cs95.get("statement")))
ok("A2 REQUIRED health conclusion follows the released interval (M427: 'Cell-spread trend not resolved' only when it includes zero)", any(("Cell-spread trend not resolved" if _cs_m427[0] <= 0 <= _cs_m427[1] else "Positive conditional cell-spread slope") in t for t in T.values()))
# W4a (M329)
ok("A2 REQUIRED depth-squared weighted cycle sum wording present", any("depth-squared weighted cycle sum" in t for t in T.values()))
ok("A2 REQUIRED regen-by-temperature Compare title says pack-temperature bin", any("pack-temperature bin" in t for t in T.values()))
ok("A2 REQUIRED direction-reversals label present (M363: 'Pack-current direction reversals', not an engine-start count)", any("Pack-current direction reversals" in t for t in T.values()))
# M351 (p22.12 / p23.16 / F31.r1)
_ref473 = A["degradationTrends"]["cellSpread"]["clusterRobustOLS"].get("ciReference")      # M473: the label is bound to the payload reference (t(df=G-1)), never a typed 'normal (z)'
ok("A2 REQUIRED cell-spread interval basis stated (cluster-robust (CR1) %s interval, day clusters; bound to ciReference)" % _ref473, bool(_ref473) and any(("cluster-robust (CR1) %s interval" % _ref473) in t and "day clusters" in t for t in T.values()))
ok("A2 REQUIRED resistance-record simulation is an IID residual-model reference distribution, not a noise test, day dependence not modelled", any(all(x in t for x in ("IID residual-model reference distribution", "not a noise test", "Day dependence is not modelled")) for t in T.values()))
ok("A2 REQUIRED rounded-to-zero p-values shown as p<0.001 in the Risk table; p-values stated unadjusted for multiplicity", any("p<0.001" in t and "unadjusted for multiplicity" in t for t in T.values()))
# M352 (F13.3 / p21.5 / p21.6)
ok("A2 REQUIRED ambient basis stated: labelled vehicle_sensor (driver-recorded, uncalibrated), substituted count, mean of start and end readings, equal intervals, reading times not recorded", any(all(x in t for x in ("labelled vehicle_sensor", "driver-recorded", "uncalibrated", "are substituted", "mean of the start and end readings", "equal intervals", "reading times are not recorded")) for t in T.values()))
ok("A2 REQUIRED ambient basis table with per-cohort counts rendered", any("Ambient basis by cohort" in t and "Trapezoidal mean" in t for t in T.values()))
# M353 (F18.r1 / p15.4)
ok("A2 REQUIRED registry offset row: one corpus-wide constant, two-pass, not applied to gross throughput, GTC or FCE, class label 'Derived, corpus constant'", any(all(x in t for x in ("one corpus-wide constant", "two-pass", "not applied to gross throughput, GTC or FCE", "Derived, corpus constant")) for t in T.values()))
# M354 (F08.r1 / p25.2)
_cmo = json.load(open("summary_arrays.json", encoding="utf-8"))["cohortMeta"]
_obs_line = "Observed {a} = Warm {w} + Shoulder {s} + Cold {c}".format(a=_cmo["all"]["observed"], w=_cmo["warm"]["observed"], s=_cmo["shoulder"]["observed"], c=_cmo["cold"]["observed"])
ok("A2 REQUIRED observed-sum line from cohortMeta (" + _obs_line + ") and Cold shown as observed only while below the support, as an analysed cohort once above it", any(LG.norm(_obs_line) in LG.norm(t) and (("analysed as cohorts: Warm, Shoulder, Cold" in t) if _cmo["cold"]["inferenceAvailable"] else ("observed only" in t)) for t in T.values()))
ok("A2 REQUIRED cohort counts conserve: observed(warm+shoulder+cold) == observed(all); inferenceAvailable == (eligibleForCohortView >= min)", _cmo["warm"]["observed"] + _cmo["shoulder"]["observed"] + _cmo["cold"]["observed"] == _cmo["all"]["observed"] and all(_cmo[k]["inferenceAvailable"] == (_cmo[k]["eligibleForCohortView"] >= 10) for k in ("warm", "shoulder", "cold")))
ok("A2 REQUIRED identifiability box 'What the data cannot identify' with six limits and the payload Cold count", any("What the data cannot identify" in t and "uncalibrated vehicle reading" in t and "no second vehicle in the study" in t and "assumed BSFC prior" in t for t in T.values()))
# M357 (Crawl & Stop-Go callout)
ok("A2 REQUIRED Crawl & Stop-Go callout: per-cycle ratio wording, regen-probability sentence (lowest peak-speed tercile), RPM onsets, F03 label, in all / warm / shoulder", all(any(all(x in T.get("distribution__" + m, "") for x in ("per-cycle ratio approach regen / launch discharge", "lowest peak-speed tercile", "RPM onsets: RPM from", "start type not separated", "no regen-direction energy at all")) for _ in [0]) for m in ("all", "warm", "shoulder")))
# M366 (F03 re-anchoring: raw/ = sha256-verified originals)
_pv = json.load(open("summary_arrays.json", encoding="utf-8"))["provenanceSensitivity"]
_pr = _pv["raw"]
import csv as _csv5
_nrows5 = sum(1 for _ in _csv5.DictReader(open("drive_master.csv", encoding="utf-8")))
_ncan5 = sum(1 for x in json.load(open("raw_manifest.json", encoding="utf-8"))["files"] if x["role"] == "canonical")
# M377a: nCanonical is bound to the live corpus (drive_master rows == manifest canonical entries), not to the 489 of M366; the 333 re-exports were replaced at M366 (of 489 then)
ok("A2 REQUIRED M366 payload: all canonical copies in raw/ match the manifest sha256 and the 333 re-exports are recorded as replaced", _pr["nCanonicalHashFailing"] == 0 and _pr["formerReexportsReplaced"] == 333 and _pr["nCanonical"] == _nrows5 == _ncan5)
_m366 = "%d of %d canonical copies in raw/ match the manifest sha256; %d lower-precision re-exports were replaced by the sha256-verified originals (M366" % (_pr["nCanonical"] - _pr["nCanonicalHashFailing"], _pr["nCanonical"], _pr["formerReexportsReplaced"])
ok("A2 REQUIRED M366 Methodology provenance sentence bound to provenanceSensitivity.raw (" + _m366 + ")", _m366 in open("xtrail_summary.jsx", encoding="utf-8").read().replace("{r.nCanonical-r.nCanonicalHashFailing} of {r.nCanonical}", "%d of %d" % (_pr["nCanonical"] - _pr["nCanonicalHashFailing"], _pr["nCanonical"])).replace("{r.formerReexportsReplaced}", str(_pr["formerReexportsReplaced"])))
ok("A2 REQUIRED M366 basis label 'raw/ = sha256-verified originals (M366)' present in the rendered dashboard", any("raw/ = sha256-verified originals (M366)" in t for t in T.values()))
# M366 headline-gate disclosures (Director ruling Rev 2)
_f12 = json.load(open("summary_arrays.json", encoding="utf-8"))["fuelAnalytics"]["fuel12"]
_sh = _f12["m366Shift"]
_pct = lambda v: ("+" if v > 0 else "-" if v < 0 else "") + ("%.2f" % abs(v * 100)) + "%"
ok("A2 REQUIRED M366 FUEL-12 states plainly that it moved outside its previous 95% CI, with the previous and current estimates bound to the payload",
   any(all(x in t for x in ("FUEL-12 moved outside its previous 95% CI", _pct(_sh["previous"]["aggregate"]["est"]), _pct(_f12["aggregate"]["est"]), "not a paired test")) for k, t in T.items() if k.startswith("fuel__") and k.endswith("__all")))
ok("A2 REQUIRED M366 the five outside-CI estimates are all FUEL-12 and the disclosure counts are bound (headline gate)", _sh["nOutsidePreviousCi"] == 5 and len(_sh["outsidePaths"]) == 5 and all(p.startswith("/fuelAnalytics/fuel12/") for p in _sh["outsidePaths"]))
# M370 (P4): each carried-forward GTR block states its OWN basis (the M366 collective "former re-exports" sentence was accurate for gtrClosure only); bound to staleBlocks.perBlock
_sb = json.load(open("summary_arrays.json", encoding="utf-8"))["generatorTractionRecon"]["staleBlocks"]
_nprod = json.load(open("summary_arrays.json", encoding="utf-8"))["generatorTractionRecon"]["nProduction"]
for _m in ("all", "warm", "shoulder", "compare"):
    _t = T.get(f"fuel__{_m}", "").replace("  ", " ")
    ok(f"A2 REQUIRED M370 Fuel {_m} dump: Blocks line plus one basis sentence per block (milestone, n drives, n days or 'not recorded', current headline set, raw basis, status), bound to staleBlocks.perBlock",
       ("Blocks " + ", ".join(_sb["blocks"])) in _t and all(
           f"{p['block']}: basis {p['basisMilestone']}" in _t and f"{p['nDrives']} drives" in _t and (f"{p['nDays']} days" in _t if p["nDays"] is not None else "n days not recorded" in _t)
           and f"(current GTR headline set: {_nprod} drives); raw basis: {p['rawBasis']}; {p['status']}." in _t for p in _sb["perBlock"]), _m)
ok("A2 REQUIRED M370 crossval label states that it is not recomputable and not a validation of the current headline", any("Path A coefficients unpreserved; not recomputable; pre-M366 basis; not a validation of the current headline" in t for k, t in T.items() if k.startswith("fuel__")))
# M373 (P2): simultaneity / speedSplit / sensitivity refreshed on the originals; descriptive point values, no interval; wording bound to the payload; direction claims verified from the payload values
_G3 = json.load(open("summary_arrays.json", encoding="utf-8"))["generatorTractionRecon"]
_rb3 = {p["block"]: p for p in _G3.get("refreshedBlocks", [])}
_js = lambda x: (("%s" % x)[:-2] if isinstance(x, float) and float(x).is_integer() else "%s" % x)
ok("A2 REQUIRED M373 payload: three blocks refreshed (refreshedBlocks), staleBlocks keeps crossval (and gtrClosure only while it is disclosed as carried: scope.carriedAtIngestion; M377b), each refreshed block states the O basis and 'no interval'",
   sorted(_rb3) == ["sensitivity", "simultaneity", "speedSplit"] and _G3["staleBlocks"]["blocks"] in (["crossval"], ["crossval", "gtrClosure"]) and (_G3["staleBlocks"]["blocks"] == ["crossval"] or "carriedAtIngestion" in _G3["gtrClosure"]["scope"]) and all(p["rawBasis"] == "raw/ = sha256-verified originals (M366)" and "no interval" in p["status"] for p in _rb3.values()))
for _m in ("all", "warm", "shoulder", "compare"):
    _t3 = " ".join(" ".join(T.get(k, "") for k in T if k.endswith("__" + _m)).split())
    ok(f"A2 REQUIRED M373 {_m} dumps: one refreshed-block sentence per block (milestone, basis, n drives, n days, status) plus the attribution sentence",
       all(f"{p['block']}: refreshed {p['basisMilestone']} on {p['rawBasis']}, {p['nDrives']} drives, {p['nDays']} days; {p['status']}." in _t3 for p in _rb3.values()) and "Attribution: " + next(iter(_rb3.values()))["provenanceDelta"] + "." in _t3, _m)
_simu = {r["type"]: r for r in _G3["simultaneity"]}
_ss = {r["bin"]: r for r in _G3["speedSplit"]}
_all3 = " ".join(" ".join(T.values()).split())
_sts = ("genPlusBattDischarge", "chargesAndDrives", "genAloneNeutral", "fullyBanked")
ok("A2 REQUIRED M373 simultaneity text: 'largest generator-active state in urban and mixed driving' (M524 wording; M373 originally 'engine-on') is TRUE in the payload (charge-and-drive is the maximum state of both rows), the not-monotonic remark is TRUE, and the wording is rendered",
   all(max(_simu[t][k] for k in _sts) == _simu[t]["chargesAndDrives"] for t in ("urban", "mixed"))
   and not (all(a <= b for a, b in zip([_simu[t]["chargesAndDrives"] for t in ("urban", "mixed", "mixed_highway", "highway")], [_simu[t]["chargesAndDrives"] for t in ("urban", "mixed", "mixed_highway", "highway")][1:]))
            or all(a >= b for a, b in zip([_simu[t]["chargesAndDrives"] for t in ("urban", "mixed", "mixed_highway", "highway")], [_simu[t]["chargesAndDrives"] for t in ("urban", "mixed", "mixed_highway", "highway")][1:])))
   and "charge-and-drive is the largest generator-active state in urban and mixed driving" in _all3 and "charge-and-drive is not monotonic across the four types" in _all3
   and f"charge-and-drive for {_js(_simu['urban']['chargesAndDrives'])}% of generator-active time (mixed {_js(_simu['mixed']['chargesAndDrives'])}%)" in _all3)
ok("A2 REQUIRED M373 simultaneity basis note: refreshed, descriptive, no interval, deadband deltas bound to refreshedBlocks",
   all(x in _all3 for x in ("Basis note: recomputed on the live corpus per-second", "descriptive point shares, no interval", "replacing the raw basis by the former lower-precision re-exports changes any share by at most %s pp at 0.5 kW" % _js(_rb3["simultaneity"]["deadbandMaxAbsDeltaPP_O_minus_R"]["primary_0.5kW"]))))
_bins = ("0-20", "20-60", "60-90", "90-120")
ok("A2 REQUIRED M373 speedSplit text: 'f_gen is higher in the faster bins' and 'battery arm lower in the faster bins' are TRUE in the payload (f_gen strictly increasing over the first four bins; battery 0-20 > 90-120) and the wording, validation counts and refresh note are rendered",
   all(_ss[a]["fGen"] < _ss[b]["fGen"] for a, b in zip(_bins, _bins[1:])) and _ss["0-20"]["battery"] > _ss["90-120"]["battery"]
   and all(x in _all3 for x in ("f_gen is higher in each faster bin", "the battery arm's absolute contribution is lower in the faster bins", "this is a property of the binning",
                                "matched fuel_recon_master.csv on %d of %d drives" % (_rb3["speedSplit"]["validation"]["nMatched"], _rb3["speedSplit"]["validation"]["nChecked"]))))
# M463: a milestone that CARRIES the GTR-family blocks (generatorTractionRecon.carriedAtIngestion, tools/gtr_carry_label.py) renders a carry caption and the carry statement instead of the 'BASE equals the live headline' sentence,
# and the BASE gate is checked against the block's OWN recorded live headline at the time of its refresh (never against the newer live headline).
_carry = _G3.get("carriedAtIngestion")
_live_head = {"gen100": _G3["corpus"]["generator"], "trac100": _G3["corpus"]["tractionGross"], "fgen": _G3["corpus"]["fGen"], "etaBus": _G3["corpus"]["etaBus"]}
if _carry:
    ok("A2 REQUIRED M463 carried GTR-family blocks: the carry statement and the carried sensitivity caption are rendered, the live headline numbers in the statement equal the payload, and the carried BASE row equals the block's own recorded gate (not the newer live headline)",
       _carry["statement"] in _all3 and ("Carried from the %s refresh on raw/ = sha256-verified originals over %d drives (not recomputed at this ingestion; the BASE row can differ from the live headline, see the carry note); descriptive point values, no interval." % (_rb3["sensitivity"]["basisMilestone"], _rb3["sensitivity"]["nDrives"])) in _all3
       and _rb3["sensitivity"]["baseGate"]["passed"] and _G3["sensitivity"][0]["fgen"] == _carry["carried"]["sensitivity"]["baseFgen"] == _rb3["sensitivity"]["baseGate"]["equalsLiveHeadline"]["fgen"]
       and _carry["liveHeadline"]["fGen"] == _live_head["fgen"] and _carry["liveHeadline"]["nProduction"] == _G3["nProduction"] and _carry["followUp"] in _carry["statement"])
else:
    ok("A2 REQUIRED M373 sensitivity caption: refreshed note rendered and BASE equals the live headline (gate passed in the run)",
       "Recomputed on the live corpus at ingestion on raw/ = sha256-verified originals over %d drives (the BASE row equals the live headline); descriptive point values, no interval." % _rb3["sensitivity"]["nDrives"] in _all3
       and _rb3["sensitivity"]["baseGate"]["passed"] and _rb3["sensitivity"]["baseGate"]["equalsLiveHeadline"] == _live_head)
ok("A2 REQUIRED M373 the section-4a sentence in the simultaneity paragraph is qualified (no typed 38 % / 62 % numbers, no 'deliberately')",
   "this table does not test it" in _all3 and "holds ~38% load" not in _all3)
ok("A2 REQUIRED M373 wording fixes: buffer sentence (urban larger charge-and-drive, highway larger battery-discharge: TRUE in the payload), thin 120+ bin not higher than 90-120 (TRUE), sensitivity title and previous-table disclosure, logged standstill draw, drive-type chart n labelled as a different set",
   _simu["urban"]["chargesAndDrives"] > _simu["highway"]["chargesAndDrives"] and _simu["highway"]["genPlusBattDischarge"] > _simu["urban"]["genPlusBattDischarge"] and _ss["120+"]["fGen"] <= _ss["90-120"]["fGen"]
   and all(x in _all3 for x in ("has the larger charge-and-drive share and the highway row (%d drives) the larger battery-discharge share; this state mix is consistent with, but does not test, a power-buffer role" % _simu["highway"]["nDrives"],
                                "is not higher than 90\u2013120", "Sensitivity \u2014 single-axis perturbations", "on every single axis (model-derived point values). The previous table (M279 basis) had %d of %d axes at or above 0.5" % (_rb3["sensitivity"]["previousBlock"]["nAxesFgenAtOrAbove0p5"], _rb3["sensitivity"]["previousBlock"]["nAxes"]),
                                "the logged key-on standstill draw", "the drive-type chart above counts every headline drive")))
_fg3 = [r["fgen"] for r in _G3["sensitivity"]]
_pb3 = _rb3["sensitivity"]["previousBlock"]
_mg3 = 0.5 - max(_fg3)
_rel3 = "is smaller than" if _mg3 < _pb3["combinedDriftMaxAbsFgen_R_minus_published"] else "is not smaller than"      # M388: the relation word follows the payload numbers
if max(_fg3) < 0.5:
    ok("A2 REQUIRED M373 sensitivity previous-table disclosure is TRUE: the refreshed table has no axis at or above 0.5, the previous table had 3, and the rendered margin-vs-drift relation (smaller / not smaller) matches the payload numbers",
       _pb3["nAxesFgenAtOrAbove0p5"] == 3
       and "the margin of the highest axis to 0.5 here (%.3f) %s that drift (%s)" % (_mg3, _rel3, _pb3["combinedDriftMaxAbsFgen_R_minus_published"]) in _all3)
else:        # M466 (Director wording): the refreshed table has axes at or above 0.5; the rendered sentence states the script-counted number and the crossing wording
    ok("A2 REQUIRED M466 sensitivity table with axes at or above 0.5: the rendered sentence states the payload count and 'the range includes 0.5, side not established' (M999)",
       "the refreshed table has %d of %d axes at or above 0.5 (highest %.3f); the range includes 0.5, side not established" % (sum(1 for x in _fg3 if x >= 0.5), len(_fg3), max(_fg3)) in _all3)
_l4, _l5 = _G3["limitations"][4], _G3["limitations"][5]
ok("A2 REQUIRED M373 limitations[4] and [5]: recomputed-on-the-live-corpus wording present, crossval no longer called 'current', most urban engine-on time is charge-and-drive or fully banked (TRUE)",
   "recomputed on the live corpus at ingestion on raw/ = sha256-verified originals (M366) as descriptive point values with no interval" in _l4 and "the M265 fix did not change them" in _l4
   and "most urban engine-on time is classified as charge-and-drive or fully banked" in _l5 and (_simu["urban"]["chargesAndDrives"] + _simu["urban"]["fullyBanked"]) > 50)
_l6 = _G3["limitations"][6]
ok("A2 REQUIRED M373 limitations[6] (speed split provenance): recomputed on the live corpus, no typed M255-era counts, the check count is stated in the speed-split text (script-written %d of %d)" % (_rb3["speedSplit"]["validation"]["nMatched"], _rb3["speedSplit"]["validation"]["nChecked"]),
   "recomputed on the live corpus at ingestion on raw/ = sha256-verified originals (M366)" in _l6 and "145" not in _l6 and "n=11" not in _l6 and "16.5 km" not in _l6 and "matched fuel_recon_master.csv on %d of %d drives" % (_rb3["speedSplit"]["validation"]["nMatched"], _rb3["speedSplit"]["validation"]["nChecked"]) in _all3)
# M375: canonical-clean eligibility; known answers recomputed from the files (eligibility.py), never typed
import eligibility as EL
import pandas as _pd
_fr5 = _pd.read_csv("fuel_recon_master.csv")
_ex5 = EL.excluded_files(EL.load_flags("drive_master.csv"), _fr5["file"])
_can5 = _fr5[~_fr5["file"].isin(_ex5)]
_ea = _G3.get("eligibilityAlignment") or {}
# M463: when the family blocks are CARRIED (generatorTractionRecon.carriedAtIngestion) the eligibility alignment states the counts of the carried blocks (smaller than the live headline set); the live headline is still recomputed from the files
_carry5 = _G3.get("carriedAtIngestion")
_ea_live = bool(_ea) and _ea["current"]["nProduction"] == len(_can5) and _ea["current"]["nDrives"] == int(_can5["f_gen"].notna().sum()) and _ea["nFuelInstrumentedRows"] == len(_fr5)
_ea_carried = bool(_ea) and bool(_carry5) and _ea["current"]["nProduction"] == _carry5["carried"]["sensitivity"]["nDrives"] < len(_can5) and _ea["nFuelInstrumentedRows"] < len(_fr5)
ok("A2 REQUIRED M375 payload: eligibilityAlignment states the canonical-clean headline counts (recomputed from the files: nProduction = canonical-clean fuel rows, nDrives = those with f_gen, km), the excluded IDs equal the drive_master flags, and the headline carries exactly these counts (carried blocks: their own recorded counts)",
   bool(_ea) and _G3["nProduction"] == len(_can5) and _G3["nDrives"] == int(_can5["f_gen"].notna().sum()) and (_ea_live or _ea_carried)
   and abs(_G3["kmProduction"] - round(float(_can5[_can5["f_gen"].notna()]["distance_km"].sum()), 1)) < 1e-9 and sorted(e["file"] for e in _ea["excluded"]) == sorted(_ex5))
for _m in ("all", "warm", "shoulder", "compare"):
    _t5 = " ".join(" ".join(T.get(k, "") for k in T if k.endswith("__" + _m)).split())
    ok(f"A2 REQUIRED M375 {_m} dumps: the one-time eligibility note is rendered from the payload (the P_aux-low sentence is rendered wherever the sensitivity table is: all / warm / shoulder, not Compare)",
       bool(_ea) and " ".join(_ea["note"].split()) in _t5 and (_m == "compare" or " ".join(_ea["sensitivityNote"].split()) in _t5), _m)
_cn_d, _cn_p, _cn_f = (_ea["current"]["nDrives"], _ea["current"]["nProduction"], _ea["nFuelInstrumentedRows"]) if _carry5 else (_G3["nDrives"], _G3["nProduction"], len(_fr5))   # M463: carried blocks state their own counts
ok("A2 REQUIRED M375 refreshed-block statuses and the closure set note state canonical-clean with script-bound counts",
   all(("canonical-clean (ens_outlier_v2), %d of %d fuel-instrumented drives" % (_n5, _cn_f)) in _rb3[b]["status"] for b, _n5 in (("sensitivity", _cn_d), ("simultaneity", _cn_d), ("speedSplit", _cn_p)))
   and "the headline set is the %d canonical-clean (ens_outlier_v2) of %d fuel-instrumented drives" % (_cn_p, _cn_f) in _G3["gtrClosure"]["scope"]["excludedNote"] and "open item" not in _G3["gtrClosure"]["scope"]["excludedNote"])
ok("A2 REQUIRED M375 the seasonal GeneratorTractionRecon entry metadata states the canonical-clean rule and the one-time note says it is a definition change, not a correction",
   "canonical-clean (ens_outlier_v2) and f_gen not NaN" in json.load(open("summary_arrays.json", encoding="utf-8"))["seasonalCharts"]["charts"]["GeneratorTractionRecon"]["statisticalUnit"] and "not a correction" in _ea.get("note", ""))
_pv2 = json.load(open("summary_arrays.json", encoding="utf-8"))["provenanceSensitivity"]["disclosure"]
ok("A2 REQUIRED M366 F03 disclosure does not claim all estimates stay inside their CIs (it states the counts and that the outside ones are FUEL-12)", "all FUEL-12" in _pv2 and "remain inside their previous 95% CIs" in _pv2 and "remain inside their CIs" not in _pv2)
# M379a (logger PID-cadence disclosure, bound to the payload)
_lc = json.load(open("summary_arrays.json", encoding="utf-8"))["loggerCadence"]
ok("A2 REQUIRED M379a logger-cadence disclosure bound to loggerCadence (regime counts and days, the fast runs, 'not yet quantified', the confound statement)",
   any(all(x in t for x in ("Logger PID cadence", "%d drives on %d days are fast-cadence" % (_lc["counts"]["fast"], _lc["nDaysByRegime"]["fast"]), "%d drives on %d days are slow-cadence" % (_lc["counts"]["slow"], _lc["nDaysByRegime"]["slow"]),
                            "confounded by season, ambient and drive mix") + (("An emulated sampling-sensitivity study", "not a causal cadence effect",
                            "a ratio of %.3f (95%% CI %.3f–%.3f) for gross throughput" % (_lc["sensitivity"]["grossThroughputRatio"]["fastToSlow"]["estimate"], *_lc["sensitivity"]["grossThroughputRatio"]["fastToSlow"]["ci95"]),
                            "%.1f%% of the corpus gross throughput" % (_lc["sensitivity"]["corpusImplication"]["fastRegimeShareOfGrossThroughput"] * 100), "no published value is corrected", "not established as insensitive",
                            "differs from the master's post-processed distance on %d of %d study-set drives" % (_lc["sensitivity"]["validation"]["masterReproduction"]["nDistanceDiffering"], _lc["sensitivity"]["validation"]["masterReproduction"]["nDrives"]))
                            + (("depends on the emulator variant",) if _lc["sensitivity"]["robustnessClassFlips"] else ()) if _lc.get("sensitivity") else ("not yet quantified",))) for t in T.values()))
if _lc.get("sensitivity"):
    _gr = _lc["sensitivity"]["grossThroughputRatio"]["fastToSlow"]
    ok("A2 REQUIRED M379b sensitivity line next to the GTC / FCE / rainflow-EFC headline (emulated sampling sensitivity, bound to loggerCadence.sensitivity)",
       any(("Emulated sampling sensitivity: thinning the fast-cadence drives to the slow-regime cadence lowers their gross throughput by %.1f–%.1f%%" % ((1 - _gr["ci95"][1]) * 100, (1 - _gr["ci95"][0]) * 100)) in t
           and "descriptive, under the emulation" in t for t in T.values()))
if _lc.get("stratified"):
    _st = _lc["stratified"]
    _w, _sh = _st["energyIntensityByRegime"]["warm"], next(r for r in _st["cohortByRegime"] if r["cohort"] == "shoulder" and r["regime"] == "fast")
    _wf = next(r for r in _st["cohortByRegime"] if r["cohort"] == "warm" and r["regime"] == "fast")
    ok("A2 REQUIRED M380 regime-stratified view bound to loggerCadence.stratified (stratified EI, regime-period contrast, covariate re-run, flips, observational / not a cadence effect)",
       any(all(x in t for x in ("Regime-stratified view (observational, confounded by season, ambient and drive mix)",
                                "%.1f kWh/100 km in fast-cadence drives (%d drives, %d days)" % (_w["fast"]["value"], _w["fast"]["nDrives"], _w["fast"]["nDays"]),
                                "a regime period, not a cadence effect",
                                "with the published estimator the interval includes zero in all three variants" if all(c["ci95"][0] <= 0 <= c["ci95"][1] for c in (_st["warmVsShoulderContrast"][k] for k in ("original", "binaryRegime", "threeLevelRegime"))) else "with the published estimator the side of zero of the interval differs between variants",
                                "an independent plain-OLS re-derivation gives %.2f, 95%% CI %.2f to %.2f: a method disagreement, the side of zero being estimator- and seed-dependent and marginal" % (_st["independentOlsRederivation"]["variants"]["original"]["estimate"], *_st["independentOlsRederivation"]["variants"]["original"]["ci95"]),
                                "no decision flips in any variant" if _st["nFlips"] == 0 else "decision flips: %d" % _st["nFlips"])) for t in T.values()))
    ok("A2 REQUIRED M380 EnergyIntensity note line: fast-cadence share of the Warm and Shoulder gross throughput bound to the payload",
       any(("Logger-cadence regime (M380): fast-cadence drives carry %.1f%% of the Warm and %.1f%% of the Shoulder gross throughput" % (_wf["shareOfCohortGrossThroughput"] * 100, _sh["shareOfCohortGrossThroughput"] * 100)) in t for t in T.values()))
# M364 (buffer-thesis wording: qualified description, derived badges)
_src = open("xtrail_summary.jsx", encoding="utf-8").read()
_all_t = " ".join(T.values())
ok("A2 REQUIRED M364 qualified thesis wording present (consistent with ... not a test; described as a power buffer; Pack Energy per Cycle title)", all(x in _all_t for x in ("this reading is an interpretation, not a test", "it does not by itself establish it", "it does not by itself test the power-buffer description", "Crawl & Stop-Go — Pack Energy per Cycle", "described as a power buffer", "not tested against an alternative such as a controller SoC policy")))
ok("A2 REQUIRED M364 conclusion scope is bound (S.dateRange and observed counts from cohortMeta), no typed season", "${S.dateRange}; ${S.cohortMeta?.warm?.observed" in _src and "warm and shoulder season" not in _src)
_meas = [i + 1 for i, ln in enumerate(_src.split(chr(10))) if 'EvidenceBadge status="measured"' in ln]
ok("A2 REQUIRED M364 badge audit: only the one non-thesis Measured badge (AFR; M956: the departure speed artefact is a set of deltas, so Derived; M624: the oil/coolant lag badge is Derived because coolant and oil are logged / app-calculated) remain; M818: the register legend no longer carries a Measured badge, its key lists Derived and Modelled with definitions (%d: %s)" % (len(_meas), _meas), len(_meas) == 1)
# M363 (D-13 remainder + engine-cycling section text)
_esr = json.load(open("summary_arrays.json", encoding="utf-8"))
_det = _esr["engineStartRate"]["detector"]
_intro = "Engine speed above %s rpm counts as ON. Runs shorter than %s s are filtered out, and short sensor gaps (up to %s s) are filled with the last reading" % (_det["rpmThreshold"], _det["minRunS"], _det["ffillLimitS"])
ok("A2 REQUIRED M363 section E intro: detector parameters bound to engineStartRate.detector, descriptive-only wording, speed-zone view wording", any(all(x in t for x in (_intro, "It is not a verified ignition or cold-start event", "The charts are descriptive, so no wear or mechanism is inferred", "so the difference between zones cannot be attributed to either one")) for k, t in T.items() if k.startswith("charts__") and k.endswith("__all")))
ok("A2 REQUIRED M363 By Speed and ON Duration captions: observed association, controller logic not observed, no purpose inferred", any(all(x in t for x in ("the controller logic is not observed here", "with no mechanism or purpose inferred", "detector-defined ON runs")) for k, t in T.items() if k.startswith("charts__") and k.endswith("__all")))
ok("A2 REQUIRED M363 reversal metric titled as direction reversals, not engine starts (Highway vs City and Compare dumps) and the payload leaves agree", any("Pack-current direction reversals (not an engine-start count)" in t for k, t in T.items() if k.startswith("highway_vs_city__")) and _esr["comparisonCube"]["metrics"]["starts_100km"]["label"] == "Pack-current direction reversals (not an engine-start count)" and "Urban hi" not in _esr["engineStartRate"]["publishedEngineStartsByType"]["note"])
# M361 (intake-air channel availability, bound to meta.intakeAir)
_ia = json.load(open("summary_arrays.json", encoding="utf-8"))["meta"]["intakeAir"]
_ia_line = "Intake-air channel: unavailable since %s (last valid drive %s; no value from drive %s); %d of %d drives carry a value, %d drives on %d days follow the last valid drive and %d earlier drives also have no value." % (_ia["lastValidDate"], _ia["lastValidDrive"], _ia["firstDriveWithoutValue"], _ia["nDrivesValid"], _ia["nDrives"], _ia["nDrivesAfterLastValid"], _ia["nDaysAfterLastValid"], _ia["nDrivesNoValue"] - _ia["nDrivesAfterLastValid"])
# M812 (analyses/M812_spec.md Rev 2 section 9): the Summary fuel finding equals the payload (range or single figure, trips, days, dates, quartiles) and carries no forbidden wording.
_fh = (A.get("fuelAnalytics") or {}).get("headline2km"); _fq = ((A.get("fuelAnalytics") or {}).get("fuel11") or {}).get("distribution", {}).get("primary_km_ge_2", {}).get("est", {}).get("tripWeighted")
if _fh and _fq:
    _d1 = lambda v: "%.1f" % v
    _fig = ("Fuel-logged trips of about 2 km or more used %s to %s L/100 km (pooled, weighted by distance; logged / app-calculated). The value depends on the pre-registered distance threshold (1.5 to 2.5 km) and on the fuel quantity used. This is a range of point estimates, not an interval" % (_d1(_fh["stopRule"]["range"][0]), _d1(_fh["stopRule"]["range"][1]))) if _fh["stopRule"]["display"] == "range" else ("Fuel-logged trips of about 2 km or more used %s L/100 km, 95%% interval %s to %s (pooled, weighted by distance; logged / app-calculated" % (_d1(_fh["e1"]["est"]), _d1(_fh["e1"]["ci95"][0]), _d1(_fh["e1"]["ci95"][1])))
    _tail = "%d trips on %d days at 2 km, %s to %s" % (_fh["e1"]["nTrips"], _fh["e1"]["nDays"], _fh["firstDay"], _fh["lastDay"])
    _mid = "The middle half of trips used %s to %s L/100 km." % (_d1(_fq["q25"]), _d1(_fq["q75"]))
    _ov = {k: t for k, t in T.items() if k.startswith("overview__")}
    ok("A2 REQUIRED M812 Summary fuel finding: payload range or pooled figure, trips, days, dates and quartiles in every Overview dump", bool(_ov) and all(_fig in t and _tail in t and _mid in t and "not SoC-corrected; not an annual or official figure" in t for t in _ov.values()))
    ok("A2 REQUIRED M812 Summary fuel finding: no typical, measured or battery-life wording in the finding", all(not re.search(r"typical|measured|battery life", t[t.find("Fuel use on trips of about 2 km"):t.find("Fuel use on trips of about 2 km") + 900], re.I) for t in _ov.values() if "Fuel use on trips of about 2 km" in t))
# M813 (analyses/M813_spec.md Rev 2, Director decision): the Distribution text states the day-blocked permutation result from the payload (p values, strata, pairs, days, runs) and no longer calls the within-day test corroboration.
_db = ((A.get("regimeTransition") or {}).get("permutationTestDayBlocks"))
if _db:
    _pf = lambda p, n: ("p<%.4f" % (1.0 / (n + 1))) if p <= 1.0 / (n + 1) + 1e-5 else ("p=%.4f" % p)
    _sent = "(%s; within ISO weeks, %d weeks with 2 or more days, %s; %d across-day pairs, %d days, %d runs)" % (_pf(_db["primary"]["p"], _db["primary"]["nPermutations"]), _db["S1_isoWeek"]["nStrataWithTwoOrMoreBlocks"], _pf(_db["S1_isoWeek"]["p"], _db["S1_isoWeek"]["nPermutations"]), _db["primary"]["nAcrossDayPairs"], _db["nDays"], _db["nRuns"])
    _lead = "Permuting the order of whole days within each run, consecutive days' drive-type mixes resemble each other more than a random ordering of the same days" if _db["decisionRule"]["keepStatementAsWritten"] else "Resemblance across days is not established at this support"
    _dist = {k: t for k, t in T.items() if k.startswith("distribution__") and not k.endswith("__compare")}
    ok("A2 REQUIRED M813 Distribution text: the day-blocked permutation sentence equals the payload and says p values, not intervals, and that drift is not separated", bool(_dist) and all(_lead in t and _sent in t and "These are permutation p values, not intervals. Slow drift in route or season is not separated from day-to-day persistence." in t for t in _dist.values()))
    ok("A2 REQUIRED M813 Distribution text: the within-day test is described as within-day order only (no corroboration wording)", all("It tests within-day order only, not resemblance across days." in t and "Independent corroboration" not in t for t in _dist.values()))
# M814 (analyses/M814_spec.md Rev 2, Director wording): the Summary buffer illustration states the frozen T7 window from the payload (month, eligible of candidates, seconds) and its limits.
_et = (A.get("exampleTraces") or {}); _t7 = (_et.get("traces") or {}).get("T7"); _s7 = (_et.get("selection") or {}).get("T7")
if _t7 and _s7:
    _cap = ("One drive from %s, chosen by a fixed rule that requires both signs at the first engine start (%d of %d windows qualify; %d s of rotation, closest to the median)." % (_t7["month"], _s7["eligible"], _s7["candidates"], _t7["engineRotationSeconds"]),
            "logged pack power was above +1 kW for %d s and below -1 kW with target torque at or above zero (not braking) for %d s." % (_t7["dischargeSeconds"], _t7["chargeSeconds"]),
            "It is not an average or representative drive and not evidence of how often this occurs or of the energy balance.", "Rotation is not combustion.", "Generator output is not logged, so reading this as the pack absorbing and supplying the engine-traction difference is an interpretation.")
    _ov7 = {k: t for k, t in T.items() if k.startswith("overview__")}
    ok("A2 REQUIRED M814 Summary buffer illustration: payload month, eligible of candidates, seconds and the limits sentences in every Overview dump", bool(_ov7) and all(all(c in t for c in _cap) and "Illustration of the buffer finding: pack power changes sign while the engine rotates (one drive)" in t for t in _ov7.values()))
# M817 (analyses/M817_spec.md Rev 2): the Thermal-tab battery-versus-ambient section states the definitions and binds the below-ambient figures, the peak deltas under both conventions and the disclosure to the payload; the typed range is gone.
_pc = A.get("batteryVsAmbientPeakConvention"); _ba = A.get("belowAmbient")
if _pc and _ba:
    _lr = _pc["listRows"]; _m = _pc["m799StartEndCounts"]; _f = lambda v: "{:,}".format(v)
    _need = ("Start delta = the first pack mean minus the START ambient reading; peak delta = the peak pack mean minus the END ambient reading.",
             "Below-ambient starts: %s drives start colder than the recorded ambient; the largest gap is %s\u00b0C (%s)." % (_f(_ba["n"]), _ba["maxDeltaC"], _ba["maxDeltaDrive"]),
             "Peak deltas reach +%s\u00b0C with the registered peak (%s rows at +15\u00b0C or more) and +%s\u00b0C if only seconds with all four sensors are used (%s rows)." % (_lr["deltaPeakRegistered"]["largest"], _f(_lr["deltaPeakRegistered"]["atOrAbove15"]), _lr["deltaPeakAllFour"]["largest"], _f(_lr["deltaPeakAllFour"]["atOrAbove15"])),
             "the peak is lower in %s of %s drives (%s by 2\u00b0C or more); start values change in %s and end values in %s of %s drives; neither convention is preferred." % (_f(_lr["nBatPeakLower"]), _f(_pc["basis"]["nDrivesWithAllFourSensors"]), _f(_lr["nBatPeak2COrMore"]), _f(_m["pmStartChangedDrives"]), _f(_m["pmEndChangedDrives"]), _f(_m["nDrivesWithAlternative"])))
    _th = {k: t for k, t in T.items() if k.startswith("thermal__") and not k.endswith("__compare")}
    ok("A2 REQUIRED M817 Thermal battery-vs-ambient section: definitions, below-ambient figures, peak deltas under both conventions and the disclosure equal the payload in every Thermal dump", bool(_th) and all(all(x in t.replace("\u00b0", "\u00b0") for x in _need) for t in _th.values()), [x[:40] for x in _need if not all(x in t for t in _th.values())])
    ok("A2 REQUIRED M817 Thermal battery-vs-ambient section: the typed range and its glosses are not rendered", all(not re.search(r"\+16 to \+26|long fast legs|Both are expected given the conditions|Pack-mean \(4-sensor\)", t) for t in _th.values()))
# M818 (analyses/M818_spec.md Rev 2, Director wording): the Conclusions entries state the engine rotating-time rate with its interval, the gross-throughput ratio consistent with the charge ratio, the restart gate share and the speed-band SoC percentiles from the payload; no Measured badge remains on the tab.
_er = A.get("engineRuntime"); _se = A.get("startEventReconcile"); _bi = A.get("bufferImpulse"); _sb = A.get("socBySpeed")
_cc = {k: t for k, t in T.items() if k.startswith("conclusions__") and not k.endswith("__compare")}
if _er and _se and _bi and _sb and _cc:
    _ri = _er["rateIntervals"]["supportedOnPer10kKm"]
    _w1 = "for %.1f h per 10,000 km of RPM-supported time (95%% day-clustered interval %.1f\u2013%.1f, %d days, %d drives)" % (_er["totals"]["supportedOnPer10kKm"], _ri["ci95"][0], _ri["ci95"][1], _ri["nDays"], _er["totals"]["nDrives"])
    _w4 = "On %s%% of engine-start triggers, the battery gives a brief, bounded discharge impulse" % _se["bufferGatePct"]
    _w4b = "Of {:,} start triggers, %s%% pass the buffer-impulse gate ({:,} detected events)".format(_se["nStartTriggers"], _bi["nEvents"]) % _se["bufferGatePct"]
    _bd = _sb[4]; _w5 = "120+ km/h band pooled time-sample SoC median %s%% (IQR %s\u2013%s%%)" % (_bd[4], _bd[3], _bd[5])
    ok("A2 REQUIRED M818 Conclusions: the engine rotating-time rate and interval, the restart gate share and counts and the speed-band SoC median and IQR equal the payload in every Conclusions dump",
       all(_w1 in t and _w4 in t and _w4b in t and _w5 in t for t in _cc.values()), [x[:50] for x in (_w1, _w4, _w4b, _w5) if not all(x in t for t in _cc.values())])
    def _ratio_ok(t):
        m = re.search(r"Gross throughput \(charge plus discharge\) is ([0-9.]+) times gross discharge \(charge/discharge ([0-9.]+)\)\. This is arithmetic for any pack with nearly balanced charge and discharge", t)
        return bool(m) and abs(float(m.group(1)) - 1.0 - float(m.group(2))) <= 0.0015
    ok("A2 REQUIRED M818 Conclusions: the gross-to-gross-discharge ratio equals 1 plus the charge-to-discharge ratio (the near-definitional reason is stated)", all(_ratio_ok(t) for t in _cc.values()))
    ok("A2 REQUIRED M818 Conclusions: no Measured badge on the tab, the legend defines Derived and Modelled, and the engine-runtime entries do not claim a demand or speed association",
       all("Measured" not in t and "Derived: calculated from the logged data with a stated rule or selection." in t and not re.search(r"associated with demand", t) and "Whether the time depends on demand or road speed is not tested here" in t and "Whether it depends on demand or road speed is not tested here" in t for t in _cc.values()))
# M819 (analyses/M819_spec.md Rev 2): the Thermal-tab Sensor-1 gap sentences are bound to eolBaselines.s1Delta and thermalHighwayBand and carry no typed range.
_s1 = (A.get("eolBaselines") or {}).get("s1Delta"); _hb = A.get("thermalHighwayBand")
if _s1 and _hb:
    _g = lambda v: "%g" % v
    _dc = _s1.get("dayClustered")                      # M822 (analyses/M822_spec.md Rev 2): the interval clause is bound to eolBaselines.s1Delta.dayClustered
    _dsm = _dc["daySensitivity"]["medianOfDayMedians"] if _dc else None
    _dsout = bool(_dc and (_dsm["point"] < _dc["median"]["lo"] or _dsm["point"] > _dc["median"]["hi"]))
    _first19 = ("Over {:,} logged rows from %s files with all four probes present, Sensor 1 minus the four-probe mean of the same row has median %s \u00b0C (95%% day-clustered interval %s to %s \u00b0C over %s days), 90th percentile %s \u00b0C (interval %s to %s \u00b0C) and maximum %s \u00b0C (pooled rows weighted by logging cadence; no interval for the maximum; not a sensor measurement uncertainty).".format(_s1["nSamples"]) % (_s1["nFiles"], _g(_s1["medianC"]), _g(_dc["median"]["loR1"]), _g(_dc["median"]["hiR1"]), _dc["nDays"], _g(_s1["p90C"]), _g(_dc["p90"]["loR1"]), _g(_dc["p90"]["hiR1"]), _g(_s1["maxC"]))) if _dc else \
        ("Over {:,} logged rows from %s files with all four probes present, Sensor 1 minus the four-probe mean of the same row has median %s \u00b0C, 90th percentile %s \u00b0C and maximum %s \u00b0C (pooled rows, not weighted by drive or day; no interval).".format(_s1["nSamples"]) % (_s1["nFiles"], _g(_s1["medianC"]), _g(_s1["p90C"]), _g(_s1["maxC"])))
    _sens19 = (("The median of the per-day medians, with each day weighted equally, is %s \u00b0C (interval %s to %s \u00b0C), which lies outside the pooled-row interval: the pooled figure depends on how days are weighted." % (_g(_dsm["pointR1"]), _g(_dsm["loR1"]), _g(_dsm["hiR1"]))),) if _dsout else ()
    _need19 = (_first19,) + _sens19 + (
               "the median over drives of the per-drive maximum gap is about %s\u00b0C, up to about %s\u00b0C." % (_g(_hb["gapMedianC"]), _g(_hb["gapMaxC"])),)
    _th = {k: t for k, t in T.items() if k.startswith("thermal__") and not k.endswith("__compare")}
    ok("A2 REQUIRED M819 Thermal: the Sensor-1 minus four-probe-mean statistics and the per-drive maximum gap equal the payload in every Thermal dump; the typed range and the co-timed wording are not rendered",
       bool(_th) and all(all(x in t for x in _need19) and not re.search(r"cooler at equilibrium|co-timed hottest-probe|Measured at the same moment", t) for t in _th.values()), [x[:50] for x in _need19 if not all(x in t for t in _th.values())])
ok("A2 REQUIRED M361 Overview data-health line from meta.intakeAir (counts equal the payload; no cause language)", any(_ia_line in t for k, t in T.items() if k.startswith("overview__")))
ok("A2 REQUIRED M361 Battery Thermal Pattern: availability sentence, per-class counts, pre-outage gap, pack probes use all drives", any(all(x in t for x in (_ia_line, "Drives with a value by thermal class: Warm %d of %d" % (_ia["byCohort"]["warm"]["nDrivesValid"], _ia["byCohort"]["warm"]["nDrives"]), "pre-outage figure", "the four pack probes use all drives")) for k, t in T.items() if k.startswith("thermal__") or k.startswith("charts__") or k.startswith("health__") or k.startswith("records__")))
ok("A2 REQUIRED M361 Records intake rows: pre-outage scope and no routing wording", any("Pre-outage scope: drives up to %s" % _ia["lastValidDate"] in t and "among drives that carry a value" in t for k, t in T.items() if k.startswith("records__")))
ok("A2 REQUIRED M361 baseline sentence is bound (pre-outage baseline, drives with a value, up to the last valid date; the collapsed panel is absent from the dumps)", "pre-outage baseline: pack mean minus intake-air median" in open("xtrail_summary.jsx", encoding="utf-8").read())
# M362 (Engine ON/OFF cycling: distribution summary instead of min-max; short-trip denominator disclosed)
_es = json.load(open("summary_arrays.json", encoding="utf-8"))["engineStartsByType"]
_urb = next(x for x in _es if x["label"] == "Urban")
_est_t = [t for k, t in T.items() if "Engine starts (RPM onsets) per 100 km" in t]
ok("A2 REQUIRED M362 starts chart rendered with the new caption and footnote in the All / Warm / Shoulder dumps", len(_est_t) >= 3)
ok("A2 REQUIRED M362 chart wording (detector-defined RPM onsets, not ignition or cold-start events; denominator-unstable; descriptive display threshold; M343 pooled diamond with CI; F03) and no min-max headline",
   bool(_est_t) and all(all(x in t for x in ("detector-defined RPM onsets", "not verified ignition or cold-start events", "denominator-unstable", "descriptive display threshold, never an exclusion", "raw/ = sha256-verified originals (M366)")) for t in _est_t))
ok("A2 REQUIRED M362 urban row n and short-drive count bound to the payload (All dump)", any(("n=%d drives, %d days" % (_urb["n"], _urb["nDays"])) in t and ("%d under %s km" % (_urb["nShort"], int(_urb["shortKm"]))) in t for k, t in T.items() if k.endswith("__all") and "Engine starts (RPM onsets) per 100 km" in t))
# M845: the maximum is described only when it falls on a short drive (maxKm < shortKm, the jsx rule); at the unified rpm > 400 rule the urban maximum is on a longer drive, so the footnote must then omit it
_urb_short = _urb["maxKm"] < _urb["shortKm"]
ok("A2 REQUIRED M362 urban maximum described as a short drive in the footnote when the maximum is on a short drive, omitted otherwise (All dump)", any((("Urban maximum %d per 100 km on a %s km drive" % (_urb["hi"], _urb["maxKm"])) in t) == _urb_short for k, t in T.items() if k.endswith("__all") and "Engine starts (RPM onsets) per 100 km" in t))
# M360 (GTR Sankey default-visible with explicit residual branches; Director ruling analyses/M360_spec.md)
_zc = json.load(open("summary_arrays.json", encoding="utf-8"))["generatorTractionRecon"]["gtrClosure"]
_pcs = lambda v: ("+" if v > 0 else "") + ("%.2f" % (v * 100)) + "%"
_excess = _pcs(_zc["nodeExcess"]["relToGenerator"])
for _m in ("all", "warm", "shoulder", "compare"):
    _t = T.get("fuel__" + _m, "")
    ok(f"A2 REQUIRED M360 Fuel {_m} dump: Sankey note (reconstructed not measured; node not closed with residual {_excess}; residual not distributed; f_gen includes 0.5; F03) and no reveal-button wording",
       all(x in _t for x in ("Reconstructed (model-derived) flows, not measured", "The generator node is not closed: residual " + _excess, "is drawn as a hatched branch and is not distributed", "includes 0.5: neither a battery majority nor a generator majority is established", "raw/ = sha256-verified originals (M366)", "unallocated residual", "canonical-clean (ens_outlier_v2 excluded", "rest on slightly different drive sets")) and "Show allocation sketch" not in _t)
# M359 (B-HandoffSequence): marginal medians are not one realised sequence; resolution band; counts bound to the payload
_hs = json.load(open("summary_arrays.json", encoding="utf-8"))["handoffSequence"]
_o = _hs["modalOrderings"]
_pre = sum(x["n"] for x in _o if "dischargePeak" in x["sequence"] and x["sequence"].index("dischargePeak") < x["sequence"].index("engineStart"))
_aft = sum(x["n"] for x in _o if "dischargePeak" in x["sequence"] and x["sequence"].index("dischargePeak") > x["sequence"].index("engineStart"))
_hs_txt = [t for k, t in T.items() if "Descriptive timing, not a single realised sequence" in t]
ok("A2 REQUIRED handoff section rendered with the new title and the callout in all/warm/shoulder dumps", len(_hs_txt) >= 3 and all("Battery, engine and boost timing around engine start" in t for t in _hs_txt))
ok("A2 REQUIRED handoff callout: marginal-not-realised wording, resolution band separate from the bootstrap interval, tie rule, boost subset, F03 label",
   bool(_hs_txt) and all(all(x in t for x in ("not one realised sequence", "timing resolution", "same-sample ties", "handoffs with an onset", "raw/ = sha256-verified originals (M366)", "does not establish that the buffer acts first")) for t in _hs_txt))
ok("A2 REQUIRED handoff ordering split equals the payload integer counts (all dump: strictly before %d, at or after %d of %d)" % (_pre, _aft, _hs["nHandoffs"]),
   any(("covering %d handoffs" % _pre) in t and ("at or after it in %d " % _aft) in t for t in T.values() if "Descriptive timing, not a single realised sequence" in t and t.startswith("") and ("of %d handoffs" % _hs["nHandoffs"]) in t))
# M358 (F21.r1): C-rate risk map with A / kW primary axes
_ak = json.load(open("summary_arrays.json", encoding="utf-8"))
_n_ak = len(_ak["cRatePointsAK"])
_rated_ak = (_ak.get("exposureBasis") or {}).get("basis") == "rated5Ah"   # M415: the selector label and the caption follow the exposure basis
_crate_sel = "C-rate (rated 5 Ah)" if _rated_ak else "C-rate (assumed capacity)"
_crate_cap = "C-rate = current/5 A (rated); no longer pack-voltage dependent" if _rated_ak else "CAP_KWH = 2.1 kWh"
ok("A2 REQUIRED C-rate map: A/kW/C-rate selector, drive-peak-power not-co-timed wording, assumed-capacity caveat, F03 label, n bound to cRatePointsAK",
   any(all(x in t for x in ("Peak charge current (A)", "Peak charge power (kW)", _crate_sel, "not co-timed with peak current", _crate_cap, "raw/ = sha256-verified originals (M366)", f"n={_n_ak} of {_n_ak} drives plotted", "logged (BMS-reported via OBD)")) for t in T.values()))
ok("A2 REQUIRED C-rate map payload: cRatePointsAK first three columns equal cRatePoints; new keys present", _n_ak == len(_ak["cRatePoints"]) and all(a[:3] == b for a, b in zip(_ak["cRatePointsAK"], _ak["cRatePoints"])) and all(k in _ak for k in ("cRateRefLinesAK", "cRateAxes")))
# M356 (Cs-21)
ok("A2 REQUIRED Crawl & Stop-Go: 'Energy by phase window' table with the not-additive statement, reconstructed wording and the F03 label", any(all(x in t for x in ("Energy by phase window", "not additive", "Reconstructed from logged HV current", "regen-direction energy is a positive magnitude", "raw/ = sha256-verified originals (M366)")) for t in T.values()))
ok("A2 REQUIRED Crawl & Stop-Go phase table carries the CI and days, the gap caveat, the approach-list distinction and the blind-audit disagreement", any(all(x in t for x in ("95% CI", "Samples with no I×V are dropped", "differ from the zero-inflation of the standalone approach list", "Blind audit of the M356 corpus (n=%d drives; own resampling, reported not tuned); not repeated on the current corpus" % json.load(open("summary_arrays.json", encoding="utf-8"))["crawlStopGo"]["phaseEnergy"]["blindAudit"]["basisNDrives"], "share ≤ 0 Wh (1 Hz grid)")) for t in T.values()))
# M355 (Cs-1)
_mm = json.load(open("summary_arrays.json", encoding="utf-8"))["meta"]
_pct = "%.1f" % (_mm["totalKm"] / _mm["odometer"] * 100)
ok("A2 REQUIRED Overview: odometer 'dash reading as of " + _mm["odometerAsOf"] + "', logged share = total logged km / dash odometer (" + _pct + " %), counts by basis", any(("dash reading as of " + _mm["odometerAsOf"]) in t and "Counts by basis" in t and "lifetime odometer" in t and (_pct) in t for t in T.values()))
ok("A2 REQUIRED car-age sentence is bound to the registration date and the as-of date (S.registeredDate, S.carAgeAsOf; the sentence sits in a collapsed panel absent from the tab dumps)", 'registered ", S.registeredDate, ", as of ", S.carAgeAsOf' in open("xtrail_summary.jsx", encoding="utf-8").read())
# W5a (M330)
ok("A2 REQUIRED ambient-axis gap described as drives that do not enter the ambient rows", any("drives that do not enter the ambient rows" in t for t in T.values()))
# W6a (M331)
ok("A2 REQUIRED SoC-pattern section states the extractor is absent / panels illustrative", any("script that produced the panels is not in the repository" in t for t in T.values()))
# W1a (M332)
ok("A2 REQUIRED f_gen stated as a model-derived allocation index", any("f_gen is a model-derived allocation index" in t for t in T.values()))
ok("A2 REQUIRED section titles 'Net pack-energy recovery' and 'Observed engine-start contexts'",
   any("Net pack-energy recovery" in t for t in T.values()) and any("Observed engine-start contexts" in t for t in T.values()))
# M333: the GTR closure residual is visible in every mode (F14.10), without any reveal
for _m in ("all", "warm", "shoulder", "compare"):
    ok(f"A2 REQUIRED GTR closure residual present in the Fuel {_m} dump", "Allocation excess over generator output" in T.get(f"fuel__{_m}", ""))
# M336: interval accounting block present with the required Director wording (Fuel All dump), numbers bound to the payload
def _keep(v, d, thr):   # M368 (R2): mirror of fmtKeep in xtrail_summary.jsx - fixed decimals, more digits only if rounding would cross the threshold
    k = d
    while k < 8 and ((round(v, k) > thr) - (round(v, k) < thr)) != ((v > thr) - (v < thr)):
        k += 1
    return f"{v:.{k}f}"
_z = (A.get("generatorTractionRecon") or {}).get("gtrClosure") or {}
_fa = T.get("fuel__all", "").replace("  ", " ")
ok("A2 REQUIRED M336 closure block wording (consistent within the dual bracket; not closed; CI straddles 0.5; residual; provenance)",
   all(x in _fa for x in ["consistent within the dual bracket, but not closed when the", "Pre-registered verdict, zero-crossing split (R0)", "straddles 0.5", "Battery → traction is a model residual", "raw/ = sha256-verified originals (M366)", "bounding cases, not calibrated intervals"]))
ok("A2 REQUIRED M336 closure block numbers equal the payload",
   bool(_z) and f"{_keep(_z['fGen']['est'], 2, 0.5)} ({_keep(_z['fGen']['ci95'][0], 2, 0.5)} to {_keep(_z['fGen']['ci95'][1], 2, 0.5)})" in _fa and f"{_z['scope']['nDrives']} of {_z['scope']['nCanonical']} drives" in _fa)
# M337: Fuel analytics v1 wording and payload-bound numbers (Fuel All dump)
_fx = (A.get("fuelAnalytics") or {})
_fxd = T.get("fuel__all", "")
ok("A2 REQUIRED M337 FUEL-12 wording (consistency check, dt-cap dependence, same app, review margin, F03, not M299-reproducible)",
   all(x in _fxd for x in ["internal consistency check of two logged/app-calculated series", "not a bias estimate", "Agreement does not establish independence or external accuracy (same app)",
                           "arbitrary margin fixed in advance", "raw/ = sha256-verified originals (M366)", "Not M299-reproducible"]))
ok("A2 REQUIRED M337 FUEL-01/11 wording (descriptive, SoC not corrected, confounded, trip mix not a consumption trend)",
   all(x in _fxd for x in ["no cause is attributed to the pattern", "not corrected for the change in battery charge", "short-trip bands may be biased upward",
                           "not a consumption trend", "no trend test and no seasonal reading"]))
if _fx:
    _a = _fx["fuel12"]["aggregate"]
    ok("A2 REQUIRED M337 numbers equal the payload (trips/days, pooled rate, reconciliation chain)",
       f"{_a['nTrips']} trips, {_a['nDays']} days" in _fxd and f"{_fx['fuel01']['pooledAll']['est']:.2f} ({_fx['fuel01']['pooledAll']['ci95'][0]:.2f}" in _fxd
       and f"{_fx['reconciliation']['canonicalDrives']} canonical drives" in _fxd and f"{_fx['reconciliation']['analysisEligible']} analysis trips" in _fxd)
for _m in ("warm", "shoulder", "compare"):
    ok(f"A2 REQUIRED M337 cohort note present in the Fuel {_m} dump", "individual trips of the selected thermal cohort" in T.get(f"fuel__{_m}", ""))
# M339: Fuel analytics v2 wording and payload-bound numbers (Fuel All dump)
_fs = A.get("fuelStates") or {}
_fw = A.get("fuelWarmup") or {}
ok("A2 REQUIRED M339 FUEL-03 wording (temporal states, not allocations, same-bin thresholds, dwell definition, hash split not paired, speed/SoC/rpm cell-identical to the originals before M366, HV rounding of the former re-exports stated)",
   all(x in _fxd for x in ["temporal states of the logged fuel rate", "not exclusive fuel-source allocations", "thresholds of 0.5 and 1 km/h are the same bin", "dwell: a stationary run is stationary only if", "not a paired test", "cell-identical to the sha256-verified originals", "HV current and voltage in the former raw/ copies were rounded", "do not depend on the re-export rounding", "all trips are now on the sha256-verified originals", "a temporal state of the logged rate, not an allocation of fuel to the battery"]))
ok("A2 REQUIRED M339 FUEL-02 wording (associations, pointwise CI, no zero-filled continuation, confounding, method disagreement, left-censoring)",
   all(x in _fxd for x in ["The lines are associations", "pointwise 95% CI", "no zero-filled continuation", "confounded with trip length, season, speed profile and the unlogged time since the previous drive", "method disagreement of 0.1 L/100 km", "left-censored"]))
if _fs and _fw:
    _g = _fs["groups"]["all"]
    ok("A2 REQUIRED M339 numbers equal the payload (overall stationary share and CI, trips/days, left-censored count)",
       f"{_g['nTrips']} · {_g['nDays']}" in _fxd and f"{_g['stationaryShare']['est']*100:.2f}% ({_g['stationaryShare']['ci95'][0]*100:.2f}%" in _fxd
       and f"{_fw['excluded']['leftCensored']} trips already had the engine running" in _fxd)
# M342 (Cs-41): the engine-off (EV) traction text states that engine-off movement does not identify the energy source
ok("A2 REQUIRED engine-off traction text says engine-off movement does not identify the energy origin", any("Engine-off movement does not identify the energy’s origin" in t for t in T.values()))
# M343: engine-start rate (RPM onsets) wording and payload-bound numbers (Distribution/Charts tab dumps)
_esr = A.get("engineStartRate") or {}
_charts_all = T.get("charts__all", "")
if _esr:
    _pa = _esr["primary"]["all"]
    ok("A2 REQUIRED M343 headline and detector wording (RPM onsets, detector parameters, not current reversals, F10.r1 partly open, F03)",
       all(x in _charts_all for x in ["Engine-start rate (RPM onsets), pooled ratio of sums", f"{_pa['est']:.1f} RPM onsets per 100 km", "RPM onsets are not current-direction reversals; the two are different quantities",
                                      "Detector-defined count", "F10.r1 is partly open", "raw/ = sha256-verified originals (M366)", "file-boundary bookkeeping, not a cold-start measure"]))
    ok("A2 REQUIRED M343 Cold reads below minimum support with the drive count from the payload while it is below the support; once open the payload carries the Cold estimate and the below-support wording is gone",
       (f"Cold: below minimum support ({_esr['primary']['coldBelowSupport']['nDrives']} drives" in _charts_all) if not _cold_open else
       (_esr["primary"].get("cold") is not None and "Cold: below minimum support" not in _charts_all))
# M345: the Pure-Electric buffer-limit panel states that usable energy and the window budget scale with the assumed (unverified) CAP_KWH
_capv = ((A.get("constantProvenance") or {}).get("CAP_KWH") or {})
ok("A2 REQUIRED engine-off buffer-limit text says usable energy and window budget scale in proportion to the assumed CAP_KWH (value and verified flag from the payload)",
   any(f"CAP_KWH = {_capv.get('value')} kWh" in t and ("unverified" if not _capv.get("verified") else "verified") in t and "both scale in proportion to that assumed capacity and the budget fraction scales inversely" in t for t in T.values()))
# M334: Fuel tab banner and scenario wording present in every mode dump
for _m in ("all", "warm", "shoulder", "compare"):
    ok(f"A2 REQUIRED Fuel basis banner and SoC-balanced scenario wording in the Fuel {_m} dump",
       "What the fuel data are" in T.get(f"fuel__{_m}", "") and "SoC-balanced scenario" in T.get(f"fuel__{_m}", ""))
ok("A2 REQUIRED fuelContract numbers in the banner equal the payload", all(x in T.get("fuel__all", "").replace("  ", " ") for x in
   [f"present in {A['fuelContract']['coverage']['rate']['columnPresent']} of {A['fuelContract']['coverage']['nCanonical']} canonical files", f"({A['fuelContract']['lhvRatioDefinition']} = {A['fuelContract']['lhvRatio']:g})"]))
ok("A2 REQUIRED selector label reads 'Thermal cohort'", any("Thermal cohort" in t for t in T.values()))
_tq = A["torqueBySpeed"]; _zc = {}                                                                     # M630 (W1-06): the torque-chart plateau label equals the regenMin plateau of the payload
for _d in _tq:
    _zc.setdefault(_d["regenMin"], []).append(_d["speed"])
_pl = sorted([(v, z) for v, z in _zc.items() if len(z) >= 2], key=lambda x: -len(x[1]))[0]
ok("A2 REQUIRED M630 torque chart: caption states the axis, the plateau label equals the payload regenMin plateau, the clipped regen minimum is labelled",
   all(("regen minimum %s N·m in the zones %s km/h" % (_pl[0], ", ".join(_pl[1]))) in T.get("distribution__" + m, "") and "axis -180 to 160" in T.get("distribution__" + m, "") for m in ("all",))
   and all(str(_d["regenMin"]) in T.get("distribution__all", "") for _d in _tq if _d["regenMin"] < -180))
_uc = A["comparisonCube"]["urbanContrast"]["bands"]                                                   # M629 (W1-05): the Cold rows named in the Compare urban-contrast prose are the payload bands that carry a Cold value
ok("A2 REQUIRED M629 urban Cold note: every payload band with a Cold value is named with its drives and days, and the false 'no urban trips of 3 km or longer' sentence is absent",
   all(("%s (%d drives, %d days" % (b["band"], b["cold"]["nDrives"], b["cold"]["nDays"])) in T.get("highway_vs_city__all", "") for b in _uc if b.get("cold")) and any(b.get("cold") for b in _uc)
   and "Cold has no urban trips of 3 km" not in T.get("highway_vs_city__all", ""))
ok("A2 REQUIRED HVAC caveat gives the sub-15 C ambient bins with their drives and days (M843: replaces the earlier 'is limited' sentence; 358 drives are below 15 C)", any("Bins below 15 °C (drives, days):" in t for t in T.values()))

# ---------- B. prose == payload ----------
mc = A["metricConvention"]
g_over_d = f"{mc['grossThroughputKwh'] / mc['grossDischargeKwh']:.3f}"
conc = T.get("conclusions__all", "")
ok("B gross/discharge ratio in Conclusions == payload", f"= {g_over_d}× gross discharge" in conc, g_over_d)
ep = {s["key"]: s["pct"] for s in A["energyPath"]["chargeSources"]}
ok("B operating-state shares in Conclusions == energyPath",
   f"engine-off braking {ep['pure_regen']:g}%" in conc and f"braking overlap {ep['dual']:g}%" in conc, str(ep))     # M608: JS renders 27.0 as 27 (a payload share that is an exact integer)
cold = A["cRateRefLines"]["zones"]["coldBelowC"]
# M567: the Health count uses the points with a T1 sample within 3 s of the current peak (tiers cotimed / nearby of powerPeakTemperature.acViewX); late points are counted separately
_acx = A["powerPeakTemperature"]["acViewX"]
_near3 = [(_acx[p[5]]["x"], p[1]) for p in A["cRatePointsAK"] if _acx[p[5]]["tier"] in ("cotimed", "nearby")]
n_cold = sum(1 for p in _near3 if p[0] < cold)
ok("B cool-charging count in Health == cRatePointsAK within 3 s (acViewX)", f"{n_cold} of {len(_near3)}" in T.get("health__all", ""), str(n_cold))
ei = A["seasonalCharts"]["charts"]["EnergyIntensity"]["data"]
ok("B EnergyIntensity headline is the clean basis", str(ei["all"].get("eligibility","")).startswith("canonical_clean")
   and "publishedBasisSensitivity" in ei["shoulder"])
rf = A["rfDodHistogram"]
ok("B rainflow prose == payload", f"{_jsn(rf['le2PctShare'])}% of counted cycles" in conc and f"deepest reaches {_jsn(rf['maxDodPct'])}%" in conc)
dr = A["meta"]["dateRange"]
ok("B observed date range bound in Conclusions", dr in conc, dr)
cube_all = T.get("highway_vs_city__all", "")
u = (A.get("comparisonCube") or {"urbanContrast":{"bands":[{"difference":{"estimate":"__none__"}}]}})["urbanContrast"]["bands"][0]
ok("B urban contrast rendered == payload", f"Δ {u['difference']['estimate']}" in cube_all or f"Δ +{u['difference']['estimate']}" in cube_all)

# ---------- C. mode behaviour ----------
sh = T.get("highway_vs_city__shoulder", ""); wm = T.get("highway_vs_city__warm", ""); cm = T.get("highway_vs_city__compare", "")
ok("C cube follows selector (Shoulder shows 'Showing: Shoulder')", "Showing: Shoulder" in sh)
ok("C cube follows selector (Warm shows 'Showing: Warm')", "Showing: Warm" in wm)
ok("C Compare shows both cohorts", "Showing:WarmShoulder" in cm.replace(" ", ""))
# M463: follows the support state of the payload (the hard-coded >= 3 held while the shoulder cohort had unobserved non-urban classes; with the Oct 13-17 drives none is unobserved any more)
_sh_none = len({(r["m"], r["c"]) for r in (A.get("comparisonCube") or {}).get("rows", []) if r.get("k") == "shoulder" and r.get("st") == "none"})
_sh_thin = any(r.get("k") == "shoulder" and r.get("st") == "thin" for r in (A.get("comparisonCube") or {}).get("rows", []))
ok("C Shoulder non-urban classes rendered by their support state (not observed >= payload count of 'none' rows; thin rows rendered as thin)", sh.count("not observed") >= _sh_none and (not _sh_thin or "thin" in sh.lower()), f"none rows {_sh_none}")
cc = A["seasonalCharts"]["_meta"]["cohortCounts"]
ok("C Cold has no fabricated data (cold n=0 -> no cold tab dumps)", cc["cold"] > 0 or not any(k.endswith("__cold") for k in T))
# M465: once Cold meets the support rule its tab dumps must exist (dump_tabs.js renders mode 'cold') and Compare / the urban contrast must carry it, exploratory and without an interval
_cold_on = cc["cold"] >= 10 and A["cohortMeta"]["cold"]["inferenceAvailable"] is True
_cold_tabs = [k for k in T if k.endswith("__cold")]
ok("C M465 Cold tab dumps exist when the Cold cohort meets the support rule (and not otherwise)", (len(_cold_tabs) >= 9) if _cold_on else (not _cold_tabs), f"{len(_cold_tabs)} cold dumps")
_uc = ((A.get("comparisonCube") or {}).get("urbanContrast") or {})
_hvc = T.get("highway_vs_city__compare", "")
ok("C M465 Compare cube shows the Cold column with the exploratory marker, and the urban contrast states Cold as exploratory with no interval and no difference",
   (not _cold_on) or ("exploratory" in _hvc.lower() and "cold" in _hvc.lower() and any("exploratory, no interval" in t or "exploratory): point estimate only" in t for t in T.values())),
   "cold compare text")
ok("C M465 urban contrast Cold cells carry no interval and no difference in the payload", all((b.get("cold") is None) or (b["cold"].get("ci95") is None and "difference" not in b["cold"]) for b in _uc.get("bands", [])))
# M820: a leaked token is a rendered value, not the word used in prose ("... is NaN for this leg"). The single pattern lives in leak_tokens.json (shared with validate_jsdom.js through leak_tokens.js);
# any bare undefined is flagged except before behaviour/behavior, by, for, value or after "load " (M779: "an undefined value" is the verbatim wording of the bmsPowerMap monotone note), NaN next to a number, unit or punctuation slot, any Infinity and any "${".
LEAK = re.compile(json.load(open("leak_tokens.json", encoding="utf-8"))["pattern"])
leak = [k for k, t in T.items() if LEAK.search(t)]
ok("C no leaked NaN/undefined/Infinity in any tab/mode", not leak, str(leak[:4]))
# M826 (analyses/M826_spec.md Rev 2): leaf-level rules (an element's own text; shared definition leak_tokens.json "leaf") applied in Python to the candidates that dump_tabs.js writes; a missing or empty file fails.
import leaf_leaks as _LL
_lc_p = P("tabtext/_leaf_candidates.json")
_lc = json.load(open(_lc_p, encoding="utf-8")) if os.path.exists(_lc_p) else None
_lc_ok, _lc_iss = _LL.check_candidates(_lc, list(T))
ok("C M826 no leaked token at leaf level (exact NaN, undefined, Infinity, null, [object Object], Invalid Date as a whole text node; short leaf with NaN, undefined or Infinity) in any tab/mode", _lc_ok, _lc_iss[:4])

# ---------- M955 (analyses/M955_spec.md): recurrence gates for the self-audit wording classes (tools/consistency_checks.py) ----------
import consistency_checks as CC
_pstr = {"payload %d" % i: x for i, x in enumerate(LG.payload_strings(A))}
_n1, _b1 = CC.interval_wording(T)
_b1 += CC.interval_wording(_pstr)[1]
ok("M955 R1 'spans / includes / excludes zero' agrees with the printed interval in every tab/mode and payload string (at least 5 pairs read)", _n1 >= 5 and not _b1, f"{_n1} pairs; {_b1[:2]}")
import pandas as _pd955
_cold955 = int((_pd955.read_csv(P("seasonal_drive_master.csv"), usecols=["thermal_regime"], low_memory=False).thermal_regime == "cold").sum())
_b2 = CC.winter_phrases(T, _cold955) + CC.winter_phrases(_pstr, _cold955)
ok("M955 R2 no text says cold or winter data are absent while the Cold cohort holds drives (%d)" % _cold955, not _b2, str(_b2[:3]))
_code955, _ = LG.split_jsx(open("xtrail_summary.jsx", encoding="utf-8").read())
_b3 = CC.new_literals(CC.literal_drive_counts(_code955), json.load(open(os.path.join("tools", "literal_drive_counts_baseline.json"), encoding="utf-8")))
ok("M955 R3 no new typed 'N drives' literal in the dashboard code (bind the count to S.*)", not _b3, str(_b3[:5]))
_b4 = CC.empty_values(T)
ok("M955 R4 no rendered sentence with a hole where a value belongs", not _b4, str(_b4[:2]))
_n5, _b5 = CC.point_in_interval(A)
ok("M955 R5 every payload point lies inside its 95 %% interval (%d checked)" % _n5, _n5 >= 500 and not _b5, str(_b5[:3]))

# ---------- D. payload integrity ----------
ok("D no record won by a canonically invalid drive",
   all(r.get("disclosure", {}).get("winnerValidity") != "canonically_invalid" for r in A["records"]))
bad_dates = sorted({t for t in re.findall(r"20\d\d-[-0-9]{0,7}", payload_txt) if "--" in t or re.fullmatch(r"20\d\d-\d\d-", t)})
ok("D no malformed ISO date tokens", not bad_dates, str(bad_dates))
md5 = hashlib.md5(open(P("drive_master.csv"), "rb").read()).hexdigest()
ok("D seasonalCharts._meta stamped with live master", A["seasonalCharts"]["_meta"]["corpusMd5"] == md5)
ok("D no rawManifestError in artifact stamps", "rawManifestError" not in json.dumps(A["_artifactStamps"]))
for cid in ("CycleByType", "EfficiencyBands"):
    labs = [e.get("label") for e in (A["seasonalCharts"]["charts"][cid]["data"].get("shoulder") or [])]
    ok(f"D {cid} class labels canonical (no lowercase placeholders)", all(l in ("Urban", "Mixed", "Mixed Highway", "Highway") for l in labs), str(labs))

# ---------- A3 (M368): unjustified precision in rendered numbers (per-leaf records from dump_tabs.js; precision_gate.py; precision_allowlist.json) ----------
import precision_gate as PG
_lf = json.load(open(P("tabtext/_precision_leaves.json"), encoding="utf-8")) if os.path.exists(P("tabtext/_precision_leaves.json")) else None
_allow = json.load(open(P("precision_allowlist.json"), encoding="utf-8"))
ok("A3 per-leaf precision records present (dump_tabs.js wrote tabtext/_precision_leaves.json)", _lf is not None)
_viol, _orph = PG.check(_lf or [], _allow)
ok("A3 no rendered number with > 4 decimals and > 3 significant figures, and no raw p string, outside the allow-list (All/Warm/Shoulder/Compare)", not _viol,
   "; ".join(f"{t}/{m}: {x} in '{s}'" for t, m, s, x in _viol[:5]))
ok("A3 every precision allow-list entry matches a rendered leaf (no orphans)", not _orph, "; ".join(e["text"][:60] for e in _orph[:3]))
ok("A3 every precision allow-list entry names class, reason and milestone", all(e.get("class") and e.get("reason") and e.get("milestone") for e in _allow))

# ---------- A4 (M382, audit 2026-10-05 gates G3/G4/G5): text must follow the producing facts; support identity ----------
import pandas as pd
_dm4 = pd.read_csv(P("drive_master.csv"))
_norm4 = lambda t: " ".join(t.split())
_concl4 = {k: _norm4(v) for k, v in T.items() if k.startswith("conclusions__")}
_fam4 = next(f for f in A["eligibility"]["families"] if f["family"].startswith("EV traction census"))
_ev4 = A["evTraction"]
ok("A4 G3 EV census family and the EV-share estimator share ONE support (same n and km)", _fam4["n"] == _ev4["nValid"] and abs(_fam4["km"] - _ev4["kmValid"]) < 0.05,
   f"family {_fam4['n']}/{_fam4['km']} vs estimator {_ev4['nValid']}/{_ev4['kmValid']}")
_ex4 = (A.get("masterRefitAudit") or {}).get("exclusionSets") or {}
for _k4, _v4 in _ex4.items():
    if _v4.get("identicalFileSetOnCommonRows") is False and _k4 == "ens_outlier_v2":
        ok("A4 G4 a non-identical historical exclusion set renders as 'not file-identical' with its published/rebuilt counts (every Conclusions dump)",
           bool(_concl4) and all("not file-identical" in t and f"{_v4['publishedN']} published vs {_v4['rebuiltN']} rebuilt" in t for t in _concl4.values()))
_raw4 = (A.get("provenanceSensitivity") or {}).get("raw") or {}
if _raw4.get("originalsAvailable") and _raw4.get("nCanonicalHashFailing") == 0:
    ok("A4 G4 originals status: the Conclusions state that raw/ holds the sha256-verified originals (all canonical files match the manifest)",
       bool(_concl4) and all("raw/ holds the sha256-verified originals" in t for t in _concl4.values()))
_sc4 = A["eligibility"]["dataCoverage"]["signCheck"]
ok("A4 G4 sign check: categories sum to the corpus and the rendered provenance states every category count (no 'every file' claim)",
   _sc4["ok"] + _sc4["notTestable"] + _sc4["anomaly"] + _sc4["missing"] == _sc4["total"] == len(_dm4)
   and all((f"{_sc4['ok']} ok" in t and f"{_sc4['notTestable']} not testable" in t and f"{_sc4['missing']} without an energy trace" in t) for t in _concl4.values()))
_sccol4 = _dm4["sign_check"].fillna("missing").astype(str).value_counts().to_dict()
ok("A4 G3 dataCoverage.signCheck equals the master sign_check counts", (_sccol4.get("ok", 0), _sccol4.get("not_testable", 0), _sccol4.get("missing", 0)) == (_sc4["ok"], _sc4["notTestable"], _sc4["missing"]))
_dq4 = A["energyUncertaintyMC"]["grossThroughputMC"]["dataQualityNote"]
_mg4 = _dm4.set_index("file")["gross_throughput_kwh"]
if (A.get("throughputRule") or {}).get("rule") == "c1":   # M999: the Monte Carlo nominal energy is on the c1 rule
    import pandas as _pd999
    _mg4 = _pd999.read_csv("throughput_c1.csv", encoding="utf-8").set_index("file")["gross_throughput_kwh"]
ok("A4 G3 MC data-quality note: each listed contributor's nominal energy equals the master (a drive with non-zero energy is never described as zero)",
   all(abs(c["nominalKwh_1500ms"] - round(float(_mg4[c["file"]]), 4)) < 1e-9 for c in _dq4["topContributors"]))
_g4 = A["generatorTractionRecon"]
_gl4 = {g["term"]: g["value"] for g in _g4["glossary"]}
ok("A4 G5 glossary efficiency rows equal corpus.etaEng / corpus.etaBus (bound, 3 decimals)",
   _gl4.get("η_eng") == f"{float(_g4['corpus']['etaEng']):.3f}" and _gl4.get("Generator-bus/fuel ratio") == f"{float(_g4['corpus']['etaBus']):.3f}")
_sc5 = _g4["gtrClosure"]["scope"]
_note5 = A["_artifactStamps"]["generatorTractionRecon"]["computationStatusNote"]
_gtr5 = ((f"gtrClosure recomputed on the live corpus ({_sc5['nDrives']} drives" in _note5) if "carriedAtIngestion" not in _sc5
         else (f"carried at the {_sc5['carriedAtIngestion']['milestone']} set ({_sc5['carriedAtIngestion']['basisNDrives']} drives" in _note5))
ok("A4 G5 GTR stamp note describes the live closure scope (a refreshed closure is not described as carried; a carried one names its basis)", _gtr5)

# ---------- M604: regeneration Compare table equals regenDisplayV2 (rebinding only, no arithmetic) ----------
_rd = A.get("regenDisplayV2")
_cmp = T.get("charts__compare", "")
if _rd and _cmp:
    _sl = "slow"
    _all = _rd["cohorts"]["all"]["strata"][_sl]["views"]["speed"]
    _bins = [l for l in _all["order"] if not (_all["bySoc"]["allSoc"]["rows"].get(l) or {}).get("payloadOnly")]
    _miss, _nchk = [], 0
    for _c in ("warm", "shoulder", "cold"):
        _sb = _rd["cohorts"][_c]["strata"][_sl]
        _rows = _sb["views"]["speed"]["bySoc"]["allSoc"]["rows"]
        for _l in _bins:
            _r = _rows.get(_l)
            if not _r or _r.get("eff") is None:
                continue
            _nchk += 1
            _want = f"{_r['eff']:.2f} %"
            if _r.get("ci95"):
                _want += f" 95% day interval [{_r['ci95'][0]:.2f}, {_r['ci95'][1]:.2f}]"
            _want2 = f"n {_r['n']} · {_r['drives']} drives · {_r['days']} days"
            if _want not in _cmp or _want2 not in _cmp:
                _miss.append((_c, _l))
        if _sb["design"]["days"] < 5:
            _nchk += 1
            if f"exploratory, {_sb['design']['days']} calendar day" not in _cmp:
                _miss.append((_c, "exploratory note"))
    ok("A4 M604 regen Compare table: every supported/thin cell (estimate, interval, n/drives/days) and the exploratory note equal regenDisplayV2 (slow-polled, all SOC, observed)", not _miss and _nchk > 0, f"{len(_miss)} mismatches of {_nchk}: {_miss[:4]}")
    ok("A4 M604 regen Compare table: no difference or pooled column, strata never in one table",
       "Δ" not in _cmp[_cmp.find("Logger polling"):_cmp.find("Logger polling") + 9000] and "fast-polled drives only" not in _cmp and "No difference between cohorts is computed" in _cmp)
    _one = T.get("charts__warm", "")
    ok("A4 M604 regen Compare table absent in single-cohort mode", "Read the cohorts side by side within this one polling group" not in _one)

# ---------- M605: cold-coolant pack-neutral context line equals the payload (counts only, no rate/table) ----------
_cn = A.get("coldNeutralContext")
_cnt = T.get("methods__all", "")
if _cn:
    _bad = []
    for _k, _st in _cn["strata"].items():
        _b = _st["base"]
        _want = f"{_b['seconds']} s in {_b['intervals']} interval" + ("" if _b["intervals"] == 1 else "s") + f" ({_b['drives']} drive" + ("" if _b["drives"] == 1 else "s") + f", {_b['days']} day" + ("" if _b["days"] == 1 else "s") + f") (within \u00b12 A: {_st['i2Beside3']['i2']['seconds']} s)"
        if _want not in _cnt:
            _bad.append(_k)
    ok("A5 M605 cold-coolant pack-neutral line: every stratum's seconds, intervals, drives, days and the 2 A count equal coldNeutralContext", not _bad and "Fueled (app-calculated), cold-coolant, high-SoC, pack-neutral engine context" in _cnt, f"mismatch: {_bad}")
    ok("A5 M605 label: line states the payload label and no rate or share is rendered", all(v["finalLabel"] == "candidate, not supported" for v in _cn["strata"].values()) == ("engine context: candidate, not supported." in _cnt) and not any(v["conditionalRate"]["computed"] for v in _cn["strata"].values()))

# ---------- M606: thermal provenance line equals the payload and its intake-air numbers equal the M361 Overview note ----------
_tp = A.get("thermalProvenance")
_tt = T.get("thermal__all", "")
if _tp:
    _ia = _tp["channels"]["intake"]["epoch"]
    _mi = (A.get("meta") or {}).get("intakeAir") or {}
    _want = f"HV-battery intake air logged on {_ia['nValid']} drives ({_ia['firstValidDate']} to {_ia['lastValidDate']}); empty on the {_ia['nAfterLastValid']} drives since (logging fact; the owner reports a battery software update as the cause, which the logs cannot confirm)."
    ok("A6 M606 provenance line: intake-air counts and dates equal thermalProvenance", _want in _tt, "line missing or different")
    ok("A6 M606 provenance line: intake-air numbers equal meta.intakeAir (M361 Overview note)", (_ia["nValid"], _ia["lastValidDate"], _ia["nAfterLastValid"]) == (_mi.get("nDrivesValid"), _mi.get("lastValidDate"), _mi.get("nDrivesAfterLastValid")))
    _bad = []
    for _k, _lab in (("engineCoolant", "Engine coolant"), ("hvCoolant", "HV coolant")):
        for _s, _b in _tp["channels"][_k]["byStratum"].items():
            if f"{_b['flags'].get('ok', 0)}/{_b['nDrives']} " + {"fast": "fast-polled", "slow": "slow-polled", "unknown": "without a cadence label"}.get(_s, _s) not in _tt:
                _bad.append((_k, _s))
    ok("A6 M606 provenance line: coolant ok counts per cadence group equal thermalProvenance (all groups shown)", not _bad, f"mismatch: {_bad}")
    ok("A6 M606 provenance line: no cause or freshness claim", "freshness not observable" in _tt and "which the logs cannot confirm" in _tt and bool(_tp.get("ownerStatement")))

# ---------- A7 (M682): the early-versus-late cell-spread display equals earlyLateContrast (Y2 only; the 95 % interval only beside the 98.33 % one; nothing for Y3) ----------
_el = A.get("earlyLateContrast") or {}
_ely = (_el.get("outcomes") or {}).get("Y2") or {}
_elv = _ely.get("intervalV2") or {}
if _elv.get("status") == "interval with simulated coverage":
    _eh = T.get("health__all", "")
    _ea = _ely["pathA"]
    _f1 = lambda x: f"{x:.1f}"
    _want = [f"{_f1(_ea['estimate'])} mV", f"95% [{_f1(_elv['ci95'][0])}, {_f1(_elv['ci95'][1])}] mV", f"98.33% [{_f1(_elv['ci98_33'][0])}, {_f1(_elv['ci98_33'][1])}] mV",
             f"{_ea['nEarlyDrives']} early drives on {_ea['nEarlyDays']} days", f"{_ea['nLateDrives']} late drives on {_ea['nLateDays']} days", f"{_ea['matchedLateDrives']} late drives matched", f"Late minus early, matched state bins: {_ea['estimate']:+.1f} mV".replace("+", "+"),
             "weights recomputed per deletion, 98.33%", "no coverage study) " + ("excludes" if (_ely["pathB"]["primaryMatchedSupport"]["ci98_33"][0] > 0 or _ely["pathB"]["primaryMatchedSupport"]["ci98_33"][1] < 0) else "includes") + " zero at 98.33%"]
    _miss = [w for w in _want if w not in _eh]
    ok("A7 M682 early-versus-late cell-spread display: estimate, both intervals, window counts and matched drives equal earlyLateContrast (Y2)", not _miss, f"missing: {_miss}")
    ok("A7 M682 display: 98.33% interval stated beside the 95% one; no display of the median pack voltage or the resistance proxy contrast",
       "98.33%" in _eh and "Early versus Late Drives in Matched State Bins: Loaded Cell Spread" in _eh.replace("EARLY VERSUS LATE DRIVES IN MATCHED STATE BINS: LOADED CELL SPREAD", "Early versus Late Drives in Matched State Bins: Loaded Cell Spread") and "median pack voltage" not in _eh.split("Early versus Late Drives")[1][:4000].lower().replace("the median pack voltage is not displayed", ""))

# ---------- A7 (M689): the early-versus-late display is HIDDEN whenever its interval is not the supported "interval with simulated coverage" (stale coverage study, no study, no admissible construction, slow-only) ----------
if _elv and _elv.get("status") != "interval with simulated coverage":
    _eh2 = T.get("health__all", "").lower()
    ok("A7 M689 early-versus-late display hidden: interval status '" + str(_elv.get("status")) + "' is not the supported status, so neither the section title nor a mV estimate line is rendered",
       "early versus late drives in matched state bins" not in _eh2 and "late minus early, matched state bins" not in _eh2)
elif _elv:
    ok("A7 M689 early-versus-late display shown only with the supported interval status (guard present in the rendered tab)", "late minus early, matched state bins" in T.get("health__all", "").lower())

# ---------- A7 (M683, M958): the counter-continuity table equals betweenDriveLogging; the dash-odometer comparison equals dashOdometerCoverage ----------
_bd = A.get("betweenDriveLogging") or {}
_dc = A.get("dashOdometerCoverage") or {}
ok("A7 M958 dashOdometerCoverage present", bool(_dc.get("intervals")))
if _bd.get("months") and _dc.get("intervals"):
    _ov = T.get("overview__all", "")
    _w, _t = _bd["window"], _dc["total"]
    _need = [f"the app's distance counter rose by {_w['odometerAdvanceKm']:.1f} km during logged drives (logged distance {_w['loggedKm']:.1f} km)", f"It rose by a further {_w['unloggedGapKm']:.1f} km in {_w['nGapSteps']} gaps",
             f"the logs cover {100 * _t['share']:.1f}% of the distance on the dash odometer ({_dc['nIntervals']} intervals, {_dc['nDrives']} drives on {_dc['nLoggedDays']} logged days). The odometer advanced {_t['dashKm']} km, and the logged drives of those days cover {_t['loggedKm']:.1f} km"]
    for _m in _bd["months"]:
        _lab = (" (" + ", ".join(_m["labels"]) + ")") if _m.get("labels") else ""
        _need.append(f"{_m['month']}{_lab}{_m['nDrives']}{_m['nDrivingDays']} / {_m['nCalendarDays']}{_m['loggedKm']:.1f}{_m['odometerAdvanceKm']:.1f}{_m['unloggedGapKm']:.1f} ({_m['nGapSteps']})")
    for _r in _dc["intervals"]:
        _need.append(f"{_r['from']} to {_r['to']}{' *' if _r['derivedEnd'] else ''}{_r['dashKm']}{_r['loggedKm']:.1f}{100 * _r['share']:.1f}%")
    _miss = [x for x in _need if x not in _ov]
    ok("A7 M958 display: counter-continuity sentence and month rows, dash comparison sentence and every interval row equal the payload", not _miss, f"missing: {_miss[:3]}")
    ok("A7 M958 display: the interval sums equal the total and the not-in-logs remainder is not called measured unlogged driving",
       sum(r["dashKm"] for r in _dc["intervals"]) == _t["dashKm"] and abs(sum(r["loggedKm"] for r in _dc["intervals"]) - _t["loggedKm"]) <= 0.06 * _dc["nIntervals"] and f"The remaining {_t['notInLogsKm']:.1f} km are not a measurement of driving without the logger" in _ov)

# ---------- A7 (M684): the exposure-vector display equals exposureVector (every temperature bin row, the screens S1-S4, the caption figures; no share interval, S5 not shown) ----------
_ev = A.get("exposureVector") or {}
if _ev.get("Q1_Q2_Q4_clean"):
    _eh2 = T.get("health__all", "")
    _need = [f"{_ev['Q6_totals']['ahThroughputAll']:.1f} Ah throughput in {_ev['population']['nWithIvPairs']} drives on {_ev['population']['nDaysAll']} days", f"{_ev['Q6_totals']['ahThroughputPerDrivingDay']:.1f} Ah per driving day",
             f"the {_ev['population']['nCanonicalClean']} canonical-clean drives on {_ev['population']['nDaysClean']} days"]
    for _b in _ev["Q1_Q2_Q4_clean"]["bins"]:
        if (_b["nDrives"] > 0 and _b["status"] != "not shown") or _b["bin"] == "unassigned":
            _need.append(f"{_b['bin']}{_b['ahDischarge']:.1f}{_b['ahCharge']:.1f}{_b['ahThroughput']:.1f}{100 * _b['shareOfThroughput']:.1f}%{_b['hours']:.1f}{_b['nDrives']} / {_b['nDays']}{_b['status']}")
        else:
            _need.append(f"{_b['bin']}not shown ({_b['nDrives']} / {_b['nDays']} drives / days)" if _b["nDrives"] > 0 else f"{_b['bin']}not observed at this support")
    for _k, _s in _ev["Q5_screens_clean"]["primary"].items():
        if _s["status"] != "not shown":
            _need.append(f"{_k}: {_s['definition']}{_s['ah']:.1f}{100 * _s['share']:.1f}%{_s['nDrives']} / {_s['nDays']}{_s['status']}")
        else:
            _need.append(f"{_k}: {_s['definition']}not shown{_s['nDrives']} / {_s['nDays']}{_s['status']}")
    _miss = [x for x in _need if x not in _eh2]
    ok("A7 M684 exposure-vector display: caption figures, every temperature-bin row and every screen row equal exposureVector", not _miss, f"missing: {_miss[:3]}")
    ok("A7 M684 display: counted exposure not damage, no share interval displayed, S5 hidden when not shown",
       "not lifetime exposure and not an ageing estimate" in _eh2 and "Intervals for the shares are not displayed (no coverage study has been run on them)" in _eh2 and "Nothing is extrapolated to colder packs" in _eh2 and "S3 reading:" in _eh2 and "|I| / 5 A" not in _eh2)

# ---------- A7 (M685): the seasonal-fits display equals seasonalFits (Q1 to Q3 estimates, intervals, the priors printed beside, held-out skill; Q4 not displayed) ----------
_sf = A.get("seasonalFits") or {}
if _sf.get("Q3"):
    _th = T.get("thermal__all", "")
    _q1, _q2, _q3 = _sf["Q1"]["primary"], _sf["Q2"]["primary"], _sf["Q3"]["primary"]
    _ho = _sf["Q3"]["heldOut"]; _pr = _sf["Q1"]["priorM28CompareConsumptionSlope"]["prior"]
    _need = [f"Estimated from {_sf['data']['support']['nDrives']} drives on {_sf['data']['support']['nDays']} days",
             f"{_q1['estimate']:.4f}; fractional {_sf['Q1']['fractionalSlopePerC']['estimate']:.4f}; across the sensitivities", f"[{_q1['ci95'][0]:.4f}, {_q1['ci95'][1]:.4f}]",
             f"{_q2['estimate']:.3f}; across the sensitivities", f"[{_q2['ci95'][0]:.3f}, {_q2['ci95'][1]:.3f}]",
             f"{_q3['tauH']:.2f} h; across the sensitivities", f"[{_q3['ci95'][0]:.2f}, {_q3['ci95'][1]:.2f}] h",
             f"{_ho['skillVsBetterReference']['estimate']:.3f}; skill = 1 - MAE model / MAE reference; MAE {_ho['maeModelC']:.2f} deg C vs persistence {_ho['maePersistenceC']:.2f}, full relaxation {_ho['maeFullRelaxationC']:.2f}",
             "A positive value means colder drives use more battery Ah per km"]      # M852: the M28 prior band, its overlap statement and the retention-band gaps are no longer displayed
    _miss = [x for x in _need if x not in _th]
    ok("A7 M685 seasonal-fits display: support counts, Q1 to Q3 estimates and intervals, and the held-out skill equal seasonalFits (the M28 prior rows were removed in M852)", not _miss, f"missing: {_miss[:3]}")
    ok("A7 M685 display: associations not effects, Q4 not displayed, sampling variability only",
       "never temperature effects" in _th and "(Q4) is not displayed" in _th and "no coverage study" in _th and "exposure index is not a life" not in _th)

# ---------- A7 (M688): the parked-time display equals parkedTimeBudget (window hours, bands, cold and hot hours with their grid ranges, gap-class rows, endpoint check, known-error sentence) ----------
_pt = A.get("parkedTimeBudget") or {}
if _pt.get("B3"):
    _th = T.get("thermal__all", "")
    _ac, _w, _b3, _fl = _pt["accounting"], _pt["window"], _pt["B3"], _pt["flags"]
    _need = [f"Window of {_ac['windowHours']:.1f} h from the first key-on to the last key-off ({_w['nDrives']} drives): {_ac['drivingHours']:.1f} h of driving are logged; {_ac['parkedAssignedHours']:.1f} h are parked time in {_w['nGapsAssigned']} gaps",
             f"{_ac['unassignedGapHours']:.1f} h in {_w['nGapsUnassigned']} gaps have no end-of-drive pack temperature",
             f"{_fl['parkedHoursShare']*100:.1f}% of the parked hours lie in gaps of 12 h or longer", f"{_fl['coldHoursInGapsOf36hOrLonger']:.1f} h of the modelled parked hours below 10 deg C lie in gaps of 36 h or longer"]
    for _k, _lab in (("cold10", "below 10 deg C"), ("cold15", "below 15 deg C"), ("hot35", "at 35 deg C or more"), ("hot40", "at 40 deg C or more")):
        _g = _b3[_k]["grid"]
        _need.append(f"modelled parked hours {_lab}{_b3[_k]['primary']:.1f} h{_g['min']:.1f} to {_g['max']:.1f} h; low end: ")
    for _r in _pt["B1"]["bands"]:
        if True:   # M843 (owner request 2026-12-06): every band, including the sub-zero one below the support floor, is drawn and tabled
            _need.append(f"{_r['band']}{_r['drivingCleanHours']:.2f}{_r['parkedModelledHours']:.1f}{_r['grid']['min']:.1f} to {_r['grid']['max']:.1f} h{_r['nGaps']} / {_r['nDays']}{'below the support floor, exploratory' if _r['status'] == 'not shown' else _r['status']}")
    for _c, _v in _pt["B4"]["byClass"].items():
        if "maeModelC" in _v:
            _need.append(f"{_c}{_v['n']}{_v['maeModelC']:.2f}{_v['maePersistenceC']:.2f}{_v['maeFullRelaxationC']:.2f}{_v['signedBiasModelC']:.2f}{'yes' if _v['modelBeatsBetterReference'] else 'no'}{_v['placeboMae5thPercentileC']:.2f}{'yes' if _v['skillDropsUnderPlacebo'] else 'no'}")
    _miss = [x for x in _need if x not in _th]
    ok("A7 M688 parked-time display: window hours, bands, cold and hot hours with their grid ranges, the share in long gaps and the endpoint check equal parkedTimeBudget", not _miss, f"missing: {_miss[:3]}")
    ok("A7 M688 display: modelled not measured, endpoint-checked only, ranges are a grid not an interval, bands below 5 C drawn as exploratory (M843) with the warm-bias caveat, mixed sensors not summed",
       "modelled, not measured" in _th and "Endpoint-checked only" in _th and "not a confidence interval" in _th and "not a statement that the pack was never that cold" in _th and "not summed into one total" in _th and "(owner statement 2026-11-16)" in _th and "drawn as exploratory, including the sub-zero band" in _th and "validated only" not in _th)

# ---------- A7 (M715): the legacy-scenario note and the Thermal time-constant wording equal the payload blocks exposureScenarios and restartTemperature ----------
_xs, _rt = A.get("exposureScenarios") or {}, A.get("restartTemperature") or {}
if _xs and _rt:
    _co, _th2 = T.get("conclusions__all", ""), T.get("thermal__all", "")
    _fmt = lambda v: f"{int(v + 0.5):,}"                                               # JS Math.round + toLocaleString("en-US")
    _pr = _xs["integrationRule"]["S2_projectRule"]
    _g, _km = _pr["gtc_5Ah_rated"], _pr["annual_km"]
    _m2 = _rt["parkModel"]["M2_fullSample_nonFlagged"]
    _tau = f"τ ≈ {_m2['tau_h']} h (95% interval [{_m2['tauCi'][0]}, {_m2['tauCi'][1]}] h"
    ok("A7 M715 legacy-scenario note: the day-block figures equal exposureScenarios (project integration rule), the cold results are stated as NOT SUPPORTED, no ageing claim",
       f"for a balanced year of about {_fmt(_km[0])} km" in _co and f"are about {_fmt(_g[0])} [{_fmt(_g[1])}, {_fmt(_g[2])}] for one realised year" in _co and "Legacy scenario basis." in _co and "NOT SUPPORTED" in _co
       and "not an ageing or end-of-life estimate" in _co and "assumption spread not included" in _co)
    ok("A7 M715 Thermal wording: the parked-cooling time constant equals restartTemperature (one-state model), no heating-versus-cooling asymmetry or ratio is claimed",
       _tau in _th2 and "no ratio between them is drawn" in _th2 and "asymmetric time constant" not in _th2 and "slower cooling" not in _th2)
    ok("A7 M715 parked-time note: the restart-pair time constant equals restartTemperature and the primary is attributed to the seasonal fit (D-05)",
       f"gives τ ≈ {_m2['tau_h']} h (95% interval [{_m2['tauCi'][0]}, {_m2['tauCi'][1]}] h; modelled, one window)" in _th2 and "owner decision D-05" in _th2)

print(f"\nSEMANTIC GATE: {len(passes)} passed, {len(fails)} failed")
sys.exit(1 if fails else 0)
