# M956 spec: text consistency (wording only)

Source: self-audit 2026-12-22, dashboard findings Medium 2, 3, 5-12, 14, 17-20, all Low items; code finding A5 and the hardcoded historical figures; "app-counter" naming. No estimator, eligibility or figure changes. Numbers in new wording are bound to S.* keys (or written by the producer from its own values), never typed. Old wording of each fix is added to language_gate.py (M956-*). No chart is removed. Payload keys are not renamed.

| Id | Now | New wording (braces = bound) |
|---|---|---|
| m2 | Records: "always below the hottest-probe figure by the fixed ~9°C spatial gradient" (measured median of T1 minus pack maximum is about 1 °C; 9 °C is the pack-to-intake gap) | "never above the hottest-probe figure". Other offsets on Health / Conclusions: check against their sources, keep only if they name what they compare |
| m3 | Risk map: headline count uses the previous drive-maximum rule while the chart draws the timing-tier rule; axis note "assumed-capacity units" on a rated 5 Ah basis | Headline = the timing-tier count (the one drawn); previous count stays in the method note. "rated 5 Ah basis" |
| m5 | "clearly out-predicts SoC alone"; "demand, not SoC, sets the trigger" | "predicts better than SoC alone, though the absolute skill is low (PR-AUC {a} against {b}; fitted on {n} drives)"; "the start probability is associated with power demand more than with SoC" |
| m6 | "The two leading triggers are power demand and high-speed cruise" | "The two largest single tags are ...; the SoC-maintenance tags together account for {x} % and {u} % of starts are unclassified" |
| m7 | "Every trip departs cold ... and with a depleted buffer" | "At the median, the departure window is colder than mid-trip ({coolant} °C, CI). The departure SoC difference ({soc} pp, CI) is not resolved." The second sentence is derived from whether the CI includes 0; KPI subtitle "SoC against mid-trip" instead of "depleted buffer" |
| m8 | "a level shift ... fits better than a steady linear trend" only | add "; a model with calendar-month fixed effects fits better still" derived from the model AICs (only when true), and say which model the quoted slope comes from |
| m9 | Step and dependence limits: "autocorrelation about 0.27", "about 20 weeks", "about 22 effective weeks", "late window is 8 days" | written by the producers from their own values ({rho}, {G}, late-window days) |
| m10 | "every energy-stress measure moves in the benign direction"; "One measure looks adverse: loaded cell spread 22.5 vs 22.5 mV (p=0.9987)" | derived from the p values: "point estimates are lower when the engine stays cold; differences with p >= 0.05 are not resolved"; "looks adverse" only when the difference is resolved, else "loaded cell spread does not differ" |
| m11 | "an elevation is resolved only within 44 h" as a memory time course | "... is resolved within {h} h only; the shorter windows lie below baseline and are not resolved, so no time course is established (several windows, not adjusted for multiplicity)", conditional on the shorter-window cells |
| m12 | Evidence ledger: mixed-effects "failed to converge (Singular matrix)" typed literal; Methods: converged, with an estimate | ledger sentence derived from the same payload record Methods uses (converged / estimate, or the failure) |
| m14 | Fuel: "current at {410} drives", "same 259 canonical-clean drives" beside 648, "shoulder-enriched (30 % vs 25 %)" while Cold is more enriched | first two: state the basis as the one-off pass they come from ("one-off pass, not refreshed"); third: name the most enriched cohort from the values |
| m17 | "the generator holds it there"; "the controller lets it ride a lower setpoint" | "the SoC band is lower at these speeds"; no statement of control intent |
| m18 | "Flat terrain means baro is mostly weather-driven" (corpus relief span about 1 km) | delete the sentence |
| m19 | 873, 876 and 878 drives with incompatible explanations | each place states its own selection with a computed count ({878 - engineOnDrives} drives lack one channel; the per-100 km rate set is drives with distance) |
| m20 | "about 44-82 %" SoC window | "{min}-{max} %" from S.eolBaselines.socWindow |
| L1 | Ukrainian channel name inside an English caption | "calculated boost pressure" (the Methods raw-column list keeps literal column names) |
| L2 | "start start < 28 C", and other real missing spaces / doubled words found in the DOM | fixed |
| L3 | "p=1.0000", "seed range 0.000-0.000" | "p > 0.999", "p < 0.001" via one formatter |
| L4 | Second vehicle: rear-motor applicability note "(e-4ORCE (AWD) only ...)" | removed from display; source citations that name e-4ORCE stay |
| L5 | "Measured" badges on ECU / app-reported values | "Logged" |
| L6 | Old master hash 91c147b1 printed in reader text | removed or labelled as the hash of that earlier result |
| L7 | n=40 history note; "In the historical v5-era corpus (n=107) ... 6.22 to 3.79" | both sentences removed (internal history) |
| L8 | the app distance counter called "odometer" (advance, basis) | "app distance counter"; the 99.3 % share itself is M958 |
| A5 | key starts_per_100km holds current reversals | add current_reversals_per_100km; keep the old key, marked deprecated |

Out of scope: medium 1, 4, 13, 15, 16 (M957), H1 replacement (M958), chart corrections (M959), payload stamps (M961).

Checks: a gate or test per derived sentence where the wording depends on a sign or a p value; semantic gate, jsdom, text pins, ci_local, release_check. Director wording review of this spec before implementation; no blind audit (no new figure).

## Rev 1: Director wording review (verdict: revise), applied
- m11 is a sign error, not wording: the `elevated` flag tested p < 0.05 only; the 44 h and 72 h ceilings (71.5, 71.0 %) are BELOW the 73.5 % baseline. **Stated deviation from "no figure changes"**: the flag now also requires median > baseline; leaves changed: socBandReset.windows[44h, 72h].elevated true -> false, persistenceH 72 -> null, retracted.reason. Wording derived from sign and p.
- m5: "start probability varies more across speed strata than across SoC"; PR-AUC quoted with SoC-only value, event rate and fit drives.
- m6: top two tags from the sorted shares; "tags", not "triggers".
- m3: the headline states both parts (within 3 s; paired 3-10 s).
- m8: month-fixed-effects note says it gives no linear slope.
- m9: "week clusters" / "ISO weeks", not "effective weeks"; the stale "fit as well as" limit corrected.
- m10: "no difference ... is resolved", and the partial-correlation sentence only when the difference is resolved.
- m12: "bfgs converged after lbfgs raised", per metric, with validity.
- m20: "observed SoC range". L5: "Derived" for the departure deltas.

## Deviations and deferred
- L6 (old master hash in carried basis notes): deferred to M965 (hashes out of reader text); the notes are accurate about which build they used.
- L2 "km/h):at least" and table-cell concatenations: text-extraction artefacts between blocks, not defects.
- m19: only the "Five early-May files" sentence had a wrong count; the other counts name different selections.
- m2: the other pack/probe offsets on Health and Conclusions were not changed (not verified as wrong).
