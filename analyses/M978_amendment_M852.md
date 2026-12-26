# Amendment to M852 (all-year model), dated 2026-12-26, written before the winter ingestion

Reason: owner decision 2026-12-26, one battery capacity figure across the dashboard (analyses/M978_spec.md).
Change, executed in stage S2 after the winter ingestion and not before: the sensitivity registered as variant V4, "rated-basis FCE (5 Ah reference)" (payload `allYearModel.sensitivities.variants.V4`), becomes the primary full-cycle-equivalent basis of the all-year model, with its interval and bracket on the same basis. The former primary is kept as a labelled sensitivity.
Unchanged: the mix design, month support rules, factor test rule, the frozen M852 spec text (its sha256 record is not edited) and every non-capacity quantity.
Status at writing: the current-corpus V4 value is already in the payload, so this is not a blind choice with respect to the pre-winter data; it is fixed before any winter drive is seen. 5.0 Ah stays verified:false.
