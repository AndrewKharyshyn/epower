# M379 Rev 5 addendum (M908): the guard STOP becomes a frozen flag band

Status: Director ruling `analyses/M908_cadence_director_ruling.json` (2026-12-14); owner sign-off "Yes, approve" (chat, 2026-12-14). Post hoc by construction (chosen after seeing the periods 1.105 and 1.112 s).

Rule (replaces the guard-zone STOP of M578 / M827):
- `THRESHOLD_S = 1.10 s` unchanged: fast iff period < 1.10 s, slow iff >= 1.10 s. No historical assignment changes. 1.105 s (`2026-12-12_11-38-06`) and 1.112 s (`2026-12-13_16-35-01`) are slow by the strict rule.
- `BOUNDARY_BAND = [1.06, 1.135) s` (the M578 limits), FROZEN: never narrowed again. A drive inside it is a "boundary-band drive, assigned by the strict 1.10 s rule; sensitivity both ways" (flag only). `GUARD_ZONE` stays as an alias of the band for importers.
- STOP for the Director when the band holds more than `BAND_CAP = 10` drives (5 at 796 + 82 drives), or when the both-ways sensitivity changes a displayed regen cell's support status, an S*, a point leaving its previous day interval (M446 O7), a cold per-stratum day-floor status (M608) or the B6 status. Past the cap the next step is the M578 follow-up epoch covariate from the raw PID header.
- Both-ways sensitivity, payload-only new keys (no renames): primary vs boundary drives assigned to the other regime vs excluded, for the regenDisplayV2 fast / slow strata including the cold cells, B6 (stays FAILED; a pass under either assignment is never shown) and the slow_flag consumers; the cadence monitor lists the boundary drives (report only). A blind audit precedes any display.
- Language: never "regime confirmed", "misclassified", "corrected", "true cadence", "fast vs slow effect"; the period is a proxy for the polling epoch, not a physical regime.

Tests: `tests/synthetic/test_regime_reader.py`, `test_cadence_regime.py`, `test_raw_prescan.py` (band flags, strict rule assigns, cap STOP at 11).
Open: within-drive window-median check of the two drives; ML16 0/16 on ingestion (the v6 reader imports the rule); the M827 CHANGELOG line that calls 1.199 s "inside the guard zone" is wrong and is corrected in the M908 entry.
