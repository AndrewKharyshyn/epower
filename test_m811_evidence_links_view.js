// M811 (analyses/M811_spec.md Rev 2): per-statement evidence links on the Conclusions tab, final navigation guard and digit-masked text guard.
// Run `node dump_tabs.js` first. Pins = digit-masked text of the M810 build (digits and number runs become #, so an ingestion that only changes numbers does not break it; any wording change does and must be repinned deliberately).
const fs = require('fs'), crypto = require('crypto');
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
const H = x => crypto.createHash('sha256').update(x).digest('hex');
const MODES = ['all', 'warm', 'shoulder', 'cold', 'compare'];
const mask = s => s.replace(/\s+/g, '').replace(/[0-9][0-9.,]*/g, '#');
// M822: the thermal pins were re-pinned after the Sensor-1 gap interval sentence (deliberate, analyses/M822_spec.md Rev 2); M819: the thermal and conclusions pins were re-pinned (two more evidence links, the bound Sensor-1 gap text); M818: the conclusions pins were re-pinned after the wording pass; M817: the thermal, records and conclusions pins were re-pinned after the pack-mean wording; M814: the overview pins were re-pinned after the Summary gained the buffer illustration; M813: the conclusions and distribution pins were re-pinned after the regime-persistence wording (spec section 7); M812: the overview pins were re-pinned after the Summary gained the fuel finding (deliberate, analyses/M812_spec.md section 9).
const PIN_OTHER = {
 "overview": {
  "all": "31e3b097ed961686603346c7c3c7d1fc83aa11191849b3c4aa00ec89f5c5a6be",
  "warm": "a1dc9647e07880c489ccfdd76b87a1d4a0d79b32c816ba606d5688f02f4e0736",
  "shoulder": "616891c524ceddba44f4b1d51e1c53faa7b4132ac91d7d1c6978e8684cf666f1",
  "cold": "1d962f5aef99fc2b5f37f5e5911755192ece796044f824bd533f7aaac97704b9",
  "compare": "0ca566b95b5284bbe0dd79145cfa4b809c66b00cacc496de9dfbbc2e96aa9873"
 },
 "charts": {
  "all": "1374f7c8f10254c9052191f7f4adc091103d973b0c412ff8c2e203e46b77b8e2",
  "warm": "e099feb3ae656786b9dc175b11d20cce427e241461173e8a735c450a19fa9c94",
  "shoulder": "f9d73f587144627223ad4decab11ecb27da68e5caca948c08be502f8be579e6e",
  "cold": "c00fbb65b9b97aa4771c01d1115bb52b9f11c7c225350469f0cce47979da2890",
  "compare": "f7b0c3ec5df7a70f0ef6d1083770a5bfa972bb13a6c6cc8fa73bcf9f7a6a3e01"
 },
 "fuel": {
  "all": "f6fec9a5ed7e77e933caccaf598ea45fb9351126a46c051bdc835815147645ad",
  "warm": "8bfc235fe7bfee2faa0a49629177b21617166ea02ed0b499acc418b7765ee92a",
  "shoulder": "06c63904b714235e01d468ab8a0a22581d43a7604140e3c4efa83d67da1fe113",
  "cold": "798efce117d6e5f37b4409eb105195f8bac46caa54f764f56055553b8e3dc019",
  "compare": "bb881b5c46e27e597a946f7377035ad48f01f989294874f8b47fc5978881cea2"
 },
 "distribution": {
  "all": "441b7c02271f9cc8c43495567e5162d7b4c14b174690526148dba6e8d75f7b42",
  "warm": "f6a41379db7fba0d8c9e82bbfa00aa3ce4e5b8b98d63bbd43e04ad557fa287ea",
  "shoulder": "0c8f282342a908eab561599d7926ad37871c5d8427e3ff44b5c9177ff034ec50",
  "cold": "0f147af14de817dd51fedf838025fb208c2bd70408154084700ffe9bdafa14c3",
  "compare": "3809faccf7d1b73b02057b1fd8ddf4dc6e726b26c347d44baf3213d1dd5835da"
 },
 "highway vs city": {
  "all": "1a4dc08801ed5732efd2d23654c667e523593b441ce041d6bcef026a839ab148",
  "warm": "270142821d296e5f21b159b9db17f61f69d0d7fab5e4c914ace5fa22ee4ed34d",
  "shoulder": "f08eda11bcaaac7b0b61af7a7e698643360158961dfbc49d426c4e4439ca6031",
  "cold": "7ec894ad8da3d52a17ffb8288fac242418f6ab21c377be271f1d526ddaa16f15",
  "compare": "46414491f30101a670f21a5ad827842b63ebde0c7e40c4d6aacb62c6600a77dc"
 },
 "thermal": {
  "all": "d582b00f635dbc6ec36c39ccfa85ba8d0dc8155e7d7f654dfb6c2a3550ea3169",
  "warm": "c0a9ef670964c0119ec79935a79a1555ce3a3f72f1ae98ea30a8cf2882a2f7a7",
  "shoulder": "c0a9ef670964c0119ec79935a79a1555ce3a3f72f1ae98ea30a8cf2882a2f7a7",
  "cold": "fbf69fcf0bab74f0dd28a53bc56daf405d84893b68e502a60ffc4f540331efb7",
  "compare": "5792c93d5845dd9fe2e434144456746dc2098723b995544b3484e93fceb585cb"
 },
 "records": {
  "all": "04965199489af7b479e734a9e38ff8ecf0d83cc4803393a86c1336769f0c5016",
  "warm": "8af298b3c3f68b13cb33a80892f5fc3c12cf6b50f95153e972cfbac2c48ae636",
  "shoulder": "8af298b3c3f68b13cb33a80892f5fc3c12cf6b50f95153e972cfbac2c48ae636",
  "cold": "8af298b3c3f68b13cb33a80892f5fc3c12cf6b50f95153e972cfbac2c48ae636",
  "compare": "98a9ffb8f06b02527a5f1e282f290201266e1dc5d1f634492b0c8cbb3c631fef"
 },
 "health": {
  "all": "5f236a5d58d2f9d9a996dce389592c6656e39254117ae0e8b52344ff3dd1b282",
  "warm": "98a56e3589b9fc7102830e7edb4eb1cf1127704bddcb6081fef07198f2d7c123",
  "shoulder": "98a56e3589b9fc7102830e7edb4eb1cf1127704bddcb6081fef07198f2d7c123",
  "cold": "98a56e3589b9fc7102830e7edb4eb1cf1127704bddcb6081fef07198f2d7c123",
  "compare": "b655eb46dff769cc63b0259c7262a0f93a94abe896e1bd34a0e90232e7b48650"
 },
 "methods": {
  "all": "ec8813a92fec3e51bfc1f541b7e82718865d352a8bc6fc4331faaba60f7820d3",
  "warm": "0dca6b3a0a3ca8aeab5a8bf151c43c75f3d2b58b8b4d6db84f28b12fad367d75",
  "shoulder": "0dca6b3a0a3ca8aeab5a8bf151c43c75f3d2b58b8b4d6db84f28b12fad367d75",
  "cold": "f30d3c355a4acfd5a67b53f7d729086c8569bf29d84a4698727a6028c9c80c1d",
  "compare": "a5c738f3dec26fac6a8bd25fa82443453c78ff0225a236d4256661e6c50d8f1d"
 }
};
const PIN_CONCL = {
 "all": "5006d9c1e47d864125f84c55d56c2003ac23f1ba09e119ac4f44ac8ea212880b",
 "warm": "85f5363993e3df6209d208619ab47745f7711ece2d33c59c080560c6891d813c",
 "shoulder": "85f5363993e3df6209d208619ab47745f7711ece2d33c59c080560c6891d813c",
 "cold": "85f5363993e3df6209d208619ab47745f7711ece2d33c59c080560c6891d813c",
 "compare": "17f47b4c01384a22761fe71e364ebf099a3809011b4c0fcf2f6e1f147b5fd826"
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
