// M806 (analyses/M806_spec.md Rev 2): reader guide on Charts, Distribution and Highway vs city. Every rendered section carries a sid and sits in exactly one group; entries hide when their section is absent; a click scrolls; the guide key is bound to the approved wording; the text of the three tabs (all five modes, guide removed) is byte-identical to the pre-change hash.
const fs = require('fs'), crypto = require('crypto'), cp = require('child_process');
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
const jsx = fs.readFileSync('xtrail_summary.jsx', 'utf8');
const m = jsx.match(/\/\*M806-GUIDE-BEGIN\*\/([\s\S]*?)\/\*M806-GUIDE-END\*\//);
const G = new Function(m[1] + '; return READER_GUIDES;')();
const all = Object.values(G).flatMap(g => g.groups.flatMap(x => x[1]));
t('each sid appears in exactly one group', new Set(all).size === all.length);
const words = JSON.stringify(G);
t('guide wording ladder: no typical, measured, proves, confirms, health, life', !/typical|measured|proves|confirms|degrad|battery life|health/i.test(words));
t('key wording: BMS estimate, not the driver display, not a capacity figure', /battery management system's own estimate/.test(G.charts.key[2]) && /not the driver-display percentage and not a capacity figure/.test(G.charts.key[2]));
if (typeof globalThis.MessageChannel === 'undefined') { globalThis.MessageChannel = class { constructor() { this.port1 = { onmessage: null, postMessage: d => setImmediate(() => this.port2.onmessage && this.port2.onmessage({ data: d })) }; this.port2 = { onmessage: null, postMessage: d => setImmediate(() => this.port1.onmessage && this.port1.onmessage({ data: d })) }; } }; }
const { JSDOM } = require('jsdom');
const HTML = fs.readFileSync(process.env.XT_HTML || 'xtrail_dashboard.html', 'utf8');
const sleep = ms => new Promise(r => setTimeout(r, ms));
const dom = new JSDOM(HTML, { runScripts: 'dangerously', pretendToBeVisual: true, beforeParse(w) { w.MessageChannel = globalThis.MessageChannel; w.console.error = () => {}; w.console.warn = () => {}; w.__scrolled = []; w.HTMLElement.prototype.scrollIntoView = function () { w.__scrolled.push(this.id); }; } });
const d = dom.window.document, click = el => el.dispatchEvent(new dom.window.MouseEvent('click', { bubbles: true }));
const tabBtn = n => [...d.querySelectorAll('nav.xt-nav button')].find(b => b.textContent.trim().toLowerCase() === n);
(async () => {
  await sleep(900);
  for (const tab of Object.keys(G)) {
    for (const mode of ['all', 'compare']) {
      click(tabBtn(tab)); await sleep(500);
      const cb = d.querySelector(`button[data-cohort-btn="${mode}"]`); if (cb && !cb.disabled) { click(cb); await sleep(500); }
      const guide = d.querySelector('[data-reader-guide]');
      t(`${tab}/${mode}: the guide is present and states the tab question`, !!guide && guide.textContent.includes(G[tab].intro));
      const tiles = [...d.querySelectorAll('.xt-tile')].filter(x => x.querySelector('h2') && !x.hasAttribute('data-reader-guide'));
      const unlabeled = tiles.filter(x => !/^sec-/.test(x.id) && x.parentElement.closest('.xt-tile') === null).map(x => x.querySelector('h2').textContent.slice(0, 50));
      const sids = tiles.filter(x => /^sec-/.test(x.id)).map(x => x.id.slice(4));
      t(`${tab}/${mode}: every rendered section carries a sid (${unlabeled.length} without)`, unlabeled.length === 0);
      const grouped = new Set(G[tab].groups.flatMap(x => x[1]));
      t(`${tab}/${mode}: every rendered sid is in a group`, sids.every(s => grouped.has(s)));
      const links = [...d.querySelectorAll('[data-guide-link]')];
      t(`${tab}/${mode}: every link target exists and shows the verbatim section title`, links.length > 0 && links.every(b => { const el = d.getElementById('sec-' + b.getAttribute('data-guide-link')); return el && el.querySelector('h2').textContent === b.textContent; }));
      t(`${tab}/${mode}: no link for a section that is not rendered`, links.every(b => sids.includes(b.getAttribute('data-guide-link'))) && links.length === sids.filter(s => grouped.has(s)).length);
      if (mode === 'all') { dom.window.__scrolled.length = 0; click(links[0]); t(`${tab}: a click scrolls to the section`, dom.window.__scrolled[0] === 'sec-' + links[0].getAttribute('data-guide-link')); }
    }
  }
  cp.execSync('node dump_tabs.js', { stdio: 'ignore' });
  const h = crypto.createHash('sha256');
  fs.readdirSync('tabtext').filter(x => /^(charts|distribution|highway_vs_city)__.*\.txt$/.test(x)).sort().forEach(x => { h.update('tabtext' + String.fromCharCode(92) + x); h.update(fs.readFileSync('tabtext/' + x)); });
  t('text of the three tabs (5 modes, guide removed) is byte-identical to the pre-change hash', h.digest('hex') === '2eca3f5e9de19cbb7f63715cdfe1041ffc4b0cbcbf5436e45536f8c64a774e21');
  console.log(f ? 'M806 READER GUIDE TEST FAILED' : 'M806 READER GUIDE TEST PASSED'); process.exit(f ? 1 : 0);
})();
