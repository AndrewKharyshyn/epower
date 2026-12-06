// M811 (analyses/M811_spec.md Rev 2): per-statement evidence links on the Conclusions tab, final navigation guard and digit-masked text guard.
// Run `node dump_tabs.js` first. Pins = digit-masked text of the M810 build (digits and number runs become #, so an ingestion that only changes numbers does not break it; any wording change does and must be repinned deliberately).
const fs = require('fs'), crypto = require('crypto');
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
const H = x => crypto.createHash('sha256').update(x).digest('hex');
const MODES = ['all', 'warm', 'shoulder', 'cold', 'compare'];
const mask = s => s.replace(/\s+/g, '').replace(/[0-9][0-9.,]*/g, '#');
// M838 (D2): thermal pins re-pinned (heat-soak gap sensitivity recomputed on the 796-drive corpus, analyses/M837_spec.md D2); M837 (D1): thermal pins re-pinned (peak-convention disclosure on the 796-drive master, analyses/M837_spec.md D1); M822: the thermal pins were re-pinned after the Sensor-1 gap interval sentence (deliberate, analyses/M822_spec.md Rev 2); M819: the thermal and conclusions pins were re-pinned (two more evidence links, the bound Sensor-1 gap text); M818: the conclusions pins were re-pinned after the wording pass; M817: the thermal, records and conclusions pins were re-pinned after the pack-mean wording; M814: the overview pins were re-pinned after the Summary gained the buffer illustration; M813: the conclusions and distribution pins were re-pinned after the regime-persistence wording (spec section 7); M812: the overview pins were re-pinned after the Summary gained the fuel finding (deliberate, analyses/M812_spec.md section 9).
const PIN_OTHER = {
 "overview": {
  "all": "71cfc385865b2a97371fe834b2e56e62236983e4ff752b435b8c54317acdb5f7",
  "warm": "87b4d730ce6f5d25d28348f050ef5f990422d28aeb7c863180a5e18ac356472d",
  "shoulder": "c26ac53fc101ce66b6a36acc90f478cf2c492c58712094e485c0c3afc488881e",
  "cold": "421d29d012c45ea4d9a6f2771fda07299004125f68a776b1deb69c41ef5f2b07",
  "compare": "61a6965d4f09b4f712a9a35b1a17af38fc6a216dc8d403453056c946060ed96c"
 },
 "charts": {
  "all": "10fd39a354a91b66937178737cdda36e773c838d05620e5b6a0e106e0a6b2866",
  "warm": "7506b97aee23db57d31b0d63d5d03673d12f096a3c85dcb30a168affcc65bd2a",
  "shoulder": "6f27d28309594a2a96f5e03f1337dd54554a8fe7de68efe5a174622f1fe80b18",
  "cold": "974c7e45b4b1bf2d021e61a3ad6d93c4e3b8d2695d194089f04cd700824b9411",
  "compare": "ac3dea2a9e15c36ef86d24445d5d65864390d414824abf3bd6c29e1fa0a229b1"
 },
 "fuel": {
  "all": "c3cbc41cec5b2cbff94f15edf489e22a53f939a2e8bb16578c64b2b5b78caea9",
  "warm": "2d8a2e0c08ecfef560ea4a7310dedeeb77892e4dd7765cfb0c005b0e55cd001b",
  "shoulder": "3deaa0bc117dd4376bef72a649be26d5d6abe727ab41514e29255bf5dd0aa327",
  "cold": "8a8d999031cc2ef7d834354da8d44f14df8aeee669b5c0d2bbe7a401daa14b95",
  "compare": "a96e58caacd63a675ccbe4a785b752f92d193ecd3ca6ed8a8cbfc2cc2730e2ee"
 },
 "distribution": {
  "all": "e4abfdc52978d08995e2ffbaeba0ee12b6f8720911806db10999d09448d64ae7",
  "warm": "ad3ff7a06bdc502c6d1470b23b8de34556ddc71bace5418b90da3b56caacc395",
  "shoulder": "7d6391349ca86d967618a75c14f53ddd9829bc84e258efbb6b7fc4646c331ee3",
  "cold": "062c556ec6973bdba5e4240eab52b3bcf0cfa163276fd7ef49205ca585069546",
  "compare": "e3165e6b416abf26c6ee0e7e7db5a23159e67daa2d5493d5189e93579f1f0599"
 },
 "highway vs city": {
  "all": "bfa82f4acb14573e254aa84935c065488d01cdd5bbc90ef78ab062e0fadfc027",
  "warm": "6fa397a6b3782f4c404efe7fad1f1b16bd9f56c9c3ab0f4843f229f59f1a90bb",
  "shoulder": "c5b3a133ba826cc224175bc77f2921bebc9ddaef7774374faf7f6979e5b598d3",
  "cold": "e11c1277ba2b0c52601f5c45c574f150313e15765c04cef8b136bbe3e0c13400",
  "compare": "68d98381f743cc3e06d6c560e2cdf0edf3e9f71019da5ae4b7a8619e954673f1"
 },
 "thermal": {
  "all": "feca7b00597ae991a8869d98c05dbc5abe479f9653908ce578c4ae03c233a719",
  "warm": "f79f56d79ae8fac85a343390b3194a7ac79cd70b13330b88ed48c972a4027ce9",
  "shoulder": "f79f56d79ae8fac85a343390b3194a7ac79cd70b13330b88ed48c972a4027ce9",
  "cold": "b6672158b46e4b07eab36a8bc6b2e8fdb8a75c59f50a7ed436415cb73e25e3da",
  "compare": "19cb93f673c3da3f61de5ce652e075f0f2e320efd26db70ed5774bf022732599"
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
 "all": "de272e9a4a7ffc39208fcd959f3d21c74d438ac1997de0fc043473b142bc35e8",
 "warm": "b1219758e269257bf07eee478f4e0c897e92265c44c29c84c496c68a3bb4a63a",
 "shoulder": "b1219758e269257bf07eee478f4e0c897e92265c44c29c84c496c68a3bb4a63a",
 "cold": "b1219758e269257bf07eee478f4e0c897e92265c44c29c84c496c68a3bb4a63a",
 "compare": "228745ddd029102992b2715115eb18fcf5378899ee587ebe3ae98d9a34ea567c"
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
