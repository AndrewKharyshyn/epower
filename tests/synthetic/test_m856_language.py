"""M856 (analyses/M856_spec.md Rev 3, section 12 test 4): negative language tests. Each label sentence of 4.6 passes M856-compiled-wording (global + scoped), M446-stratified-display, M551-N01-runs, M553-N13-window-use and
M781-bms-single-view-wording; each forbidden pattern is caught in a compiled context; scope tests: the existing pooledReference label passes, the word 'pooled' inside a compiled payload block or data-* node fails,
and a compiled caption rendered outside its data-* node fails (scope-leak, caption identified by its payload source)."""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
os.chdir(ROOT); sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import language_gate as LG

LABELS = [
    "Both (compiled): fast-polled and slow-polled drives (logger RPM sampling interval below / at or above 1 s) combined; fast-polled share 37.5 % of the kinetic energy of this bar. A mixture of two logger cadences, not a correction and not comparable with a single-cadence bar.",
    "The cadence-invariance check B6 FAILED (14 of 22 supported cells fail); the compiled column does not change the B6 outcome.",
    "Both cadences (compiled): fast and slow logger cadence regimes combined; fast share 41.2 % of runs, 55.0 % of drives. A mixture of two logger cadences, not a correction and not comparable with a single-cadence value.",
    "Window-use verdict given per cadence stratum only.",
    "All logs (composite, kW): earlier and later logging periods combined; earlier-log share 62.0 % of seconds. The earlier logs were converted to kW by the pipeline on a coarser value step; a mixture of two logging periods, not a correction.",
    "supported only after combining the two cadences; neither cadence alone meets the support floor",
    "not displayed pending review", "resolution not evaluable", "verdict given per cadence stratum only",
    "the shape across bins partly reflects the cadence mix", "resolution brackets of the contributing strata",
]
for s in LABELS:
    assert LG.scan_text(s) == [], (s, LG.scan_text(s))                       # global rules (M446, M551, M553, M781, M856 global, every other rule)
    assert not LG.M856_SCOPED.hits(s), s                                      # scoped rule
# each forbidden pattern is caught in a compiled context (scoped) or globally
FORBID_SCOPED = ["the pooled column", "a representative level", "the typical value", "a corrected bar", "the bar rises with temperature", "a gradient across bins", "falls over the range", "increases across bins", "decreases with SOC"]
for s in FORBID_SCOPED:
    assert LG.M856_SCOPED.hits(s), s
FORBID_GLOBAL = ["cadence independent", "cadence-free level", "resolves the B6 check", "discharges the cadence invariance check B6", "the overall true level", "the actual level"]
for s in FORBID_GLOBAL:
    assert "M856-compiled-wording" in LG.scan_text(s), s
# scope tests
A = {"regenDisplayV2": {"cohorts": {"all": {"pooledReference": {"label": "cadence-mixed pooled, reference only"}}}},
     "regenDisplayV2Compiled": {"label": LABELS[0]}}
assert LG.scan_compiled_payload(A) == {}                                      # the existing pooledReference label passes
A["regenDisplayV2Compiled"]["note"] = "the pooled column of both cadences, a longer compiled caption"
assert "M856-compiled-wording" in LG.scan_compiled_payload(A)                  # 'pooled' inside a compiled payload block fails
assert LG.scan_compiled_dom({"data-regen-compiled": "the pooled column"}) == {"data-regen-compiled": True} and LG.scan_compiled_dom({"data-regen-compiled": LABELS[0], "other": "pooled"}) == {}
leak = LG.scan_compiled_leaks(A, {"charts__all": "intro text. the pooled column of both cadences, a longer compiled caption. more text"})
assert leak and leak[0][0] == "charts__all"                                    # a compiled caption rendered outside its data-* node fails
assert LG.scan_compiled_leaks({"regenDisplayV2Compiled": {"label": LABELS[0]}}, {"charts__all": LABELS[0]}) == []
# the existing pooled wording elsewhere in the dashboard is not hit by the global rule
assert LG.scan_text("cadence-mixed pooled, reference only") == []
# M872 deviation: the old ordered-relation wording is caught in the compiled BMS block / node only
OLD = "below-maximum median is higher in each warmer supported bin (5, 10 C, lower bin edges); descriptive, not a temperature effect"
assert LG.M856_SCOPED_BMS.hits(OLD) and LG.M856_SCOPED_BMS.hits("no ordered relation is established")
assert "M856-compiled-wording" in LG.scan_compiled_payload({"bmsPowerMapComposite": {"x": OLD}})
assert LG.scan_compiled_payload({"bmsPowerMap": {"eras": {"hp": {"input": {"monotone": {"maxShare": OLD}}}}}}) == {}     # the per-period payload is untouched
assert LG.scan_compiled_dom({"data-bms-composite": OLD}) == {"data-bms-composite": True} and LG.scan_compiled_dom({"data-regen-compiled": "no ordered relation is established"}) == {}
for s in LABELS:
    assert not LG.M856_SCOPED_BMS.hits(s), s
print("test_m856_language: OK")
