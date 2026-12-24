# M955 spec: recurrence gates for the High-severity wording classes (self-audit dashboard findings)

Tooling milestone: no new figure, no displayed wording change unless a gate finds a real defect (then it is listed and fixed here). No blind audit.

Pure functions in `tools/consistency_checks.py`, known-answer tests in `tests/synthetic/test_m955_consistency_checks.py` (each check has a case that must fail and a case that must pass), called from `semantic_gate.py` on every rendered tab dump (and payload strings where stated).

| Id | Rule | Fails when |
|---|---|---|
| R1 interval wording | A printed interval followed or preceded, in the same sentence, by "spans zero", "includes zero" or "excludes zero" agrees with the signs of its bounds | the words contradict the bounds |
| R2 winter phrases | While the Cold cohort holds drives (S), no rendered or payload text says that cold or winter data do not exist or are not yet observed | such a phrase with Cold drives > 0 |
| R3 literal drive counts | The number of "N drives" literals typed in `xtrail_summary.jsx` strings does not grow | a literal not in the committed baseline |
| R4 empty values | No rendered sentence has a hole where a value belongs ("between and", "[, ]", "95% CI )", a unit after "and/to/of" with no number) | any hit |
| R5 point in interval | A rendered "value (95 % CI a-b)" has a <= value <= b (rounding tolerance of the printed precision) | value outside; a known legitimate case is listed by name with its reason |

Limits, stated: R1 and R5 read only the printed forms they parse (a parsed-count floor is asserted so a format change cannot silently empty the check); R2 is a phrase list, not comprehension; R3 is a ratchet, not a proof that the remaining literals are right.
