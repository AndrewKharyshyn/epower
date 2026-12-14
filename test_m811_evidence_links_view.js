// M811 (analyses/M811_spec.md Rev 2): per-statement evidence links on the Conclusions tab, final navigation guard and digit-masked text guard.
// M876: highway vs city re-pinned (speed-band legend now >= 60 km/h; the threshold of the start-ratio sentence is bound to the payload).
// Run `node dump_tabs.js` first. Pins = digit-masked text of the M810 build (digits and number runs become #, so an ingestion that only changes numbers does not break it; any wording change does and must be repinned deliberately).
const fs = require('fs'), crypto = require('crypto');
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
const H = x => crypto.createHash('sha256').update(x).digest('hex');
const MODES = ['all', 'warm', 'shoulder', 'cold', 'compare'];
// M904: thermal re-pinned (basis sentence of the heat-soak gap sensitivity block after the DST-aware pair join; analyses/M904_spec.md Rev 2).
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
  "all": "407743d9929fb19b7db4fa85e701755372707d42e62f2e1573e5e0437826cc6c",
  "warm": "46226d0595e2e8de59a232f66482f0009a123554320cd31d381cafded1c38473",
  "shoulder": "f0ecd72b02165c52e9ce0df59aa83c5f08ef113b9109a900a9aeb1ea61850b7a",
  "cold": "1a0a78f57cbb4e41db648eeccd6dfe7380d0a7135e7b23da3116690b32c8ec52",
  "compare": "f3783882bb3ed8b655798994af38689fe920c07485c6021c6b58253c1018553d"
 },
 "charts": {
  "all": "706b11d144c78807e07aa94dc1ca8d175cbbdb6deea8f343a18aa971a2be8ba4",
  "warm": "9480e449aa050a2ff0dabc04e2cfc990a954f31b978f5833c16aaac04806be46",
  "shoulder": "f9a241137394bb537fea45b6ecf71395a37940f59e71fb9697c7c9cc0fc40d7e",
  "cold": "2e51f1335bd186bafea9281f54719e59a18b2b4a843adcd38d02de9d6563af30",
  "compare": "fc520bad1c0b45b0c621bdf0c258dc52f04f4710b4c4ae80d757358f549daba8"
 },
 "fuel": {
  "all": "ecf3c1f33c1565eefddb0c94277d5f618d4f39f6d0275a8640af36ff0d8cd858",
  "warm": "961db3923f6b089e5b48fd538c959c46b781c2777da1c561541ab5f045bd6328",
  "shoulder": "81c9c6fbf4e55d086d75376fec0584ac7ec8b734b7bb459e208f3782803c7801",
  "cold": "15130e094dc691aa185e58852694003d76f319b41096a48b69bd7ba6e7539da8",
  "compare": "9c934a12f820837fd12984f0247fbf5803b2e70f407074b5c84e4c001ef93816"
 },
 "distribution": {
  "all": "ffeaf6480406647288ef3959e7ac306f4a0f3d64635beca4191acaf72a611fa3",
  "warm": "6a8094d3e8590f6595e9c1bc9e5a278d6a1b909277052b7795ca194940496c32",
  "shoulder": "9ff99ce5385906373af4873fe0dd86417f14c753e29776f4c54eb79821d574f8",
  "cold": "73fec029d6ccfbd83caa5442e5d688de77d63bf95ae5ce75a3d589ff93210b4c",
  "compare": "45d69c93c6ec633a510f79a514a860b3a2d347b5916fdeb76b0a98c316e7410f"
 },
 "highway vs city": {
  "all": "10cb266291c33e471f9e33aee07fd10914b07a8c8b32bff4425e1623e144cf85",
  "warm": "8a4136ced4e004ef2ba6c9cb50f7a15fa105143c74f49f1168a012c5cf669861",
  "shoulder": "36c99551eaae2c1e0699789f79626a4fe986f34ac5a13ecf632e4495af4d24c6",
  "cold": "87be6f76621cdf348e4e612adbef78ba6b3d0e9b681201e32011777274b2eb2b",
  "compare": "185b5217a9cb66a440e912dc2f76b63bad4e762f91437654d9549578a947ee9a"
 },
 "thermal": {
  "all": "87a2ef6f0f58c61ecf710a533c419ee5b5533828e8836c38b822443226ff37c4",
  "warm": "e408d7c196ac52753a3ad97b83014a224a3e91ace3c7858a9956853403c5714f",
  "shoulder": "e408d7c196ac52753a3ad97b83014a224a3e91ace3c7858a9956853403c5714f",
  "cold": "59cc1c6b79474682c798fe3b52ccf5c70fdfcf50cd91af177eb670aaa60f5603",
  "compare": "ac9419265ace7a8a806fa3dbbd57eecc1ca37dd035b55ca825811a5c8c60e466"
 },
 "records": {
  "all": "5370d7f9ae00fc81ab5cbf2347d115967eafbe8cd2fe94ed0a4dc3675d55352f",
  "warm": "ee2a437775587d292d5a4b1a4814975ef3c2909258fe6783c686194050f666f2",
  "shoulder": "ee2a437775587d292d5a4b1a4814975ef3c2909258fe6783c686194050f666f2",
  "cold": "ee2a437775587d292d5a4b1a4814975ef3c2909258fe6783c686194050f666f2",
  "compare": "756ce81d13b9336dfab763e9b823685a1dcb6ece31e4288b2f478c852c77eac5"
 },
 "health": {
  "all": "6602202be383f2dcf02f9fb48608fd5e8d3f6717795a04ed68ac94033043b4db",
  "warm": "0519c28d71a6f47a654b3ffa640c6bab799bd0c847143fbef789c6aa6af50a2e",
  "shoulder": "0519c28d71a6f47a654b3ffa640c6bab799bd0c847143fbef789c6aa6af50a2e",
  "cold": "0519c28d71a6f47a654b3ffa640c6bab799bd0c847143fbef789c6aa6af50a2e",
  "compare": "56cb8ca81b0c5e97d0d323510406bd5d2baba8aa991a2a81284265fc0b6fb790"
 },
 "methods": {
  "all": "639d3acdbf929f761e2cddb01508313f4a7e802729aebfc31356739eedbba6fb",
  "warm": "c14910fd974e9f020957ff027763832b9240900e79cae70d1b12306bd4a77fb5",
  "shoulder": "c14910fd974e9f020957ff027763832b9240900e79cae70d1b12306bd4a77fb5",
  "cold": "c14910fd974e9f020957ff027763832b9240900e79cae70d1b12306bd4a77fb5",
  "compare": "d532a8003f985477c7874c4ec88cde2465eb0f193e5628bc84e549f5c8fbefb1"
 }
};
const PIN_CONCL = {
 "all": "ba3254725d3852d61db957320527188db2ca597300ce2ac610978761a6d52a45",
 "warm": "822ce14dc323ed5e1bbd3bec52e599d769837b259cb84d860b40ccc4c4f4be4a",
 "shoulder": "822ce14dc323ed5e1bbd3bec52e599d769837b259cb84d860b40ccc4c4f4be4a",
 "cold": "822ce14dc323ed5e1bbd3bec52e599d769837b259cb84d860b40ccc4c4f4be4a",
 "compare": "e0a42f67d360f00d017525303db11f0f941b660ff45e6bfaf8d350b3b4619ccb"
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
