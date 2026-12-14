// M810 (analyses/M810_spec.md Rev 2): Data & methods tab. Moved sections keep their text; the glossary is reachable again; the sessions filter narrows rows and an empty filter restores them.
// M876: highway vs city re-pinned (speed-band legend now >= 60 km/h; the threshold of the start-ratio sentence is bound to the payload).
// Run `node dump_tabs.js` first (writes tabtext/). Pinned hashes = M809 build (Overview + Distribution character multiset per mode; other tabs byte hash over the five modes).
const fs = require('fs'), crypto = require('crypto');
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
const MODES = ['all', 'warm', 'shoulder', 'cold', 'compare'];
// M845: Overview/Distribution/Charts/Highway-vs-City pins re-pinned after the engine On/Off definitions were unified on rpm > 400 (wording of the engine-start, ON-duration, By-speed, turbo and regeneration notes; analyses/M845_spec.md Rev 2).
// M843: the Overview/Distribution and thermal pins were re-pinned after the display batch (wording of the road-trip note, coolant-circuit note, parked-temperature note, new charts; analyses/M843_spec.md). M842: the thermal pin was re-pinned after the X3 note carries the stratum sentence and a live-master basis label (analyses/M842_spec.md; text of the cloud note only). M840: the Overview/Distribution and thermal pins were re-pinned after the cloud cross-check notes were refreshed on the 796-drive master and carry a per-note basis label (analyses/M840_spec.md; text of the cloud notes only). M838 (D2): the thermal pin was re-pinned after the heat-soak gap sensitivity block was recomputed on the 796-drive master (analyses/M837_spec.md D2); M837 (D1): the thermal pin was re-pinned after the peak-convention disclosure was recomputed on the 796-drive master and lost its "(M799)" label (deliberate, analyses/M837_spec.md D1); M822: the thermal pin was re-pinned after the Sensor-1 gap interval sentence (deliberate, analyses/M822_spec.md Rev 2); M817: the thermal and records pins were re-pinned after the pack-mean wording; M814: re-pinned after the Summary gained the buffer illustration; M813: re-pinned again after the regime-persistence wording (spec section 7); M812: re-pinned after the Summary gained the fuel finding (deliberate, analyses/M812_spec.md section 9); numbers inside it change at every ingestion.
// M904: the thermal pin was re-pinned after the basis sentence of the heat-soak gap sensitivity block (rerun with the DST-aware pair join; analyses/M904_spec.md Rev 2). No other tab changed.
// M872 (M856): charts, thermal, records re-pinned (compiled-view labels; default views unchanged).
// M855: Overview/Distribution/Fuel/Highway-vs-City/Thermal/Health pins re-pinned after display-only chart wording and legend edits (xtrail_summary.jsx; recomputed from the current build text).
// M866: the records pin was re-pinned after the decimation bracket block of the Observed Power Demand section (analyses/M866_spec.md).
// M854: the charts pin was re-pinned after the one C3 sentence of the Engine cycling view (S.engineStartHazard.speedBandContrast, All cohort only; analyses/M854_spec.md).
// M853: the thermal pin was re-pinned after the registered-sensitivity table (allYearModel.sensitivities, analyses/M853_spec.md).
// M852: the thermal pin was re-pinned after the All-year model section (S.allYearModel), the removal of the M28 prior rows from the seasonal-fit view and the legacy blend and Arrhenius paragraphs (analyses/M852_spec.md sections 24-25).
// M847: the thermal pin was re-pinned after the new section on BMS-reported possible input power near the upper SoC limit (S.socCeilingView; analyses/M847_spec.md). No other tab changed. M850: re-pinned again after the linked SoC episodes section (S.socEpisodes; analyses/M850_spec.md); no other tab changed. M851: thermal and highway-vs-city re-pinned after display batch 2 (maxShare sentence, M28 input-assumption label, 24+ bin labels, by-era ceiling-share plot; analyses/M851_spec.md).
const PIN_COMBINED = {
 "all": "b3ab41c5bfae2b036ec186afed5dc5f64980699c691aa47418a3dceea227270f",
 "warm": "84d88c5d364278e3d83e237d0c0cda5d2a481cb46b7698dbaf40cf3fbf950ab8",
 "shoulder": "9667336d6c9e870f4ff4d484bee3a499a728e1adabd9db45d1b1ab8f35b2a341",
 "cold": "e2411288e4bff1dd8835f5f82c99dce58b4d29eda5f46c2999525ca414dd4612",
 "compare": "23619bcd53e7a12dfe0d82c1fb7cf5bbb47326dc381dcba58c49ea52218b1c6c"
};
const PIN_OTHER = {
 "charts": "7f2e25a437d6ac828c56fe6a5f17e5d09264850d06a9eb4f7c96560efcb32d24",
 "fuel": "d2f7153706b57e0d322a5432e499d9a5f79a394f8bd6e822cf926fc1defd0aed",
 "highway vs city": "7f32d70cea12abf22f19dc9daea2d4cfab89db87abff59afcfaf19ddbb56f12e",
 "thermal": "d6560605518d751061046f3896dc6398234d01eb093e6fbe0e48d17636975c53",
 "records": "be90e0f1fe0f3edbaad873e1c8644a3dd81fd578cca2ac6069cc1ad916eeb3bf",
 "health": "e29b35555ea6d38d28ad05b689fa383a6f52de58cdbcb1792b8de9036b1e0cb7",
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
