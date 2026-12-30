// M991: second pass after the 18-item batch (labels, decimals, flow diagram, legends).
// M991: pins re-pinned (torque chart title split, ambient legend, illustration and class colours, power-demand combined view); old pins reproduced from the origin/main build.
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
  "all": "02fd1b0a56a8fb83a9efdc630002939bc3dc0f1e4a14e034fbd791f21dfc1e17",
  "warm": "124330435f0389846f2600aa6d0d8ec341bac8e69a4b9c7aae1142f0cd6c438c",
  "shoulder": "530e425ad6553ea6b42e18b87e5d078752e57e8fae9a1463108a178518f15373",
  "cold": "09ec8f85e00888343eaa85663d58aa0214607b4ba35ee9f37c30ed2a987a2a82",
  "compare": "12ec37a1cd04a332542c510ac4e94bae7fb17006136e93f64c75100c2a3974ae"
 },
 "charts": {
  "all": "7aaa974ce3e9ed4e5ea7904ef85c09b71c810a74b5b37961e7e3a09b99d9da8c",
  "warm": "ec9a36da50dc10ec8948cbe4fc37a61e4d1435f83cf707dd89d71eb30261d3d3",
  "shoulder": "1c22810b8d286e5871fd3c9c2d6e8817010ce1f75151da988a1b9de1f8ded25b",
  "cold": "cb22f7cb4f7e0c5a3aec3b6bb6890ea77095ba6a150e530502c45ce23796371e",
  "compare": "9d182c52761e5466af6bdf33ed41fafcd484176b18922b73d2c010422e691b9f"
 },
 "fuel": {
  "all": "2532e585cecb25308a3273ef882d2486b63079b557a3bb3b3728705b5f6c0aa2",
  "warm": "58dfa8e87ec50dc59b15bae62445b1e97f95bf1ccc7080b1eec5b0670501ed33",
  "shoulder": "6d614184d63ec00316e796347c96c4861c8fc8677e7ea842421ca1072e1435f5",
  "cold": "a8d57320715e53a3faab5d30891ab626050ec9e16f61f0c03bd1b107c6979142",
  "compare": "902c3e306ebb2c470b6a9feb866dc453b4c666fe4a4a598100c72377d3474c31"
 },
 "distribution": {
  "all": "55f8ef09928dd9d9f33833cc50ad8344da19de085bd97728748d938ee0daff8d",
  "warm": "9a1b7802cdba9f907e5201fa723971347b70a7208294bcf9581f4f6b751dbbb8",
  "shoulder": "d9064e7dbd7ffce7212f881a51f8f19c864fef829229c7a0e5c20ee9ba3e2c3f",
  "cold": "033b39e3e809d5cbdca8e68f645258eb97053c8b3d75ec696fc9e8eba845b12c",
  "compare": "477859df3fd0f5caab3803dcee2095b53d8489a77a162279a47adcda7efce5b7"
 },
 "highway vs city": {
  "all": "475ccb748e08e34c89b48b11c33db834bccd4a40e6452ad30b5064c58d17f008",
  "warm": "2c6f5235d3c621104867e7ba3cc9d4e5b2d8b0c96cae16a8fef8c8d7b1ddbb6b",
  "shoulder": "a8ee7c393532a4d5e86b97ddd0255d4032e63c55ac289a2c09fe7d40cb1dcece",
  "cold": "efe8ae0d60216923f5cf59c23d5e0fd4cc1456449c81ab67d5c2148d91e90747",
  "compare": "5f21fa244f27412a722fe76eb0c59dcf2c8561b04b04dd2805cf291ea3c22291"
 },
 "thermal": {
  "all": "e15e0bb873bac8c87402c7e121319b5c31363ce8e689c313fc8892c0ddee66c4",
  "warm": "da554feedcf8030e5905e775bd4fc0f5f901a802d22e0964222fdd8a263f2e2a",
  "shoulder": "da554feedcf8030e5905e775bd4fc0f5f901a802d22e0964222fdd8a263f2e2a",
  "cold": "950bd2e510f21cd02c2d49e8f09a4088ca88965af25e6e3c35f32a9c6acf7126",
  "compare": "1fad9ac2089832d6edc5a02b6a06e114b2410f43bfd8bc4a8e0495c1f7f16d21"
 },
 "records": {
  "all": "85184ee1c4fe2b550636f3d867b5bddef35a5d57bf200239d050a1c3a7304f16",
  "warm": "c19d4171c428cd2b4a5f2787bdc64557d4f7dd1b9607492107ca565a3e6dd0bc",
  "shoulder": "c19d4171c428cd2b4a5f2787bdc64557d4f7dd1b9607492107ca565a3e6dd0bc",
  "cold": "c19d4171c428cd2b4a5f2787bdc64557d4f7dd1b9607492107ca565a3e6dd0bc",
  "compare": "cb3922eb67a7afbecff0ced965b33211df8e7dca55f5934d28bdd3e77d1ed5b7"
 },
 "health": {
  "all": "6199a10965cbda9e5117e15077372cb1812ebd076b9e1033d09a93b6ea5118c6",
  "warm": "1b6f4f4c7c9383f6d4d815698644d56a31f9916d46171bdbcee66483149e92b3",
  "shoulder": "1b6f4f4c7c9383f6d4d815698644d56a31f9916d46171bdbcee66483149e92b3",
  "cold": "1b6f4f4c7c9383f6d4d815698644d56a31f9916d46171bdbcee66483149e92b3",
  "compare": "497aa69f92250d34bf3955a99763761e50ae049cb4f48f40d0dc2ad1421864d3"
 },
 "methods": {
  "all": "375abb6058b2e4f37122682987ed9e36239351af8f07247aa65f796db1d13235",
  "warm": "52208c8306df23cf3077c00259a1d0220374275733073c993f6cbaea97431634",
  "shoulder": "52208c8306df23cf3077c00259a1d0220374275733073c993f6cbaea97431634",
  "cold": "52208c8306df23cf3077c00259a1d0220374275733073c993f6cbaea97431634",
  "compare": "cd3c4aa13b3a2f6e93c1f0665b5d71a794c4ae70751fc54660d0d1d0b1017598"
 }
};
const PIN_CONCL = {
 "all": "6d901c9760ef7f4d47de1f227b76349ca53cf62198a5e2d4e2908b5e7f53672d",
 "warm": "9ce53908bf22f2abf3c1fc8093b7e0cb7b6ee31e70ee0e04dfe3da3660c510bd",
 "shoulder": "9ce53908bf22f2abf3c1fc8093b7e0cb7b6ee31e70ee0e04dfe3da3660c510bd",
 "cold": "9ce53908bf22f2abf3c1fc8093b7e0cb7b6ee31e70ee0e04dfe3da3660c510bd",
 "compare": "df2057838e6b8762d56540a26be12bca5294fe91fe292b44f10bc8d7792be95a"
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
