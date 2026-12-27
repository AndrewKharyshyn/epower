// M811 (analyses/M811_spec.md Rev 2): per-statement evidence links on the Conclusions tab, final navigation guard and digit-masked text guard.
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
  "all": "198b5c7839a792008629bf86deb89b34b3aa9a2c2012d0d33621ff627a6ec5ad",
  "warm": "9fed6f6cee88155a7b4277b2ba113bcec0f7457252d224b8cca7819722c66fb3",
  "shoulder": "8a8288846c017b42d4b5140a70d2d474e650ca291a7bbbfd1c8d40639148e2b5",
  "cold": "0bec8c1de2161bdf48a2d74be1de33329367eb7fafa2ab505572110d9837d59b",
  "compare": "4a337f3d350caae0c836af73fd2333599a3df1116ac97a9095bb6f6c57207c69"
 },
 "charts": {
  "all": "6604941a98ca1e7dd532e2323c44f14bf4e10e471e1fd03d2a1ebcf8ffa9a537",
  "warm": "35b46b27a89342fc6144365bd637346bb8dd895d64f81c6c95dd36283ec19d9c",
  "shoulder": "d86c654afb9a5b8a92fab3fe6dd5e012e6926238e10674fa11efa89152ca8753",
  "cold": "bf581bfe4cd06f7de81602bd1ca93995e6f0b275929a87d4d30c10a5ac73f98a",
  "compare": "f9cecdc69e1e055c5ff7083f1fd54269912afc9fd00d428175aa38f9901de4b1"
 },
 "fuel": {
  "all": "8de808f0fe244b43468ebdab4d46cd7de7b5dce05aaf714533a963053393e412",
  "warm": "354a9797242c6faedeea875156717cc3ca333cb0295942392bff60c179015d31",
  "shoulder": "7a8e64f3210f1153dca3e087a8215b6a033711bb4b7d3a7a513cbcfffa05b342",
  "cold": "5e0fbb2c0509e4ddcd2a3597acd49f478d47c11554a30a0e7e15d916dc6d6b32",
  "compare": "e92ad30ce8f8b1dfbfbf006c7b705269f48d93cd8bea040117df4bc7015dac99"
 },
 "distribution": {
  "all": "10d475d09d9cfc759d2dc5aa34886bff4e01052a51143857105b9050f14394d6",
  "warm": "4ad3c497230ee52a4e138411b8c0d4e5d407ebe46b09319a0bdbd8ab94c556e6",
  "shoulder": "f7c6380622b5eea839ed7d4b9fbd6c7d5a990b35a1f798ef70d3896ee0507a0e",
  "cold": "070623675581224b08b58672acd7055f82b376997a1c719e8bba7f5bad7437c7",
  "compare": "bd9a8477731fd3e6e0469876903db78f6e0de29ea5c978f20e238fc1dee04eee"
 },
 "highway vs city": {
  "all": "8b5a4227bdd4f29efa4cf89fa95e2227dd23aeaea10c4a477787dc1d01e13b9d",
  "warm": "1ca17410a99339cf78e5779888f015a3daa7e490ea53c08aff9d21126ebddd1c",
  "shoulder": "d8514a25073eea14051b78e31bdc6361d327fd27dde1b6b1bc92e0eb268a2a32",
  "cold": "7af110dd8de92c2ef92b08867000475aff1ccd3236bf95cec26d19e598da2d51",
  "compare": "abf4a98e48544421d95b52ef6ef9c8471640c75ff7f67dbb8c3156679dadc0e7"
 },
 "thermal": {
  "all": "6b85bea0385ff5939564c9642b4ec785d358fe1a71838364ee398f4a481b2087",
  "warm": "5946e0169dda56a0d89ab1ea833358737ac5041f298056d136375623a5cdd7fb",
  "shoulder": "5946e0169dda56a0d89ab1ea833358737ac5041f298056d136375623a5cdd7fb",
  "cold": "e734d6ac0773d3fbcf187ddf4dcedb887a1fa8af691db692ead4ddf69a179f09",
  "compare": "3488115762cee5194628eb9842aa89107d7dcce49dbf4bafb48c2eb4d2951013"
 },
 "records": {
  "all": "30c7096ee32751c983a4e58a88ba2f24f195664fcb8b6189e405f7c4782df94b",
  "warm": "1e0ce0eb9f64bdb73cef3ad6ed6316c3a12ef5e9298a909aca772fcc12fd54c5",
  "shoulder": "1e0ce0eb9f64bdb73cef3ad6ed6316c3a12ef5e9298a909aca772fcc12fd54c5",
  "cold": "1e0ce0eb9f64bdb73cef3ad6ed6316c3a12ef5e9298a909aca772fcc12fd54c5",
  "compare": "32e6c5ba916a784277443bf67bc0d2a6fce0f69cea158a1395e6224622e1d25e"
 },
 "health": {
  "all": "6c787fc3383f9dd8d662289481bd81c7e6280b0e0a30f5c3eafbb6ee4fad9138",
  "warm": "9390258f593497ede1cd6bf38809b21a35c9b7e14309e56227d2f61926001659",
  "shoulder": "9390258f593497ede1cd6bf38809b21a35c9b7e14309e56227d2f61926001659",
  "cold": "9390258f593497ede1cd6bf38809b21a35c9b7e14309e56227d2f61926001659",
  "compare": "abd39cfa1a5ad6baa9ef7d63c113d5dbcee63c97caf4cf14c587f37d3cf9d6c6"
 },
 "methods": {
  "all": "7ea1009d6fe567716c45de9e087dcaa0b48f9cb8533ac66a59ec281e4da905aa",
  "warm": "723d39c514d7bf27bad7b8f1676be03df1906ccf7f4cb87f17e09ead80cef602",
  "shoulder": "723d39c514d7bf27bad7b8f1676be03df1906ccf7f4cb87f17e09ead80cef602",
  "cold": "723d39c514d7bf27bad7b8f1676be03df1906ccf7f4cb87f17e09ead80cef602",
  "compare": "2fe3ffbdfa64286b791e4cc185e0c2b011cc93fd85b093bfe0180611ed4df7c7"
 }
};
const PIN_CONCL = {
 "all": "d5a28b44eb369c0cf91d2873f4f6ffc2719080b083d3122902dd64ece774e9fa",
 "warm": "f4634545e415052bdacc8d9e860c41e97b25fe404f195a494d5c183ab26eccff",
 "shoulder": "f4634545e415052bdacc8d9e860c41e97b25fe404f195a494d5c183ab26eccff",
 "cold": "f4634545e415052bdacc8d9e860c41e97b25fe404f195a494d5c183ab26eccff",
 "compare": "1f7d0db805721f1f7d5839c6462418c9332e17b6f8b27c8ef500df75a163b8a6"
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
