# M820 spec: one text-aware leaked-token check for the semantic gate and the jsdom validation (roadmap F19)

Rev 1. Committed BEFORE any code changes. Author: main session (Sonnet). Tooling and test change only: no dashboard text, payload or figure changes. Director review of the design required (a gate change). No article use.

## 0. Verified state
- `semantic_gate.py` (check "C no leaked NaN/undefined/Infinity in any tab/mode", about line 1269) already scans the rendered text of all ten tabs in the five cohort modes (50 dumps) with a text-aware regex `LEAK`: a leaked value is `NaN` or `undefined` next to a number, unit or punctuation slot, or any `Infinity` or `${`; the word used in prose ("... is NaN for this leg", "(NaN feature vector)", "route and load undefined", "an undefined value", "undefined behaviour") is not flagged. M779 recorded the "undefined value" exception.
- `validate_jsdom.js` (check (f), about line 125) is naive: after all tabs have been clicked it reads the text of the LAST rendered tab only and fails on any substring `undefined`, `NaN`, `Infinity` or `${`. The Methods tab legitimately contains the prose "NaN" in several validity sentences (inventory of the rendered text of all tabs: 52 distinct contexts of the words NaN, null and undefined; the NaN and undefined ones are all prose; "null" is statistical wording and is not a token of interest). In M810 this forced the tab order of the jsdom loop to keep Conclusions last, which hides every other tab from that check. The two checks therefore disagree on what a leak is, and the jsdom check covers one tab.
- Counts for orientation: the regex flags none of the 52 current contexts (the semantic gate is green).

## 1. What changes
1. One definition: `leak_tokens.json` holds the pattern (single source of truth, with a note on its semantics); `semantic_gate.py` compiles it instead of the inline literal; a new `leak_tokens.js` module exposes `leakContexts(text)` using the same pattern (the Python and JavaScript regex dialects both support the constructs used: word boundary, negative look-ahead and fixed-width negative look-behind).
2. `validate_jsdom.js` checks EVERY tab: after clicking a tab and its inner buttons it runs `leakContexts` on the rendered text of that tab and fails with the tab name and the context; the naive final check (f) and the tab-order workaround comment are removed (the order of `tabLabels` no longer matters).
3. A parity case table `tests/leak_token_cases.json` (strings with the expected verdict) is read by `tests/synthetic/test_leak_tokens.py` and `test_leak_tokens.js`, so the two engines cannot drift: prose cases (the verbatim contexts of the current inventory) must NOT be flagged; leak cases (`NaN%`, `12 NaN kWh`, `NaN mV`, `Infinity`, `${x}`, a bare `undefined`, `undefined km`) must be flagged. The Python test also asserts that `semantic_gate.py` loads `leak_tokens.json` (no inline copy).
4. Both tests are added to the CI lists. Nothing else changes.

## 2. Rules (frozen before the work)
- The pattern text is unchanged from the semantic gate's current literal (no semantic change to what is flagged); the only behavioural change is that the jsdom check now applies it to every tab instead of a naive substring test to one tab.
- A negative control: the check is exercised by injecting a leaked token into the rendered text in the JS test (a synthetic DOM string passed to `leakContexts`), proving it flags `NaN%` and passes the prose cases; the full `validate_jsdom.js` run must still pass on the current build (zero leaks over ten tabs).
- Gates: `node validate_jsdom.js` (10 tabs, 0 console errors), `semantic_gate.py` (unchanged result), release check, the two new tests. `drive_master.csv` MD5 checked before and after.

## 3. Out of scope
New token types (for example `[object Object]`, `Invalid Date`), the cohort-mode loop of `validate_jsdom.js`, wording changes in the dashboard, the Compare-mode text.

## 4. Questions for the Director
1. Is a shared JSON pattern the right way to keep the two engines in step, or should the jsdom check call the Python regex (a subprocess) or read the dumps?
2. Should the jsdom check also cover the five cohort modes, or is the semantic gate's coverage of all 50 dumps enough?
3. Are any additional leaked-token shapes worth adding now (`[object Object]`, `Invalid Date`, `undefined` inside a number), or kept for a later milestone?
