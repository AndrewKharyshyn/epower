// M811 (analyses/M811_spec.md Rev 2): per-statement evidence links on the Conclusions tab, final navigation guard and digit-masked text guard.
// M876: highway vs city re-pinned (speed-band legend now >= 60 km/h; the threshold of the start-ratio sentence is bound to the payload).
// Run `node dump_tabs.js` first. Pins = digit-masked text of the M810 build (digits and number runs become #, so an ingestion that only changes numbers does not break it; any wording change does and must be repinned deliberately).
const fs = require('fs'), crypto = require('crypto');
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
const H = x => crypto.createHash('sha256').update(x).digest('hex');
const MODES = ['all', 'warm', 'shoulder', 'cold', 'compare'];
// M910: the thermal pins were re-pinned after the SoC-ceiling and linked-SoC-episode charts (analyses/M910_spec.md; old pins reproduced from the origin/main build, difference is pure insertion).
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
  "all": "0aa4802b31fe4da0c436cbddd663a2ca3d76a4789282a5b8f82f0b45be77c571",
  "warm": "3754694c4f80f6a14a4f4781d7e9c09cfbff6b62cefdb669d54eb134f97f857c",
  "shoulder": "5942ad27599780795b8a13c5cc0cd6efe83b3e4746c3b07a839893055ad26f36",
  "cold": "9286ab56d36094d7b9894e195b15a7746f88c1bea64dd1dc5f6da77b006ada71",
  "compare": "6cff5b8d787b14915e25af371db69575828467100935f7e79ce0e52f55e7f77f"
 },
 "charts": {
  "all": "c6c01d4b2d5823eeb99836edf92291cc3319299e37e117cbb204d64a874611e8",
  "warm": "477ee36e327f14fa6e7d46df9c8a0720099e0cacbb49c5964651cc336c2f613c",
  "shoulder": "fa67d4a4f588d0625c3f37ddf5f0b18ae90d13617676aacdbe7feedc333c2022",
  "cold": "ac471fad4136d09648467391d6a854e3a875ec42b4f8b7f8767606a79d5f8f1e",
  "compare": "286fd6030b738bc26d2da53ef37be6b58d314d7e18e7d82905241d998f0550bb"
 },
 "fuel": {
  "all": "3d3178d8c8e849205935d14ba05a16d3e2585f083ebf7ee826a0fcecb8285866",
  "warm": "1de46a099aa96b74ec73cd240522d351e2c2d23857a6483bb22970929037f164",
  "shoulder": "9f446a0ce9bc2faa35dae9d5aa56315fb838432b7bd8acead4a0f2cc41d37ac7",
  "cold": "96f541933352ef470c1ecd547d1ae961c8830fe6dfb6a31d254d5ff8e13ed353",
  "compare": "3ba2eb020fc73962ff3343fecaa0dc2f4a84a88271208a2d831b6778cad504bc"
 },
 "distribution": {
  "all": "eccc6ed19f731d0a143607ec583c75908d3612dbb06f08ae92a099456b9d2bd8",
  "warm": "6a353f5d06bb4919587087555a1f2a5b0963aa4c9e254578f583bd5b899c4f29",
  "shoulder": "a68b86c41f15fea8138620633ddfa21f4b5311d2d152e1bca54bb999132d7d37",
  "cold": "503c7d79c276a264c7947cb2a2fdd7eacbda64f0cfcdfa202572bdf42e9811e3",
  "compare": "114a786112bb486f8b4ab8197c620c294c37a823ea28f91e1df18e021af61985"
 },
 "highway vs city": {
  "all": "ca304cb3b4ace2f559c003ffa6a7119064efa38f655f8f6521d1e820a87447cf",
  "warm": "f3daf3f7b25f021526ac2baa734e02073472cce1cb2235c817a5def831d7234e",
  "shoulder": "67d1a56a7452cb5d0cf1fc523af682b0073036dec6d17984d08ee3d8628d5189",
  "cold": "191c17d6e9a279eb8f5e86f49e4126a1f5d7c5956b952b5d73e843608e8ef371",
  "compare": "e3298dd399bdf7f6ce370f15bc48a1b7170aa076d743e6c58d03ec5370a4f341"
 },
 "thermal": {
  "all": "76ce3ed267e3a5e4a941fb540aa6f9955edd6ac9559a15810e4147ec2d1aa16b",
  "warm": "4b00907c515f3d2908bec02d38e5ffe34d766e330f32039cdc0335b8a211d27e",
  "shoulder": "4b00907c515f3d2908bec02d38e5ffe34d766e330f32039cdc0335b8a211d27e",
  "cold": "c6bee41542c10dad89d60749270cb022ef57a29bb2fea02c2bab048bfd764d04",
  "compare": "dcbbcb3bf0d98d016de746e2514c2368555d5cbad443af9ed4904ba2d2ac9de3"
 },
 "records": {
  "all": "7f4957a3fa385b5f0e41d368817ccee70eb051fc984e09baca50169ef37a9766",
  "warm": "36e85bde30724c88e318697d63d01caab287c852c857f996404bd4d73f2bb1dc",
  "shoulder": "36e85bde30724c88e318697d63d01caab287c852c857f996404bd4d73f2bb1dc",
  "cold": "36e85bde30724c88e318697d63d01caab287c852c857f996404bd4d73f2bb1dc",
  "compare": "40f1751ba73c464e25909eee7eebe5cc4aa35d60b1a9d119afaa694adbacd3ed"
 },
 "health": {
  "all": "9f0c05e0196303ea49f71584a2aa8af242c81e1737aa7b75859d94b4d3de130f",
  "warm": "8488cb66e834ce5c3b2ef3429a68f3fd8ecee1d551ef1c8cb28ab2e1565daa51",
  "shoulder": "8488cb66e834ce5c3b2ef3429a68f3fd8ecee1d551ef1c8cb28ab2e1565daa51",
  "cold": "8488cb66e834ce5c3b2ef3429a68f3fd8ecee1d551ef1c8cb28ab2e1565daa51",
  "compare": "168e0f5321ded4c09b496b69c5b1c844ba8aba2fff83926d117b5a248a9da041"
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
 "all": "fb75e57bd7288bb43557fc823ec7136524dfd4a7243e422b6318784853386f77",
 "warm": "3fcd339e9aa989a2da4e24bc4d2aa3b4b4a13374a6a2994a80107f1781704c0f",
 "shoulder": "3fcd339e9aa989a2da4e24bc4d2aa3b4b4a13374a6a2994a80107f1781704c0f",
 "cold": "3fcd339e9aa989a2da4e24bc4d2aa3b4b4a13374a6a2994a80107f1781704c0f",
 "compare": "e71d365b34dcfdf3c55a6f2a86341c83533ec2f6cf63bbf31f5a563dd2b6df25"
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
