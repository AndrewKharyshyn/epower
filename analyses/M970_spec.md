# M970 spec (Rev 1, after Director review "revise"; no second spec review asked): daily-profile stability index without bootstrap duplicates

Source: self-audit code finding A8; split from M961. Block: `S.dailyFingerprints` (`compute_summary_arrays._daily_fingerprints`), not displayed. drive_master.csv unchanged.

## Defect
In each of 200 day-bootstrap draws the adjusted Rand index (ARI) is computed on `best_labels[picks]` against the refit labels of `X[picks]`. A day drawn twice has two identical rows that fall in one cluster under both labelings, so duplicates tend to raise the index.

## Estimand and method
Agreement between the original k-partition and a partition refitted on a day bootstrap, each distinct day counted once. This asks whether a k-cut repeats; it does not show that distinct groups exist (a continuum can also be cut stably).
- Primary: k-means fitted on `X[picks]` (seed 42, n_init 10, k fixed, full-sample scaling); ARI on the DISTINCT days in `picks`.
- Sensitivity (stored): the refitted model predicts all days; ARI on the out-of-bag days only. Stored: median, range, number of draws.
- Unit: calendar day. 200 draws, seed 42. Stored: median, 2.5-97.5 percentile range of the draws (not a confidence interval of a true value), draws used, share of draws below 0.4, ARI basis.
- Control first: the former with-duplicates estimator must reproduce the stored median 0.9472, range [0.2159, 1.0], 200 draws, 162 days. If not, the difference is attributed before anything is spliced.

## Decision rule (fixed before the result)
Primary median ARI >= 0.4 (a pre-set project threshold) = the partition reproduces. The corrected estimator is adopted whatever the outcome; the former values are kept as `medianAriWithDuplicates`, `ariCi95WithDuplicates`. If the primary passes and the out-of-bag median is below 0.4, the verdict states the disagreement and the case returns to the Director.

## Wording
Verdict: "k-group partition reproduces under day resampling (median ARI x, distinct days)". "reported as real" and "stable recurring duty profiles detected" are removed from verdict, methodology, docstring and note; so is the outdated "warm-season" in the note.

## Splice scope
`dailyFingerprints`: stabilityCheck, verdict, note, dailyFingerprintsMethodology. On a failed rule also clusters and featureLoadings (null). Deep-diff: nothing else.

## Checks
The stability index is a helper (X, labels, k). Known-answer test, means over several seeds: two separated groups give a duplicate-free median near 1; on an unstructured cloud the duplicate-free median is below the with-duplicates one. Blind audit of control, primary and out-of-bag values.
