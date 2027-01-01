# M1021 spec: plainer wording, no bracketed milestone codes (wording only)

Drafted before any edit (then numbered M1013, later renumbered); Director wording review: go-with-changes, applied below.

## Scope
Text a reader sees on the tabs other than Methods & Glossary that carries a milestone code alone in brackets, "(M###)", and the prefix "M41 (2026-07-17) reframing:" in the health risk text.

## Rule
Delete the bracketed code only when the brackets hold the code alone; change no other word, number or claim.

## Exceptions (kept as written)
- "(M366)" after "raw/ = sha256-verified originals" (required label).
- "(M119-v2)", "pre-M366 basis", codes outside brackets, file names and spec paths, the Methods tab.
- "NOT generator saturation" stays when the prefix is removed.
- CHANGELOG, specs and frozen registrations are never edited.

## Sources
The literals that produce the text (dashboard source, generators, summary_config.json) and the matching published strings. Payload keys are never renamed. No recomputation. One-off historical splice scripts are not edited, except the M526 constants that a test reads as the producer of the limitation sentence (recorded deviation).

## Checks
Every difference between the rendered text before and after is a deleted code or the prefix; semantic gate; jsdom tests. A language rule is added only where the code carried wording (the reframing prefix).

## Review
Director wording review. No blind audit, no owner sign-off (no figure changes).
