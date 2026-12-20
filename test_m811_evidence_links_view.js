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
  "all": "f5599ebc4d852db5561d281f11a81f10d10a70878bae4db41a1ad59d669daa5d",
  "warm": "4b357f718b267adc28d96db096787e9a526fd4acdd6e938b7d47d7617b3c3015",
  "shoulder": "8a15a329dbbb6c9129b78f07291763e36e0a0a5742c732725850e5b05c9f24f9",
  "cold": "e2ba4c4055739463ea9d77c58c5e4abb1b95397a3262d29c9f3b4cf3be887215",
  "compare": "39c57dfe3ef211086419ebee700241dc3890d5de004414f9ca7ff9a910607ae1"
 },
 "charts": {
  "all": "c6c01d4b2d5823eeb99836edf92291cc3319299e37e117cbb204d64a874611e8",
  "warm": "477ee36e327f14fa6e7d46df9c8a0720099e0cacbb49c5964651cc336c2f613c",
  "shoulder": "fa67d4a4f588d0625c3f37ddf5f0b18ae90d13617676aacdbe7feedc333c2022",
  "cold": "ac471fad4136d09648467391d6a854e3a875ec42b4f8b7f8767606a79d5f8f1e",
  "compare": "286fd6030b738bc26d2da53ef37be6b58d314d7e18e7d82905241d998f0550bb"
 },
 "fuel": {
  "all": "b47a1c682029aceb715b9985f0fd4cbc3affc2a7e8b6a45e2c0a8a4b3f4a8845",
  "warm": "0d1118e382de6ca6360807d578466720f6499058ef46d431c982f0ca1c764c2c",
  "shoulder": "e5248e76699c5934b8ed25c57bf617b833ed03b3136f69c9bfe401992481963f",
  "cold": "a4f157352b8d61319dfd81e07e872ee68876b1bb861c382dd4a86fcfa2b14a78",
  "compare": "c647af0eb233538bf6772a50482f727a031de4735a38a94333fe891f0f680177"
 },
 "distribution": {
  "all": "fe4c7064f1f206c4a2aba817509710397adeb4fda274e7790d4e603d746f41b5",
  "warm": "dfa10c31adad550411274be1df19e29456588a230a1748b990d3e6b0e40f6a0b",
  "shoulder": "bae7b6414ad75245342189ea89594a82766597776c46363ec0e9eb3ab0c22eb0",
  "cold": "d59144fd1aea4d88eb59d8d8d906c44201dc722c45bbaa106f35a520e187d372",
  "compare": "0c385282eb9ee15498d6868f721a0862ddb13c5562cb6d3b4994314c83b136d9"
 },
 "highway vs city": {
  "all": "ca304cb3b4ace2f559c003ffa6a7119064efa38f655f8f6521d1e820a87447cf",
  "warm": "f3daf3f7b25f021526ac2baa734e02073472cce1cb2235c817a5def831d7234e",
  "shoulder": "67d1a56a7452cb5d0cf1fc523af682b0073036dec6d17984d08ee3d8628d5189",
  "cold": "191c17d6e9a279eb8f5e86f49e4126a1f5d7c5956b952b5d73e843608e8ef371",
  "compare": "e3298dd399bdf7f6ce370f15bc48a1b7170aa076d743e6c58d03ec5370a4f341"
 },
 "thermal": {
  "all": "2599f4c96137fb9d82f1dd69755fa7983cfccbdba192556d2e0b29cb28a97a13",
  "warm": "00d322fbb5c947e7b6cbda97d07cf496db0f642f15d8de9241a51cb3b47a7677",
  "shoulder": "00d322fbb5c947e7b6cbda97d07cf496db0f642f15d8de9241a51cb3b47a7677",
  "cold": "b313f6bbd8b01c3a5d2fd2f3e066cd5f5e36772946abce1365d4c006c54f8a88",
  "compare": "777bf1f5dfe62aec37d934676c2430cd0a7d6e6646395ac82cda11262ee107bf"
 },
 "records": {
  "all": "37e5a3cfc47c6bab00ea0ad91709ddcaf6a82ae2b4191af65b498a74dff7fb28",
  "warm": "a1c904c01f5976a4ce575c42e1dac34d6974a2830f749159f8db89b73438c0a5",
  "shoulder": "a1c904c01f5976a4ce575c42e1dac34d6974a2830f749159f8db89b73438c0a5",
  "cold": "a1c904c01f5976a4ce575c42e1dac34d6974a2830f749159f8db89b73438c0a5",
  "compare": "8e8f62e0be15d18edf73203b86655e1c498f669118f30a6ab7894208472dcf64"
 },
 "health": {
  "all": "7c141c2d26ea9a9e3fb8e56f0b9b99b054d3e7b067fcbd56ee89c5b4da6035b0",
  "warm": "3888c4d66dae9b222301a816c381e90dc75a77249e2a424c0772c8413a1be6a3",
  "shoulder": "3888c4d66dae9b222301a816c381e90dc75a77249e2a424c0772c8413a1be6a3",
  "cold": "3888c4d66dae9b222301a816c381e90dc75a77249e2a424c0772c8413a1be6a3",
  "compare": "f8604cf577cb4e656d2322cecc8c8826c5958a2195d78a96a387ee4bdbe1455c"
 },
 "methods": {
  "all": "833c9458829479809c0dc0a75bd3d672d8cc3b2204b039f0e1ba3acaabb82efc",
  "warm": "7f6287a4649c2f9c1d51c2b7cf9fa58463f9a487f49a25bf04e1d888625187ab",
  "shoulder": "7f6287a4649c2f9c1d51c2b7cf9fa58463f9a487f49a25bf04e1d888625187ab",
  "cold": "7f6287a4649c2f9c1d51c2b7cf9fa58463f9a487f49a25bf04e1d888625187ab",
  "compare": "1160dc87063ff41ca6e5e5586c5f1c8f2a880d322fbdc21120f84dcb132a9b36"
 }
};
const PIN_CONCL = {
 "all": "f75f0296a5a9bf978950cc07face3d409e7d1285dff7752e8bb03240a5ea2e0f",
 "warm": "6a3124a682b8510402bee53bd8ee540b8ecfd854c6044f6a5a2941337ef6bc29",
 "shoulder": "6a3124a682b8510402bee53bd8ee540b8ecfd854c6044f6a5a2941337ef6bc29",
 "cold": "6a3124a682b8510402bee53bd8ee540b8ecfd854c6044f6a5a2941337ef6bc29",
 "compare": "aef7f023f0b47d6e7c1bc55d803659ec098a92a30a95be78b4ebfbbf5de5ab97"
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
