// test_m874_layout.js (M874, analyses/M874_spec.md Rev 2, B1 and B2; layout only): (B1) in the regeneration "Both (side by side)" speed view no two value labels overlap
// (boxes from x, y and text length), every plotted value stays in DOM text (label or <title>); (B2) the last tick label of the Ambient temperature oscillation chart ends inside the viewBox.
const fs = require('fs'); const { JSDOM } = require('jsdom');
if (typeof globalThis.MessageChannel === 'undefined') { globalThis.MessageChannel = class { constructor() { this.port1 = { onmessage: null, postMessage: d => setImmediate(() => this.port2.onmessage && this.port2.onmessage({ data: d })) }; this.port2 = { onmessage: null, postMessage: d => setImmediate(() => this.port1.onmessage && this.port1.onmessage({ data: d })) }; } }; }
const html = fs.readFileSync(process.env.XT_HTML || 'xtrail_dashboard.html', 'utf8');
let fails = 0; const ok = (label, c) => { console.log((c ? 'PASS ' : 'FAIL ') + label); if (!c) fails++; };
const dom = new JSDOM(html, { runScripts: 'dangerously', pretendToBeVisual: true, beforeParse(w) { w.MessageChannel = globalThis.MessageChannel; w.console.error = () => {}; w.console.warn = () => {}; } });
const d = dom.window.document, sleep = ms => new Promise(r => setTimeout(r, ms)), click = el => el.dispatchEvent(new dom.window.MouseEvent('click', { bubbles: true }));
(async () => {
  await sleep(1000);
  const tabs = [...d.querySelectorAll('button')];
  click(tabs.find(b => b.textContent.trim().toLowerCase() === 'charts')); await sleep(600);
  const both = d.querySelector('[data-regen-stratum="both"]'); ok('side-by-side button present', !!both); if (!both) process.exit(1);
  click(both); await sleep(400);
  const panel = d.querySelector('[data-regen-v2="panel"][data-regen-view="efficiency"]'); ok('speed view panel', !!panel); if (!panel) process.exit(1);
  const labs = [...panel.querySelectorAll('[data-regen-dot-label="speed"]')].map(t => ({ x: +t.getAttribute('x'), y: +t.getAttribute('y'), w: t.textContent.length * 4.7 + 1, t: t.textContent }));
  ok('labels drawn', labs.length > 0);
  let overlap = 0; for (let i = 0; i < labs.length; i++) for (let j = i + 1; j < labs.length; j++) { const a = labs[i], b = labs[j]; if (Math.abs(a.x - b.x) < (a.w + b.w) / 2 && Math.abs(a.y - b.y) < 8) overlap++; }
  ok('no two value labels overlap in the side-by-side speed view (' + overlap + ' overlaps)', overlap === 0);
  const groups = [...panel.querySelectorAll('svg g')].filter(g => g.querySelector(':scope > title') && g.querySelector(':scope > circle'));
  ok('every plotted dot keeps its value in <title> text', groups.length > 0 && groups.every(g => /:\s*-?[\d.]+ %/.test(g.querySelector('title').textContent)));
  click(tabs.find(b => b.textContent.trim().toLowerCase() === 'thermal')); await sleep(600);
  const sq = d.querySelector('[data-ambient-sequence]'); ok('ambient sequence chart found', !!sq);
  if (sq) { const svg = sq.querySelector('svg'), vb = svg.getAttribute('viewBox').split(' ').map(Number); const ts = [...svg.querySelectorAll('text')].filter(t => /^\d{4}-\d{2}$/.test(t.textContent)); const t = ts[ts.length - 1];
    const x = +t.getAttribute('x'), end = t.getAttribute('text-anchor') === 'end'; ok('last date tick label ends inside the viewBox (' + t.textContent + ')', ts.length > 0 && (end ? x : x + t.textContent.length * 4.4) <= vb[2] - 10 + 0.01); }
  process.exit(fails ? 1 : 0);
})();
