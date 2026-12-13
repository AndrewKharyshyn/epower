# M901 addendum A (owner assumption, 2026-12-12): assumed cabin-HVAC proxy group G9

Written before any G9 number exists. Does not change `M901_spec.md` Rev 2.1 (its sha256 is recorded by the primary run); G9 is a SEPARATE run.

Owner assumption (Andrii, chat): no HVAC PID exists, but (a) cabin HEATING (cold weather) starts after the first engine start of the drive, or at key-on if the drive is not the first drive of that calendar day; (b) AIR CONDITIONING (warm/hot weather) starts at key-on.

## Definitions (fixed now)
- Classes by driver-recorded start ambient: cold = T_amb_start < 10 C; warm = T_amb_start >= 20 C; 10-20 C = no HVAC assumption (both features 0).
- First drive of the day = earliest `time_start` of that calendar `date` in the full master (all 796 rows, not only eligible ones).
- `hvac_heat_min` = cold ? (first drive of day ? max(duration_min - t_first_on_min, 0) : duration_min) : 0.
- `hvac_ac_min`   = warm ? duration_min : 0.
- Group G9_hvac_assumed = [hvac_heat_min, hvac_ac_min]; added to PRIMARY-7 (so 8 groups, no G7), same sample, winsorisation, response (T_end), folds, refit day bootstrap (seed 42, 4000), Path B 20 fold-seed repeats.
- Sensitivities: class thresholds (8, 22) and (12, 18); week-blocked CV; the unwinsorised form.

## Interpretation limits (binding)
G9 is an ASSUMED proxy (owner assumption), never "measured HVAC", never "cabin temperature". It is a deterministic function of (ambient class, first-engine-start time, first-drive flag, duration), so it is collinear with G4 (ambient), G5 (engine timing) and G6 (duration). Therefore: (i) report the Shapley share of G9 AND the bundle "ambient + engine proxy + HVAC proxy"; (ii) report the incremental CV R^2 of G9 over the 7-group model, `R2(8) - R2(7)`, with a day-bootstrap CI; (iii) a G9 share is called "not separable from ambient" if its CI lower bound <= 5 pp or the bundle shares move by more than 10 pp between G9-in and G9-out; (iv) the assumption itself is untestable with this corpus; only its consequence for the fit is reported. Language: estimated / assumption-based variance share.
