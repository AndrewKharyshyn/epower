#!/usr/bin/env python3
"""release_check.py (M284, hardened M290) - clean-environment release gate for the front-end / derived-artefact layer.

Stages the DECLARED input set FLAT (the project layout) into a fresh temp dir, then: `npm ci`, rebuild
xtrail_dashboard.html, validate_jsdom.js, test_cold_fixture.js, the Python suites, derived-artefact drift gates
(post-step is a no-op on shipped arrays; cohort_arrays.json regenerates byte-identically) and HTML assertions.

Scope (stated, not implied): it does NOT rebuild drive_master.csv from the 410 raw CSVs (raw->master clean-room
rebuild is an OPEN item) and does not run the ML16 determinism harness (see ml16_determinism_check.py).
Suites whose declared inputs are absent are reported SKIPPED - never PASS.
Run from the work tree or a flat project checkout:  python3 release_check.py

M290 (audit 2026-09-22) hardening - "make the release tests authoritative":
  * The old `"assumptions registry marker present": "data-assumptions-registry" in html` check was a FALSE-GREEN:
    build_html.js inlines the transpiled JSX component source into a <script>, so the `data-assumptions-registry`
    attribute string is present in xtrail_dashboard.html whether or not S.assumptionsRegistry has any entries
    (the component returns null at RUNTIME when empty). The gate therefore passed a release whose users saw no
    table. It is replaced by (a) a payload-SCHEMA assertion here and (b) a rendered-DOM row-count assertion in
    validate_jsdom.js (which actually executes React in jsdom).
  * Added payload data-integrity assertions that catch the two live defects this audit confirmed: a GTR glossary
    whose values disagree with generatorTractionRecon.corpus (stale f_gen 0.602 vs live 0.488), and malformed ISO
    date tokens produced by the fn[:8] day-key bug (fixed at source in compute_summary_arrays._day_key).
"""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile, time
TIMINGS = []
from pathlib import Path

SRC = Path(os.environ.get("XT_WORK", Path(__file__).resolve().parent))
SEARCH = [SRC, SRC / "claude", SRC / "seasonal", SRC / "track3", SRC / "track4"]
REQUIRED = ["leak_tokens.json", "throughput_rule.py", "throughput_c1.csv", "leak_tokens.js", "xtrail_summary.jsx", "summary_arrays.json", "summary_config.json", "energy_uncertainty_mc.json", "odometer_anomalies.json", "ah_throughput.csv", "timing_support.csv", "powerfade_density.csv", "engine_runtime_sidecar.csv", "engine_runtime_sidecar.csv.codekey", "highway_share.csv", "highway_states.csv", "stopgo_per_drive.csv", "heatsoak_pair_delta.csv", "cell_spread_weekly_frame.csv", "steady_load_spread.csv", "steady_load_contexts.csv", "resistance_joint_sidecar.csv", "resistance_joint_sidecar.csv.codekey", "degradation_trends.py", "build_html.js", "validate_jsdom.js",
            "test_cold_fixture.js", "test_ambient_table.js", "test_gtr_gate.js", "test_fuel_tab.js", "test_regen_axes.js", "test_warmup_chart.js", "package.json", "package-lock.json", "drive_master.csv", "battery_temp_extremes.csv", "originals_manifest.json", "raw_manifest.json", "soc_patterns.json",
            "seasonal_core.py", "seasonal_adjust.py", "test_seasonal_adjust.py", "cohort_arrays.py", "cohort_arrays.json",
            "seasonal_drive_master.csv", "seasonal_dependency.json", "raw_temperature_triplets.csv",
            "project_paths.py", "derived_literals.py", "build_assumptions_registry.py", "model_constants.py",
            "patch_m284_data.py", "test_assumptions_registry.py", "refresh_seasonal_kpis.py", "records_resistance.py",
            "records_rainflow.py", "cohort_distributions.py", "test_track4.py", "apply_m284_post.sh",
            "dump_tabs.js", "semantic_gate.py", "test_cohort_rates.py", "records_disclosure.py", "sample_bounds.py", "f03_provenance_flag.py", "f03_provenance.json", "language_gate.py", "eligibility.py", "precision_gate.py", "precision_allowlist.json", "fuel_contract_flag.py", "fuel_contract.json", "fuel_recon_master.csv", "data_health.json", "drive_mass.csv", "drive_mass_meta.json"]
TOOLS_REQUIRED = ["consistency_checks.py", "fast_parse.py", "throughput_frame.py", "literal_drive_counts_baseline.json", "changelog_io.py", "refresh_meta_sources.py", "intake_air_block.py", "odometer_check.py", "ah_throughput.py", "timing_support.py", "powerfade_equivalence.py", "engine_runtime.py", "highway_share.py", "highway_states.py", "example_traces.py", "stopgo_per_drive.py", "heatsoak_delta.py", "cell_spread_weekly.py", "steady_load_spread.py", "m573_cell_spread_step.py", "dependence_sensitivity.py", "resistance_joint_matrix.py", "stamp_common.py", "day_bootstrap.py", "exposure_frame.py", "stamp_basis.py", "m438_weights_check.py", "regime_reader.py", "leaf_leaks.py", "local_gap.py", "capacity_ref.py", "drive_mass.py", "mass_sensitivity.py", "belt_mass.py", "prune_carried.py", "io_trace.py", "cloud_registration.py", "cloud_import.py", "cloud_refresh.py", "carried_register.py", "carried_blocks.json", "mynissan_import.py", "study_refresh.py"]   # M419: semantic_gate imports stamp_basis.check; called by apply_m284_post.sh (M355; M361 imports intake_air_block)
OPTIONAL = ["warm_baseline_freeze.json", "event_ledger.json", "compute_seasonal.py", "seasonal_config.json",
            "seasonal_arrays.json", "test_seasonal.py"]
LEGACY_NEEDS = ["test_seasonal.py", "compute_seasonal.py", "seasonal_config.json", "seasonal_arrays.json",
                "warm_baseline_freeze.json", "event_ledger.json"]
PY_TESTS = ["test_seasonal_adjust.py", "test_seasonal.py", "test_assumptions_registry.py", "test_track4.py", "test_cohort_rates.py"]
fails, notes = [], []

def find(name):
    for d in SEARCH:
        if (d / name).is_file(): return d / name
    return None

def run(cmd, cwd, label=None, must=True):
    exe = shutil.which(str(cmd[0])) if sys.platform == "win32" else None       # Windows: npm/node resolve to .cmd/.exe shims
    env = None
    if sys.platform == "win32":     # repo bytes are LF; Windows text-mode writes would make byte-identity checks (post-step no-op) fail on CRLF
        shim = str(Path(__file__).resolve().parent / "tools" / "eol_shim")
        env = dict(os.environ, PYTHONPATH=shim + (os.pathsep + os.environ["PYTHONPATH"] if os.environ.get("PYTHONPATH") else ""),
                   PYTHONUTF8="1")
    _t0 = time.monotonic()
    r = subprocess.run([exe, *cmd[1:]] if exe else cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    ok = r.returncode == 0
    TIMINGS.append((round(time.monotonic() - _t0, 1), (label or " ".join(map(str, cmd)))[:90]))       # M671 (P-06): wall-clock per step, printed at the end; instrumentation only
    print(("PASS " if ok else "FAIL ") + (label or " ".join(map(str, cmd))))
    if not ok:
        print((r.stdout + r.stderr)[-1500:])
        if must: fails.append(label or " ".join(map(str, cmd)))
    return r

def md5(p): return hashlib.md5(Path(p).read_bytes()).hexdigest()

# ── M290: payload-integrity helpers (assert rendered CONTENT / schema, not source strings) ──
def _approx(a, b, tol=0.01):
    try: return abs(float(a) - float(b)) <= tol
    except (TypeError, ValueError): return False

def _bad_date_token(tok):
    # A year-prefixed date-like token is malformed if it has a doubled separator
    # ('2026--0-9-') or a trailing separator with no day ('2026-09-'). Numeric
    # ranges like '2000-2400' (rpm) are NOT flagged: they lack a second '-'.
    if "--" in tok: return True
    if re.fullmatch(r"20\d\d-\d\d-", tok): return True
    return False

def _scan_dates(o):
    out = []
    if isinstance(o, dict):
        for v in o.values(): out += _scan_dates(v)
    elif isinstance(o, list):
        for v in o: out += _scan_dates(v)
    elif isinstance(o, str):
        for tok in re.findall(r"20\d\d-[-0-9]{0,7}", o):
            if _bad_date_token(tok): out.append(tok)
    return out

def payload_checks(arrays_path):
    """Content/schema assertions on summary_arrays.json (M290). Returns {label: bool}."""
    sa = json.load(open(arrays_path, encoding="utf-8"))
    checks = {}

    # (1) assumptions registry: SCHEMA, not a source marker. 15 typed entries, each with the fields the
    #     AssumptionsRegistryTable renders. (Rendered-DOM row count is asserted in validate_jsdom.js.)
    reg = sa.get("assumptionsRegistry") or {}
    entries = reg.get("entries") or []
    checks["assumptions registry schema (15 typed entries in payload)"] = (
        reg.get("nEntries") == 15 and len(entries) == 15
        and all(all(k in e for k in ("id", "label", "value", "klass", "verified")) for e in entries))

    # (2) GTR glossary must agree with generatorTractionRecon.corpus (catches the stale f_gen 0.602 / buffer 0.398).
    gtr = sa.get("generatorTractionRecon") or {}
    corp = gtr.get("corpus") or {}
    gl = {g.get("term"): g.get("value") for g in gtr.get("glossary", [])}
    gloss_ok = True
    if "f_gen" in gl and not _approx(gl["f_gen"], corp.get("fGen")): gloss_ok = False
    tb = gl.get("Generator-bus/fuel ratio")      # M471: the term of corpus.etaBus (the pre-M332 term "η tank→bus" is a forbidden wording)
    if tb is not None and not _approx(tb, corp.get("etaBus")): gloss_ok = False
    bb = gl.get("Battery-buffer share")
    if bb is not None and corp.get("fGen") is not None and not _approx(bb, 1 - float(corp["fGen"])): gloss_ok = False
    checks["GTR glossary consistent with corpus (no stale f_gen/buffer)"] = gloss_ok

    # (3) M291 audit B7: a zero-observation cohort must be null (or a status object) on every chart — never a
    #     non-null list of label-only entries (the EfficiencyBands.cold zero-as-real placeholder). A "label-only"
    #     cold entry is a dict that carries a label but no numeric datum and no explicit n/status.
    def _label_only(e):
        if not isinstance(e, dict): return False
        data_keys = set(e.keys()) - {"label", "key", "color", "name"}
        return not data_keys  # a bare {label:...} with nothing else
    b7_ok = True
    for name, chart in (sa.get("seasonalCharts", {}).get("charts", {}) or {}).items():
        if not isinstance(chart, dict): continue
        d = chart.get("data")
        cold = d.get("cold") if isinstance(d, dict) else None
        if isinstance(cold, list) and cold and all(_label_only(e) for e in cold):
            b7_ok = False
    checks["cold cohort null-with-reason everywhere (no label-only zero-as-real)"] = b7_ok

    # (4) M291 audit B8: every dataset-extremes record carries a disclosure contract (eligibility rule +
    #     excludedByCap), and any record that excluded drives by a cap also discloses the raw pre-cap extremum.
    recs = sa.get("records") or []
    b8_ok = bool(recs) and all(
        isinstance(r.get("disclosure"), dict)
        and "eligibilityRule" in r["disclosure"] and "excludedByCap" in r["disclosure"]
        and (r["disclosure"]["excludedByCap"] == 0 or "rawExtremum" in r["disclosure"])
        for r in recs)
    checks["records disclosure contract present (no silent sane_max drops)"] = b8_ok

    # (5) M313 standing rule: new drives are added to the "Sessions (grouped by phase)" ledgers (sessionGroups and sessions) on EVERY
    #     ingestion (tools/extend_session_ledgers.py). The newest corpus date must be covered in both ledgers and no ledger row may
    #     disagree with the master (the historical Sep 04-11 window was backfilled in M313).
    import datetime as _dt
    sla = sa.get("sessionLedgerAudit") or {}
    try:
        newest = _dt.datetime.strptime(sa["meta"]["dateRange"].split("–")[-1].strip(), "%b %d, %Y").date().isoformat()
    except Exception:
        newest = None
    checks["session ledgers cover the newest drive date and agree with the master (M313)"] = bool(
        newest and sla and all(newest not in ((sla.get(k) or {}).get("datesUncovered") or []) and (sla.get(k) or {}).get("nMismatched") == 0
                               for k in ("sessions", "sessionGroups")))

    # (5a) M852: the All-year model block (tools/allyear_payload.py, ingestion stage allyear_model) is present, keyed to the LIVE master MD5 and to the frozen
    #      spec text (a stale block after an ingestion, or after a spec edit without a rebuild, fails here), carries its labels, and holds no life-in-years wording.
    aym = sa.get("allYearModel") or {}
    _ay_prov = aym.get("provenance") or {}
    try:
        _ay_master = hashlib.md5((Path(SRC) / "drive_master.csv").read_bytes()).hexdigest()
        _ay_spec = hashlib.sha256((Path(SRC) / "analyses" / "M852_spec.md").read_bytes()).hexdigest()
    except Exception:
        _ay_master = _ay_spec = None
    checks["All-year model block present, keyed to the live master and the frozen spec, labelled, no life-in-years wording (M852)"] = bool(
        aym and _ay_master and _ay_prov.get("masterMd5") == _ay_master and _ay_prov.get("specSha256") == _ay_spec
        and bool((aym.get("labels") or {}).get("mixLabel")) and bool((aym.get("labels") or {}).get("stressLabel"))
        and not any(w in json.dumps(aym).lower() for w in ("years to end of life", "battery life", "typical year", "average driver")))

    # (5a2) M876: the legacy socHysteresis block reads the one engine On/Off rule (rpm > 400) and carries the labelled former rpm > 500 sensitivity (`former500`, frozen in analyses/M876_former500.json and restored by the ingestion
    #       stage tools/m876_former500.py: the arrays rebuild drops spliced leaves, so a whole-file rewrite with the stage skipped would otherwise lose it silently); no 500-gate wording outside former500.
    sh_ = sa.get("socHysteresis") or {}
    f5_ = sh_.get("former500") or {}
    try:
        _f5_sha = hashlib.sha256((Path(SRC) / "analyses" / "M876_former500.json").read_bytes()).hexdigest()
        _f5_rec = (Path(SRC) / "analyses" / "M876_former500.sha256").read_text(encoding="utf-8").strip()
    except Exception:
        _f5_sha = _f5_rec = None
    checks["socHysteresis at the one engine On/Off rule with the labelled former500 sensitivity present and its archive intact (M876)"] = bool(
        sh_ and "rpm>400)" in str(sh_.get("methodology", "")) and f5_ and "rpm>500)" in str(f5_.get("methodology", "")) and f5_.get("startRatioClustered") and f5_.get("decimationBracket")
        and _f5_sha and _f5_sha == _f5_rec
        and "rpm>500" not in json.dumps({k: v for k, v in sh_.items() if k != "former500"}).replace(" ", ""))

    # (5b) M749: the additive cloud cross-check block (tools/cloud_payload.py, ingestion stage cloud_payload) is present, carries its status, basis and the three note items, X1 stays held back, and no
    #      cloud kilometre, hour or odometer value is in it (a whole-file arrays rewrite with the stage skipped would otherwise drop the key silently).
    cc = sa.get("cloudCrossChecks") or {}
    checks["cloud cross-check block present with status, basis and notes X1-X4 (M749, M760, M766)"] = bool(
        cc and cc.get("status") == "auxiliary; not an article figure" and bool(cc.get("basis"))
        and all(cc.get(k) for k in ("x2BetweenDriveLogging", "x3Ambient", "x4Timestamps", "sourceSha256")) and bool(cc.get("x1LoggedDistance")) and str((cc.get("x1LoggedDistance") or {}).get("ruleLabel", "")).startswith("revised rule P")
        and all(str((cc.get(k) or {}).get("basisLabel", "")).startswith("basis: ") for k in ("x1LoggedDistance", "x2BetweenDriveLogging", "x3Ambient", "x4Timestamps"))
        and str(cc.get("basis", "")).startswith(("mixed basis", "basis: ")) and isinstance(cc.get("carriedNotes"), list) and bool((cc.get("x3Provenance") or {}).get("inputFingerprint"))
        and not any(w in json.dumps(cc) for w in ("total_km_cloud", "netCloudOdometerGainKm", "lowerBiasedCloudTotal", "cloudLastOdoKm", "cloudPlusLogged", "bracketsReading")))

    # (5b1) M930a (Director C5): the M776 cross-reference to M739 names the file used, its role and master, reproduces the M739 digest and carries the aligned population (same span, same OBD window set); the legacy -3.9 % comparison key is gone
    _x = (sa.get("cloudMonthlyCoverage") or {}).get("crossReferenceM739") or {}
    checks["M776 cross-reference to M739 is digest-reproduced, role auxiliary, aligned population stated, legacy relativeDifference absent (M930a)"] = bool(
        _x and _x.get("digestReproduced") is True and _x.get("m739Role") == "auxiliary" and _x.get("m739Units") == _x.get("recomputedUnits") and _x.get("m739File") and _x.get("m739MasterMd5")
        and isinstance(_x.get("alignedUnits"), int) and isinstance(_x.get("alignedRelativeDifference"), float) and "relativeDifference" not in _x and "alignmentRule" in _x)

    # M913: basis labels are read from the payload (staleness.corpusDrives / refreshedAt) instead of milestone-specific strings that had to be extended at every refresh
    def _basis_names_corpus(blk, fmt):
        n = (blk.get("staleness") or {}).get("corpusDrives")
        return isinstance(n, int) and not isinstance(n, bool) and (fmt % n) in str(blk.get("basis"))

    def _refresh_label_in_basis(blk):
        """A recomputed block states in its basis the milestone that refreshed it: staleness.refreshedAt (when the stamp carries one) must be named there."""
        r = (blk.get("staleness") or {}).get("refreshedAt")
        return r is None or (isinstance(r, str) and re.fullmatch(r"M\d+", r) is not None and ("refreshed at %s" % r) in str(blk.get("basis")))

    # (5b2) M758: the carried heat-soak gap sensitivity block is present with its basis, labels and staleness fields, and its numbers equal the registered result leaf by leaf (tools/heatsoak_gap_payload.py --check).
    #       A stale basis (live master differs from the registered one) never fails the gate: it is disclosed on the page.
    hg = sa.get("heatSoakGapSensitivity") or {}
    try:
        import subprocess as _sp
        _hg_eq = _sp.run([sys.executable, str(Path(SRC) / "tools" / "heatsoak_gap_payload.py"), "--check"], capture_output=True, cwd=str(SRC), env=dict(os.environ, PYTHONUTF8="1")).returncode == 0
    except Exception:
        _hg_eq = False
    checks["heat-soak gap sensitivity block present, carried- or recomputed-labelled and equal to the registered result (M758, M837)"] = bool(
        hg and (((hg.get("staleness") or {}).get("carried") is True and "later drives are not included" in str(hg.get("basis")))
                or ((hg.get("staleness") or {}).get("carried") is False and _basis_names_corpus(hg, "corpus of %d drives") and _refresh_label_in_basis(hg)))
        and hg.get("bins") and hg.get("tau") and (hg.get("setLabels") or {}).get("A") == "all pairs, registered corpus" and _hg_eq)

    # (5b3) M767: the carried grade-class share block is present with its basis, labels and staleness fields, and its numbers equal the registered result (tools/grade_shares_payload.py --check).
    gs = sa.get("gradeClassShares") or {}
    try:
        import subprocess as _sp
        _gs_eq = _sp.run([sys.executable, str(Path(SRC) / "tools" / "grade_shares_payload.py"), "--check"], capture_output=True, cwd=str(SRC), env=dict(os.environ, PYTHONUTF8="1")).returncode == 0
    except Exception:
        _gs_eq = False
    checks["grade-class share block present, carried-labelled and equal to the registered result (M767)"] = bool(
        gs and ((gs.get("staleness") or {}).get("carried") is True and "later drives are not included" in str(gs.get("basis")) or (gs.get("staleness") or {}).get("carried") is False and _basis_names_corpus(gs, "retest on %d drives")) and len(gs.get("classes") or []) == 5 and gs.get("coverage") and gs.get("limits") and _gs_eq)

    # (5c) M755: every ambientByDrive entry is readable by the shared reader (tools/ambient_protocol.readings) and the non-canonical ones are exactly the frozen legacy keys: a new bare number or one-reading list
    #      fails here instead of being skipped silently by a block that parses it list-only (the 66 drives of 11-22 Sep 2026 were).
    try:
        _root = Path(SRC)
        import sys as _sys
        _sys.path.insert(0, str(_root / "tools"))
        import ambient_protocol as _ap
        _amb = (json.load(open(_root / "summary_config.json", encoding="utf-8")).get("ambientByDrive")) or {}
        _legacy = set(json.load(open(_root / "tools" / "ambient_legacy_keys.json", encoding="utf-8"))["keys"])
        _ok = bool(_amb) and all(_ap.readings(v) is not None for v in _amb.values()) and {k for k, v in _amb.items() if not _ap.is_canonical(v)} <= _legacy
    except Exception:
        _ok = False
    checks["ambientByDrive entries readable by the shared reader; non-canonical only the frozen legacy keys (M755)"] = bool(_ok)

    # (6) M314: the Thermal-tab ambient table lists EVERY drive (count == corpus), each with a valid [start, *interim, end] list, and reaches the newest date.
    at = sa.get("ambientTable") or {}
    arows = at.get("rows") or []
    checks["ambient table covers every drive with [start, *interim, end] and a thermal class (M314/M315)"] = bool(
        arows and len(arows) == at.get("nDrives") == (sa.get("meta") or {}).get("totalDrives")
        and all(isinstance(r.get("a"), list) and len(r["a"]) >= 2 and all(isinstance(x, (int, float)) for x in r["a"]) for r in arows)
        and all(r.get("c") in ("warm", "shoulder", "cold") for r in arows) and sum((at.get("cohortCounts") or {}).values()) == len(arows)   # M315: thermal class per drive
        and all(isinstance(r.get("ow"), list) and len(r["ow"]) == 5 and isinstance(r.get("cw"), list) and len(r["cw"]) == 5
                and r.get("cs") in ("not_cold_soaked", "probable", "cold_soaked", "unknown") for r in arows)                # M316: warm-up series + cold-soak status per drive
        and at.get("nWithStartTemps") == sum(1 for r in arows if r.get("p") is not None and r.get("o") is not None and r.get("w") is not None)
        and newest and max(r["d"] for r in arows) == newest)

    # (7) M317: Huber spread-fit provenance (append-only history) agrees with the published cellHealthTrend numbers (n and the interval are the SAME object).
    sfp = sa.get("spreadFitProvenance") or {}
    lat, cht = sfp.get("latest") or {}, sa.get("cellHealthTrend") or {}
    hist = sfp.get("history") or []
    pci = ((lat.get("slopeII") or {}).get("S1") or {}).get("ci95")          # Amendment 1: S1 (two-stage) is the published interval
    checks["spread-fit provenance consistent with cellHealthTrend (n, Huber slope interval, history) (M317)"] = bool(
        lat and hist and sfp.get("nRecords") == len(hist) and hist[-1].get("masterMd5") == lat.get("masterMd5")
        and len(((lat.get("data") or {}).get("keepSetSha256")) or "") == 64
        and (lat.get("data") or {}).get("nClean") == cht.get("nHuber")
        and ((cht.get("huberSlopeCi95") is None) == (pci is None or ((lat.get("slopeII") or {}).get("S1") or {}).get("inconclusive") is True))
        and (pci is None or (cht.get("huberSlopeCi95") and all(abs(round(x, 2) - y) < 1e-9 for x, y in zip(pci, cht["huberSlopeCi95"]))))
        and all(((sfp.get("calibration") or {}).get(d) or {}).get("S1PassBand") is True for d in ("design1", "design2")))   # S1 calibrated in both simulation designs (Amendment 1)

    # (8) M321: the M119-v2 pack-temperature ladder drift monitor is present, current and consistent with the ladder basis; a V2 refit without a
    #     re-derived ladder, a stale cache or changed selection code, or an unacknowledged W2/W3 (new-spec trigger) FAILS here (spec analyses/M321_spec.md).
    #     Evaluated against the repository tree (SRC), because it hashes tools/ and analyses/ files that the clean-environment copy does not carry.
    try:
        sys.path.insert(0, str(SRC / "tools"))
        import m321_ladder_monitor as _m321
        _f, _w = _m321.gate(sa, root=str(SRC))
    except Exception as _e:
        _f = [f"M321: ladder-monitor gate could not run: {_e}"]
    for _x in _f:
        checks["M321: " + _x.replace("M321: ", "")] = False
    checks["ladder drift monitor present, current and consistent with the ladder basis (M321)"] = not _f

    # (9) M340 (audit F07): the raw side-pass CSV that feeds the native intake-air extrema rows covers EXACTLY the master files (same order) and carries
    #     intake_max: a stale side-pass is a release failure, never a silent omission of the rows (the in-builder fallback stays, but is no longer the only guard).
    try:
        import csv as _csv
        _d = Path(arrays_path).parent
        _mf = [r["file"] for r in _csv.DictReader(open(_d / "drive_master.csv", encoding="utf-8"))]
        _tr = _csv.DictReader(open(_d / "battery_temp_extremes.csv", encoding="utf-8"))
        _tf = [r["file"] for r in _tr]
        _te_ok = _mf == _tf and "intake_max" in (_tr.fieldnames or [])
    except Exception:
        _te_ok = False
    checks["battery_temp_extremes.csv covers exactly the master files and carries intake_max (M340: stale side-pass fails, never silent)"] = bool(_te_ok)

    # (10) M346: the originals manifest (second sha256-manifested archive, option 2) is internally consistent and never claims to be the archive of record:
    #      every record id is a canonical raw_manifest record with the SAME sha256, ids unique, counts equal, archiveOfRecord False, owner decision recorded.
    try:
        _d = Path(arrays_path).parent
        _om = json.loads((_d / "originals_manifest.json").read_text(encoding="utf-8"))
        _rm = {x["record_id"]: x["sha256"] for x in json.loads((_d / "raw_manifest.json").read_text(encoding="utf-8"))["files"] if x["role"] == "canonical"}
        _ids = [x["record_id"] for x in _om["records"]]
        _om_ok = (_om["archiveOfRecord"] is False and _om["allVerifiedAgainstManifest"] is True and len(_ids) == len(set(_ids)) == _om["nRecords"] == _om["expectedCount"]
                  and all(_rm.get(x["record_id"]) == x["sha256"] and len(x["sha256"]) == 64 for x in _om["records"])
                  and (_om.get("ownerDecision") or {}).get("option") == 2 and "second sha256-manifested archive" in _om["status"])
    except Exception:
        _om_ok = False
    checks["originals_manifest.json is a consistent second archive (not the archive of record; sha256 equal to raw_manifest; owner decision recorded) (M346)"] = bool(_om_ok)
    # (11) M366 (F03 re-anchoring): raw/ holds the sha256-verified originals: every canonical raw file matches its raw_manifest.json sha256, and the 333 removed re-exports are recorded (sha256 list)
    try:
        import hashlib as _h, re as _re
        _root = Path(__file__).resolve().parent
        _man = [x for x in json.loads((_root / "raw_manifest.json").read_text(encoding="utf-8"))["files"] if x["role"] == "canonical"]
        _dig = lambda n: _re.sub(r"\D", "", n.rsplit(".", 1)[0])
        _idx = {_dig(n): n for n in os.listdir(_root / "raw") if n.lower().endswith(".csv") and not n.startswith("e4ORCE")}
        _bad = [x["record_id"] for x in _man if _dig(x["raw_name"]) not in _idx or _h.sha256((_root / "raw" / _idx[_dig(x["raw_name"])]).read_bytes()).hexdigest() != x["sha256"]]
        _arch = json.loads((_root / "analyses" / "F03_originals" / "archived_reexports_sha256.json").read_text(encoding="utf-8"))
        _raw_ok = (not _bad) and len(_man) == sum(1 for _ in __import__("csv").DictReader(open(_root / "drive_master.csv", encoding="utf-8"))) and len(_man) >= 489 and _arch["n"] == 333 and len(_arch["files"]) == 333
    except Exception:
        _raw_ok = False
    checks["every canonical raw file matches raw_manifest.json sha256 (raw/ = sha256-verified originals; 333 removed re-exports recorded) (M366)"] = bool(_raw_ok)
    # M513 (analyses/M513_spec.md Rev 2): the stamps of the declared blocks are derived from their declared dependencies; config-section hashes equal the live config sections; a raw identity, when present,
    # equals the live raw_manifest corpusHash (an absent one is a WARN: evidence missing). Headline blocks that would FAIL escalate to the Director.
    try:
        sys.path.insert(0, str(SRC / "tools"))
        import stamp_common as _sc
        _dir = Path(arrays_path).parent
        _cfg = json.loads((_dir / "summary_config.json").read_text(encoding="utf-8"))
        _live = json.loads((_dir / "raw_manifest.json").read_text(encoding="utf-8")).get("corpusHash")
        _lm = __import__("hashlib").md5((_dir / "drive_master.csv").read_bytes()).hexdigest()    # M519 (R01): live master and the declared input files (read from the source tree: the gate's clean copy holds only the required files) are compared with the declared identities
        _pb, _ = _sc.verify_declared(sa, _cfg, _sc.load_deps(str(SRC / "tools" / "stamp_dependencies.json")), _live, _lm, str(SRC))
        for _p in _pb:
            checks["M513 declared stamp: " + _p] = False
        checks["declared stamps (tools/stamp_dependencies.json) derive from their declared dependencies: config sections and raw identity equal the live ones (M513)"] = not _pb
    except Exception as _e:
        checks["M513 declared stamps could not be verified: %r" % (_e,)] = False
    return checks

def payload_warnings(arrays_path):
    """M290 soft checks: disclosed-pending defects that need a raw-pass rebuild to clear.
    Malformed ISO date tokens are a symptom of the fn[:8] day-key bug (fixed at source in
    compute_summary_arrays._day_key); they clear on the next ThermalFuelPenalty raw regen,
    which also widens its (currently day-collapsed) bootstrap CIs. Reported, not failed."""
    sa = json.load(open(arrays_path, encoding="utf-8"))
    warns = []
    bad = sorted(set(_scan_dates(sa)))
    if bad:
        warns.append(f"malformed ISO date tokens present {bad} - fn[:8] day-key defect; source fixed "
                     f"(_day_key), clears on the next ThermalFuelPenalty raw-pass regen (also widens its CIs)")
    # M307 (Director, F5), reworded by M614: a degenerate mixed-effects fit is reported; the headline is the cluster-robust OLS for every metric either way.
    for m, d in (sa.get("degradationTrends") or {}).items():
        if isinstance(d, dict) and (d.get("mixedEffects") or {}).get("degenerate"):
            warns.append(f"degradationTrends.{m}: mixed-effects sensitivity fit degenerate (headline {d.get('primaryEstimator')}, rule {d.get('headlineEstimatorRule')}); "
                         f"ingest_core aborts only if the headline estimator or rule CHANGES vs the previous arrays (M614)")
    # M300 (Director): every stamp's fullConfigHash should equal md5(summary_config.json). WARN until the
    # 5fb4cded... (stamped) vs on-disk config mismatch is investigated; then promote to FAIL.
    import hashlib
    cfg = Path(arrays_path).with_name("summary_config.json")
    if cfg.exists():
        h = hashlib.md5(cfg.read_bytes()).hexdigest()
        stale = sorted({v.get("fullConfigHash") for v in sa.get("_artifactStamps", {}).values()
                        if isinstance(v, dict) and v.get("fullConfigHash") not in (None, h)})
        if stale:
            # M513: INFO (retired as a warning): a whole-file hash is not a dependency; declared blocks name the md5 of each config section they read, and their previous whole-file hash is kept in stampLineage
            print(f"INFO _artifactStamps fullConfigHash {stale} != md5(summary_config.json) {h} - undeclared stamps keep the whole-file hash of the config revision they were stamped under (M300 retired to INFO, M513)")
    # M468 (audit F03): a COMPUTED stamp that names a raw-manifest corpus hash other than the live one is listed (WARN): either the block really was not rebuilt on the live raw identity, or the stamp carries a stale upstream record; each needs a dependency explanation, never a blanket restamp
    rm = Path(arrays_path).with_name("raw_manifest.json")
    if rm.exists():
        live = json.loads(rm.read_text(encoding="utf-8")).get("corpusHash")
        lag = sorted(k for k, v in sa.get("_artifactStamps", {}).items() if isinstance(v, dict) and v.get("computationStatus") == "computed"
                     and (v.get("upstreamHashes") or {}).get("rawManifestCorpusHash") not in (None, live))
        if lag:
            warns.append(f"_artifactStamps: {len(lag)} computed stamps name a raw-manifest corpus hash other than the live {live[:12]}: {lag}")
    try:                                           # M513: a declared block whose raw identity is absent (evidence missing) stays a WARN
        sys.path.insert(0, str(SRC / "tools"))
        import stamp_common as _sc
        _cfg2 = json.loads(Path(arrays_path).with_name("summary_config.json").read_text(encoding="utf-8"))
        _live2 = json.loads(Path(arrays_path).with_name("raw_manifest.json").read_text(encoding="utf-8")).get("corpusHash")
        warns.extend("declared stamp " + i for i in _sc.verify_declared(sa, _cfg2, _sc.load_deps(str(SRC / "tools" / "stamp_dependencies.json")), _live2)[1])
    except Exception as ex:
        fails.append("gate did not run: declared stamp verification: %r" % (ex,))
    try:
        sys.path.insert(0, str(SRC / "tools"))
        import m321_ladder_monitor as _m321
        warns.extend(_m321.gate(sa, root=str(SRC))[1])     # M321: W1 / W3-info / W4 / F03 flags are WARN (W2 / W3 are gated by acknowledgement)
    except Exception as ex:
        fails.append("gate did not run: M321 ladder monitor: %r" % (ex,))
    return warns

def main():
    tmp = Path(tempfile.mkdtemp(prefix="xt_release_"))
    try:
        for f in REQUIRED:
            s = find(f)
            if s is None: fails.append(f"missing declared input {f}")
            else: shutil.copy2(s, tmp / f)
        for f in TOOLS_REQUIRED:          # M355: post-step helpers kept under tools/ (new tooling lives there)
            s = SRC / "tools" / f
            if not s.is_file(): fails.append(f"missing declared input tools/{f}")
            else: (tmp / "tools").mkdir(exist_ok=True); shutil.copy2(s, tmp / "tools" / f)
        for f in OPTIONAL:
            s = find(f)
            if s is not None: shutil.copy2(s, tmp / f)
        if fails: return
        run(["npm", "ci", "--no-audit", "--no-fund"], tmp)
        if fails: return
        run(["node", "build_html.js"], tmp); run(["node", "validate_jsdom.js"], tmp); run(["node", "test_cold_fixture.js"], tmp); run(["node", "test_ambient_table.js"], tmp); run(["node", "test_gtr_gate.js"], tmp); run(["node", "test_fuel_tab.js"], tmp); run(["node", "test_regen_axes.js"], tmp); run(["node", "test_warmup_chart.js"], tmp)   # M333: GTR accounting gate in every mode; M314: ambient table section (Thermal tab)
        # M299: semantic release gate — rendered prose (every tab x All/Warm/Shoulder/Compare) vs the one payload
        run(["node", "dump_tabs.js"], tmp, "render per-tab/per-mode text (dump_tabs.js)")
        run([sys.executable, "semantic_gate.py"], tmp, "semantic gate: forbidden wording + prose==payload + mode behaviour (M299)")
        run([sys.executable, "tools/odometer_check.py"], tmp, "odometer continuity: every anomaly of drive_master.csv is recorded (M401, audit D4)")
        run([sys.executable, "tools/ah_throughput.py", "--check"], tmp, "Ah-throughput sidecar: one row per master drive, null pattern and kWh of the identical loop match the master (M402, audit F16b)")
        run([sys.executable, "tools/timing_support.py", "--check"], tmp, "timing-support sidecar: one row per master drive, n_loaded equals the master n_loaded_spread_samples, flags follow their numbers (M479, flag-only)")
        run([sys.executable, "tools/powerfade_equivalence.py", "--check"], tmp, "primary-design equivalence block: refitted from drive_master.csv and the tracked density sidecar (CR1 TOST, bootstrap, six hard stops), equals the payload block (M486)")
        run([sys.executable, "tools/engine_runtime.py", "--check"], tmp, "engine-runtime block: the tracked sidecar recomputed through the C0 control (per-drive engine_on_pct reproduction, legacy corpus figure) equals the payload block (M512)")
        run([sys.executable, "tools/highway_share.py", "--check"], tmp, "highway-share block: the tracked sidecar reconciles with the master band and discharge seconds (zero tolerance) and the recomputed joint and conditional shares equal the payload block (M597)")
        run([sys.executable, "tools/stopgo_per_drive.py", "--check"], tmp, "stop-and-go per-drive block: the tracked sidecar reproduces the published crawlStopGo (rows, cycles, stops, per-type median and quartiles) and equals the payload block (M796)")
        run([sys.executable, "tools/heatsoak_delta.py", "--check"], tmp, "heat-soak delta block: the tracked per-pair sidecar reproduces the registered M751 pair counts and set sizes and equals the payload block (M797)")
        run([sys.executable, "tools/cell_spread_weekly.py", "--check"], tmp, "cell-spread weekly block: the tracked frame sidecar reproduces S.cellHealthTrend (n, slope, conditional interval) and the recomputed weekly medians, two fits and two-stage intervals equal the payload block (M798)")
        run([sys.executable, "tools/example_traces.py", "--check"], tmp, "example-traces block: the shown T8 trace is the drive named by S.evTraction.runMax, the selection counts are recorded (a stale selection is reported, never re-selected) (M795)")
        run([sys.executable, "tools/highway_states.py", "--check"], tmp, "highway-states block: the tracked sidecar reconciles with the M597 highway-share seconds (zone sums and inclusive band, partition identity) and the recomputed three-state shares equal the payload block (M792)")
        run([sys.executable, "tools/steady_load_spread.py", "--check"], tmp, "steady-load cell-spread block: the tracked sidecars reconcile with the master loaded p95 and pair counts (zero tolerance) and the recomputed steady and loaded slopes, difference and grade equal the payload block (M603)")
        run([sys.executable, "tools/resistance_joint_matrix.py", "--check"], Path(__file__).resolve().parent, "joint sensitivity matrix (M514): the tracked sidecar recomputed through the S1 fidelity stop, the 54 cells and the pre-registered ladder equals the payload block (evaluated against the repository tree: it reads analyses/M503_result.json and the frozen spec)")
        _rr = Path(__file__).resolve().parent                                          # M417 (audit F11): the sample replay reads the real raw/ (not copied into the clean tree)
        if (_rr / "tools" / "replay_master.py").exists() and (_rr / "raw").is_dir():
            run([sys.executable, "tools/replay_master.py", "--sample", "--no-write", "--raw-dir", str(_rr / "raw")], _rr, "replay: the pinned sample of drives rebuilt from the sha256-verified raw files reproduces every column the builder produces (M417, audit F11)")
        _ci_txt = (Path(__file__).resolve().parent / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")       # M628 (P-05): the typed CI anchor must follow the master
        _m = re.search(r"--expect-master-md5 ([0-9a-f]{32})", _ci_txt)
        _live = md5(Path(__file__).resolve().parent / "drive_master.csv")
        _ok = bool(_m) and _m.group(1) == _live
        print(("PASS " if _ok else "FAIL ") + "ci.yml master MD5 anchor equals the live drive_master.csv (M628, P-05)" + ("" if _ok else " (ci.yml %s, live %s: update the anchor in the ingestion PR)" % (_m.group(1) if _m else None, _live)))
        if not _ok: fails.append("ci.yml master MD5 anchor != live master")
        run([sys.executable, "tools/carried_register.py", "--check"], Path(__file__).resolve().parent, "carried blocks (M994): every carriedForward block has a written reason")
        run([sys.executable, "tools/release_identity.py", "--check"], Path(__file__).resolve().parent, "release identity (M621, P-01): release_identity.json equals master MD5, payload block count, sha256 of the shipped files and the raw snapshot id (evaluated against the repository tree; regenerate with python tools/release_identity.py after the last content change)")
        run([sys.executable, "tools/exposure_frame.py", "--check"], tmp, "exposure basis: every drive with a finite legacy gtc has a sidecar Ah value, no legacy fallback (M414, spec M413)")
        for t in PY_TESTS:
            if t == "test_seasonal.py":
                miss = [n for n in LEGACY_NEEDS if not (tmp / n).exists()]
                if miss:
                    notes.append(f"SKIPPED test_seasonal.py: missing {', '.join(miss)} (legacy suite; run in the project checkout)"); continue
            run([sys.executable, t], tmp)
        # derived-artefact drift gates
        a0 = md5(tmp / "summary_arrays.json"); c0 = md5(tmp / "summary_config.json")
        run(["bash", "apply_m284_post.sh"], tmp, "post-step apply_m284_post.sh runs", must=True)
        for n, b in (("summary_arrays.json", a0), ("summary_config.json", c0)):
            same = md5(tmp / n) == b; print(("PASS " if same else "FAIL ") + f"post-step is a no-op on shipped {n}")
            if not same: fails.append(f"post-step changes shipped {n}")
        k0 = md5(tmp / "cohort_arrays.json"); run([sys.executable, "cohort_arrays.py"], tmp, "cohort_arrays.py regenerates")
        same = md5(tmp / "cohort_arrays.json") == k0; print(("PASS " if same else "FAIL ") + "cohort_arrays.json byte-identical after regeneration")
        if not same: fails.append("cohort_arrays.json drift")
        html = (tmp / "xtrail_dashboard.html").read_text(encoding="utf-8")
        h = md5(tmp / "drive_master.csv")
        # M290: HTML checks that are legitimately string-level (corpus-hash stamp, unresolved template tokens,
        # a specific gated-record label, KPI payload presence). The assumptions-registry check MOVED to the
        # payload-schema/DOM assertions below/in validate_jsdom.js (the old string check was a false-green).
        checks = {
            "stale '145/374' literal absent": "145/374" not in html,
            "corpus hash present in build": h in html,
            "no unresolved template tokens": "__XT_" not in html,
            "gated pack-resistance record present": "excitation-gated maximum" in html,
            "KPI interval payload present": '"ci95"' in html and "essDays" in html,
        }
        # M290: content/schema assertions on the shipped payload (authoritative, not source-marker).
        checks.update(payload_checks(tmp / "summary_arrays.json"))
        # M610b (spec R6): a collect pass (run_ingest.py --collect-stops) leaves runs/<ts>/collect.token while it is open; a release must never be cut with one open
        checks["no collect-pass token is open (M610b)"] = not any((SRC / "runs").glob("*/collect.token")) if (SRC / "runs").is_dir() else True
        for k, v in checks.items():
            print(("PASS " if v else "FAIL ") + k)
            if not v: fails.append(k)
        # M290: disclosed-pending soft checks (do not fail the release; surfaced for the next rebuild).
        for w in payload_warnings(tmp / "summary_arrays.json"):
            print("WARN " + w); notes.append(w)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)

if __name__ == "__main__":
    main()
    for n in notes: print("NOTE", n)
    print("TIMING total %.0f s over %d subprocess steps; slowest: %s" % (sum(t for t, _ in TIMINGS), len(TIMINGS), "; ".join("%.0f s %s" % x for x in sorted(TIMINGS, reverse=True)[:8])))     # M671 (P-06)
    try:                                                                                # M417: state of the on-demand full replay
        import hashlib as _h
        _rp = Path(__file__).resolve().parent / "analyses" / "replay" / "replay_report_full.json"
        _cur = _h.md5((Path(__file__).resolve().parent / "drive_master.csv").read_bytes()).hexdigest()
        if _rp.exists():
            _j = json.loads(_rp.read_text(encoding="utf-8"))
            print("NOTE full-corpus replay (tools/replay_master.py --full): last report %s master %s, %d of %d shared columns identical, registered exceptions only: %s" % ("for the CURRENT" if _j.get("publishedMasterMd5") == _cur else "STALE (master changed since; re-run before a release that touches the builder) for", (_j.get("publishedMasterMd5") or "")[:8], _j.get("nColumnsIdentical", 0), _j.get("nColumnsCompared", 0), _j.get("ok")))
    except Exception as _ex:
        fails.append("gate did not run: full-corpus replay unreadable: %r" % (_ex,))
    try:                                                                                # M879: the generator-traction decimation bracket leaf is a carried sensitivity keyed to its basis (WARN only)
        import hashlib as _h2
        _root = Path(__file__).resolve().parent
        _lf = (json.loads((_root / "summary_arrays.json").read_text(encoding="utf-8")).get("generatorTractionRecon") or {}).get("decimationBracket")
        if _lf:
            _b = _lf.get("basis") or {}
            _ok = _b.get("masterMd5") == _h2.md5((_root / "drive_master.csv").read_bytes()).hexdigest() and _b.get("fuelReconMasterSha256") == _h2.sha256((_root / "fuel_recon_master.csv").read_bytes()).hexdigest()
            print("NOTE generatorTractionRecon.decimationBracket (M879): basis %s (a carried sensitivity leaf, not recomputed at ingestion)" % ("current" if _ok else "STALE (master or fuel_recon_master changed since; re-run tools/gtr_recon_decimation.py before using the leaf)"))
    except Exception as _ex:
        fails.append("gate did not run: M879 bracket leaf unreadable: %r" % (_ex,))
    try:                                                                                # M899: the cohort-split bracket leaf (sibling of the M879 leaf) is a carried sensitivity keyed to its basis (WARN only)
        import hashlib as _h3
        _root3 = Path(__file__).resolve().parent
        _lf3 = (json.loads((_root3 / "summary_arrays.json").read_text(encoding="utf-8")).get("generatorTractionRecon") or {}).get("decimationBracketCohorts")
        if _lf3:
            _b3 = _lf3.get("basis") or {}
            _ok3 = (_b3.get("masterMd5") == _h3.md5((_root3 / "drive_master.csv").read_bytes()).hexdigest() and _b3.get("fuelReconMasterSha256") == _h3.sha256((_root3 / "fuel_recon_master.csv").read_bytes()).hexdigest()
                    and _b3.get("seasonalDriveMasterSha256") == _h3.sha256((_root3 / "seasonal_drive_master.csv").read_bytes()).hexdigest())
            print("NOTE generatorTractionRecon.decimationBracketCohorts (M899): basis %s (a carried sensitivity leaf, not recomputed at ingestion)" % ("current" if _ok3 else "STALE (master, fuel_recon_master or seasonal_drive_master changed since; re-run tools/gtr_recon_cohort_decimation.py before using the leaf)"))
    except Exception as _ex:
        fails.append("gate did not run: M899 bracket leaf unreadable: %r" % (_ex,))
    try:                                                                                # M900: the sensitivity / simultaneity / speedSplit bracket leaf (sibling of the M879 leaf) is a carried sensitivity keyed to its basis (WARN only)
        import hashlib as _h4
        _root4 = Path(__file__).resolve().parent
        _lf4 = (json.loads((_root4 / "summary_arrays.json").read_text(encoding="utf-8")).get("generatorTractionRecon") or {}).get("decimationBracketFamily")
        if _lf4:
            _b4 = _lf4.get("basis") or {}
            _ok4 = _b4.get("masterMd5") == _h4.md5((_root4 / "drive_master.csv").read_bytes()).hexdigest() and _b4.get("fuelReconMasterSha256") == _h4.sha256((_root4 / "fuel_recon_master.csv").read_bytes()).hexdigest()
            _g4 = json.loads((_root4 / "summary_arrays.json").read_text(encoding="utf-8")).get("generatorTractionRecon") or {}
            _ok4 = _ok4 and all(_b4.get("storedBlocksSha256", {}).get(_k) == _h4.sha256(json.dumps(_g4.get(_k), sort_keys=True).encode("utf-8")).hexdigest() for _k in ("sensitivity", "simultaneity", "speedSplit"))
            print("NOTE generatorTractionRecon.decimationBracketFamily (M900): basis %s (a carried sensitivity leaf, not recomputed at ingestion)" % ("current" if _ok4 else "STALE (master, fuel_recon_master or a stored block changed since; re-run tools/gtr_family_decimation.py before using the leaf)"))
    except Exception as _ex:
        fails.append("gate did not run: M900 bracket leaf unreadable: %r" % (_ex,))
    try:                                                                                # M901: the gtrClosure bracket leaf (sibling of the M879 leaf) is a carried sensitivity keyed to its basis (WARN only)
        import hashlib as _h5
        _root5 = Path(__file__).resolve().parent
        _g5 = json.loads((_root5 / "summary_arrays.json").read_text(encoding="utf-8")).get("generatorTractionRecon") or {}
        _lf5 = _g5.get("decimationBracketClosure")
        if _lf5:
            _b5 = _lf5.get("basis") or {}
            _ok5 = (_b5.get("masterMd5") == _h5.md5((_root5 / "drive_master.csv").read_bytes()).hexdigest()
                    and _b5.get("gtrClosureBlockSha256") == _h5.sha256(json.dumps(_g5.get("gtrClosure"), sort_keys=True).encode("utf-8")).hexdigest())
            print("NOTE generatorTractionRecon.decimationBracketClosure (M901): basis %s (a carried sensitivity leaf, not recomputed at ingestion)" % ("current" if _ok5 else "STALE (master or the gtrClosure block changed since; re-run tools/gtr_closure_decimation.py before using the leaf)"))
    except Exception as _ex:
        fails.append("gate did not run: M901 bracket leaf unreadable: %r" % (_ex,))
    try:                                                                                # M880: the SoC-ceiling decimation bracket leaf is a carried sensitivity keyed to its basis (WARN only)
        import hashlib as _h3
        _root3 = Path(__file__).resolve().parent
        _lf3 = (json.loads((_root3 / "summary_arrays.json").read_text(encoding="utf-8")).get("socCeilingView") or {}).get("decimationBracket")
        if _lf3:
            _ok3 = (_lf3.get("basis") or {}).get("masterMd5") == _h3.md5((_root3 / "drive_master.csv").read_bytes()).hexdigest()
            print("NOTE socCeilingView.decimationBracket (M880): basis %s (a carried sensitivity leaf, not recomputed at ingestion)" % ("current" if _ok3 else "STALE (master changed since; re-run tools/soc_ceiling_decimation.py before using the leaf)"))
    except Exception as _ex:
        fails.append("gate did not run: M880 bracket leaf unreadable: %r" % (_ex,))
    try:                                                                                # M881: the heat-soak pair-delta decimation bracket leaf is a carried sensitivity keyed to its basis (WARN only)
        import hashlib as _h4
        _root4 = Path(__file__).resolve().parent
        _lf4 = (json.loads((_root4 / "summary_arrays.json").read_text(encoding="utf-8")).get("heatSoakDelta") or {}).get("decimationBracket")
        if _lf4:
            _b4 = _lf4.get("basis") or {}
            _ok4 = _b4.get("masterMd5") == _h4.md5((_root4 / "drive_master.csv").read_bytes()).hexdigest() and _b4.get("sidecarSha256") == _h4.sha256((_root4 / "heatsoak_pair_delta.csv").read_bytes()).hexdigest()
            print("NOTE heatSoakDelta.decimationBracket (M881): basis %s (a carried sensitivity leaf on the frozen 785-pair M751 basis)" % ("current" if _ok4 else "STALE (master or the pair sidecar changed since; re-run tools/heatsoak_delta_decimation.py before using the leaf)"))
    except Exception as _ex:
        fails.append("gate did not run: M881 bracket leaf unreadable: %r" % (_ex,))
    try:                                                                                # M882: the heat-soak carryover decimation bracket leaf is a carried sensitivity keyed to its basis (WARN only)
        import hashlib as _h5
        _root5 = Path(__file__).resolve().parent
        _lf5 = (json.loads((_root5 / "summary_arrays.json").read_text(encoding="utf-8")).get("heatSoakCarryover") or {}).get("decimationBracket")
        if _lf5:
            _ok5 = (_lf5.get("basis") or {}).get("masterMd5") == _h5.md5((_root5 / "drive_master.csv").read_bytes()).hexdigest()
            print("NOTE heatSoakCarryover.decimationBracket (M882): basis %s (a carried sensitivity leaf, recomputed only by an explicit run)" % ("current" if _ok5 else "STALE (master changed since; re-run tools/heatsoak_carryover_decimation.py before using the leaf)"))
    except Exception as _ex:
        fails.append("gate did not run: M882 bracket leaf unreadable: %r" % (_ex,))
    try:                                                                                # M883: the inter-drive carryover decimation bracket leaf is a carried sensitivity keyed to its basis (WARN only)
        import hashlib as _h6
        _root6 = Path(__file__).resolve().parent
        _lf6 = (json.loads((_root6 / "summary_arrays.json").read_text(encoding="utf-8")).get("interDriveCarryover") or {}).get("decimationBracket")
        if _lf6:
            _ok6 = (_lf6.get("basis") or {}).get("masterMd5") == _h6.md5((_root6 / "drive_master.csv").read_bytes()).hexdigest()
            print("NOTE interDriveCarryover.decimationBracket (M883): basis %s (a carried sensitivity leaf, recomputed only by an explicit run)" % ("current" if _ok6 else "STALE (master changed since; re-run tools/interdrive_carryover_decimation.py before using the leaf)"))
    except Exception as _ex:
        fails.append("gate did not run: M883 bracket leaf unreadable: %r" % (_ex,))
    try:                                                                                # M884: the warm-up decimation bracket leaf is a carried sensitivity keyed to its basis (WARN only)
        import hashlib as _h7
        _root7 = Path(__file__).resolve().parent
        _lf7 = (json.loads((_root7 / "summary_arrays.json").read_text(encoding="utf-8")).get("shortTripWarmup") or {}).get("decimationBracket")
        if _lf7:
            _b7 = _lf7.get("basis") or {}
            _ok7 = _b7.get("masterMd5") == _h7.md5((_root7 / "drive_master.csv").read_bytes()).hexdigest() and _b7.get("analyzerSha256") == _h7.sha256((_root7 / "compute_drive_summary_v6.py").read_bytes()).hexdigest()
            print("NOTE shortTripWarmup.decimationBracket (M884): basis %s (a carried sensitivity leaf, recomputed only by an explicit run)" % ("current" if _ok7 else "STALE (master or the analyzer changed since; re-run tools/warmup_points_decimation.py before using the leaf)"))
    except Exception as _ex:
        fails.append("gate did not run: M884 bracket leaf unreadable: %r" % (_ex,))
    try:                                                                                # M885: the warm-up curve decimation bracket leaf is a carried sensitivity keyed to its basis (WARN only)
        import hashlib as _h8
        _root8 = Path(__file__).resolve().parent
        _lf8 = (json.loads((_root8 / "summary_arrays.json").read_text(encoding="utf-8")).get("warmupCurve") or {}).get("decimationBracket")
        if _lf8:
            _b8 = _lf8.get("basis") or {}
            _ok8 = _b8.get("masterMd5") == _h8.md5((_root8 / "drive_master.csv").read_bytes()).hexdigest() and _b8.get("analyzerSha256") == _h8.sha256((_root8 / "compute_summary_arrays.py").read_bytes()).hexdigest()
            print("NOTE warmupCurve.decimationBracket (M885): basis %s (a carried sensitivity leaf, recomputed only by an explicit run)" % ("current" if _ok8 else "STALE (master or the accumulator changed since; re-run tools/warmup_curve_decimation.py before using the leaf)"))
    except Exception as _ex:
        fails.append("gate did not run: M885 bracket leaf unreadable: %r" % (_ex,))
    try:                                                                                # M886: the fuel warm-up decimation bracket leaf is a carried sensitivity keyed to its basis (WARN only)
        import hashlib as _h9
        _root9 = Path(__file__).resolve().parent
        _lf9 = (json.loads((_root9 / "summary_arrays.json").read_text(encoding="utf-8")).get("fuelWarmup") or {}).get("decimationBracket")
        if _lf9:
            _b9 = _lf9.get("basis") or {}
            _ok9 = _b9.get("masterMd5") == _h9.md5((_root9 / "drive_master.csv").read_bytes()).hexdigest() and _b9.get("analyzerSha256") == _h9.sha256((_root9 / "tools" / "fuel_analytics2.py").read_bytes()).hexdigest() and _b9.get("reconEngineSha256") == _h9.sha256((_root9 / "recon_engine.py").read_bytes()).hexdigest()
            print("NOTE fuelWarmup.decimationBracket (M886): basis %s (a carried sensitivity leaf, recomputed only by an explicit run)" % ("current" if _ok9 else "STALE (master or the producer changed since; re-run tools/fuel_warmup_decimation.py before using the leaf)"))
    except Exception as _ex:
        fails.append("gate did not run: M886 bracket leaf unreadable: %r" % (_ex,))
    try:                                                                                # M887: the heat-soak gap sensitivity decimation bracket leaf is a carried sensitivity keyed to its basis (WARN only)
        import hashlib as _h10
        _root10 = Path(__file__).resolve().parent
        _lf10 = (json.loads((_root10 / "summary_arrays.json").read_text(encoding="utf-8")).get("heatSoakGapSensitivity") or {}).get("decimationBracket")
        if _lf10:
            _b10 = _lf10.get("basis") or {}
            _ok10 = _b10.get("masterMd5") == _h10.md5((_root10 / "drive_master.csv").read_bytes()).hexdigest() and _b10.get("registeredSha256") == _h10.sha256((_root10 / "analyses" / "M837_rerun" / "M751_heatsoak_gap_sensitivity.json").read_bytes()).hexdigest()
            print("NOTE heatSoakGapSensitivity.decimationBracket (M887): basis %s (a carried sensitivity leaf, recomputed only by an explicit run)" % ("current" if _ok10 else "STALE (master or the registered result changed since; re-run tools/heatsoak_gap_decimation.py before using the leaf)"))
    except Exception as _ex:
        fails.append("gate did not run: M887 bracket leaf unreadable: %r" % (_ex,))
    try:                                                                                # M888: the fuel speed-state decimation bracket leaf is a carried sensitivity keyed to its basis (WARN only)
        import hashlib as _h11
        _root11 = Path(__file__).resolve().parent
        _lf11 = (json.loads((_root11 / "summary_arrays.json").read_text(encoding="utf-8")).get("fuelStates") or {}).get("decimationBracket")
        if _lf11:
            _b11 = _lf11.get("basis") or {}
            _ok11 = _b11.get("masterMd5") == _h11.md5((_root11 / "drive_master.csv").read_bytes()).hexdigest() and _b11.get("analyzerSha256") == _h11.sha256((_root11 / "tools" / "fuel_analytics2.py").read_bytes()).hexdigest() and _b11.get("reconEngineSha256") == _h11.sha256((_root11 / "recon_engine.py").read_bytes()).hexdigest()
            print("NOTE fuelStates.decimationBracket (M888): basis %s (a carried sensitivity leaf, recomputed only by an explicit run)" % ("current" if _ok11 else "STALE (master or the producer changed since; re-run tools/fuel_states_decimation.py before using the leaf)"))
        else:
            print("NOTE fuelStates.decimationBracket (M888): leaf ABSENT (a standalone fuel_analytics2 run drops it; the ingestion carry re-attaches it)")
    except Exception as _ex:
        fails.append("gate did not run: M888 bracket leaf unreadable: %r" % (_ex,))
    try:                                                                                # M889: the matched-sensor regression record is a carried sensitivity keyed to its basis (WARN only)
        import hashlib as _h12
        _root12 = Path(__file__).resolve().parent
        _lf12 = (json.loads((_root12 / "summary_arrays.json").read_text(encoding="utf-8")).get("interDriveCarryover") or {}).get("matchedRegression")
        if _lf12:
            _b12 = _lf12.get("basis") or {}
            _ok12 = _b12.get("masterMd5") == _h12.md5((_root12 / "drive_master.csv").read_bytes()).hexdigest() and _b12.get("analyzerSha256") == _h12.sha256((_root12 / "compute_summary_arrays.py").read_bytes()).hexdigest()
            print("NOTE interDriveCarryover.matchedRegression (M889): basis %s (a carried sensitivity record, recomputed only by an explicit run)" % ("current" if _ok12 else "STALE (master or the accumulator changed since; re-run tools/interdrive_matched_regression.py before using the record)"))
    except Exception as _ex:
        fails.append("gate did not run: M889 matched-regression record unreadable: %r" % (_ex,))
    try:                                                                                # M890: the first-start decomposition record is a carried sensitivity keyed to its basis (WARN only)
        import hashlib as _h13
        _root13 = Path(__file__).resolve().parent
        _lf13 = (json.loads((_root13 / "summary_arrays.json").read_text(encoding="utf-8")).get("interDriveCarryover") or {}).get("firstStartDecomposition")
        if _lf13:
            _b13 = _lf13.get("basis") or {}
            _ok13 = _b13.get("masterMd5") == _h13.md5((_root13 / "drive_master.csv").read_bytes()).hexdigest() and _b13.get("analyzerSha256") == _h13.sha256((_root13 / "compute_summary_arrays.py").read_bytes()).hexdigest()
            print("NOTE interDriveCarryover.firstStartDecomposition (M890): basis %s (a carried sensitivity record, recomputed only by an explicit run)" % ("current" if _ok13 else "STALE (master or the accumulator changed since; re-run tools/firststart_decomposition.py before using the record)"))
    except Exception as _ex:
        fails.append("gate did not run: M890 first-start decomposition record unreadable: %r" % (_ex,))
    try:                                                                                # M891: the influence record is a carried sensitivity keyed to its basis (WARN only)
        import hashlib as _h14
        _root14 = Path(__file__).resolve().parent
        _lf14 = (json.loads((_root14 / "summary_arrays.json").read_text(encoding="utf-8")).get("interDriveCarryover") or {}).get("influenceRecord")
        if _lf14:
            _b14 = _lf14.get("basis") or {}
            _ok14 = _b14.get("masterMd5") == _h14.md5((_root14 / "drive_master.csv").read_bytes()).hexdigest() and _b14.get("analyzerSha256") == _h14.sha256((_root14 / "compute_summary_arrays.py").read_bytes()).hexdigest()
            print("NOTE interDriveCarryover.influenceRecord (M891): basis %s (a carried sensitivity record, recomputed only by an explicit run)" % ("current" if _ok14 else "STALE (master or the accumulator changed since; re-run tools/influence_record.py before using the record)"))
    except Exception as _ex:
        fails.append("gate did not run: M891 influence record unreadable: %r" % (_ex,))
    try:                                                                                # M892: the first-start candidates record is a carried method record keyed to its basis (WARN only)
        import hashlib as _h15
        _root15 = Path(__file__).resolve().parent
        _lf15 = (json.loads((_root15 / "summary_arrays.json").read_text(encoding="utf-8")).get("interDriveCarryover") or {}).get("firstStartCandidates")
        if _lf15:
            _b15 = _lf15.get("basis") or {}
            _ok15 = _b15.get("masterMd5") == _h15.md5((_root15 / "drive_master.csv").read_bytes()).hexdigest() and _b15.get("analyzerSha256") == _h15.sha256((_root15 / "compute_summary_arrays.py").read_bytes()).hexdigest()
            print("NOTE interDriveCarryover.firstStartCandidates (M892): basis %s (a carried method record, recomputed only by an explicit run)" % ("current" if _ok15 else "STALE (master or the accumulator changed since; re-run tools/firststart_candidates.py before using the record)"))
    except Exception as _ex:
        fails.append("gate did not run: M892 first-start candidates record unreadable: %r" % (_ex,))
    try:                                                                                # M893: the level-rule first-start record is a carried method record keyed to its basis (WARN only)
        import hashlib as _h16
        _root16 = Path(__file__).resolve().parent
        _lf16 = (json.loads((_root16 / "summary_arrays.json").read_text(encoding="utf-8")).get("interDriveCarryover") or {}).get("firstStartLevel")
        if _lf16:
            _b16 = _lf16.get("basis") or {}
            _ok16 = _b16.get("masterMd5") == _h16.md5((_root16 / "drive_master.csv").read_bytes()).hexdigest() and _b16.get("analyzerSha256") == _h16.sha256((_root16 / "compute_summary_arrays.py").read_bytes()).hexdigest()
            print("NOTE interDriveCarryover.firstStartLevel (M893): basis %s (a carried method record, recomputed only by an explicit run)" % ("current" if _ok16 else "STALE (master or the accumulator changed since; re-run tools/firststart_level.py before using the record)"))
    except Exception as _ex:
        fails.append("gate did not run: M893 first-start level record unreadable: %r" % (_ex,))
    print("NOT COVERED at every release: the full-corpus raw -> master replay (on demand: tools/replay_master.py --full); the ML16 columns are a frozen historic fit restored from the published master, and the clean-room refit differs (open item); ML16 determinism is a separate harness.")
    print("RELEASE CHECK " + ("FAILED: " + "; ".join(fails) if fails else "PASSED"))
    sys.exit(1 if fails else 0)
