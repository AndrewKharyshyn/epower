// M820 (analyses/M820_spec.md Rev 2): parity test of the shared leaked-token pattern (JavaScript side). Reads tests/leak_token_cases.json; the Python side is tests/synthetic/test_leak_tokens.py.
const fs = require('fs');
const LT = require('./leak_tokens.js');
let f = 0; const t = (n, c, x) => { if (!c) { f++; console.log('FAIL', n, x || ''); } else console.log('  ok:', n); };
const C = JSON.parse(fs.readFileSync('tests/leak_token_cases.json', 'utf8'));
t('prose contexts from the rendered dumps are not flagged (' + C.prose.length + ')', C.prose.every(s => !LT.hasLeak(s)), C.prose.filter(s => LT.hasLeak(s)).join(' | '));
t('leak shapes are flagged (' + C.leak.length + ')', C.leak.every(s => LT.hasLeak(s)), C.leak.filter(s => !LT.hasLeak(s)).join(' | '));
t('documented known gaps are not flagged by design (' + C.knownGap.length + ')', C.knownGap.every(s => !LT.hasLeak(s)), C.knownGap.filter(s => LT.hasLeak(s)).join(' | '));
t('repeated calls give the same answer (no shared lastIndex state)', [0, 1, 2].every(() => LT.hasLeak('Value: NaN%') && !LT.hasLeak('is NaN for this leg')));
t('leakContexts returns the context of every leak in a text', LT.leakContexts('x: NaN% and ${x} and Infinity').length === 3);
t('the pattern keeps its non-ASCII code points as escapes or characters, not mojibake (omega U+03A9, degree U+00B0, en dash U+2013)', /Ω/.test(LT.PATTERN) && /°/.test(LT.PATTERN) && /–/.test(LT.PATTERN) && !/Î|Â|â€/.test(LT.PATTERN));
const jsdomSrc = fs.readFileSync('validate_jsdom.js', 'utf8');
t('validate_jsdom.js holds no inline token list and uses the shared module on every tab and in the cohort loop', !/badTokens/.test(jsdomSrc) && /require\('\.\/leak_tokens\.js'\)/.test(jsdomSrc) && (jsdomSrc.match(/LT\.leakContexts/g) || []).length >= 2);
// M826 (analyses/M826_spec.md Rev 2): leaf-level rules
t('leaf prose (verbatim shortest prose leaves of tools/m826_inventory.py) is not flagged (' + C.leafProse.length + ')', C.leafProse.every(x => LT.leafFlag(x, [x]) === null), C.leafProse.filter(x => LT.leafFlag(x, [x])).join(' | '));
t('leaf leak shapes are flagged (' + C.leafLeak.length + ')', C.leafLeak.every(x => LT.leafFlag(x, [x]) !== null), C.leafLeak.filter(x => LT.leafFlag(x, [x]) === null).join(' | '));
t('a single text node equal to a token in a long leaf is flagged (L1node)', C.leafLeakNodeText.every(n => LT.leafFlag(n.join(''), n) === 'L1node'));
t('glued tokens remain documented gaps (' + C.leafKnownGap.length + ')', C.leafKnownGap.every(x => LT.leafFlag(x, [x]) === null));
t('the M820 pattern still misses the M820 knownGap strings and L2 catches those with the token as a whole word', C.knownGap.every(x => !LT.hasLeak(x)) && ['Loaded spread NaN mV.', 'share NaN%', '(NaN%', 'ratio NaN (', 'p=NaN,'].every(x => LT.leafFlag(x, [x]) === 'L2') && ['Valueundefined', 'RatioNaN%'].every(x => LT.leafFlag(x, [x]) === null));
t('whitespace runs are collapsed before the exact rule', LT.leafFlag('  NaN \n ', ['  NaN \n ']) === 'L1');
t('length is counted in code points: a 60-code-point leaf is checked, a 61-code-point leaf is not (L2)', LT.leafFlag('x'.repeat(50) + ' NaN ' + 'y'.repeat(5), []) === 'L2' && LT.leafFlag('x'.repeat(57) + ' NaN ' + 'y'.repeat(5), []) === null);
{ const { JSDOM } = require('jsdom'); const dom = new JSDOM('<div id="r"><table><tr><td>NaN</td><td>12.5</td></tr></table><span>share NaN%</span><p>' + 'The value vsag_R_pack_mohm is NaN for this leg only and is a genuine validity statement that runs well beyond sixty characters. </p><b>Rate: <i>undefined</i></b><small>fine</small></div>');
  const L2 = LT.leafLeaks(dom.window.document.getElementById('r'));
  t('negative control on a real DOM: a bare NaN cell, a short "share NaN%" leaf and an undefined text node are flagged; the long validity sentence is not (' + L2.length + ' found)', L2.length === 3 && L2.map(x => x.why).sort().join() === 'L1,L1,L2', JSON.stringify(L2)); }
t('the leaf definition holds the Python-origin tokens only because the inventory shows zero hits', JSON.parse(fs.readFileSync('analyses/M826_inventory.json', 'utf8')).pythonOriginTokensIncluded === true && JSON.parse(fs.readFileSync('leak_tokens.json', 'utf8')).leaf.l1PythonTokens.length === 4);
const dumpSrc = fs.readFileSync('dump_tabs.js', 'utf8');
t('dump_tabs.js writes the leaf candidates for every scanned state', /_leaf_candidates\.json/.test(dumpSrc) && /leafCandidates/.test(dumpSrc));
console.log(f ? 'M820 LEAK TOKEN TEST (JS) FAILED' : 'M820 LEAK TOKEN TEST (JS) PASSED'); process.exit(f ? 1 : 0);
