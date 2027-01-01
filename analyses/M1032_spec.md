# M1032: chart text at least 11 px on screen, cut labels (second readability step)

Structure and style only; no text, value, scale, axis or data mark changes. Conditions R3 to R6 of the M1029 Director review apply (`analyses/M1029_spec.md`).

Method: where a chart had room it is drawn larger at the same geometry (uniform scaling: interval charts, engine start/stop panels, donuts, urban contrast, small multiples, surfaces, calendar); where it had none the font size is raised (stop-and-go histograms, one zone label, fuel comparison plots). In Compare mode the flow sketches are stacked one per row (same node positions and shared scale).

Checks at 1366x768, five modes by ten tabs, all disclosures open (795 charts): on-screen text size, overlapping label pairs, labels cut at an edge, and identity of all chart text and mark counts against main.

## Correction to M1029
The page is drawn with CSS zoom 1.25 (1.4 above 1800 px). M1029 compared unzoomed CSS sizes with 11 px, so on screen its HTML text below that mark was already 8.1 to 13.75 px; the smallest (below 8.8 CSS px) were the only ones under 11 px on screen. M1029's sizes stand (all HTML text is now at least 13.75 px on screen), but its count of small pieces overstated the problem. SVG text in this milestone is measured on screen (zoom included).
