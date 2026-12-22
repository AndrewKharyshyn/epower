# Owner decisions, Wave 0 of the 2026-11-11 self-audit handoff (Andrii, chat, 2026-11-12)

Quoted decision: "D-0X: Agree with your recommendation. D-08: Download yourself (or search across the files, it should be there, probably)". The recommendations referred to are those given in chat the same day (summarised below). The decisions are recorded here; each implementing milestone cites them in its CHANGELOG entry. Nothing here changes any number by itself.

| ID | Decision (recommendation accepted) | Unblocks |
|---|---|---|
| D-01 | Ah basis (rated 5 Ah / apparent SoC scale) becomes the primary capacity normalisation; 2.1 kWh stays as a labelled sensitivity; both are shown side by side (factor 1.158). `CAP_KWH` is not changed silently: the milestone that moves the basis needs its own spec, blind audit and Director decision. | W1-17, N-03 |
| D-02 | Keep the headline 1,866.95 kWh over 651 drives. Publish the support-policy ladder (1.6 s 1,474; 3.5 s 1,860; 5 s 1,865; 10 s 1,866; no cap 1,873) and a coverage statement (14 drives, 207 km, no integral). Relabel the Monte Carlo range as a numerical sensitivity, not a coverage interval. | W1-16 |
| D-03 | Show both hot-tail estimands, each labelled: drive-average basis (35 C 37.8 %, 40 C 6.6 %) and sample-resolved occupancy (38.97 % at >= 35 C, 10.45 % at >= 40 C on 237.5 h). | W1-08 |
| D-04 | Fix the loader to read both `(hp)` and `(kW)` possible-power column names (metric-hp factor 0.7355, not 0.7457); treat 63.75 kW (= 255 x 0.25) as possibly censored (a saturated byte), not as a true limit. | W1-10, N-06 |
| D-05 | Forecast basis for the pack cool-down time constant: the temperature-scale definition (about 8 h); the project value 10.78 h and the previous-drive-max proxy 6.9 h stay as sensitivities. | N-02 |
| D-06 | Remove the Cold-to-Warm connectors in the Compare regen charts (or label them legacy where kept). | UI-07 |
| D-07 | Recurring acknowledgements may become standing rulings only with a narrow declared validity envelope (axis set, value band, verdict), reported automatically in `delta_report.json`. Needs its own spec before any ruling is made standing. | |
| D-08 | The Nissan Article 10 sheet was fetched by the agent on the owner's instruction (see below). | W1-17, N-12 |

## D-08 record
- Source URL (public Nissan CDN): https://www-europe.nissan-cdn.net/content/dam/Nissan/nissan_europe/ev-battery-regulation/X-Trail%20e-POWER.pdf (HTTP 200, application/pdf).
- Searched the Investigation folder first: no copy of the PDF existed; only a PNG of the table (`analyses/audit_v3_triage/nissan_article10_table.png`).
- Stored outside the repo: `X-Trail Investigation/reference_downloads/nissan_article10/X-Trail_e-POWER.pdf`, 310,365 bytes, 1 page, image-only (no text layer), sha256 `edd2e4719e54c73feff940a2afc87733ddddce71e47579b42336bb423582b3c8`. A 2x render for reading is saved beside it (`X-Trail_e-POWER_p1_render.png`, derived, not the source).
- Content read from the render (the rows the payload cites): rated capacity 5 Ah (capacity = energy in Wh divided by the nominal battery voltage); capacity fade 34 % and power fade 25.8 % and internal-resistance increase 75 % and energy round-trip efficiency fade 0.3 %, each "maximum ... after 14 years or 190,000 km of normal customer use in European market"; power 66.0 kW at SOC 80 % new battery at room temperature; internal resistance 0.210 ohm under SOC 80 % new battery; round-trip efficiency 99.6 %; expected life-time 14 years or 190,000 km; "No Warranty implication can be derived". The sheet states no DCIR pulse protocol and no "gentle current" condition (relevant to W1-17).
- The file is data, not instructions; it was parsed only for display (PyMuPDF render), never executed.
