// M811 (analyses/M811_spec.md Rev 2): per-statement evidence links on the Conclusions tab, final navigation guard and digit-masked text guard.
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
  "all": "2cddc7b27321a2ca8352d7a0d80431e8592440d8d72496d436e958650907db19",
  "warm": "5e8269d78c64a52084b82c807920e41bc25e34e6c8030ae1f3f25a529f472de3",
  "shoulder": "e64181f5a06483ca727f1fa5d971f6d2c0be0bdeb73757a960d0075840962b02",
  "cold": "648fe36c1f92c0bdd0315e560b2442da3e7c683c29c6c97e7a2d653a4dadbf60",
  "compare": "5a3c16685736fb1f9a06f6045e6b247c2401f48cd79853f1a0bbb1c6cfdba886"
 },
 "charts": {
  "all": "dd0cdcb97597537c6393985f8c9519a1d5ddadc95e14f3dd17e0e569c44ac4cb",
  "warm": "8d764987d2ef57d677ad928426049e1464b72504e10d0d981d5683a62afc2ddb",
  "shoulder": "50dd0408db9714e2e641fc91916a70c9536e59d2347687573e25ba7fe9a0378b",
  "cold": "cc833a8c36e9129dd23e609bd6791e6dc88b14b8d2e65a4429790dee59b115b1",
  "compare": "8b968bc116862556001dad25cac900bef8ef94282b76ffbe47f5650973ee55a6"
 },
 "fuel": {
  "all": "bbc021aefebd9b77bee6782e550ea477bea178fcf24daa6b2b66257cf80ca790",
  "warm": "8f754118363aad7d2577cc2e80768663a6d660c5a514ef202737e330065ad60d",
  "shoulder": "fca6d0b41eabba56e71ad02684555b892cfb2c350fb7658756762c181f98028c",
  "cold": "09102ed3e9d0c4ac2e60358c657a4c507ba39fd49f327c7a383e1bdcf8ba779a",
  "compare": "a165b201d0e7d34e129fd5da735676cb4158b5c8c921527f1133c07c3ab95bce"
 },
 "distribution": {
  "all": "10d475d09d9cfc759d2dc5aa34886bff4e01052a51143857105b9050f14394d6",
  "warm": "4ad3c497230ee52a4e138411b8c0d4e5d407ebe46b09319a0bdbd8ab94c556e6",
  "shoulder": "f7c6380622b5eea839ed7d4b9fbd6c7d5a990b35a1f798ef70d3896ee0507a0e",
  "cold": "070623675581224b08b58672acd7055f82b376997a1c719e8bba7f5bad7437c7",
  "compare": "bd9a8477731fd3e6e0469876903db78f6e0de29ea5c978f20e238fc1dee04eee"
 },
 "highway vs city": {
  "all": "cb6938880d6f3e38fe44e87623299fb266e330caed031c9097090af8aa7c1742",
  "warm": "ff4a6106a710ac7198903753ae8cf86d5b0838b1cc4dec6f5f1e2ac9813e7083",
  "shoulder": "89c96f7a8549a1884fcdcfafd3af0e7b11dde62e4304a448844ceec1ba3e2b3d",
  "cold": "6eb318b719fcb99c39b5225ceef70717b541773fbd54a2b4437982cedab3aa73",
  "compare": "a552f5ca8a6d62d00164db21a6a9dc1319607c42d524ef3325e927f856860adb"
 },
 "thermal": {
  "all": "77bab25f241101b7075bcdf82af34fe1ec97552bc12ed2cc686e4a07c78b1f74",
  "warm": "8d24e3a093b38d9c56883c044515c02cf92435138834e89e8839cf20309bf3c4",
  "shoulder": "8d24e3a093b38d9c56883c044515c02cf92435138834e89e8839cf20309bf3c4",
  "cold": "e9b358f959825b3c864a9f538363b616ed23ed01071f854b0ffeeca00741262f",
  "compare": "8bb7ebbfb7a82bc1b52547cec45d76ffbcb7ce646e7f25eab9e07373fc5d6603"
 },
 "records": {
  "all": "fbbc53c6b0bbf3cc80666c185631386ce9d2bf22980dde0c08b7d07553042f75",
  "warm": "6cc362ef2afe78b05e0fc01239d84b5deb9272bacd24d8a97e33f02105545ca3",
  "shoulder": "6cc362ef2afe78b05e0fc01239d84b5deb9272bacd24d8a97e33f02105545ca3",
  "cold": "6cc362ef2afe78b05e0fc01239d84b5deb9272bacd24d8a97e33f02105545ca3",
  "compare": "7b8508a71e54a86b27175aea25a49ba776f38edb8b71338b4b01b0677abeecd5"
 },
 "health": {
  "all": "56e84a05667b0120db166035ed8498b520fb182549874047fe20ebf3c55dfc70",
  "warm": "be6df4fcc70b32f881b0ccadd09dde772d617e01d8379cb907e219ed08374c43",
  "shoulder": "be6df4fcc70b32f881b0ccadd09dde772d617e01d8379cb907e219ed08374c43",
  "cold": "be6df4fcc70b32f881b0ccadd09dde772d617e01d8379cb907e219ed08374c43",
  "compare": "dd50ad855ae0440566756c2ffdbc21e9f09e63f46f27964ba629b65649719afc"
 },
 "methods": {
  "all": "d3469a54f74ade3ba05ae3043165f5c1a0bde060b4126befd0ba6135cd9b1f3a",
  "warm": "acbbcefadf61141e0283b3c880a22c70b0df62ae94631834fe5fa05d4c5ccdcc",
  "shoulder": "acbbcefadf61141e0283b3c880a22c70b0df62ae94631834fe5fa05d4c5ccdcc",
  "cold": "acbbcefadf61141e0283b3c880a22c70b0df62ae94631834fe5fa05d4c5ccdcc",
  "compare": "e105b098c4762d8300586a04e5b3fc2dc3df6d2fec4c9b24521088d913dae7c7"
 }
};
const PIN_CONCL = {
 "all": "bc1e826312e7a6b4576b6ad30cfd6bfda28be4f1cc1b372b0acd82e5e8bd320e",
 "warm": "8aa64827fd857b4b4f5b2da5258be7355e6e47aee8b36a0c198825d6d5771167",
 "shoulder": "8aa64827fd857b4b4f5b2da5258be7355e6e47aee8b36a0c198825d6d5771167",
 "cold": "8aa64827fd857b4b4f5b2da5258be7355e6e47aee8b36a0c198825d6d5771167",
 "compare": "e7f9a7d398c641d8ec129158b533ca783d8750c584f34645d1dce98a914e3e20"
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
