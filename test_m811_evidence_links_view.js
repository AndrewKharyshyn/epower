// M1013: pins re-pinned (turnover-per-km difference with its interval, analyses/M1013_spec.md); old pins reproduced from the origin/main build.
// M1009: pins re-pinned (turnover per km on paired drives, analyses/M1009_spec.md); old pins reproduced from the origin/main build.
// M1008: pins re-pinned for the two added Methods tables (coverage ranges, decimation brackets); old pins reproduced from the origin/main build.
// M1007: charts pins re-pinned (turnover scenario views on the rated basis, analyses/M1007_spec.md); old pins reproduced from the origin/main build.
// M1006: pins re-pinned for the W4 readability changes (days under each fuel week, count scale, warm-up drive strip, larger minimum text); old pins reproduced from the origin/main build.
// M1005: pins re-pinned for the M998 audit W3 companion blocks (added tables and sentences only); old pins reproduced from the origin/main build.
// M1005: pins re-pinned for the M998 audit W3 companion blocks (added tables and sentences only); old pins reproduced from the origin/main build.
// M1004: pins re-pinned for the M998 audit W2 figures (drives without fuel samples, month km weights, parked-hours split); old pins reproduced from the origin/main build.
// M1003: pins re-pinned for the M998 audit wording changes (derived month texts, driven days, resistance verdict, cold distance share); old pins reproduced from the origin/main build.
// M1000: pins re-pinned for the new charge-level by speed maps on the Charts tab (analyses/M1000_spec.md).
// M999: pins re-pinned for the integration-rule switch (data-bound figures and derived sentences, the zero-crossing totals beside throughput / GTC / FCE; analyses/M999_spec.md).
// M993: records-tab pins re-pinned (new section: window use across linked drives).
// M993: records-tab pins re-pinned (new section: window use across linked drives).
// M992: pins re-pinned (dashboard adjustments, combined view, label fixes, model moved, coverage chart removed).
// M989: pins re-pinned (weekly fuel value labels, held-back wording, white panels, RPM table header, larger charts); old pins reproduced from the origin/main build.
// M988: pins re-pinned (cell-channel snapshot section removed, two BMS labels reworded); old pins reproduced from the M987 build.
// M987: pins re-pinned (chart readability: trace ticks, temperature-range labels, heat-soak held-out charts); old pins reproduced from the origin/main build.
// M811 (analyses/M811_spec.md Rev 2): per-statement evidence links on the Conclusions tab, final navigation guard and digit-masked text guard.
// M981: pins re-pinned (wording: plainer text, unsupported claims withdrawn (analyses/M981_spec.md)); old pins reproduced from the origin/main build.
// M980: pins re-pinned (SoC ceiling wording, Records 130+ note, rpm-unknown charge note (analyses/M980_spec.md)); old pins reproduced from the origin/main build.
// M977: pins re-pinned (plainer wording, Overview and Conclusions (analyses/M977_spec.md)); old pins reproduced from the origin/main build.
// M976: pins re-pinned (records support rule (analyses/M976_spec.md)); old pins reproduced from the origin/main build.
// M975: pins re-pinned (evidence-ledger class and seasonal spread column (analyses/M975_spec.md)); old pins reproduced from the origin/main build.
// M971: pins re-pinned (evidence-ledger re-integration median (analyses/M971_spec.md)); old pins reproduced from the origin/main build.
// M974: pins re-pinned (M969 steady-current paragraph now renders); old pins reproduced from the origin/main build.
// M973: pins re-pinned (cold-start callout wording (analyses/M973_spec.md)); old pins reproduced from the origin/main build.
// M969: pins re-pinned (records distance floor and steady-pair cell spread (analyses/M969_spec.md)); old pins reproduced from the origin/main build.
// M957: pins re-pinned (value-consistency wording, fuel table and regeneration line (analyses/M957_spec.md)); old pins reproduced from the origin/main build.
// M960: pins re-pinned (energy-balance closure term wording); old pins reproduced from the origin/main build.
// M959: pins re-pinned (chart display corrections); old pins reproduced from the origin/main build.
// M958: pins re-pinned (dash-odometer comparison replaced the app-counter share); old pins reproduced from the origin/main build.
// M956: pins re-pinned after the text-consistency wording changes (analyses/M956_spec.md); old pins reproduced from the origin/main build.
// M955: conclusions pins re-pinned after the clean-room rebuild sentence stopped printing an empty column list (found by gate M955 R4); old pins reproduced from the origin/main build.
// M953: pins re-pinned after the High-severity wording fixes; every old pin was reproduced from the origin/main build first and the tab text differences are only the sentences of analyses/M953_spec.md.
// M921 (wave A, analyses/M921_spec.md Rev 2): charts (digit only), conclusions, distribution, fuel and health pins re-pinned after the wording pass; the HEAD-vs-current tab text difference is limited to the sentences listed in the spec (starts legend threshold, winter claims, driver-perceived and low-current wording, Urban sentence printed once, Fuel population words, Health chips); no payload value and no other tab changed.
// M930c: fuel (milestone label M919 -> M930c in the GTR source note) and thermal (master hash string in the basis sentence, 91c147b1 -> eb7eeecf) pins re-pinned after the distance_source backfill and the pipeline run on the new master (analyses/M930c_spec.md); the HEAD-vs-current tab text difference is limited to those tokens; no other tab and no wording changed.
// M930a: overview (combined) and thermal pins re-pinned after the cloud monthly cross-reference (aligned M739 comparison, first-row windows) and the refreshed cloud notes X1-X4 on the 878-drive master with window-intersected ambient coverage (analyses/M930_spec.md Rev 3); the HEAD-vs-current tab text difference is limited to the cloud monthly paragraph/table and the cloud cross-check notes; no other tab changed.
// M919: re-pinned after the SoC range quarantine (analyses/M919_spec.md): charts, fuel, highway vs city, thermal, records, health; the text difference vs the origin/main build is data-bound (SoC-derived figures, the Maximum SoC record wording, record drive labels, fuel stamp milestone label, master hash string); no other wording changed.
// M876: highway vs city re-pinned (speed-band legend now >= 60 km/h; the threshold of the start-ratio sentence is bound to the payload).
// Run `node dump_tabs.js` first. Pins = digit-masked text of the M810 build (digits and number runs become #, so an ingestion that only changes numbers does not break it; any wording change does and must be repinned deliberately).
const fs = require('fs'), crypto = require('crypto');
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
// M998: the thermal pins were re-pinned after two pure insertions on the Thermal tab (BMS regeneration row, first-start regression caveat).
const H = x => crypto.createHash('sha256').update(x).digest('hex');
const MODES = ['all', 'warm', 'shoulder', 'cold', 'compare'];
// M917: the thermal pins were re-pinned after the hp-era cells of S.socCeilingView were corrected (analyses/M917_spec.md); the HEAD pins were reproduced exactly from the origin/main build first; the digit-masked text difference is one cell: hp shoulder 40-50 no longer has a degenerate interval (1.0 [1, 1]) and shows an interval.
// M911: the thermal pin was re-pinned after the refresh of S.socCeilingView on the 878-drive master (analyses/M911_spec.md); the HEAD pins were reproduced exactly from the HEAD build first; the digit-masked text difference is one sign (the lower bound of the cold raw pooled motored-seconds interval is now positive, a script-written interval).
// M910: the thermal pins were re-pinned after the SoC-ceiling and linked-SoC-episode charts (analyses/M910_spec.md; old pins reproduced from the origin/main build, difference is pure insertion).
// M909: overview, distribution and thermal digit-masked pins re-pinned (HEAD pins reproduced exactly from the HEAD build first; non-digit text difference: master hash strings, the M909 basis wording and one verdict word of the heat-soak gap sensitivity; analyses/M909_spec.md).
// M908: every digit-masked pin re-pinned after the 82-drive December batch (the 50 HEAD pins were reproduced exactly from the HEAD build text before re-pinning; the non-digit text difference is data-bound: rolling month axes, chart legend rows and series that appear with the supported cold cohort, the thin-month label that vanished, generated status words; no new section or sentence wording). M904: thermal re-pinned (basis sentence of the heat-soak gap sensitivity block after the DST-aware pair join; analyses/M904_spec.md Rev 2).
// M872 (M856): charts, thermal, records re-pinned (compiled-view labels; default views unchanged).
// M855: overview, fuel, distribution, highway vs city, thermal, health re-pinned after display-only chart wording and legend edits (recomputed from the current build text).
// M867: conclusions re-pinned (logger-cadence refresh paragraph). M866: records re-pinned (decimation bracket block).
// M854: charts re-pinned (the C3 sentence, All cohort only).
// M853: thermal re-pinned again (registered-sensitivity table).
// M852: thermal re-pinned (All-year model section, M28 prior rows removed, legacy blend and Arrhenius paragraphs rewritten) and the Conclusions pins re-pinned for one rewritten sentence of the winter-risk statement (the all-year description; analyses/M852_spec.md sections 24-25, Director wording rulings).
// M847: the thermal pins were re-pinned after the new BMS input-power section (S.socCeilingView). M850: re-pinned again after the linked SoC episodes section (S.socEpisodes). M851: thermal and highway-vs-city re-pinned after display batch 2.
const mask = s => s.replace(/\s+/g, '').replace(/[0-9][0-9.,]*/g, '#');
// M845: Overview/Distribution/Charts/Highway-vs-City pins re-pinned after the engine On/Off definitions were unified on rpm > 400 (wording of the engine-start, ON-duration, By-speed, turbo and regeneration notes; analyses/M845_spec.md Rev 2).
// M838 (D2): thermal pins re-pinned (heat-soak gap sensitivity recomputed on the 796-drive corpus, analyses/M837_spec.md D2); M837 (D1): thermal pins re-pinned (peak-convention disclosure on the 796-drive master, analyses/M837_spec.md D1); M822: the thermal pins were re-pinned after the Sensor-1 gap interval sentence (deliberate, analyses/M822_spec.md Rev 2); M819: the thermal and conclusions pins were re-pinned (two more evidence links, the bound Sensor-1 gap text); M818: the conclusions pins were re-pinned after the wording pass; M817: the thermal, records and conclusions pins were re-pinned after the pack-mean wording; M814: the overview pins were re-pinned after the Summary gained the buffer illustration; M813: the conclusions and distribution pins were re-pinned after the regime-persistence wording (spec section 7); M812: the overview pins were re-pinned after the Summary gained the fuel finding (deliberate, analyses/M812_spec.md section 9).
// M986: fuel pins re-pinned (new weekly fuel consumption section with season and ambient; analyses/M986_spec.md).
// M986: fuel pins re-pinned (new weekly fuel consumption section with season and ambient; analyses/M986_spec.md).
const PIN_OTHER = {
 "overview": {
  "all": "b94e5829b1234d65a7229eae17978e8baafa86ccd70cab9a8a1e5aa06f989a11",
  "warm": "14b6068372a4a0e90195bb9eba70f30531939e30d4095f557a414c9e514831b1",
  "shoulder": "95abc075925dcd63448d6b5cd8c3d44dfe6ee4f4e4f07f31c5caf6ccad1209ad",
  "cold": "c85d68e536f1b4a68c8af398c95c1af0c6b141f085133de372b5bf84b257485e",
  "compare": "ae98d6ee96af0dcbe953935a89de9e40ed3c8381f5e213a578596ca08127cd04"
 },
 "charts": {
  "all": "008ba4f0a9eea295898ef416073f49c478b90ec483dc65e89d1160431423bdd7",
  "warm": "e41bd0af5589c09748d2ea7b007824baf68c1b947a34b90d94aeb187c586f91c",
  "shoulder": "f1ca507b4e90f7e94a66b0451da6ef73e73a547a4881ba255f62af136922abac",
  "cold": "f357d43d2a04bee2a681cccb43518f2fed4975ace1c3fa4d0c39206843cdc743",
  "compare": "6f3ecd972661198ec259705d9cad0c978946f90f97fc0c4038d7d39ba1f3c6f0"
 },
 "fuel": {
  "all": "b24ed376c11f0425d4859a23ee370e1a18b2f69661464edaef27f65232085407",
  "warm": "05a928c8c59a2d72cc71858ac2782ea5def35d4a850d903ddd3269d17a8f3c33",
  "shoulder": "0a5855ff87024da3eea68c15bf8e200595c3daf6df8e904b2a36cdca8d18e2e0",
  "cold": "e58e042af4faeb9b1d2813167a30d0188ff8035de9df5b884ac8c0dd641d7fd4",
  "compare": "810f674b8cea193ca9148e1b3ff5b2674445f0d3fd4fefac917c0ffd542852a2"
 },
 "distribution": {
  "all": "b047136f1c33e3559bfd556821fde9de0bcd6749e479b2f9995824c059a073d0",
  "warm": "d8c392705cfe3b8be794eafb86096b1c5011deaeb8285c863ec899a71ff6fc10",
  "shoulder": "b48f554787917b97edab1ef2bcb9f97e438e87b3788b0c70d7dee7efccc53936",
  "cold": "1d6c622fa7808e654af945f44aef17c5390237a8865433679c630f6134214b09",
  "compare": "03c0232e78381760aa0e4b5ef6cb2bf09293634139164393a643b341fe5063a7"
 },
 "highway vs city": {
  "all": "c62ce7edfcd9146c5179e86727e8acf810d4bb41380edeb8fd8f3189cf32eadb",
  "warm": "598ed32d8b3696ce94274c48591a5e81dc125256ffa92af65a4e8db9125de84c",
  "shoulder": "380c7e8637e35a6dc1389f9c5b66eb6fe5afa0b9ebc02d6356dfc41875403914",
  "cold": "a745f5923220cb5883beef84316e26c6c2832019ae96bb0b8f1303a79e52f2f7",
  "compare": "1da9bae450bcdf72e723bfcb942a74af8cb1a6fa1c8c62c2981540a484b97314"
 },
 "thermal": {
  "all": "4ba9a37cc1c0b81acf5b14ef3842855ae78ec29c4bd0f57c34f6e5933c845d6a",
  "warm": "a2d7e7191b721e0da936034b4bc5cd873791dec51b7c56183dd23b4b71384d98",
  "shoulder": "a2d7e7191b721e0da936034b4bc5cd873791dec51b7c56183dd23b4b71384d98",
  "cold": "4a406678b9140c1037dde98ca00f312afe435c092ce38d9453dd637d9840d8d7",
  "compare": "626b459ce67b06650b597db2f6ddf8dcf33e15cb4cc3bccd776b9570499370ad"
 },
 "records": {
  "all": "baf3f14944575c5363ba4260fe902b60003e2dc6a7b0e163d1eb95df086eef52",
  "warm": "449ae1bfb2766f0cf0211eb822679fdfe26abccfc748e75091a31c94bcb556e6",
  "shoulder": "449ae1bfb2766f0cf0211eb822679fdfe26abccfc748e75091a31c94bcb556e6",
  "cold": "449ae1bfb2766f0cf0211eb822679fdfe26abccfc748e75091a31c94bcb556e6",
  "compare": "d514731e27e0772e7cb0f8e4c5c3e02669a856aebe4c6469f66e6b7ab0faa057"
 },
 "health": {
  "all": "d81b72303f0e1b4965108d3d5fe83d5c8d58cf5686b091ff4ca3ede79fdf133f",
  "warm": "759339f5e3197a587d2953695d5946982b67d71f3b84da8959eb3353dd819a8d",
  "shoulder": "759339f5e3197a587d2953695d5946982b67d71f3b84da8959eb3353dd819a8d",
  "cold": "759339f5e3197a587d2953695d5946982b67d71f3b84da8959eb3353dd819a8d",
  "compare": "ee93c4c5152ce41598dec7a5cf4d02b3c84d4d01449d60f5c92715fb2097d7d2"
 },
 "methods": {
  "all": "3d31e4ff853d030fecc8487546097f2f1abc2b5f088d9eaa6e699a3055502875",
  "warm": "66013e5737b0f12d2a2c7b04683b0dedc59f729a804d986d2a8a9de9e054296a",
  "shoulder": "66013e5737b0f12d2a2c7b04683b0dedc59f729a804d986d2a8a9de9e054296a",
  "cold": "66013e5737b0f12d2a2c7b04683b0dedc59f729a804d986d2a8a9de9e054296a",
  "compare": "025b11763cd7b4b14a1e2500794f98b4fb06c756160f32f5032fc7122c5cb155"
 }
};
const PIN_CONCL = {
 "all": "ad585bac9f2beea5af40335362bd9216f2b1ed297f466e5f292b3ffa60754316",
 "warm": "11f1779147da21ce077f02922f627a9aad3d3c925ed498bf8d45c078b1264245",
 "shoulder": "11f1779147da21ce077f02922f627a9aad3d3c925ed498bf8d45c078b1264245",
 "cold": "11f1779147da21ce077f02922f627a9aad3d3c925ed498bf8d45c078b1264245",
 "compare": "e2afcde3dac422fb4e096e95b4a636d5657439fd788766224a62c2525a575cc0"
};
const rd = (tab, m) => fs.readFileSync('tabtext/' + tab.replace(/ /g, '_') + '__' + m + '.txt', 'utf8');
for (const tab of Object.keys(PIN_OTHER)) for (const m of MODES) t('text guard (digit-masked, unchanged since M810): ' + tab + ' / ' + m, H(mask(rd(tab, m))) === PIN_OTHER[tab][m]);
if (typeof globalThis.MessageChannel === 'undefined') { globalThis.MessageChannel = class { constructor() { this.port1 = { onmessage: null, postMessage: d => setImmediate(() => this.port2.onmessage && this.port2.onmessage({ data: d })) }; this.port2 = { onmessage: null, postMessage: d => setImmediate(() => this.port1.onmessage && this.port1.onmessage({ data: d })) }; } }; }
const { JSDOM } = require('jsdom');
const HTML = fs.readFileSync(process.env.XT_HTML || 'xtrail_dashboard.html', 'utf8');
const sleep = ms => new Promise(r => setTimeout(r, ms));
const mk = url => new JSDOM(HTML, { url, runScripts: 'dangerously', pretendToBeVisual: true, beforeParse(w) { w.MessageChannel = globalThis.MessageChannel; w.console.error = () => {}; w.console.warn = () => {}; } });
const slug = s => s.replace(/\s+/g, '-');
const itemId = s => 'reg-item-' + String(s).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
(async () => {
  const dom = mk('http://localhost/xtrail_dashboard.html#conclusions'); await sleep(900);
  const d = dom.window.document, click = el => el.dispatchEvent(new dom.window.MouseEvent('click', { bubbles: true }));
  const nav = d.querySelector('nav.xt-nav');
  const groups = [...nav.querySelectorAll('.xt-nav-group')].map(g => [g.querySelector('.xt-nav-label').textContent, [...g.querySelectorAll('button[id^="tab-"]')].map(b => b.textContent.trim().toLowerCase())]);
  const want = [['Summary', ['overview', 'conclusions']], ['Battery & driving', ['charts', 'distribution', 'highway vs city', 'records']], ['Fuel', ['fuel']], ['Temperature', ['thermal']], ['Battery health', ['health']], ['Data & methods', ['methods']]];
  t('navigation: six groups, ten tabs, frozen order, no empty group', JSON.stringify(groups) === JSON.stringify(want));
  const links = [...d.querySelectorAll('[data-statement-link]')];
  t('23 statement links on 19 statements (M819: the spread and resistance statements carry one each)', links.length === 23 && new Set(links.map(b => b.parentElement)).size === 19);
  t('group-level evidence links unchanged (12)', d.querySelectorAll('[data-evidence-link]').length === 12 && d.querySelectorAll('[data-evidence-links]').length === 12);
  t('every statement link has the fixed visible word and the item title in aria-label and title', links.every(b => /^evidence( [12])?$/.test(b.textContent.trim()) && b.getAttribute('aria-label') === 'Evidence: ' + b.getAttribute('data-statement-link') && b.getAttribute('title') === b.getAttribute('data-statement-link')));
  const ids = [...d.querySelectorAll('[id^="reg-item-"]')].map(e => e.id);
  const groupIds = [...d.querySelectorAll('[data-register-group]')].map(g => g.id);
  t('register item ids are unique, at least 26 and distinct from group ids', new Set(ids).size === ids.length && ids.length >= 26 && !ids.some(i => groupIds.includes(i)));
  t('every statement link target exists as a register item (resolved by data-statement-link-id)', links.every(b => ids.includes(b.getAttribute('data-statement-link-id'))));
  t('string items resolve to the slug of their title; stable-rid items use the reg-item-rid- prefix (2), unique against slugs and group ids', links.filter(b => !/^reg-item-rid-/.test(b.getAttribute('data-statement-link-id'))).every(b => b.getAttribute('data-statement-link-id') === itemId(b.getAttribute('data-statement-link'))) && links.filter(b => /^reg-item-rid-/.test(b.getAttribute('data-statement-link-id'))).length === 2 && ids.filter(i => /^reg-item-rid-/.test(i)).length === 2);
  const det = d.querySelector('[data-register-details]'); t('the register is closed before a click', !!det && !det.open);
  click(links.find(b => b.getAttribute('data-statement-link').startsWith('The generator steps'))); await sleep(200);
  t('a statement link opens the register disclosure', det.open === true);
  const lab = links.map(b => b.textContent.trim()).join('').replace(/[0-9]/g, '#');
  for (const m of MODES) {
    const own = [...mask(rd('conclusions', m))];
    for (const ch of lab) { const i = own.indexOf(ch); if (i >= 0) own.splice(i, 1); }
    t('conclusions / ' + m + ': digit-masked text minus the link labels has the M810 characters', H(own.sort().join('')) === PIN_CONCL[m]);
  }
  for (const tb of ['overview', 'conclusions', 'charts', 'distribution', 'highway vs city', 'records', 'fuel', 'thermal', 'health', 'methods']) {
    const dm = mk('http://localhost/xtrail_dashboard.html#' + slug(tb)); await sleep(700);
    const cur = dm.window.document.querySelector('nav.xt-nav [aria-current="page"]'); t('#' + slug(tb) + ' opens ' + tb, !!cur && cur.textContent.trim().toLowerCase() === tb); dm.window.close();
  }
  const gl = [...nav.querySelectorAll('button')].find(b => /Methods & Glossary/.test(b.textContent)); click(gl); await sleep(250); t('the glossary opens', gl.getAttribute('aria-pressed') === 'true');
  console.log(f ? 'M811 EVIDENCE LINKS TEST FAILED' : 'M811 EVIDENCE LINKS TEST PASSED'); process.exit(f ? 1 : 0);
})();
