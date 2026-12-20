// M921 wave B (analyses/M921b_spec.md Rev 2): population and baseline wording. Known-answer checks on the rendered tab text of the built dashboard.
// Dumps go to a temporary directory so the shared tabtext/ is never touched.
const fs = require('fs'), path = require('path'), os = require('os'), cp = require('child_process');
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
const HTML = process.env.XT_HTML || path.resolve('xtrail_dashboard.html');
const d = fs.mkdtempSync(path.join(os.tmpdir(), 'xt_m921b_')); fs.mkdirSync(path.join(d, 'tabtext'));
cp.execFileSync(process.execPath, [path.resolve('dump_tabs.js')], { cwd: d, env: Object.assign({}, process.env, { XT_HTML: HTML }), stdio: 'ignore' });
const rd = (tab, m) => fs.readFileSync(path.join(d, 'tabtext', tab + '__' + (m || 'all') + '.txt'), 'utf8');
const overview = rd('overview'), concl = rd('conclusions'), charts = rd('charts'), health = rd('health');
// B2: the analysis-basis drives are named; the bare "clean drives after" wording is gone in every mode of both tabs
t('Overview: "N drives in the analysis basis (M logged drives minus K canonical exclusions)"', /\d+ drives in the analysis basis \(\d+ logged drives minus \d+ canonical exclusions\)/.test(overview));
t('Conclusions: "N drives in the analysis basis after K canonical exclusions"', /\d+ drives in the analysis basis after \d+ canonical exclusions/.test(concl));
t('no mode of Overview / Conclusions says "clean drives after"', ['all', 'warm', 'shoulder', 'cold', 'compare'].every(m => !/clean drives after/.test(rd('overview', m)) && !/clean drives after/.test(rd('conclusions', m))));
// B3: the pack-energy n names its filter
t('Charts: pack energies over n canonical-clean drives with complete pack-energy integrals', /integrated from them over n=\d+ canonical-clean drives with complete pack-energy integrals/.test(charts));
// B1: no "same 27 mV p95" claim next to the pooled recomputation
t('Conclusions: the archived-baseline clause makes no sameness claim and prints no typed number', !concl.includes('gave the same 27 mV p95') && !concl.includes('13,741') && concl.includes('not comparable sample for sample'));
// B4: the SOH note names what the counter omits
t('Health: the SOH note states the missing cold-start stress term and no named-risk wording', health.includes('does not include a cold-start stress term') && !health.includes('named risk') && !health.includes('does not yet reflect winter cold-start driving'));
console.log(f ? 'M921B WORDING TEST FAILED' : 'M921B WORDING TEST PASSED');
process.exit(f ? 1 : 0);
