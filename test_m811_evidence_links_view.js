// M811 (analyses/M811_spec.md Rev 2): per-statement evidence links on the Conclusions tab, final navigation guard and digit-masked text guard.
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
  "all": "dcd2362b461827d0be19fc85ec0c942d19f54a13981d7a77614ad1f72a65cda7",
  "warm": "2a1f850fcdfe5bec605339b16d8428cdbe469f8f9cce6fd0b7b16c5377b5e057",
  "shoulder": "8115ff338db9ba89261c7df681a9a8a8fbfbe4ad22c5a26fd4ff29c81a7f4c4a",
  "cold": "88acfc26da659779f0cc0b91f173ce15987ce99965a131ef3a92bfbf064c5064",
  "compare": "7e1aae75e60dd3bce57ac200a6dcf0c4ddae28d025509c0391abfa7cb2e2094b"
 },
 "charts": {
  "all": "402ea53f8df8c7f00b3ddd1e95b6ff725ad8ca7dcb7c1f3f844bf665b68ead74",
  "warm": "abd1d23b0137976c835a512102434aa9547acd9083b488ba986af9d13d159d55",
  "shoulder": "06b48023a74248c00ab34ad8ce8869ae59ac2172a24b3e6c43212bddaf9aef91",
  "cold": "af971b945f7f5e2abd05b484959bea2e5483b6eff0900931fa9ff59668837e53",
  "compare": "46708c7fcf289d84b911c12ffd11eac38c4744f20589b522119c288759ff9cb5"
 },
 "fuel": {
  "all": "1fb7dd6091c1c317ba8935d7324af176008039a72084bb8e75bef9b0a32518e7",
  "warm": "191429c384df31c8b8df7c24008f0cdf6c0c234d505a3775d9ac1e16b5a3639b",
  "shoulder": "c2b66de5bdbbb19c7a93a5f64c072b26d2dff1421cde504ef48b97d62436c962",
  "cold": "a7c7a39f1a20f05c496485281bc636061d944fcc23fa22b8ee3ae2b30749691b",
  "compare": "f907efae6fa86633ae3cb31cd0d19d0114e88d59101136a5e03c96f51950c7b0"
 },
 "distribution": {
  "all": "71a7885a0b3ba5ccf1fbccc21f2dcf04869f5edbbd77d9690b44bc1c678b3bb6",
  "warm": "1951b1d3600eeb66d24ae4799949ff44118f041820cf2f482390993a3f51078d",
  "shoulder": "91715abc841d569fe43e7a850d91a1ec22d1aadb3eab3e35872581cc416ba040",
  "cold": "e42f9beec3d97590f4eeaa53b46a8fa0de49c0d213035cc55163be6df6e6cd9a",
  "compare": "647f3afa7e125ce8196c2255e9e27594fa0f867fd3f2f197ccd825032a4cf174"
 },
 "highway vs city": {
  "all": "cf137bb9c097171a7298ba93b3ad3f1719b23abedbdb03087d23bc81dc7b520b",
  "warm": "b1af887251e98d8f99260a5e2177442757fa91dbad4ad00fcce4678e0eae552c",
  "shoulder": "c39430081f0b3ddb8fde702194c131c31d112b6d2fd9e8dfb8fb86264b770b27",
  "cold": "ec1024a3901d5de1780c81bd2eddfac3e3307fd550219126f8096c49c89f75f3",
  "compare": "3dadbd5db71e86a40aa1b0044257a7480be02aa8315a5e2f6858ba8c1c6e5b19"
 },
 "thermal": {
  "all": "c3b4d8d272e31d40a7eee5a45871fbcc65a44262d2cdbca4c523053af5ce3d87",
  "warm": "bf52a62edd09825a837777842fee91e54eaa973c5db1ff89016ad5e21f2f7bb9",
  "shoulder": "bf52a62edd09825a837777842fee91e54eaa973c5db1ff89016ad5e21f2f7bb9",
  "cold": "7be1bb3f91f15228c1354d7bf3a99c6b4c8c63f3170bac43720b52497e4ee765",
  "compare": "8bb7ebbfb7a82bc1b52547cec45d76ffbcb7ce646e7f25eab9e07373fc5d6603"
 },
 "records": {
  "all": "b3c61b3f985939c962173eeb9623792a329961cb32a73662dd9408a3ee0d6161",
  "warm": "07d551e20df861f86d029754df04c5d3da77ce5f961637ca2bf1c64a9eadb197",
  "shoulder": "07d551e20df861f86d029754df04c5d3da77ce5f961637ca2bf1c64a9eadb197",
  "cold": "07d551e20df861f86d029754df04c5d3da77ce5f961637ca2bf1c64a9eadb197",
  "compare": "ea756dde6326686740e05868216bc2ea29b93def06fc20e7d6af21fa345827f9"
 },
 "health": {
  "all": "a09b0e7a8357242b4da0c868ffb66ec5773f91a9183e8d265d4973c3c689e3b8",
  "warm": "423aa8682f6724bede452f633d9fb87effd65f9ae3a098d66abe79a3943f8aac",
  "shoulder": "423aa8682f6724bede452f633d9fb87effd65f9ae3a098d66abe79a3943f8aac",
  "cold": "423aa8682f6724bede452f633d9fb87effd65f9ae3a098d66abe79a3943f8aac",
  "compare": "339eb4b4d99c9ba313fd33a59a38aead30f01aca0ba08376035c937d0dd9fe7f"
 },
 "methods": {
  "all": "9522de3d75a1f742378069efb598b371b20535e43e0c76f36067e58e7ca8f795",
  "warm": "708f9f0e274bfc1650bc2aad2b4b763e3b00c66878c21d55205fc332ce6496d4",
  "shoulder": "708f9f0e274bfc1650bc2aad2b4b763e3b00c66878c21d55205fc332ce6496d4",
  "cold": "708f9f0e274bfc1650bc2aad2b4b763e3b00c66878c21d55205fc332ce6496d4",
  "compare": "33b0dbee6561aaf0652fa2813e1bfcaa33febd7c4c3e1a72c01998c9e9485f4f"
 }
};
const PIN_CONCL = {
 "all": "1acaa9952eb4a8c5b1097a5b5153b2e71465763ce22674fcad6021ef09c2b507",
 "warm": "861939b993f1d0555ab9553c3da2ecf6b2fa62605c040d503d4df3a207c03411",
 "shoulder": "861939b993f1d0555ab9553c3da2ecf6b2fa62605c040d503d4df3a207c03411",
 "cold": "861939b993f1d0555ab9553c3da2ecf6b2fa62605c040d503d4df3a207c03411",
 "compare": "ba0d7d4b9ae973da884ef0571da763b0b06e35683ef252b579faf184531dd743"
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
