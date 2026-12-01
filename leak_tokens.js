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
// M826 (analyses/M826_spec.md Rev 2): leaf-level rules on an element's own text (shared definition: leak_tokens.json "leaf"; the semantic gate applies the same rules in Python to the candidates dump_tabs.js writes).
const LEAF = SPEC.leaf;
const escRe = t => t.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const wordRe = () => new RegExp(LEAF.wordPrefix + '(?:' + LEAF.shortWords.map(escRe).join('|') + ')' + LEAF.wordSuffix);
const normText = t => String(t || '').replace(/\s+/g, ' ').trim();
const cpLen = t => [...t].length;
// reason ('L1', 'L1node', 'L2') or null for one leaf: own text and the list of its single text nodes
function leafFlag(own, nodeTexts) {
  const tokens = LEAF.l1Tokens.concat(LEAF.l1PythonTokens || []);
  const o = normText(own);
  if (tokens.includes(o)) return 'L1';
  if ((nodeTexts || []).some(n => tokens.includes(normText(n)))) return 'L1node';
  if (o && cpLen(o) <= LEAF.shortMax && wordRe().test(o)) return 'L2';
  return null;
}
function leafOf(el) {
  const nodes = [...el.childNodes].filter(n => n.nodeType === 3).map(n => n.nodeValue);
  return { own: normText(nodes.join(' ')), nodes: nodes.map(normText).filter(Boolean) };
}
function leafLeaks(root) {
  const out = [];
  for (const el of root.querySelectorAll('*')) {
    if (el.tagName === 'SCRIPT' || el.tagName === 'STYLE') continue;
    const l = leafOf(el), why = leafFlag(l.own, l.nodes);
    if (why) out.push({ why, text: l.own.slice(0, 120) });
  }
  return out;
}
// candidates for the Python gate: a broader case-insensitive prefilter than the rules (so the gate decides), plus the scan counters
const CAND = /nan|undefined|infin|null|none|\binf\b|\[object|invalid date/i;
function leafCandidates(root, tab, mode, acc) {
  for (const el of root.querySelectorAll('*')) {
    if (el.tagName === 'SCRIPT' || el.tagName === 'STYLE') continue;
    acc.elementsScanned++;
    const l = leafOf(el);
    if (l.own && (CAND.test(l.own) || l.nodes.some(n => CAND.test(n)))) acc.candidates.push({ tab, mode, text: l.own, nodeTexts: l.nodes.filter(n => CAND.test(n)) });
  }
}
module.exports = { leakContexts, hasLeak, PATTERN: SPEC.pattern, leafFlag, leafLeaks, leafCandidates, normText };
