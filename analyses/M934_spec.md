# M934 spec Rev 1: small value labels on the bars of the trip-distance chart (display only)

Origin: owner request 2026-12-21 for the M932 chart "Trip distance: drives and share of the distance by bin": "may be it would be better to add small value labels to the histograms?". Type: display only, no estimator, no payload key touched, no number changes: the labels print values that already sit in `S.tripDistanceBins` (the same values the bar tooltips carry).

## 1. Change

Every bar of `TripDistanceBins` gets a small label above it with its share in percent, in every cohort mode:
- format: one decimal ("36.8"); a value below 0.1 % prints "<0.1" and an empty bin prints "0"; where a group has four series and the bars are narrow (compare mode with the All series on) a value of 10 or more prints without a decimal ("37") so neighbouring labels do not collide;
- size 6.5 px, the same neutral text colour as the axis labels, centred on the bar; the labels carry no new unit (the y-axis label already says percent);
- the drive count stays under the bin labels ("n="); the bar tooltips are unchanged;
- the legend note, the sentence and the axis stay as they are; no change to the colours, the hatch or the bins.

## 2. Tests and gates

`test_m932_trip_distance_view.js` gains a check that the printed labels equal the payload shares (one decimal) for the all view and for one cohort view; the digit-masked tab pins of the distribution tab are re-pinned after a before/after sentence diff that shows only the new label digits (the pin helper masks numbers, so only the number of labels moves it); semantic gate; `release_check`; isolation diff (`summary_arrays.json` byte-identical); CHANGELOG; a visual check of the all view and the compare view in the browser pane (no overlapping labels).

## 3. Falsifiers

- If `summary_arrays.json` differs from HEAD, the change is rolled back.
- If labels overlap in any cohort mode on the visual check, the narrow-bar rule is tightened before merge.

## 4. Rev 2 (Director wording review of 2026-12-21: go-with-changes; applied)

1. The label decimal is built with `v.toFixed(1)`, the same call as the tooltip (a rounding by `Math.round(v*10)/10` can differ at binary half-cases, for example 1.45); the narrow-bar rule tests `Number(v.toFixed(1)) >= 10`.
2. The label test compares the `data-tdb-value` labels with the payload in order (new `test_m934_bar_labels.js`, jsdom): the all view (16 labels), the cold view, and the four-series compare view (64 labels, integer labels for values that round to 10 or more, including the 9.96 case); the label function is read from the source, not copied.
3. The spec sentence on units is corrected (only the y-axis label states percent; the legend does not).
4. The visual check in the browser pane (all view and the four-series compare view, no overlapping labels) is recorded in the CHANGELOG.
