// M810 (analyses/M810_spec.md Rev 2): Data & methods tab. Moved sections keep their text; the glossary is reachable again; the sessions filter narrows rows and an empty filter restores them.
// M921 (wave A, analyses/M921_spec.md Rev 2): charts (digit only), conclusions, distribution, fuel and health pins re-pinned after the wording pass; the HEAD-vs-current tab text difference is limited to the sentences listed in the spec (starts legend threshold, winter claims, driver-perceived and low-current wording, Urban sentence printed once, Fuel population words, Health chips); no payload value and no other tab changed.
// M930c: fuel (milestone label M919 -> M930c in the GTR source note) and thermal (master hash string in the basis sentence, 91c147b1 -> eb7eeecf) pins re-pinned after the distance_source backfill and the pipeline run on the new master (analyses/M930c_spec.md); the HEAD-vs-current tab text difference is limited to those tokens; no other tab and no wording changed.
// M930a: overview (combined) and thermal pins re-pinned after the cloud monthly cross-reference (aligned M739 comparison, first-row windows) and the refreshed cloud notes X1-X4 on the 878-drive master with window-intersected ambient coverage (analyses/M930_spec.md Rev 3); the HEAD-vs-current tab text difference is limited to the cloud monthly paragraph/table and the cloud cross-check notes; no other tab changed.
// M919: re-pinned after the SoC range quarantine (analyses/M919_spec.md): charts, fuel, highway vs city, thermal, records, health; the text difference vs the origin/main build is data-bound (SoC-derived figures, the Maximum SoC record wording, record drive labels, fuel stamp milestone label, master hash string); no other wording changed.
// M876: highway vs city re-pinned (speed-band legend now >= 60 km/h; the threshold of the start-ratio sentence is bound to the payload).
// Run `node dump_tabs.js` first (writes tabtext/). Pinned hashes = M809 build (Overview + Distribution character multiset per mode; other tabs byte hash over the five modes).
const fs = require('fs'), crypto = require('crypto');
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
const MODES = ['all', 'warm', 'shoulder', 'cold', 'compare'];
// M845: Overview/Distribution/Charts/Highway-vs-City pins re-pinned after the engine On/Off definitions were unified on rpm > 400 (wording of the engine-start, ON-duration, By-speed, turbo and regeneration notes; analyses/M845_spec.md Rev 2).
// M843: the Overview/Distribution and thermal pins were re-pinned after the display batch (wording of the road-trip note, coolant-circuit note, parked-temperature note, new charts; analyses/M843_spec.md). M842: the thermal pin was re-pinned after the X3 note carries the stratum sentence and a live-master basis label (analyses/M842_spec.md; text of the cloud note only). M840: the Overview/Distribution and thermal pins were re-pinned after the cloud cross-check notes were refreshed on the 796-drive master and carry a per-note basis label (analyses/M840_spec.md; text of the cloud notes only). M838 (D2): the thermal pin was re-pinned after the heat-soak gap sensitivity block was recomputed on the 796-drive master (analyses/M837_spec.md D2); M837 (D1): the thermal pin was re-pinned after the peak-convention disclosure was recomputed on the 796-drive master and lost its "(M799)" label (deliberate, analyses/M837_spec.md D1); M822: the thermal pin was re-pinned after the Sensor-1 gap interval sentence (deliberate, analyses/M822_spec.md Rev 2); M817: the thermal and records pins were re-pinned after the pack-mean wording; M814: re-pinned after the Summary gained the buffer illustration; M813: re-pinned again after the regime-persistence wording (spec section 7); M812: re-pinned after the Summary gained the fuel finding (deliberate, analyses/M812_spec.md section 9); numbers inside it change at every ingestion.
// M904: the thermal pin was re-pinned after the basis sentence of the heat-soak gap sensitivity block (rerun with the DST-aware pair join; analyses/M904_spec.md Rev 2). No other tab changed.
// M872 (M856): charts, thermal, records re-pinned (compiled-view labels; default views unchanged).
// M917: the thermal pin was re-pinned after the hp-era cells, support and contrast of S.socCeilingView were corrected (raw-file lookup missed compact keys, analyses/M917_spec.md); only the thermal tab changed.
// M915: the thermal pin was re-pinned after the era bootstrap intervals of S.socCeilingView moved (per-era seed-42 streams, analyses/M915_spec.md); the HEAD pin was reproduced exactly from the origin/main build first, the five thermal dumps differ in digits only (digit-masked text identical).
// M911: the thermal pin was re-pinned after the refresh of S.socCeilingView on the 878-drive master (analyses/M911_spec.md); the HEAD pins were reproduced exactly from the HEAD build first; the digit-masked text difference is one sign (the lower bound of the cold raw pooled motored-seconds interval is now positive, a script-written interval).
// M910: the thermal pin was re-pinned after the charts added to the SoC-ceiling and linked-SoC-episode sections (analyses/M910_spec.md); the old pin was reproduced exactly from the origin/main build and the text difference is pure insertion of the new chart text. No other tab changed.
// M909: Overview/Distribution (combined) and thermal pins re-pinned after the cloud-monthly, grade-share and heat-soak refresh on the 878-drive master (the HEAD pins were reproduced exactly from the HEAD build first; the text difference is the master hash in the basis sentences, the M909 basis wording of the heat-soak gap sensitivity and its set-C 6-12 h verdict word, small instead of material; analyses/M909_spec.md, analyses/M909_director_ruling.json).
// M908: all pins re-pinned after the 82-drive December batch (the HEAD pins were reproduced exactly from the HEAD build before re-pinning; the text difference is data-bound: session rows, drive and day counts, cohort statuses, generated status words, no new section or wording). M855: Overview/Distribution/Fuel/Highway-vs-City/Thermal/Health pins re-pinned after display-only chart wording and legend edits (xtrail_summary.jsx; recomputed from the current build text).
// M866: the records pin was re-pinned after the decimation bracket block of the Observed Power Demand section (analyses/M866_spec.md).
// M854: the charts pin was re-pinned after the one C3 sentence of the Engine cycling view (S.engineStartHazard.speedBandContrast, All cohort only; analyses/M854_spec.md).
// M853: the thermal pin was re-pinned after the registered-sensitivity table (allYearModel.sensitivities, analyses/M853_spec.md).
// M852: the thermal pin was re-pinned after the All-year model section (S.allYearModel), the removal of the M28 prior rows from the seasonal-fit view and the legacy blend and Arrhenius paragraphs (analyses/M852_spec.md sections 24-25).
// M847: the thermal pin was re-pinned after the new section on BMS-reported possible input power near the upper SoC limit (S.socCeilingView; analyses/M847_spec.md). No other tab changed. M850: re-pinned again after the linked SoC episodes section (S.socEpisodes; analyses/M850_spec.md); no other tab changed. M851: thermal and highway-vs-city re-pinned after display batch 2 (maxShare sentence, M28 input-assumption label, 24+ bin labels, by-era ceiling-share plot; analyses/M851_spec.md).
const PIN_COMBINED = {
 "all": "e46e49eb77a3af9ec28e2c5bfc75f303794f723df588ac83711aa2d5862ab88a",
 "warm": "a51901ca8d105a587746912b858c3552a09d438493ae5d25cd11b30e8ce49cc0",
 "shoulder": "bdd67f683a619a3c3a4f5e7d70d33039e79345888da3ba12c2d1bb8f755a0c9d",
 "cold": "8c04596c1bf66d4aafb3393eecd0a059f08cf8a3bbaa0a3e35a96918640e704f",
 "compare": "2855b775e3cb145713b3c60dd4570547a49b6dae89d2d53170d2b80e8b6731b0"
};
const PIN_OTHER = {
 "charts": "b101bb5c78fb98790894c8897e1d9449b2643db330a48b82a5a1ef87429769b0",
 "fuel": "a41546580d2d122ff6a904c6b7ae534aa346a39d337a1a7dc2753de41927af26",
 "highway vs city": "2118a0d6d4ee49c54c2fae299c410958f8348fc9e77bc06d01868f434e7878f4",
 "thermal": "926d0787a54f190680b0380de19257a4c7801353e425e936ae017aeba8b3bc53",
 "records": "406ca7ea81840e3a1bb7b7c0e718663691f3f411087e856336e0e5422f6fe225",
 "health": "30a9d3ecd7ce6b27a40f7ed83c4b25786ace9f5222742c7a2d252ab41dd28d44",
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
