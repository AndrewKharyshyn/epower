# M960 spec (Rev 0): the -0.387 A figure is an energy-balance closure term, not a sensor offset

Source: audit/self_audit_2026-12-22 numeric/findings.md D2 and HANDOFF N2. The energy balance without a loss term returns -0.39 A; an Ah balance needs about 0.05 A (capacityBasis.currentOffsetFitA 0.040 [-0.026, 0.101]); with an I2R term the offset is not separable from zero. Caveat: if the BMS SoC integrates the same sensor, the Ah balance cannot see an offset.

## Change (wording and display only; no payload value, no master column change)
1. Every reader-facing name "current offset" / "sensor offset" for the offsetUncertainty figure becomes "energy-balance closure term (includes resistive loss)", with one sentence: it is not identified as a sensor offset (Ah balance near zero; not separable from zero with an I2R term).
2. Retire from display the regeneration sensitivity variants V6_offset and VCb_combinedOffset (payload keys stay).
3. The sentence "Net-draw metrics are reported with this offset applied" and the badge "applied to net-draw metrics": to be verified against the code; displayed net-draw records use net_draw_per100km (uncorrected). The corr2p columns stay in drive_master for the eligibility/outlier features only; say so.
4. The gross-metric sensitivity (throughput shift if the term were subtracted from samples; integration scenario D1) stays, labelled "a sensitivity that treats the whole closure term as a sensor offset; an upper-bound style case, not a correction".
5. No substitute offset is applied anywhere. language_gate: forbid "residual-balance current offset is applied" and "Net-draw metrics are reported with this offset applied".

## Accept / reject
Director wording review. Blind audit only if any displayed number changes (none planned).

## Rev 1 (Director review 2026-12-25: revise; supersedes conflicting text above)
- Name: "energy-balance closure term (not separated from resistive loss)" (not "includes": the split is not identified).
- Ah-balance sentence binds capacityBasis.currentOffsetFitA with its interval, and says the BMS SoC may integrate the same sensor, so a value near zero does not prove there is no offset.
- KEEP regeneration variants V6 and VCb, relabelled "Closure term treated as a constant sensor offset (sensitivity)".
- Item 3 corrected: the corr2p value IS displayed in the per-day session notes (net corr2p sum); the single-pass corrected value feeds the "Lowest net battery draw" record, K2 / K5 rows, netDrawCorrMC and the fuel / GTR reconstruction. Say where the term is subtracted; not in gross throughput, GTC or FCE. "Highest net battery draw" is uncorrected.
- Item 4: no "upper-bound". Item 5: "no NEW offset is applied".
- Text-only payload leaves may change (registry, notes, definitions): deep-diff shows zero numeric differences.
- Sites: jsx 701, 797, 3509, 3537, 5405, 5885, 5984, 6630, 7288, 7290, 15950-15952, 15976-15980, 16274-16275, 16308-16309, 16395; build_assumptions_registry.py:167-178; payload text (scenario D1-D3 definitions, session notes, lowest-draw note); gates semantic_gate.py 266, 549-561; keep M421 required statements.
- Moving displayed figures to uncorrected net draw is a separate milestone with a blind audit (not this one).

## Deviation (Director wording review 2026-12-25)
- Rev 1 item 3 was wrong on one point: netDrawCorrMC uses the TWO-PASS value (energy_uncertainty_mc.py), not the single-pass one. The dashboard text states the code.
- Added: day-note footnote explaining 'net corr2p'. Ten wording fixes from the review applied.
