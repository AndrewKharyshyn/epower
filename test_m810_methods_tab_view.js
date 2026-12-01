// M810 (analyses/M810_spec.md Rev 2): Data & methods tab. Moved sections keep their text; the glossary is reachable again; the sessions filter narrows rows and an empty filter restores them.
// Run `node dump_tabs.js` first (writes tabtext/). Pinned hashes = M809 build (Overview + Distribution character multiset per mode; other tabs byte hash over the five modes).
const fs = require('fs'), crypto = require('crypto');
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
const MODES = ['all', 'warm', 'shoulder', 'cold', 'compare'];
// M822: the thermal pin was re-pinned after the Sensor-1 gap interval sentence (deliberate, analyses/M822_spec.md Rev 2); M817: the thermal and records pins were re-pinned after the pack-mean wording; M814: re-pinned after the Summary gained the buffer illustration; M813: re-pinned again after the regime-persistence wording (spec section 7); M812: re-pinned after the Summary gained the fuel finding (deliberate, analyses/M812_spec.md section 9); numbers inside it change at every ingestion.
const PIN_COMBINED = {
 "all": "c1c530cb60d4ab0d514b496da62828142ad9fe8f75ff936fa78cbaa92f593b37",
 "warm": "b0b57fe68387bacd45ccb3e43014c8f4975023af907b3c23c019cd5fe68b9cc4",
 "shoulder": "233d2114d33a406d88c2ce89ae3c1f2773d4c362d6d57c44e5cae55449310650",
 "cold": "99aa807d9f611c412b706136ad731002e70fddcf41708e68dde9adca33e6e16d",
 "compare": "5b81189c1e4afc45f33eecb4226ba35ea0263b1faecc1778b8e35f1c46f3f9de"
};
const PIN_OTHER = {
 "charts": "daf5cd392598e7f90f584d97b6c67e57a691d1d5a1f48854bb782a46f40f352c",
 "fuel": "259db5960e478cb95076e91114a27b08e9e673bdf19e1860a019aea4776fc45e",
 "highway vs city": "1d13de4a3967691ae2dab24c248b074b7ba098b2506e2f7205542acdcd92b8b6",
 "thermal": "d1cdb9842699897fb3d6c905d28e9f06d35b7836cead6d500e5bb827df6e143f",
 "records": "d3bbe458f098587de16818a5d47fbf3b38069c0d49a8a039970d3b935b02f5c2",
 "health": "f3573b2aee86a5ff3bd6f3bcded413925945ddec069618f7e565a43d6c0b47bb",
 "conclusions": "da273e79cdd989ba05286c754f5489104202221f44b3ee53682a903be97a16aa"
};
const NAV = 'Data&methodsmethods?Methods&Glossary';
const H = x => crypto.createHash('sha256').update(x).digest('hex');
const rd = (tab, m) => fs.readFileSync('tabtext/' + tab.replace(/ /g, '_') + '__' + m + '.txt', 'utf8').replace(/\s+/g, '').replace(NAV, '');
for (const m of MODES) {
  const o = rd('overview', m), d = rd('distribution', m), x = rd('methods', m);
  let i = 0; while (i < x.length && o[i] === x[i] && d[i] === x[i]) i++;
  t('Overview + Distribution + Methods (page header removed) equal the pre-change Overview + Distribution characters: ' + m, H([...(o + d + x.slice(i))].sort().join('')) === PIN_COMBINED[m]);
}
for (const tab of Object.keys(PIN_OTHER).filter(x => x !== 'conclusions')) t('tab text unchanged: ' + tab, H(MODES.map(m => H(rd(tab, m))).join('')) === PIN_OTHER[tab]);
if (typeof globalThis.MessageChannel === 'undefined') { globalThis.MessageChannel = class { constructor() { this.port1 = { onmessage: null, postMessage: d => setImmediate(() => this.port2.onmessage && this.port2.onmessage({ data: d })) }; this.port2 = { onmessage: null, postMessage: d => setImmediate(() => this.port1.onmessage && this.port1.onmessage({ data: d })) }; } }; }
const { JSDOM } = require('jsdom');
const HTML = fs.readFileSync(process.env.XT_HTML || 'xtrail_dashboard.html', 'utf8');
const sleep = ms => new Promise(r => setTimeout(r, ms));
const mk = url => new JSDOM(HTML, { url, runScripts: 'dangerously', pretendToBeVisual: true, beforeParse(w) { w.MessageChannel = globalThis.MessageChannel; w.console.error = () => {}; w.console.warn = () => {}; } });
(async () => {
  const dom = mk('http://localhost/xtrail_dashboard.html#methods'); await sleep(900);
  const d = dom.window.document, click = el => el.dispatchEvent(new dom.window.MouseEvent('click', { bubbles: true }));
  const nav = d.querySelector('nav.xt-nav');
  const grp = [...nav.querySelectorAll('.xt-nav-group')].find(g => (g.querySelector('.xt-nav-label') || {}).textContent === 'Data & methods');
  t('the group "Data & methods" is drawn with the tab "methods"', !!grp && !!grp.querySelector('#tab-methods'));
  t('the #methods hash opens the tab', ((nav.querySelector('[aria-current="page"]') || {}).textContent || '').trim().toLowerCase() === 'methods');
  const secs = [...d.querySelectorAll('h2, [data-section-title]')].map(e => e.textContent);
  const root = () => d.querySelector('.xt-root'), rt = () => root().textContent; const body = rt();
  for (const s of ['Sessions (grouped by phase)', 'Declared Validity Rules of Logged Channels', 'Observability of the Logged Cell-Voltage Channels', 'How independent are the checks?', 'Cell-Spread Transient / Relaxation', 'Selected cell-channel snapshots']) t('the Methods tab shows: ' + s, body.includes(s));
  const gl = [...nav.querySelectorAll('button')].find(b => /Methods & Glossary/.test(b.textContent));
  t('the glossary button is in the nav', !!gl);
  click(gl); await sleep(300); const open = rt().length;
  t('the glossary opens', gl.getAttribute('aria-pressed') === 'true');
  click(gl); await sleep(300); t('the glossary closes', gl.getAttribute('aria-pressed') === 'false' && rt().length < open);
  const expandBtn = [...d.querySelectorAll('button')].find(b => /individual sessions/.test(b.textContent));
  t('the per-day sessions disclosure exists', !!expandBtn);
  click(expandBtn); await sleep(300);
  const inp = d.querySelector('[data-sessions-filter] input');
  t('the sessions filter input is drawn after expanding', !!inp);
  const txt0 = rt();
  const setV = v => { const proto = Object.getOwnPropertyDescriptor(dom.window.HTMLInputElement.prototype, 'value'); proto.set.call(inp, v); inp.dispatchEvent(new dom.window.Event('input', { bubbles: true })); };
  setV('zzzz-no-such-session'); await sleep(300);
  const cnt = d.querySelector('[data-sessions-filter-count]');
  t('a non-matching filter leaves zero sessions shown', !!cnt && /^0 of \d+ sessions shown/.test(cnt.textContent.trim()));
  setV(''); await sleep(300);
  t('an empty filter restores the page text exactly', rt() === txt0);
  click([...nav.querySelectorAll('button')].find(b => b.textContent.trim().toLowerCase() === 'overview')); await sleep(400);
  t('the Overview no longer carries the Sessions section', rt().indexOf('Sessions (grouped by phase)') < 0);
  console.log(f ? 'M810 METHODS TAB TEST FAILED' : 'M810 METHODS TAB TEST PASSED'); process.exit(f ? 1 : 0);
})();
