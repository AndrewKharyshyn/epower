# M1023 (audit 2026-12-31, new analysis 1): buffer by time scale

Rev 1, 2027-01-01, written before any result. Rev 0 was reviewed by the Director (accept with changes); all changes are folded in. Descriptive, payload block `bufferByTimeScale`; no dashboard change in this milestone.

## Question and what it can show
Of the variation in model-derived traction electrical demand at time scale tau, how much does the logged battery power move with it? A small store forces the share towards 0 at long tau, so a pass quantifies buffering; it does not independently test the buffer thesis. The share is a regression slope, not a variance share or a causal response; the controller sets both signals together. An implied generator share (1 - share) adds no evidence and is not shown.

## Signals (logged / app-calculated / estimated, never measured)
- P_b: pack voltage x pack current, positive = discharge.
- P_t: demand = commanded torque (target register, bounded as in `sample_bounds.py`) x angular speed / efficiency when driving, x efficiency when braking. Efficiency 0.90. Angular speed from **vehicle speed** (not the rpm PID, which stays rejected, M102; M102 retired torque x speed for lack of a trustworthy speed of rotation): speed / rolling radius x reduction ratio. Radius and ratio are external constants with a named source, `verified:false`, never fitted to P_b. Auxiliary load is in P_b and not in P_t (bias if it moves with demand, mainly at long tau).
- Reverse: the speed is unsigned, so P_t changes sign in `REV_CAND` episodes (`tools/reverse_mask.py`); ambiguous episodes are dropped; counts reported.
- Sensitivity torque: actual register x 256 (`tools/torque_decoder.py`) after adding a motor-torque bound. M691 in full: the declared window passed, both scale intervals exclude 256 (about +1.7 %), 4 N.m steps, residual about -1.8 N.m, validated only for |target| >= 20 N.m.

## Population and resampling
Canonical-clean drives (`ens_outlier_v2` false) with the channels; out-of-range samples set missing. 1 s grid, last observation held at most max(3 s, 2 x median polling interval of that channel in that drive); longer gaps split the segment. Polling intervals per channel and seconds lost are reported.

## Estimand
Scales tau in {5, 15, 30, 60, 300, 600, 1800} s (nested; each divides the next). Band = block mean at tau minus block mean at the next larger scale, on complete parent blocks only; labelled by its two ends (5-15 s, ..., 600-1800 s). For each band: share = sum cov(P_b band, P_t band) / sum var(P_t band), pooled over segments by seconds; r2 reported beside it. **Common support:** all bands use the same seconds, the complete 1800 s blocks. Floor: 10 days, 50 segments, effective days >= 10; otherwise "not established". Band shares on all segments long enough for that band are reported as a labelled secondary.

Buffer size, two separate quantities (segments >= 1800 s, 300 s trimmed at each end for every tau, integral reset per segment, tau <= 600; median and 95th percentile over drives with day-bootstrap intervals; losses and terminal energy excluded):
- (a) model-derived battery energy swing **if the source supplied the tau-mean demand**: range of the integral of (P_t minus its centred tau moving mean);
- (b) observed battery energy swing faster than tau: the same from P_b.
Neither is a required capacity. No Wh conversion of the state-of-charge window.

## Uncertainty
Calendar-day clustered percentile bootstrap, 4000 draws, seed 42, on the pooled sums; the contrast is paired within each draw.

## Reading rule
Primary contrast: share(15-30 s band) minus share(600-1800 s band). **Consistent with buffering** only if its interval lies above 0 in the primary, with the actual-torque register, under every time shift of P_b against P_t from -2 to +2 s, and in the fast-polled and slow-polled strata separately. Interval below 0 = "opposite"; anything else = "not established". A band whose share moves by more than 0.10 under a +-1 s shift is alignment-limited and cannot enter the contrast (if a primary band is, the result is "not established").

## Control on real data
Segments with the engine off throughout (rpm > 400 rule): the slope by band there should be near 1 (P_b supplies the demand plus auxiliaries). If it lies outside 0.8-1.2 in the 15-30 s band, no share levels are published, only the contrast.

## Sensitivities
Efficiency 0.85 / 0.95 and ratio or radius +-5 % are scale errors: they cannot change the sign of the contrast and are **not** robustness evidence; they are listed only to show how levels scale. Cold / shoulder / warm side by side with no contrast.

## Known-answer tests
Battery = fast demand component only: share 1 short, 0 long; battery 0: 0; planted 2 s delay lowers the short band; gaps split segments; bands nest and are orthogonal; a constant scale on P_t leaves the contrast sign; reverse flip; unequal polling; sinusoid swing including the moving-mean attenuation.

## Language
"moves with", not "follows" or "carries"; "consistent with", never "confirms"; no "required capacity". Blind audit before the payload is accepted; Rev 1 sha256 recorded in the CHANGELOG; article use needs the owner's sign-off.

## Rev 2 amendment (2027-01-01, before any result): the scale constant is unknown
No source for the front reduction ratio was found (web search of Nissan and catalogue pages; none in the repo). K = reduction ratio / rolling radius is therefore **not** given a value: P_t is computed with K = 1 m^-1 (arbitrary units). Consequences: no share levels are published, only the sign of the primary contrast, the scale-free ratio share(600-1800 s) / share(15-30 s) with its interval, r2 per band and the band shares relative to the 15-30 s share; buffer quantity (a) is dropped (it needs K); quantity (b) is unchanged. The engine-off control is reported relative too (no 0.8-1.2 test of a level). If the owner supplies the ratio from service data, levels can be added in a later revision. Units of the torque register do not enter for the same reason.

## Rev 3 (2027-01-01, before any result): consequences of Rev 2 for the tool
- Alignment-limited: a band whose share changes by more than **10 % of its unshifted value** under a +-1 s shift (the absolute 0.10 has no meaning with K unknown). All shifts use the same seconds (2 s trimmed from each segment end).
- The actual-torque bound (+-400 N.m after x256) is applied inside the tool; the shared `sample_bounds.py` table is not changed (deviation from Rev 1).
- The result is written to `analyses/M1023_result.json`; the payload block is spliced later with the dashboard change.
- Ambiguous reverse episodes = labels AMBIGUOUS_LOW and AMBIGUOUS_GAP of `tools/reverse_mask.py`; their seconds are set missing.
