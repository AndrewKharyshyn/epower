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
  "all": "670782d9f456c468dcdfae4ec7c63ba0bdd12d25c83ba2261528663ad61f49ac",
  "warm": "51dcad2888136545fe3a6dd62f1a03ea90ed170a6626426ffe028f68654da007",
  "shoulder": "4e012de0cd4ab08d526b2c88a47505fe5661d72640d1e930aa1730f7547c2584",
  "cold": "8ca2f5e6659f4d61ab3752ee05b513197bd6e2d7865178a8501ff09576ed8492",
  "compare": "eab1be6e5ad190a3c1f223fa080725e02a6cd19378aae4528ea76c3415e0c15c"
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
  "all": "39d60cc45d4166053f50f4fdfc405071fee2b2538dd7d0f4be49b07eaa56b384",
  "warm": "ade7704fd5918e52b6a9203f58a29bb046e36d4813721fe907beb49072ac8d14",
  "shoulder": "ade7704fd5918e52b6a9203f58a29bb046e36d4813721fe907beb49072ac8d14",
  "cold": "07c426bf9761c985778e8a99c2953296ed7f9c43264570d3ee449cf8a73adffa",
  "compare": "95a23723801a425fcaceb15d3b4262798eda600f19e389e8c8c69293878760fb"
 },
 "records": {
  "all": "ef637b679ef581889d06c367c3b376f876ac71b5c8398adc90db799a082a5a9e",
  "warm": "cb6bc5076b403607c657f38ed8027ce7c08e605326cecbe4a0591c7bdf847762",
  "shoulder": "cb6bc5076b403607c657f38ed8027ce7c08e605326cecbe4a0591c7bdf847762",
  "cold": "cb6bc5076b403607c657f38ed8027ce7c08e605326cecbe4a0591c7bdf847762",
  "compare": "084ab554ccce5485dcb2e1a7017268ee2cfc4549a778c67d2fc7787b90d85ba8"
 },
 "health": {
  "all": "a09b0e7a8357242b4da0c868ffb66ec5773f91a9183e8d265d4973c3c689e3b8",
  "warm": "423aa8682f6724bede452f633d9fb87effd65f9ae3a098d66abe79a3943f8aac",
  "shoulder": "423aa8682f6724bede452f633d9fb87effd65f9ae3a098d66abe79a3943f8aac",
  "cold": "423aa8682f6724bede452f633d9fb87effd65f9ae3a098d66abe79a3943f8aac",
  "compare": "339eb4b4d99c9ba313fd33a59a38aead30f01aca0ba08376035c937d0dd9fe7f"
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
 "all": "2bd50b7416df003b76f5a1786fa70a2473f5dddb9431d258086547c02c4723c4",
 "warm": "f10c1711279b8651f6fec75ec85b51f4bfd6b33cd842e1b8c1b211bdd6fb44ce",
 "shoulder": "f10c1711279b8651f6fec75ec85b51f4bfd6b33cd842e1b8c1b211bdd6fb44ce",
 "cold": "f10c1711279b8651f6fec75ec85b51f4bfd6b33cd842e1b8c1b211bdd6fb44ce",
 "compare": "14b0602ed2735b001821350a4641d3d20f72572f5d5bb942bc06f151cf379c85"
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
