"""M326 known-answer tests for language_gate.py (matching rules per Director rev 2) and a regression check on the existing semantic_gate FORBIDDEN list."""
import ast, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, "..", "..")
sys.path.insert(0, ROOT)
import language_gate as lg

# normalisation: arrows/hyphens/slashes/case/NFKC collapse
assert lg.norm("Tank→Traction") == "tank traction" and lg.norm("fuel-rate  PID") == "fuel rate pid" and lg.norm("410/410") == "410 410"
# positive hits: plural, case, hyphen, concatenated-words (jsdom dump) variants
assert lg.hit_phrase("no fuel-rate PID", "There is NO Fuel Rate PID on this drive")
assert lg.hit_phrase("amplitude floor", "a 1.0% Amplitude Floors rule") and lg.hit_phrase("amplitude floor", "amplitudefloor")      # plural + stripped form
assert lg.scan_text("not transfer re-serializations") == ["M325-reserialize"], lg.scan_text("not transfer re-serializations")
assert "M325-reserialize" in lg.scan_text("a transfer re-serialization (BOM)")
assert "M325-410" in lg.scan_text("byte-identical within the study archive, 410/410")
assert "W0-zerogtc" in lg.scan_text("early logs that contribute 0.0 GTC") and "W0-zerogtc" in lg.scan_text("this contributes 0.0 gtc")
assert "W0-fuelflow-avail" in lg.scan_text("fuel-flow / injector data are not available to confirm it.")
assert "W0-fuelflow-avail" in lg.scan_text("would require fuel-flow data, which the OBD logger does not provide.")
assert "W0-fuelflow-avail" in lg.scan_text("that would require fuel-flow data the logger does not provide.") and "W0-fuelflow-avail" in lg.scan_text("the OBD stream carries no fuel-flow channel.")
assert lg.scan_text("85 of those drives carry the fuel-flow PID.") == [] and lg.scan_text("no injector data are logged, and the logged fuel rate is app-calculated (air-flow based)") == []
assert "W0-zerogtc" in lg.scan_text("they contribute zero GTC") and "W0-zerogtc" in lg.scan_text("contributes 0 GTC")
assert "W0-fuelflow" in lg.scan_text("There is no fuel-flow data in the corpus") and "W0-fuelflow" in lg.scan_text("no fuel flow channel")
assert "M325-originals" in lg.scan_text("originals unavailable") and "M325-originals" in lg.scan_text("the originals are unavailable")
# context rule: 'great majority' only with fuel/PID nearby; unrelated use passes
assert "W0-greatmajority" in lg.scan_text("no fuel-rate PID on the great majority of drives")
assert lg.scan_text("the great majority of cycles are shallow") == []
# negation allowance and window (generic ctx fixture, used by later waves, e.g. 'measured' near fuel/generator)
assert lg.hit_ctx("measured", ["fuel", "generator"], "fuel energy is measured by the shunt")
assert not lg.hit_ctx("measured", ["fuel", "generator"], "fuel energy is not measured here")
assert not lg.hit_ctx("measured", ["fuel", "generator"], "the odometer is measured and the weather was warm and the road long and fuel")   # outside the 4-token window
# W2a rules
assert "W2-nocold" in lg.scan_text("(Warm/Shoulder; no Cold)") and "W2-nocold" in lg.scan_text("regimes; No Cold) winter")
assert lg.scan_text("no colder pack was verified") == [] and lg.scan_text("no cold soak was verified") == []      # near-misses must pass
assert "W2-sub15" in lg.scan_text("No sub-15°C pack data exists") and "W2-sub15" in lg.scan_text("no sub-15 °C ambient data")
assert "W2-seasonlabel" in lg.scan_text("All-data reference · season filter does not apply") and lg.scan_text("thermal-cohort filter does not apply") == []
assert "W2-warmseason-corpus" in lg.scan_text("the whole corpus is warm-season, so pack") and "W2-warmseason-corpus" in lg.scan_text("Warm-season data only.")
assert lg.scan_text("Cold: 2 observed drives on 1 date (2026-09-30), below the minimum support") == []
# W3a rules
assert "W3-measuredfade" in lg.scan_text("Power fade is measured (M25)") and "W3-measuredfade" in lg.scan_text("the measured power-fade trend")
assert lg.scan_text("a proxy, not a power-fade measurement") == []
assert "W3-nodetectable" in lg.scan_text("No detectable cell-spread trend at 8741 km") and lg.scan_text("Cell-spread trend not resolved at 8741 km") == []
assert "W3-nofade" in lg.scan_text("zero — no fade") and lg.scan_text("zero trend") == []
assert "W3-mde" in lg.scan_text("MDE ±1.7%/yr") and "W3-mde" in lg.scan_text("the minimum detectable effect") and "W3-mde" in lg.scan_text("read with its detection limit")
assert lg.scan_text("95% CI half-width ±1.7%/yr (precision, not a power calculation)") == []
assert "W3-mde" in lg.scan_text("minimum detectable fade") and "W3-mde" in lg.scan_text("not yet resolvable now") and "W3-mde" in lg.scan_text("would need a 24-month window")
assert lg.scan_text("equals the half-width after ~24 months (planning figure, ~50% power)") == []
assert lg.scan_text("gap detection and the PID cadence") == []
assert "W3-wikner" in lg.scan_text("(5%, protective per Wikner)") and "W3-wikner" in lg.scan_text("elevated per Wikner") and lg.scan_text("lower-weight rung: assumed, Wikner cross-check") == []
assert "W3-sharedcoolant" in lg.scan_text("ambient, tracking the shared coolant loop and sustained load") and lg.scan_text("tracking sustained load") == []
# W4a rules
assert "W4-measuredcapture" in lg.scan_text("= measured capture efficiency — the fraction") and "W4-measuredcapture" in lg.scan_text("measured capture by pack temperature (M22)")
assert lg.scan_text("apparent kinetic-energy recovery proxy") == [] and lg.scan_text("apparent KE recovery by pack temperature") == []
assert "W4-fulldod" in lg.scan_text("the cumulative damage is only 99 full-DoD-equivalents") and "W4-fulldod" in lg.scan_text("full-DoD-equivalent cycles")
assert lg.scan_text("a full-DoD cycle unchanged") == [] and lg.scan_text("depth-squared weighted cycle sum (generic k=2, uncalibrated)") == []
assert "W4-10x" in lg.scan_text("roughly a 10× depth mitigation") and "W4-10x" in lg.scan_text("(~10× mitigation).") and "W4-10x" in lg.scan_text("roughly a 10x mitigation")
assert lg.scan_text("a depth-weighting scenario, not a measured mitigation") == [] and lg.scan_text("10 drives were mitigated") == []
assert "W4-ambientbin" in lg.scan_text("Apparent KE recovery proxy by ambient bin (%)") and lg.scan_text("recovery proxy by pack-temperature bin") == []
assert "W4-pureregenkpi" in lg.scan_text("peak charging ceiling (pure regen)") and lg.scan_text("peak charging ceiling (engine-off braking; classifier-conditional)") == []
assert lg.scan_text("high-SoC reduction (pure regen)") == ["W4-pureregenkpi"]
assert "W4-startproxy" in lg.scan_text("Engine-start proxy per 100 km") and lg.scan_text("Current-direction reversals per 100 km, not a counted engine start") == []
# W5a rules
assert "W5-preinstr" in lg.scan_text("is the pre-instrumentation-era files with no pack-temperature channel at all, unrelated to ambient coverage")
assert lg.scan_text("is drives that do not enter the ambient rows (no parseable recorded ambient value, or no Sensor-1 pack-temperature trajectory)") == []
assert "W5-novel" in lg.scan_text("the first-ever study") and "W5-novel" in lg.scan_text("a novel method") and lg.scan_text("the first drives of May") == []
# W6a rules
assert "W6-equilibrium" in lg.scan_text("the pack reaches thermal equilibrium and holds") and "W6-accumulator" in lg.scan_text("the signature of a thermal accumulator reaching equilibrium")
assert lg.scan_text("not a demonstrated thermal equilibrium") == [] and lg.scan_text("a finite maximum, not an established equilibrium") == []
assert lg.scan_text("does not establish thermal equilibrium") == []
assert "W6-literal38" in lg.scan_text("calc engine load during these discharge seconds averages ~38%") and "W6-literal38" in lg.scan_text("calculated engine load during these discharge seconds averages ~38% (p95 ~43%)")
assert "W6-nearequilibrium" in lg.scan_text("warm starts are already near equilibrium and rise only a few degrees") and lg.scan_text("warm starts begin close to their peak") == []
# W1a rules
for old, rid in [("The battery is a buffer, corroborated through the fuel channel.", "W1-buffercorroborated"), ("Roughly two-thirds of fuel energy is lost as engine heat", "W1-twothirds"),
                 ("at a near-neutral net of +0.3 kWh/100 km", "W1-nearneutral"), ("The BSFC anchor is grounded in this corpus, not assumed.", "W1-grounded"),
                 ("Two independent paths agree in shape.", "W1-independentpaths"), ("the buffer conclusion does not depend on any one assumption", "W1-robust"),
                 ("whole-chain tank→bus efficiency", "W1-tank"), ("Tank→traction η = 18%", "W1-tank"), ("Only Fuel (chem) is measured", "W1-fuelchemmeasured"),
                 ("The generator repays half the debt", "W1-repays"), ("Engine-Start Context Taxonomy (why the generator fires)", "W1-whygen"),
                 ("of measured transient buffering", "W1-transient"), ("the charge/discharge round-trip-loss gap", "W1-roundtrip"), ("charge/discharge round-trip-loss asymmetry", "W1-roundtrip")]:
    assert rid in lg.scan_text(old), (old, lg.scan_text(old))
for old in ["The pattern is the buffer thesis in miniature", "This is the per-second core of the buffer argument.", "the bidirectional signature of a power buffer.", "The buffer does the heavy lifting precisely where",
            "The buffer is real and bidirectional", "and the buffer covers the gap", "so the buffer's relative role recedes", "the buffer conclusion does not hinge on any one assumption"]:
    assert any(r in lg.scan_text(old) for r in ("W1-bufferthesis", "W1-robust")), old
assert lg.scan_text("a bidirectional pattern consistent with a power-buffer role (a state-mix description, not a validation of the generator split)") == []
assert "W1-enrichment" in lg.scan_text("enrichment") and lg.scan_text("isolates enrichment cold friction from duty cycle") == ["M427-F18-isolates"]        # M427 (audit F18) supersedes the earlier W1b allowance: matched cells give a conditional contrast, they do not isolate
assert "W1-independentcorrob" in lg.scan_text("an independent corroboration of M265.")
assert "M813-withinday-corroboration" in lg.scan_text("Independent corroboration (M223.2). A second test corroborating the persistence finding above via a completely different mechanism.")
assert "M813-withinday-corroboration" not in lg.scan_text("Within-day order test (M223.2). It tests within-day order only, not resemblance across days.")
assert "M817-battery-ambient-wording" in lg.scan_text("Pack-mean (4-sensor) battery temperature vs the ambient. Pack driven +16 to +26 C above ambient on long fast legs. Both are expected given the conditions.")
assert "M817-battery-ambient-wording" not in lg.scan_text("Mean of the pack temperature sensors logged in each second (up to four; seconds with fewer than four sensors are included).")
assert "M818-conclusions-wording" in lg.scan_text("Engine runtime is associated with demand-related buffering behaviour rather than road speed. Total energy cycled through the cells is large relative to net discharge. Each engine restart is buffered.")
assert "M818-conclusions-wording" not in lg.scan_text("Dependence on demand or road speed is not tested here. Gross throughput is 2.067 times gross discharge.")
assert "M819-sensor1-gap-wording" in lg.scan_text("See the 4-sensor chart above for the pack mean, which runs ~4-6 C cooler at equilibrium. Sensor 1 is always the hottest.")
assert "M819-sensor1-gap-wording" not in lg.scan_text("Sensor 1 minus the four-probe mean of the same row has median 2.5 C (pooled rows, no interval).")
for ok_text in ["f_gen is a model-derived sensitivity index, not a metered split", "net traction/fuel index (model-derived)", "not a measured round-trip inefficiency",
                "Fuel is logged volume x assumed E10 LHV (the logged fuel rate is app-calculated)", "Net pack energy recovers half the debt", "assumed high-load (boost proxy)",
                "Path A and Path B share priors, so this is a consistency check on M265, not an independent corroboration"]:
    assert lg.scan_text(ok_text) in ([], ["W1-independentcorrob"]) and not any(r.startswith("W1-") and r != "W1-independentcorrob" for r in lg.scan_text(ok_text)), (ok_text, lg.scan_text(ok_text))
# M333 rules
assert "W7-conserved" in lg.scan_text("1 · Fuel → HV bus  (conserved cascade)") and "W7-conserved" in lg.scan_text("2 · Traction supply split  (conserved)")
assert "W7-conserved" in lg.scan_text("each cohort is a separate Sankey at identical node positions") and "W7-sensitivityindex" in lg.scan_text("f_gen is a sensitivity index, not an identified share")
assert lg.scan_text("allocation sketch, not conserved") == [] and lg.scan_text("f_gen is an allocation index") == []
# M334 rules
for old, rid in [("Cold-Start Thermal Fuel Penalty", "W8-penalty"), ("what does cold-engine warm-up actually cost in fuel?", "W8-penalty"), ("naive trip penalty", "W8-penalty"),
                 ("The naive 1.4× trip-level penalty decomposes cleanly", "W8-penalty"), ("the combustion-penalty result rests largely", "W8-penalty"), ("ambient-driven, not a winter penalty", "W8-penalty"),
                 ("at 2.1 kWh the whole pack holds under 0.1 L of fuel-equivalent", "W8-literals"), ("per-trip |correction| p95 up to ~2.5 for short high-drift trips", "W8-literals"), ("≈3% — small", "W8-literals"),
                 ("per-trip fixed fuel (cold-start/idle)", "W8-fixedfuel"), ("4b — Generator→Traction Electrical Energy", "W8-4b"), ("see section 4b", "W8-4b")]:
    assert rid in lg.scan_text(old), (old, lg.scan_text(old))
assert "W8-ecufuel" in lg.scan_text("Fuel flow measured: ECU fuel-flow PID, 181/410 drives")
for ok_text in ["Cold-start fuel-rate association (adjusted)", "an association, not a cost estimate and not a causal effect", "naive trip ratio", "per-trip intercept (unattributed)",
                "the cold-penalty perturbation of P_aux", "SoC-balanced scenario (η=0.30)"]:
    assert not any(r.startswith("W8-") for r in lg.scan_text(ok_text)), (ok_text, lg.scan_text(ok_text))
# hedged, correct text must NOT fail
for ok in ["engine brake thermal efficiency is therefore model-derived", "the logged fuel rate is calculated by the logger app and present on a subset of drives",
           "cycles with a range below 1.0 pp are dropped", "the remainder are excluded from GTC, not counted as zero", "156 of 489 canonical archived copies match the manifest"]:
    assert lg.scan_text(ok) == [], (ok, lg.scan_text(ok))
# payload: values only, never keys
assert lg.scan_payload({"amplitude floor": "ok", "RegenByTempMeasured": {"x": "fine"}}) == {}
assert "W0-amplitude" in lg.scan_payload({"a": [{"b": "1.0% amplitude floor"}]})
# jsx: strings FAIL, comments WARN
code, warn = lg.scan_jsx("const a = 1; // no fuel-rate PID in comment\n/* amplitude floor block comment */\nconst t = 'ok';")
assert code == [] and set(warn) == {"W0-fuelpid", "W0-amplitude"}, (code, warn)
code, warn = lg.scan_jsx("<p>byte-identical, 410/410</p>")
assert code == ["M325-410"] and warn == []
# regression: every existing semantic_gate FORBIDDEN phrase is detectable by the new matcher (migration safety)
src = open(os.path.join(ROOT, "semantic_gate.py"), encoding="utf-8").read()
tree = ast.parse(src)
fb = [n for n in ast.walk(tree) if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "FORBIDDEN"][0]
phrases = [e.elts[0].value for e in fb.value.elts if isinstance(e.elts[1], ast.Constant) and e.elts[1].value is not None]
assert len(phrases) >= 26, len(phrases)
for p in phrases:
    if not lg._words(p):
        continue                                       # purely symbolic entries cannot be word-matched; they stay on the exact-substring check A
    assert lg.hit_phrase(p, "xx " + p + " yy"), p
# M510 (audit 2026-10-25 A02): the removed route-mix / season wording and the withheld-claim wordings are detected, the bound replacements are not
_r = {x.rid: x for x in lg.RULES}
assert _r["M510-A02-shoulder-urbanonly"].hits("Shoulder is urban-only") and not _r["M510-A02-shoulder-urbanonly"].hits("urban-only clean drives, Warm vs Shoulder")
assert _r["M510-A02-nohighway-fuel"].hits("urban-dominated (no pure-highway fuel)") and _r["M510-A02-nohighway-fuel"].hits("warm-season only (no seasonal-cold penalty)")
assert not _r["M510-A02-nohighway-fuel"].hits("90 % of trips urban, 52 % of distance non-urban (5 highway trips)")
assert _r["M510-A02-degradation-claim"].hits("The cell-spread slope proves pack degradation") and not _r["M510-A02-degradation-claim"].hits("does not establish pack degradation")
assert _r["M510-A02-capacity-proven"].hits("this confirms the pack capacity is 1.8 kWh") and not _r["M510-A02-capacity-proven"].hits("does not prove that the full pack is a 1.8 kWh pack")
_r512 = _r["M512-A04-engine-runtime"]
assert _r512.hits("Total engine (generator) runtime and its rate") and _r512.hits("measured engine-on hours") and not _r512.hits("Engine-on time inside RPM-supported intervals (duration-scaled, imputed)")
# M933 (owner 2026-12-21): the removed revision-tag list wording is detected, the neighbouring glossary group titles are not
_r933h, _r933f = _r["M933-revision-tags-heading"], _r["M933-revision-tags-footer"]
assert _r933h.hits("Revision tags (M-numbers)") and _r933h.hits("<Grp title=\"Revision tags (M-numbers)\"/>") and not _r933h.hits("Abbreviations") and not _r933h.hits("Methods & statistics")
assert _r933f.hits("M-numbers are internal revision identifiers; names above summarise the CHANGELOG entry") and not _r933f.hits("Revision history is kept in CHANGELOG.md")
# M935 (M924 C9 follow-up): the old cell-spread Records wording is detected, the replacement wording is not
_r935 = {k: _r[k] for k in ("M935-cell-spread-defensible", "M935-cell-spread-collapses", "M935-cell-spread-artifact")}
assert _r935["M935-cell-spread-defensible"].hits("shown for completeness against the p95 row, which is the defensible statistic.")
assert _r935["M935-cell-spread-collapses"].hits("it collapses back to the ~10 mV resting baseline within the same drive.")
assert _r935["M935-cell-spread-artifact"].hits("A polarization/thermal artifact, not divergence -- it collapses back")
for _k in _r935.values():
    assert not _k.hits("this row does not identify which; neither row is identified here as the preferred statistic; a high value can come from polarization, a temperature difference or timing skew")
# M936: attribution wording of the channel-family comparison is detected; the plain description is not
_r936 = [_r[k] for k in ("M936-family-explains", "M936-family-causes", "M936-family-explained-away")]
assert _r936[0].hits("the later excess is explained by the channel family")
assert _r936[1].hits("the excess is caused by the fuel-rate channel family")
assert _r936[2].hits("the excess is explained away by the channel family")
for _k in _r936:
    assert not _k.hits("family and date are not separable by this comparison; the channel family moves with the date")
# M937: the old ledger artifact claims are detected, the replacement wording is not
_r937 = [_r[k] for k in ("M937-ledger-load-artifact", "M937-ledger-coolstart-artifact")]
assert _r937[0].hits("a load/temperature artifact of the deep SoC swing, not divergence.")
assert _r937[1].hits("a cool-start/low-pack-T artifact (M25 R is strongly T-dependent), not divergence.")
for _k in _r937:
    assert not _k.hits("these two values do not identify the cause of the raw spread; consistent with a cool start / low pack temperature; one drive does not separate temperature from other causes")
# M938: the old ledger "null trend" wording is detected, the replacement is not (and passes every other rule)
_r938 = _r["M938-ledger-trend-null"]
assert _r938.hits("M25 proxy; T-controlled trend remains null, CI [-7.24, +5.52] mohm/month")
_new938 = "the T-controlled monthly trend of this estimated proxy is not resolved in this window, CI [-7.24, +5.52] mohm/month; this does not establish that there is no trend"
for _k in _r.values():
    assert not _k.hits(_new938), _k
# M939: the old whole-drive wording of two Records notes is detected, the replacement is not
_r939 = [_r[k] for k in ("M939-engine-load-in-range", "M939-intake-excluded-whole")]
assert _r939[0].hits("Highest in-range OBD Absolute Engine Load PID value (can exceed 100% under boost")
assert _r939[1].hits("valid range -40 to 80 \u00b0C; a drive whose maximum exceeds 80 \u00b0C is excluded whole)")
for _k in _r939:
    assert not _k.hits("Highest retained OBD Absolute Engine Load PID value; samples above the 300% policy limit are quarantined at the source as out-of-range samples; samples outside it are quarantined at the source as out-of-range samples and the drive stays")
print("OK language_gate: normalisation, plural/stripped/ctx/negation rules, payload-values-only, jsx comments WARN, %d legacy phrases still detectable" % len(phrases))
