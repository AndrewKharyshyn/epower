// M811 (analyses/M811_spec.md Rev 2): per-statement evidence links on the Conclusions tab, final navigation guard and digit-masked text guard.
// Run `node dump_tabs.js` first. Pins = digit-masked text of the M810 build (digits and number runs become #, so an ingestion that only changes numbers does not break it; any wording change does and must be repinned deliberately).
const fs = require('fs'), crypto = require('crypto');
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
const H = x => crypto.createHash('sha256').update(x).digest('hex');
const MODES = ['all', 'warm', 'shoulder', 'cold', 'compare'];
// M854: charts re-pinned (the C3 sentence, All cohort only).
// M853: thermal re-pinned again (registered-sensitivity table).
// M852: thermal re-pinned (All-year model section, M28 prior rows removed, legacy blend and Arrhenius paragraphs rewritten) and the Conclusions pins re-pinned for one rewritten sentence of the winter-risk statement (the all-year description; analyses/M852_spec.md sections 24-25, Director wording rulings).
// M847: the thermal pins were re-pinned after the new BMS input-power section (S.socCeilingView). M850: re-pinned again after the linked SoC episodes section (S.socEpisodes). M851: thermal and highway-vs-city re-pinned after display batch 2.
const mask = s => s.replace(/\s+/g, '').replace(/[0-9][0-9.,]*/g, '#');
// M845: Overview/Distribution/Charts/Highway-vs-City pins re-pinned after the engine On/Off definitions were unified on rpm > 400 (wording of the engine-start, ON-duration, By-speed, turbo and regeneration notes; analyses/M845_spec.md Rev 2).
// M838 (D2): thermal pins re-pinned (heat-soak gap sensitivity recomputed on the 796-drive corpus, analyses/M837_spec.md D2); M837 (D1): thermal pins re-pinned (peak-convention disclosure on the 796-drive master, analyses/M837_spec.md D1); M822: the thermal pins were re-pinned after the Sensor-1 gap interval sentence (deliberate, analyses/M822_spec.md Rev 2); M819: the thermal and conclusions pins were re-pinned (two more evidence links, the bound Sensor-1 gap text); M818: the conclusions pins were re-pinned after the wording pass; M817: the thermal, records and conclusions pins were re-pinned after the pack-mean wording; M814: the overview pins were re-pinned after the Summary gained the buffer illustration; M813: the conclusions and distribution pins were re-pinned after the regime-persistence wording (spec section 7); M812: the overview pins were re-pinned after the Summary gained the fuel finding (deliberate, analyses/M812_spec.md section 9).
const PIN_OTHER = {
 "overview": {
  "all": "01836831186675e840ed102435b50a5c53343cb0339304c1a9875d8b0c6a7646",
  "warm": "9e23fcf9717bbdf46b83ca898b346998633f051ef15f0a2ac9eeff4cdbd57fdb",
  "shoulder": "c26ac53fc101ce66b6a36acc90f478cf2c492c58712094e485c0c3afc488881e",
  "cold": "421d29d012c45ea4d9a6f2771fda07299004125f68a776b1deb69c41ef5f2b07",
  "compare": "61a6965d4f09b4f712a9a35b1a17af38fc6a216dc8d403453056c946060ed96c"
 },
 "charts": {
  "all": "e768117cf37051b65d00b228a1d0233502d43b3b79be16f0961834c53d750732",
  "warm": "1d7c41ba6b0a52d6e0bc374b80dbb6a642c96e199451a7642221a5f0fc89214c",
  "shoulder": "baea01a3a3a581cacd056037db5a8277db60b5df125917d420db5e32e7d58001",
  "cold": "7391c6dbe54000cfefa3227478cd84f542b08a62f458547dfd7159a225fff8d4",
  "compare": "fc520bad1c0b45b0c621bdf0c258dc52f04f4710b4c4ae80d757358f549daba8"
 },
 "fuel": {
  "all": "c3cbc41cec5b2cbff94f15edf489e22a53f939a2e8bb16578c64b2b5b78caea9",
  "warm": "2d8a2e0c08ecfef560ea4a7310dedeeb77892e4dd7765cfb0c005b0e55cd001b",
  "shoulder": "3deaa0bc117dd4376bef72a649be26d5d6abe727ab41514e29255bf5dd0aa327",
  "cold": "8a8d999031cc2ef7d834354da8d44f14df8aeee669b5c0d2bbe7a401daa14b95",
  "compare": "a96e58caacd63a675ccbe4a785b752f92d193ecd3ca6ed8a8cbfc2cc2730e2ee"
 },
 "distribution": {
  "all": "38e89fa15335f9661a400f9a1d2b859f661640feab82a8eecb40e1ca92c70004",
  "warm": "3c00605332e2b801d6da5a68d8baf809cbf3578d6996acc2ed20457b4e461adf",
  "shoulder": "6f8fea41de7c06eebb7a8cc4402ea9162417ee200d3aa74d77869af569ec1c79",
  "cold": "7f1c6c1096829ce5412239c83152391876c4ab76643cdc61cd4068378167568e",
  "compare": "45d69c93c6ec633a510f79a514a860b3a2d347b5916fdeb76b0a98c316e7410f"
 },
 "highway vs city": {
  "all": "d9ac3f7b1b3114d8e290ded57a0111ceef56af88ad4b105d379e483c781aa509",
  "warm": "e144bc14fa3474a03c91e285f66b76d2fdb503b8b2590874516602d0b3056c04",
  "shoulder": "bea20a80e994a63595dec466521db3d4019ee48e04a93c96b6506fdd44aa4e8a",
  "cold": "bf942900214816f2b2ce41048d4333e96e436cb425ee1964d53e9e51e886d935",
  "compare": "56a3dd8b2cbb96f6317831679a056b175ea2bee36e78e6810c696508bf50fb09"
 },
 "thermal": {
  "all": "295fe6c79ad42d9fe3e3c3460bcdc3ccccb85fcb1a7e055e175e8ba6099d0376",
  "warm": "852272e2abac7f88ac5699b71280b3f0dbe8d271dc401ae84892bdf726099453",
  "shoulder": "852272e2abac7f88ac5699b71280b3f0dbe8d271dc401ae84892bdf726099453",
  "cold": "b469cccdc2b6d0e0bcd9657006d36db82396aceee19e07d90241cc3c16a67fd1",
  "compare": "c39199cf55fb43991a3a5bbef027096584b7d597be9f6ae5664e8524c3349ed6"
 },
 "records": {
  "all": "816d4d45f915b27df514e263a81c1dbf9737b5ec900b78c4e7f9232b3201cf66",
  "warm": "1fd138248ff891ed4a26617dd387c41eb2509cfb4841dc10631d412fdfbd21b6",
  "shoulder": "1fd138248ff891ed4a26617dd387c41eb2509cfb4841dc10631d412fdfbd21b6",
  "cold": "1fd138248ff891ed4a26617dd387c41eb2509cfb4841dc10631d412fdfbd21b6",
  "compare": "640fd92810cbfbbe8fdbe51bff04ff725e9f5fac93b57d36e3d1330979baee45"
 },
 "health": {
  "all": "9f5961133185d26f4e475de4f4e1fb78472f1a903c428e29e17d377512a95187",
  "warm": "c2472aabe6c996545945e1a13543e2476ff3b9a7f1f4d2b86f490ec610cab0f6",
  "shoulder": "c2472aabe6c996545945e1a13543e2476ff3b9a7f1f4d2b86f490ec610cab0f6",
  "cold": "c2472aabe6c996545945e1a13543e2476ff3b9a7f1f4d2b86f490ec610cab0f6",
  "compare": "f17b2943dbce6f6b9f0c5ab63c64b932b8b40607eb4ae13701f36021265511dd"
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
 "all": "7d92d0f75095e082e4a9c780b12dd4532400573c7e326b5385a941a14b5069e9",
 "warm": "dff2c3f31b911cda8c91f42a4e374047e86f85cbc5b71c3cd3e62668a3805a7f",
 "shoulder": "dff2c3f31b911cda8c91f42a4e374047e86f85cbc5b71c3cd3e62668a3805a7f",
 "cold": "dff2c3f31b911cda8c91f42a4e374047e86f85cbc5b71c3cd3e62668a3805a7f",
 "compare": "5bfb359153462560d51f52d987cc3dc80bffb461809cf7f794df314c72d96444"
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
