// M934 (analyses/M934_spec.md Rev 2): the small value labels on the bars of the trip-distance chart, checked in jsdom against S.tripDistanceBins: the labels are the same one-decimal values as the tooltips, in bin and series order,
// in the all view, a cohort view and the four-series compare view (narrow bars: values rounding to 10 or more print as integers).
const fs = require('fs');
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
if (typeof globalThis.MessageChannel === 'undefined') { globalThis.MessageChannel = class { constructor() { this.port1 = { onmessage: null, postMessage: d => setImmediate(() => this.port2.onmessage && this.port2.onmessage({ data: d })) }; this.port2 = { onmessage: null, postMessage: d => setImmediate(() => this.port1.onmessage && this.port1.onmessage({ data: d })) }; } }; }
const { JSDOM } = require('jsdom');
const HTML = fs.readFileSync(process.env.XT_HTML || 'xtrail_dashboard.html', 'utf8'), JSX = fs.readFileSync('xtrail_summary.jsx', 'utf8');
const A = JSON.parse(fs.readFileSync('summary_arrays.json', 'utf8')), B = A.tripDistanceBins;
const sleep = ms => new Promise(r => setTimeout(r, ms));
// the label function is read from the source (one definition, no copy)
const src = JSX.match(/const barLab = (\(v, narrow\) => \{[^\n]*\});/);
t('the label helper is in the source', !!src);
const barLab = eval(src[1]);
t('rule: one decimal as in the tooltip, <0.1 below a tenth, 0 for an empty bin', barLab(36.84, false) === '36.8' && barLab(5.04, false) === '5.0' && barLab(0.04, false) === '<0.1' && barLab(0, false) === '0' && barLab(1.45, false) === (1.45).toFixed(1));
t('rule: narrow bars print values that round to 10 or more as integers; wide bars keep the decimal', barLab(9.96, true) === '10' && barLab(9.96, false) === '10.0' && barLab(36.84, true) === '37' && barLab(9.94, true) === '9.9' && barLab(5.04, true) === '5.0');
(async () => {
  const dom = new JSDOM(HTML, { url: 'http://localhost/xtrail_dashboard.html#distribution', runScripts: 'dangerously', pretendToBeVisual: true, beforeParse(w) { w.MessageChannel = globalThis.MessageChannel; w.console.error = () => {}; w.console.warn = () => {}; } });
  await sleep(1000);
  const d = dom.window.document, click = el => el.dispatchEvent(new dom.window.MouseEvent('click', { bubbles: true }));
  const nav = d.querySelector('nav.xt-nav'), btn = txt => [...d.querySelectorAll('button')].filter(b => b.textContent.trim().startsWith(txt));
  const labels = () => [...d.querySelectorAll('[data-tdb-value="1"]')].map(e => e.textContent);
  // all view: per bin the drive share then the distance share, one decimal, wide bars
  const wantAll = B.byCohort.all.bins.flatMap(b => [barLab(100 * b.shareDrives, false), barLab(100 * b.shareKm, false)]);
  t('the all view prints 16 labels (8 bins x 2 series) equal to the payload shares, in order', JSON.stringify(labels()) === JSON.stringify(wantAll));
  // a cohort view
  click(btn('Cold')[0]); await sleep(600);
  const wantCold = B.byCohort.cold.bins.flatMap(b => [barLab(100 * b.shareDrives, false), barLab(100 * b.shareKm, false)]);
  t('the cold view prints its own shares, in order', JSON.stringify(labels()) === JSON.stringify(wantCold));
  // compare view with the All series switched on: four series, narrow bars; two panels (drive shares, distance shares)
  click(btn('Compare')[0]); await sleep(700);
  const chips = btn('All Data'); click(chips[chips.length - 1]); await sleep(600);
  const order = ['all', 'cold', 'warm', 'shoulder'];       // the filter bar order of the compare series (all, cold, warm, shoulder as rendered)
  const got = labels();
  const mk = key => B.byCohort.all.bins.flatMap((_, i) => order.map(c => barLab(100 * B.byCohort[c].bins[i][key], true)));
  const sortedEq = (a, b) => JSON.stringify([...a].sort()) === JSON.stringify([...b].sort());
  t('the compare view prints 64 labels (two panels x 8 bins x 4 series)', got.length === 64);
  t('compare labels are the payload shares under the narrow rule (same multiset per panel; integer when the value rounds to 10 or more)', sortedEq(got.slice(0, 32), mk('shareDrives')) && sortedEq(got.slice(32), mk('shareKm')));
  t('compare labels use no decimal for values of 10 and above', got.every(s => !/^\d{2,}\.\d$/.test(s)));
  console.log(f ? 'M934 LABEL TEST FAILED' : 'M934 LABEL TEST PASSED'); process.exit(f ? 1 : 0);
})();
