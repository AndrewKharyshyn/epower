"""M852 display tests (spec analyses/M852_spec.md sections 24-25): the All-year model section binds to S.allYearModel (no typed number),
leads with the observed-months statement and the conditional range, shows the real-km weighting beside the composition point, carries the
profile note and the disclosures, the old M28 rows and labels are gone, and the legacy year-based constants are not rendered."""
import json, os, re, sys
REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
jsx = open(os.path.join(REPO, "xtrail_summary.jsx"), encoding="utf-8").read()
A = json.load(open(os.path.join(REPO, "summary_arrays.json"), encoding="utf-8"))
V = A["allYearModel"]
i = jsx.index("function AllYearModelView()")
j = jsx.index("\nfunction ", i + 10)
body = jsx[i:j]

# bound, not typed: every table value reads the payload; no numeric literal of the result appears in the component
for marker in ("data-ay-lead", "data-ay-bracket", "data-ay-point", "data-ay-s1", "data-ay-months", "data-ay-exposure", "data-ay-stress", "data-ay-stage0", "data-ay-disclosures"):
    assert marker in body, marker
for lit in (str(round(V["mix"]["allYear"]["exactPct"]["city"], 1)), str(round(V["exposure"]["annual"]["km"]["point"]))):
    assert lit not in body, lit
assert "AY.bracketPct.lo[k]" in body and "dec.S1a_kmWithinSeasonCalendarBetween[k]" in body and "dec.S1b_kmPooledAllSupportedMonths[k]" in body

# lead names the observed months and the range-only rule; known-answer payload facts the lead depends on
assert V["exposure"]["gap"]["monthsSupported"] == len([m for m in V["supportTable"] if V["supportTable"][m]["supported"]])
assert V["exposure"]["gap"]["headlineRangeOnly"] == (V["exposure"]["gap"]["unobservedCalendarShare"] > 0.2)
assert "months observed" in body and "conditional range" in body and "composition point, model input" in body.replace("Composition point, model input", "composition point, model input")

# seasonal-fit view: M28 prior rows and band removed, one replaced note stays
k = jsx.index("function SeasonalFitsView")
seg = jsx[k:k + 12000]
for gone in ("M28 prior", "Beside the M28", "pri.lo", "rcp.lo", "Q2.priorM28"):
    assert gone not in seg, gone
assert "earlier assumption-based all-year model was replaced" in seg

# old labels and legacy year-based constants are not rendered
for gone in ("All-year model (M28)", "M28 prior", "input assumption (not fitted here)", "S.selectedConstant", "S.observedConstant", "S.seasonalYears", "S.seasonalAcc", "calendarLifeYrShaded"):
    assert gone not in jsx.replace("seasonalYears: A.seasonalLife", "").replace("seasonalAcc: A.seasonalLife", ""), gone
assert A["seasonalLife"] and "calendarLifeYrShaded" in A["seasonalLife"]            # the legacy block stays in the payload, dormant

# KPI card binds the range of FCE per year, not a point
assert "S.allYearModel?.exposure?.annual?.fce?.bracket" in jsx and 'l: "All-year model"' in jsx

# wording: nothing in the payload block or the component reads as a life figure, a typical year or a measured mix
blob = json.dumps(V).lower() + body.lower()
for w in ("years to end of life", "battery life", "typical year", "average driver", "typical driver", "hot season", "more accurate"):
    assert w not in blob, w
assert "not an article figure" in json.dumps(V["labels"]).lower()
print("OK test_m852_display")
