# M1028 spec: readability (audit 2026-12-31: Type, a11y, cut-off text)

Structure and style only: no figure, wording, data or S.* change. Laptop only (1366 px wide is the measured width).

## Baseline (main at M1025, rendered, 1366x768, all disclosures open, All view)
Elements with text below 11 px: about 2,160 HTML and 430 SVG (smallest 6.5 px; SVG mostly Thermal 258, Highway vs City 111, Distribution 48). Charts without an accessible name: 65. Header cells with `scope`: 0 of 603. SVG labels cut at the chart edge: 4 (Highway vs City). Clipped HTML boxes: 0. Page wider than the window: no.

## Changes
1. HTML text: every size below 11 px becomes 11 px, at the source.
2. SVG text: size raised so the rendered size is at least 11 px where the label still fits; where it would overlap or be cut, the chart gets more room (viewBox margin, rotation, fewer tick labels, never fewer data marks). A label that cannot reach 11 px is listed with its reason.
3. The 4 cut SVG labels are given room.
4. `scope="col"` / `scope="row"` on header cells.
5. Each chart without a name gets `role="img"` and an `aria-label` made from its section or card title only (no numbers, no claims).
6. Hover-only readouts get the same action on keyboard focus.

## Checks
Rendered visible text on every tab and mode is identical to main (apart from tick labels deliberately thinned, each listed); no chart is removed and no data mark changes; the measurement above is rerun and reported; screenshots of the most changed charts; no horizontal page overflow at 1366 px; semantic gate; jsdom tests; post-step idempotence.

## Review
Director review of this spec (structure only). No blind audit.

## Rev 2: Director review (go-with-changes, applied)
Split in two milestones so each can be verified. **M1028 (this one):** HTML text to at least 11 px; `scope` on true header cells; accessible names; keyboard path for hover readouts. **Later milestone:** SVG text size and the 4 cut labels (conditions R3 to R6 of the review).
- Names are the visible section or card title, read at run time from the heading itself, plus "chart i of n" where a card holds several; existing names unchanged; small swatches are `aria-hidden`.
- Charts get `role="group"`, not `role="img"`, so their text and readouts stay reachable.
- Keyboard: focus calls the same state as hover and blur clears it; one tab stop per dense chart with arrow keys; focus changes no mode, filter or cohort.
- `scope` only on `th` cells; report counts by value.
- Checks added: visible text identical; no new clipped HTML box; no page overflow at 1366 px; the list of new names beside their titles passes the language gate.
- The result is described as a readability and accessibility change, not as compliance with any standard. Remaining small text (SVG) is reported with its count.

## Rev 3: owner decision (2027-01-01, in chat): accessibility is not needed
Header scopes, accessible chart names and the keyboard path are dropped. M1028 raises HTML text below 11 px to 11 px only. SVG text and the cut labels stay for a later milestone.
