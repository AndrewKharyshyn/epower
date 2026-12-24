// M811 (analyses/M811_spec.md Rev 2): per-statement evidence links on the Conclusions tab, final navigation guard and digit-masked text guard.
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
  "all": "01b2548c2f0bf8ba31a856cf566d506029965bbcf529c8f3cf30d08c8109ddcc",
  "warm": "e6dd36b50ec5163a9be9884cc0baaaceaca79f5ef7c35b7b790bc08b62ae49e6",
  "shoulder": "5555f5a084c1e4209ada22613ca3574aa5521a039f6b1c0a8bde44b9e62a6293",
  "cold": "50515f5334035c5bd3bd02822c6f60a5b6590cc86558301e36093a4ecf2c1db2",
  "compare": "26c43281fcbb30aba2f85c250b711f762eaa52a27f5ff892062a87a1a315a557"
 },
 "charts": {
  "all": "0755535ee53e906438383e08ae6abfbc789e46742dfc57d03c1cf5e3f2b25a80",
  "warm": "e3d550f13b016364c25cc6abf4bf9901d01ce93da13621f92a30a65da8d8ab89",
  "shoulder": "c2864a96148af155f01572cc9e78e068de2d48920cdd0c2e10bcd126f83bff6f",
  "cold": "2886d30a45d2a52e2d9f3e1b9e704ad2654d6b1c74ad0ca2fe3cb46182619814",
  "compare": "53d1011e34413835a2ee555edcb789d7f18c99cd08f7cf3ef479bc44f94781ab"
 },
 "fuel": {
  "all": "53ada6eba898f41cb559ab0d04acdffb1d9b893efe227a0b2756908aa19ea0f7",
  "warm": "e1d6fe86470c6c862bdc6136f8eaf0b07262f9f13026da6061c22bdaa3bf6fd3",
  "shoulder": "c6027b8584ae6e81ec6585bdae30aed53014b52008413a384cb859667e4f4b15",
  "cold": "543d56f2f989954bded05a90cf2d02ef72953114b60d4efb7abe96567a23feb2",
  "compare": "a165b201d0e7d34e129fd5da735676cb4158b5c8c921527f1133c07c3ab95bce"
 },
 "distribution": {
  "all": "5e9d6219588f3c8e7dcfc9d67be9b6b1ba03dbac3b4d640bc2d0aab92b941c01",
  "warm": "6c649900aae3b433790f5b1a7db9ea205fb91fcf4126ef16faa60bf07c75c5c9",
  "shoulder": "e5bf2e40f52483fc6b1460e0ab6390072db4c0b93ee34a67ee976346b89f0975",
  "cold": "f2270b5a01ed189dab6379241740cce0ac67f800570b6201a07df117cc9545e6",
  "compare": "9f4d3e2288a63067d472d053a0bcc815a5bc129cb88429323acb5233a4ab599c"
 },
 "highway vs city": {
  "all": "cf137bb9c097171a7298ba93b3ad3f1719b23abedbdb03087d23bc81dc7b520b",
  "warm": "b1af887251e98d8f99260a5e2177442757fa91dbad4ad00fcce4678e0eae552c",
  "shoulder": "c39430081f0b3ddb8fde702194c131c31d112b6d2fd9e8dfb8fb86264b770b27",
  "cold": "ec1024a3901d5de1780c81bd2eddfac3e3307fd550219126f8096c49c89f75f3",
  "compare": "3dadbd5db71e86a40aa1b0044257a7480be02aa8315a5e2f6858ba8c1c6e5b19"
 },
 "thermal": {
  "all": "77bab25f241101b7075bcdf82af34fe1ec97552bc12ed2cc686e4a07c78b1f74",
  "warm": "8d24e3a093b38d9c56883c044515c02cf92435138834e89e8839cf20309bf3c4",
  "shoulder": "8d24e3a093b38d9c56883c044515c02cf92435138834e89e8839cf20309bf3c4",
  "cold": "e9b358f959825b3c864a9f538363b616ed23ed01071f854b0ffeeca00741262f",
  "compare": "8bb7ebbfb7a82bc1b52547cec45d76ffbcb7ce646e7f25eab9e07373fc5d6603"
 },
 "records": {
  "all": "9361f2c5b6b1bb8b82811ceb11c7888359dcc0f6fefae3b199afc5cbacd6a280",
  "warm": "bb38d1ae8961fff5047c6bac7fd001bdcc7b876134073fa1ced400b271e1d924",
  "shoulder": "bb38d1ae8961fff5047c6bac7fd001bdcc7b876134073fa1ced400b271e1d924",
  "cold": "bb38d1ae8961fff5047c6bac7fd001bdcc7b876134073fa1ced400b271e1d924",
  "compare": "ce965ca531c06c040a0ed8caed77638250b1d88109dab800dcb1b9ab065d1076"
 },
 "health": {
  "all": "fc2546117c4641a82bb63bd29ac61dda7455e49af08a04bf69023d450ca04a65",
  "warm": "c0a211c18c7734be3423c936bbece5d4bbd12107f8de13dde61f1fdcd4a4201f",
  "shoulder": "c0a211c18c7734be3423c936bbece5d4bbd12107f8de13dde61f1fdcd4a4201f",
  "cold": "c0a211c18c7734be3423c936bbece5d4bbd12107f8de13dde61f1fdcd4a4201f",
  "compare": "35489306b7e2ac255a1f1b0efdae937f060cf148f4f475275cabacd84e02d99f"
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
 "all": "7eb3226c6e15d8164e8da22d4353335915989562785e11f8709e4aaa7ad2c5d9",
 "warm": "9e29d4ab5c57ae111648d9bee59d53df147d851776bf37592bb4ff3f4749d4cd",
 "shoulder": "9e29d4ab5c57ae111648d9bee59d53df147d851776bf37592bb4ff3f4749d4cd",
 "cold": "9e29d4ab5c57ae111648d9bee59d53df147d851776bf37592bb4ff3f4749d4cd",
 "compare": "547f5fc0074977aa6acc6a21c6a54a23ea0b4df84bc68296ac8fae6f936ef584"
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
