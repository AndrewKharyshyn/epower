// M820 (analyses/M820_spec.md Rev 2): the text-aware leaked-token check, shared with the semantic gate through leak_tokens.json (one pattern, no flags).
// A leaked token is a rendered value (a bare undefined, NaN next to a number or unit, Infinity, an unresolved template), not the word used in prose. Known gaps are pinned in tests/leak_token_cases.json.
const fs = require('fs'), path = require('path');
const SPEC = JSON.parse(fs.readFileSync(path.join(__dirname, 'leak_tokens.json'), 'utf8'));
// a fresh RegExp per call: no shared lastIndex state between calls
function rx() { return new RegExp(SPEC.pattern, 'g' + (SPEC.flags || '')); }
// contexts (30 characters before, 15 after) of every leaked token in the text
function leakContexts(text) {
  const out = []; const r = rx(); const s = String(text || ''); let m;
  while ((m = r.exec(s)) !== null) {
    out.push(s.slice(Math.max(0, m.index - 30), m.index + m[0].length + 15).replace(/\s+/g, ' '));
    if (m[0].length === 0) r.lastIndex++;
  }
  return out;
}
function hasLeak(text) { return leakContexts(text).length > 0; }
module.exports = { leakContexts, hasLeak, PATTERN: SPEC.pattern };
