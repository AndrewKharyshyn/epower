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
const PIN_OTHER = {
 "overview": {
  "all": "6a68082c4bf54b2ac3f5184ec5fe7afd0fd3a308fabb71afefcb49acb9eb2791",
  "warm": "469e9dfc61d7904b58b1ae97ad54edc5a27e1e9c1b5a8cd0466bab038c6a8802",
  "shoulder": "01cd5899c172b79d9eb8d9a8a88f63fa97df7815e1f113e1b446ae6bdf7d98ba",
  "cold": "a404f42613e87db0a69a3ca884d96275ccca6668465fe0c9516fcafcae92b25f",
  "compare": "b342d5cf4a78f8b166510230a64237bf5c8677cf29a04b798395449d2d5513a7"
 },
 "charts": {
  "all": "07525ce68ebc96b566bf74c0193216c17f81e615d3e8b50f080de2dcba42b1e0",
  "warm": "34ae85b144a18d8e5c867cdce490202795daccccdcaa72a348a01406d3d86bba",
  "shoulder": "e72f9c4be875e562059311c78be7815e2a134e5da928e78c511379cd95cf9ed1",
  "cold": "8e9bd6550cdcef095e0b996521026ca3e4aa29b5b7d848e99339fd94d6ef3f36",
  "compare": "6fa214f2a514a9754d893a80d7f0047311357df2057244b5994e17bdda34bb11"
 },
 "fuel": {
  "all": "2d166847f92c9c3ee3ef535629ece1daa087344e687d9a45aadd345ffb234033",
  "warm": "6553e18bfd93064cf7e29e15cd75e98bede6fb440cd02af6e7e3c57db5e21ae1",
  "shoulder": "dce97ad76193487d4456ddb068dbad4a79e132f98a3597272c3032d2d42dba76",
  "cold": "6c4b04ffd5fc99fed3c23bb74a99a97bb8c00a34683f5479bb4ba648836ea57e",
  "compare": "a7f0504648fbd0beb830e6a27fc53a02f03f61c44b8480bee6c345c83fa54ff2"
 },
 "distribution": {
  "all": "136a89facae45e879b2d7ed54aac4fce60bdefea543a84abe34b4f1c189b79f3",
  "warm": "4748da2a70422a9cba8fba3494aaaed0ca7c4a04ae1472547b3ea98469471f8d",
  "shoulder": "385de343dd0a9e3c17e3cd6fa70ea1cc8f1e0b216bcfd634b71299ca9f7cc831",
  "cold": "3b6369cc0e5d1133729fe79a89fb3f7c1985aaa0784d551114a879d023525896",
  "compare": "ab27c67082705c24eea3534c173f8250ef743c0679af4f78fa83874ff8109789"
 },
 "highway vs city": {
  "all": "047a1bd4c9a5705b1590d915a45c8870113e088a207a7b41a61adbed3d1b8074",
  "warm": "7a2a664080b3d0d0497c15a20bba1c4ebdc9567fe386280259ec9f1f9d309190",
  "shoulder": "5cd9f3aec9934415cbe7b2fb6d7046f4a93a64efb20ade2428679062d277bf8a",
  "cold": "6ddff11631c5b0526ffa26c01af8d3608113fced3fb3a4bd0aa01829230ca2bd",
  "compare": "5c61a51f50a628dda14693177893d52a042ca3f2bc883ded69a1449453895050"
 },
 "thermal": {
  "all": "2ae71dfd213e80fc76b6e79762dc7454be4798e33610e3031a4d8246815f8a30",
  "warm": "d2b64d974ec32f7201bce3efbce76f5f56b3e97bd9502be08f7866c0c20d7764",
  "shoulder": "d2b64d974ec32f7201bce3efbce76f5f56b3e97bd9502be08f7866c0c20d7764",
  "cold": "c00a1a9f6633dd03b6ff2727499a41a3484e7d523306a6405495a61a7b9f3183",
  "compare": "a8d95891eb54e35dfb55d7e29b8933f49beab25e879fd7e8be67e26887871f64"
 },
 "records": {
  "all": "103f41b1a0b26d01de6151e3000c4d6942bcfe73f449b2764a59cf6c42f7e3eb",
  "warm": "51fc5e4417cf0bc865b5f98259a4af9026104dc95381460a22aebe681533b8dc",
  "shoulder": "51fc5e4417cf0bc865b5f98259a4af9026104dc95381460a22aebe681533b8dc",
  "cold": "51fc5e4417cf0bc865b5f98259a4af9026104dc95381460a22aebe681533b8dc",
  "compare": "3a6d2e638af1609a73bbd3af08a74838403e40504a371227d4c6424ca5ac622c"
 },
 "health": {
  "all": "78b2408e79935a61ba4aed2f5fbf359bf4a1446710d43ce09c2e2faa0484fd1c",
  "warm": "0e7c9a65b6d146e09d955590aba7348ca78ac42d7905d7c5a4f28e981cd488fd",
  "shoulder": "0e7c9a65b6d146e09d955590aba7348ca78ac42d7905d7c5a4f28e981cd488fd",
  "cold": "0e7c9a65b6d146e09d955590aba7348ca78ac42d7905d7c5a4f28e981cd488fd",
  "compare": "ddd1343229f8603fcaf0f20818d7b45f569b099c4e4ac32a6573640c33a502ed"
 },
 "methods": {
  "all": "7c00c28ade7800f836101631fb27e80af512e9fd98f930aadfa549018cd5e7d3",
  "warm": "9fe5753cbb6a18c5ba854c5dfb7dffac8d5731f8b8bcef3ea57afaac67041307",
  "shoulder": "9fe5753cbb6a18c5ba854c5dfb7dffac8d5731f8b8bcef3ea57afaac67041307",
  "cold": "9fe5753cbb6a18c5ba854c5dfb7dffac8d5731f8b8bcef3ea57afaac67041307",
  "compare": "ce0cee3f7902a30acbe74fb52a2b56bd54e10ca2763b374d55ac7fbc44a179c3"
 }
};
const PIN_CONCL = {
 "all": "3e4cd524c44b311f158b3300c3cb6ba20635da685999e95166b53725484c516c",
 "warm": "07a613d0e77e1b485143bcd7cc769e10de401971866fe7855e2a3dd93c23703a",
 "shoulder": "07a613d0e77e1b485143bcd7cc769e10de401971866fe7855e2a3dd93c23703a",
 "cold": "07a613d0e77e1b485143bcd7cc769e10de401971866fe7855e2a3dd93c23703a",
 "compare": "96ce01071b709f30c12b60f74a23526d1a91ba01424b6546a9223c5e04a61a17"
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
