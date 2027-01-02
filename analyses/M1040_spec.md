# M1040 (audit 2026-12-31, "Rotation help"): battery discharge while the engine rotates, in the speed-zone table

Rev 1, 2027-01-02. Presentation only: stored values of `S.bufferPowerBand` (M925), no new estimate, estimator, eligibility or payload key.
Rev 0 proposed a new analysis; the Director rejected it because M925 and M597 already publish it (conditional share at 80-120 km/h 55.94 %, known before this spec). The owner chose the smaller version.

## Change (High-Speed section, zone table of `BufferPowerView`)
1. Column: battery discharging as a share of engine-turning time, pooled, with its 95 % day interval (`regions.*.tau.0.conditional.pooled`).
2. Column: share of the zone's discharge energy that left with the engine turning (`regions.*.tau.0.ePlusRotatingShareOfDischarge`).
3. A row for the merged 80-120 km/h band.
4. One sentence for 80-120 km/h with the conditional share, interval, drives and days.
5. A note: the energy share is a ratio of logged totals without an interval and follows how often the engine turns in the zone; the canonical drive exclusion is not applied in this table.

## Language
"discharging while the engine was turning". Never "assists", "helps", "supports", "contribution", "supplies".

## Gates
Director wording review; semantic gate; browser tests; page-text pins. No blind audit (no new figure). Not for the article.
