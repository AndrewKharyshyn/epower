"""M999 (analyses/M951_spec.md section 2): every script that names a rule-dependent column, or reads ah_throughput.csv, is either routed through the
integration rule or kept on the released rule (r0) with a reason. A new reader fails until it is classified here."""
import os
import re
import subprocess

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))

PATTERN = re.compile(r"gross_throughput_kwh|gross_charge_kwh|gross_discharge_kwh|charge_eng_on_kwh|charge_eng_off_kwh|charge_pure_regen_kwh|"
                     r"charge_dual_kwh|charge_eng_only_kwh|regen_share_of_charge|ah_throughput\.csv|"
                     r"central_estimate_v2(_persample)?\(|FR\.reconstruct\(")

# routed: the file takes the rule through tools/exposure_frame.py, tools/throughput_frame.py or throughput_rule.split
ROUTED = ("cohort_arrays.py cohort_distributions.py compute_seasonal.py compute_summary_arrays.py energy_mc_precompute.py m297_comparison_cube.py "
          "records_disclosure.py refresh_seasonal_kpis.py semantic_gate.py sensitivity_gtr.py tools/capacity_basis.py "
          "tools/cohort_support.py tools/dependence_sensitivity.py tools/exposure_control_build.py tools/exposure_frame.py tools/exposure_vector.py tools/m1005_companions.py "
          "tools/gtr_closure_diag.py tools/gtr_interval_sens.py tools/ingest_core.py tools/integration_scenarios.py tools/m646_cohort_contrast.py "
          "tools/m827_alias_sensitivity.py tools/m999_splice.py tools/m1008_w5.py tools/records_support.py tools/rpm_unknown_charge.py tools/throughput_c1.py tools/urban_balance.py "
          "tools/urban_week_block.py tools/window_use.py tools/window_use_episodes.py "
          "crossval_gtr.py fuel_recon.py simultaneity_gtr.py speed_split.py tools/m373_point.py").split()

# receives an already-routed master row or frame from its caller
INHERITS = {"throughput_rule.py": "the rule itself", "tools/throughput_frame.py": "the substitution point (writes the rule block)", "recon_engine.py": "takes the master row from the routed loaders", "tools/capacity_tests.py": "capacity_basis passes the routed frame to the exposure table only; eligibility stays r0",
            "tools/highway_session_gtc.py": "exposure_frame(dm, RATED)", "tools/regime_stratified.py": "exposure_frame(dm)", "tools/exposure_splice.py": "builds from the routed control builds",
            "tools/scenario_refresh.py": "runs the scenario scripts, which stay r0",
            "tools/m375_expected.py": "rows come from the routed sensitivity_gtr cache"}

KEPT_R0 = {
    "compute_drive_summary_v6.py": "writes the released master columns", "tools/ah_throughput.py": "released sidecar", "release_check.py": "stages files and checks the released sidecar",
    "crosscheck_vehicles.py": "no c1 value for the second vehicle", "ingest_e4orce.py": "second vehicle, dormant (M805)",
    "tools/scenario_engine.py": "pre-registered (M712/M713, winter P2/P5)", "tools/scenario_frame.py": "pre-registered", "tools/allyear_exposure.py": "registered (M852)",
    "tools/allyear_stage0.py": "registered (M852)", "tools/cadence_emulate.py": "same-basis cadence comparison", "tools/cadence_refresh.py": "same-basis cadence comparison",
    "tools/cadence_regime.py": "same-basis cadence comparison", "tools/cadence_sensitivity.py": "same-basis cadence comparison", "tools/common_support.py": "reproduces the published r0 construction",
    "tools/energy_packets.py": "runs are defined by the zero crossing", "tools/n02_seasonal_fits.py": "pre-registered decision rule (M667)", "tools/m641_energy_ladder.py": "stored study",
    "tools/m902_warmup_factors.py": "stored study", "tools/m950_integration.py": "the study that compared the rules", "tools/gtr_closure_decimation.py": "stored study",
    "tools/gtr_family_decimation.py": "stored study", "tools/gtr_recon_decimation.py": "stored study", "tools/extend_session_ledgers.py": "ledger prose",
    "tools/data_health.py": "uses missingness only", "tools/dem_step_grade.py": "stored study", "tools/energy_reasons.py": "uses missingness only",
}

# not part of any build or ingestion stage (one-off or retired)
DEAD = ("build_seasonal_dashboard.py classify_all_columns.py cohort_fixes_p0.py tools/f03_followups.py tools/grade_energy_flows.py tools/m340_splice.py "
        "tools/m368_ledger_round.py tools/m382_splice.py tools/m745_decomposition.py tools/mc_dq_note_refresh.py tools/weather_proxy.py tools/m349_nan_offset_effect.py").split()


def readers():
    files = subprocess.check_output(["git", "-C", ROOT, "ls-files", "*.py"], text=True).split("\n")
    out = []
    for f in files:
        base = f.rsplit("/", 1)[-1]
        if not f or f.startswith(("audit_package", "tests/", "analyses/", "audit/")) or base.startswith("test_"):
            continue
        with open(os.path.join(ROOT, f), encoding="utf-8") as h:
            if PATTERN.search(h.read()):
                out.append(f)
    return out


def test_every_reader_is_classified():
    known = set(ROUTED) | set(INHERITS) | set(KEPT_R0) | set(DEAD)
    new = sorted(set(readers()) - known)
    assert not new, "unclassified readers of rule-dependent columns (route them or record why they stay on r0): %s" % new
    assert not (set(ROUTED) & (set(KEPT_R0) | set(DEAD))), "a file is both routed and kept"


def test_routed_files_really_route():
    for f in ROUTED:
        with open(os.path.join(ROOT, f), encoding="utf-8") as h:
            text = h.read()
        assert re.search(r"throughput_rule|throughput_frame|_rule_frame|rule_overlay|_rule_overlay|exposure_frame|row_overrides|throughput_c1", text), f


def test_dead_files_are_not_stages():
    with open(os.path.join(ROOT, "tools", "ingest_stages.json"), encoding="utf-8") as h:
        stages = h.read()
    live = [f for f in DEAD if '"%s"' % f in stages]
    assert not live, "files marked dead are ingestion stages: %s" % live


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)

# a routed helper must be defined before the first module-level statement that calls it (m373_point and m297_comparison_cube failed at run time on this)
import ast
def _early_calls(path):
    with open(os.path.join(ROOT, path), encoding="utf-8") as fh:
        tree = ast.parse(fh.read())
    helpers = {n.name: n.lineno for n in tree.body if isinstance(n, ast.FunctionDef) and n.name.startswith("_rule")}
    guard = next((n.lineno for n in tree.body if isinstance(n, ast.If) and "__name__" in ast.unparse(n.test)), None)
    found, todo = [(path, h, l) for h, l in helpers.items() if guard and l > guard], [n for n in tree.body]
    while todo:
        n = todo.pop()
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            continue
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.lineno < helpers.get(n.func.id, 0):
            found.append((path, n.func.id, n.lineno))
        todo.extend(ast.iter_child_nodes(n))
    return found
bad = [x for p_ in ROUTED for x in _early_calls(p_)]
assert not bad, "helper called before its definition: %r" % bad
print("OK helper order")
