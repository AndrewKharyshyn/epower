// M805 (analyses/M805_spec.md Rev 2): the second vehicle and the Cross-vehicle tab are discontinued. Nine tabs, no Cross-vehicle text on any tab, no nav group without buttons, an old #cross-vehicle hash falls back to Overview, no jsx reader of S.crossVehicle remains.
const fs = require('fs');
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
const jsx = fs.readFileSync('xtrail_summary.jsx', 'utf8');
t('no jsx reader of S.crossVehicle remains', !/S\.crossVehicle|CrossVehicle\s*\(|<CrossVehicle/.test(jsx));
t('the tab key cross-vehicle is gone from the source', !/"cross-vehicle"/.test(jsx));
if (typeof globalThis.MessageChannel === 'undefined') { globalThis.MessageChannel = class { constructor() { this.port1 = { onmessage: null, postMessage: d => setImmediate(() => this.port2.onmessage && this.port2.onmessage({ data: d })) }; this.port2 = { onmessage: null, postMessage: d => setImmediate(() => this.port1.onmessage && this.port1.onmessage({ data: d })) }; } }; }
const { JSDOM } = require('jsdom');
const HTML = fs.readFileSync(process.env.XT_HTML || 'xtrail_dashboard.html', 'utf8');
const sleep = ms => new Promise(r => setTimeout(r, ms));
const mk = url => new JSDOM(HTML, { url, runScripts: 'dangerously', pretendToBeVisual: true, beforeParse(w) { w.MessageChannel = globalThis.MessageChannel; w.console.error = () => {}; w.console.warn = () => {}; w.HTMLElement.prototype.scrollIntoView = function () {}; } });
(async () => {
  const dom = mk('http://localhost/xtrail_dashboard.html#cross-vehicle'); await sleep(900);
  const d = dom.window.document, click = el => el.dispatchEvent(new dom.window.MouseEvent('click', { bubbles: true }));
  const nav = d.querySelector('nav.xt-nav');
  const btns = [...nav.querySelectorAll('button')].map(b => b.textContent.trim());
  t('ten tabs plus the glossary button in the navigation', btns.length === 11);
  t('no nav button or label says Cross-vehicle', !/cross-vehicle/i.test(nav.textContent));
  t('no nav group is empty', [...nav.querySelectorAll('.xt-nav-group')].every(g => g.querySelectorAll('button').length > 0));
  t('an old #cross-vehicle hash falls back to Overview', /overview/i.test((nav.querySelector('[aria-current="page"]') || {}).textContent || ''));
  let bad = [];
  for (const b of nav.querySelectorAll('button')) { click(b); await sleep(350); if (/cross-vehicle rail|e-4ORCE AWD —/i.test(d.body.textContent)) bad.push(b.textContent.trim()); }
  t('no Cross-vehicle rail text on any tab', bad.length === 0);
  console.log(f ? 'FAILED' : 'ALL PASS'); process.exit(f ? 1 : 0);
})();
