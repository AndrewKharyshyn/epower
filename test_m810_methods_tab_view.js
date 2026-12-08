// M810 (analyses/M810_spec.md Rev 2): Data & methods tab. Moved sections keep their text; the glossary is reachable again; the sessions filter narrows rows and an empty filter restores them.
// Run `node dump_tabs.js` first (writes tabtext/). Pinned hashes = M809 build (Overview + Distribution character multiset per mode; other tabs byte hash over the five modes).
const fs = require('fs'), crypto = require('crypto');
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
const MODES = ['all', 'warm', 'shoulder', 'cold', 'compare'];
// M845: Overview/Distribution/Charts/Highway-vs-City pins re-pinned after the engine On/Off definitions were unified on rpm > 400 (wording of the engine-start, ON-duration, By-speed, turbo and regeneration notes; analyses/M845_spec.md Rev 2).
// M843: the Overview/Distribution and thermal pins were re-pinned after the display batch (wording of the road-trip note, coolant-circuit note, parked-temperature note, new charts; analyses/M843_spec.md). M842: the thermal pin was re-pinned after the X3 note carries the stratum sentence and a live-master basis label (analyses/M842_spec.md; text of the cloud note only). M840: the Overview/Distribution and thermal pins were re-pinned after the cloud cross-check notes were refreshed on the 796-drive master and carry a per-note basis label (analyses/M840_spec.md; text of the cloud notes only). M838 (D2): the thermal pin was re-pinned after the heat-soak gap sensitivity block was recomputed on the 796-drive master (analyses/M837_spec.md D2); M837 (D1): the thermal pin was re-pinned after the peak-convention disclosure was recomputed on the 796-drive master and lost its "(M799)" label (deliberate, analyses/M837_spec.md D1); M822: the thermal pin was re-pinned after the Sensor-1 gap interval sentence (deliberate, analyses/M822_spec.md Rev 2); M817: the thermal and records pins were re-pinned after the pack-mean wording; M814: re-pinned after the Summary gained the buffer illustration; M813: re-pinned again after the regime-persistence wording (spec section 7); M812: re-pinned after the Summary gained the fuel finding (deliberate, analyses/M812_spec.md section 9); numbers inside it change at every ingestion.
// M854: the charts pin was re-pinned after the one C3 sentence of the Engine cycling view (S.engineStartHazard.speedBandContrast, All cohort only; analyses/M854_spec.md).
// M853: the thermal pin was re-pinned after the registered-sensitivity table (allYearModel.sensitivities, analyses/M853_spec.md).
// M852: the thermal pin was re-pinned after the All-year model section (S.allYearModel), the removal of the M28 prior rows from the seasonal-fit view and the legacy blend and Arrhenius paragraphs (analyses/M852_spec.md sections 24-25).
// M847: the thermal pin was re-pinned after the new section on BMS-reported possible input power near the upper SoC limit (S.socCeilingView; analyses/M847_spec.md). No other tab changed. M850: re-pinned again after the linked SoC episodes section (S.socEpisodes; analyses/M850_spec.md); no other tab changed. M851: thermal and highway-vs-city re-pinned after display batch 2 (maxShare sentence, M28 input-assumption label, 24+ bin labels, by-era ceiling-share plot; analyses/M851_spec.md).
const PIN_COMBINED = {
 "all": "6872b48dd2acfc67cd995a4f34dc21490b92cbc2852187ba06b5e88767b6749e",
 "warm": "9262875a612c7b510cbd25b55c1667dceff2f3646d6b4b65ce059df5e0d7814f",
 "shoulder": "55f7df175fa064ea7ef449459ea607c04f0a42de0178a6018972b2d2530cbcc6",
 "cold": "e20fb341ca7e5e0bf1a9cfebf8ab5fcd76fd413e279ccd5dd221da082fe80cdc",
 "compare": "285151fd5214406b4cc0d818e617da72fdc7d9d4e51ec639c5ef21ce97e4c3c6"
};
const PIN_OTHER = {
 "charts": "8ed756e98498b11f0ae9aad92d81425f60d1df61239a99327743bc0ceb2b6545",
 "fuel": "267c61e67eb549c5918a84d84c257bf6090d41a359f4dde11c6d5e787a633e06",
 "highway vs city": "a6a46ab53dfd54807c9001a6d1a496f8b78d7ee540f2630283a9bad6d24d87a8",
 "thermal": "ad6f8afa9deaf243bc4fe0664ea1ba6cd27f59e3ed30a3e45221789bf0bae83e",
 "records": "21cb730be22bc937027a6ccb088e829898444fec64c9fcb8bc0d7bda6b137726",
 "health": "c1a9f6d58b4d5315b12d7cfb9613fb842dc57e231590b0bd936f887b7dea4708",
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
