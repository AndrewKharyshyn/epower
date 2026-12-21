// M937 (analyses/M937_spec.md Rev 2): the loaded-pair sentence under the Records table reads its three numbers from S.cellSpreadSupport.rule; the old ledger artifact claims are gone from the built page and the config; the digits of the two reworded ledger notes are unchanged.
const fs = require('fs');
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
if (typeof globalThis.MessageChannel === 'undefined') { globalThis.MessageChannel = class { constructor() { this.port1 = { onmessage: null, postMessage: d => setImmediate(() => this.port2.onmessage && this.port2.onmessage({ data: d })) }; this.port2 = { onmessage: null, postMessage: d => setImmediate(() => this.port1.onmessage && this.port1.onmessage({ data: d })) }; } }; }
const { JSDOM } = require('jsdom');
const HTML = fs.readFileSync(process.env.XT_HTML || 'xtrail_dashboard.html', 'utf8'), CFG = fs.readFileSync('summary_config.json', 'utf8');
const A = JSON.parse(fs.readFileSync('summary_arrays.json', 'utf8')), R = A.cellSpreadSupport.rule;
const sleep = ms => new Promise(r => setTimeout(r, ms));
const OLD = ['a load/temperature artifact of the deep SoC swing, not divergence', 'a cool-start/low-pack-T artifact (M25 R is strongly T-dependent), not divergence'];
for (const p of OLD) { t('the old ledger phrase is absent from the config: ' + p.slice(0, 40), !CFG.includes(p)); t('... and from the built page', !HTML.includes(p)); }
// digits of the two reworded notes (before = HEAD)
const { execSync } = require('child_process');
let head = '';
try { head = execSync('git show HEAD:summary_config.json', { maxBuffer: 1 << 28 }).toString('utf8'); } catch (e) { head = ''; }
if (head && head.includes(OLD[0])) {
  const digs = s => (s.match(/\d+(?:\.\d+)?/g) || []);
  const seg = (s, a, n) => { const i = s.indexOf(a); return s.slice(i - 200, i + n); };
  const before = digs(seg(head, '28.6mV raw (rank 6/93)', 330)), after = digs(seg(CFG, '28.6mV raw (rank 6/93)', 260));
  t('the line 1291 note keeps its numbers (28.6, 6/93, 22.9, 27/93 are all present after the edit)', ['28.6', '6', '93', '22.9', '27'].every(x => after.includes(x)));
  t('the line 1305 note keeps its numbers (151.2, 87, 124.6 present)', ['151.2', '87', '124.6'].every(x => digs(seg(CFG, 'cool start / low pack temperature', 40) + seg(CFG, 'vreg_R_pack 151.2', 120)).includes(x)));
}
(async () => {
  const dom = new JSDOM(HTML, { url: 'http://localhost/xtrail_dashboard.html#records', runScripts: 'dangerously', pretendToBeVisual: true, beforeParse(w) { w.MessageChannel = globalThis.MessageChannel; w.console.error = () => {}; w.console.warn = () => {}; } });
  await sleep(1000);
  const d = dom.window.document, click = el => el.dispatchEvent(new dom.window.MouseEvent('click', { bubbles: true }));
  const rec = [...d.querySelectorAll('button')].find(b => b.textContent.trim().toLowerCase() === 'records');
  click(rec); await sleep(500);
  const el = d.querySelector('[data-loaded-pair-rule="1"]');
  t('the loaded-pair sentence renders on the Records tab', !!el);
  const txt = el ? el.textContent : '';
  const want = 'A loaded pair takes each Vmax reading with the nearest Vmin reading within ' + R.pairToleranceMs + ' ms, and counts as loaded when the nearest current reading within ' + R.currentToleranceMs + ' ms of that Vmax reading is above ' + R.loadedAboveA + ' A in magnitude.';
  t('its text equals the template filled from S.cellSpreadSupport.rule (' + R.pairToleranceMs + ' ms, ' + R.currentToleranceMs + ' ms, ' + R.loadedAboveA + ' A)', txt.trim() === want);
  const sup = d.querySelector('[data-cell-spread-support="1"]');
  t('it sits inside the cell-spread support block, before the "rests on" sentence', !!sup && sup.textContent.indexOf('A loaded pair takes') > -1 && sup.textContent.indexOf('A loaded pair takes') < sup.textContent.indexOf('rests on'));
  t('the 900 A current-artifact gate is not typed on the page', !/900\s*A/.test(txt));
  console.log(f ? 'M937 TEST FAILED' : 'M937 TEST PASSED'); process.exit(f ? 1 : 0);
})();
