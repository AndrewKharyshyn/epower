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
  "all": "6bc1266ae734ad1e49ff5404a0f57513f789f3b595bd58bc33cb16bd365ed757",
  "warm": "bf95c5f1da19597fc11eb4fc3131e79309c1b51b585c28d0282b315c7e4e4931",
  "shoulder": "7e1b1d75afbb53cf2ad2fc6f45d81f349a538525fdab634ec7cae943c3bce556",
  "cold": "be87d14b7c173ff23fdec786a462965fa9aecdd09c656cbe6f1074f3dae6f701",
  "compare": "91a56f90611ed682d22ecc33ed57ce2ffa8df09952308b45d98c9918b1ec2931"
 },
 "charts": {
  "all": "0e2389ae3bc7da24509d36a178a51109aea5438b68dd64e8cda8a65f3629d990",
  "warm": "5b2d2e6af50fa872f0b2eebc8669a9d8d98aa272b9428b8f3b0ad840a33a7bec",
  "shoulder": "0bfbe4e640162374b59d804bda8446ed3cd60553de2d553409742b88176d3144",
  "cold": "eeea1a23603e8dda452f8914f03448daed556bf2c161e2f7793b8b4280cc8a70",
  "compare": "d3c0ef07d216211046b0567a7fabc089d74fd03b7e3e9160e53776e70b2d3601"
 },
 "fuel": {
  "all": "116d4a6fdcc4e7a8a7eb181894562d18715f003f0b2640aa7809376151125552",
  "warm": "2d8a2e0c08ecfef560ea4a7310dedeeb77892e4dd7765cfb0c005b0e55cd001b",
  "shoulder": "3deaa0bc117dd4376bef72a649be26d5d6abe727ab41514e29255bf5dd0aa327",
  "cold": "8a8d999031cc2ef7d834354da8d44f14df8aeee669b5c0d2bbe7a401daa14b95",
  "compare": "a96e58caacd63a675ccbe4a785b752f92d193ecd3ca6ed8a8cbfc2cc2730e2ee"
 },
 "distribution": {
  "all": "caa7131ab7b5acd42c7223d39c98c23196a6a8b001c87238ba76ed542727ec7b",
  "warm": "7ad4e52e5691d74e3bbe031775757f2f9bca4b5de47c271750a8a31e572d6d01",
  "shoulder": "2a054717400cfe082141413e32eeb438d7d8394b73240eb1eafb0e07a6fb7ede",
  "cold": "49179abdece298e1a56017b1d8a0ce512a5d7bce57041ced17614f8fc98e5991",
  "compare": "81e17a56b882901d9c08787d217b4d8950995cdb5fd9b8114ecbd32706f30563"
 },
 "highway vs city": {
  "all": "6213aed5f2c538e4f87c5aa394165504e053c070fae484a1fd22d52515113c77",
  "warm": "42bec51efaf096b0ec217e70ed0885d7a97dd1a346685bbb86c0a09aeabd66b5",
  "shoulder": "5047542620b12f94ab6c954f93240429fdd1fe4cccaf9fda89f8014a0e07a5b3",
  "cold": "5cb9fce22f26b0da738db5874f250afac20bde367308aaceaae6633d853e1f7e",
  "compare": "0704ed3357056d2c93e234da9f556024e6607dc451326a3131779cc67270b232"
 },
 "thermal": {
  "all": "f8240ffb1a9b60e940c9321223083b389937d87fc77841c6b25b07d93787b246",
  "warm": "ef791306f3cd0985c52d0d9f64ca9b5d0342c0957c8f6ac37729dde47a68a71b",
  "shoulder": "ef791306f3cd0985c52d0d9f64ca9b5d0342c0957c8f6ac37729dde47a68a71b",
  "cold": "1bd7cde337447137b636c6050e463b51d13720ec590b4a733e2602a9a5f54111",
  "compare": "0d111f6ddb42bd1d01beb9bb01e175f2979f4fb0106d3c5ee5d48cd9983851d1"
 },
 "records": {
  "all": "8c7d65b825618464c2426a42de3d4a0dad57c12ecadbed058c0c610fbc32ba25",
  "warm": "ecf7c2561eacf323873096ae80f7948ddffbdd3741b03a155b938585e3f59a43",
  "shoulder": "ecf7c2561eacf323873096ae80f7948ddffbdd3741b03a155b938585e3f59a43",
  "cold": "ecf7c2561eacf323873096ae80f7948ddffbdd3741b03a155b938585e3f59a43",
  "compare": "0c3c5f8a77b8747ac2bd2363c5eecd089efc4f042b494b35153f65ffba4dea1c"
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
