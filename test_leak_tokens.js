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
console.log(f ? 'M820 LEAK TOKEN TEST (JS) FAILED' : 'M820 LEAK TOKEN TEST (JS) PASSED'); process.exit(f ? 1 : 0);
