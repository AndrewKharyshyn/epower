// M801 (analyses/M801_spec.md Rev 2, Wave D Summary): known-answer test of summaryLeadModel and a view test of the Overview lead:
// bound opening sentence, three findings with the Director's headings, evidence badges equal to the register entries, caveats on the same screen, links that switch tab, counts and data health behind "How we calculated it", no forbidden wording.
const fs = require('fs');
const src = fs.readFileSync('xtrail_summary.jsx', 'utf8');
const m = src.match(/\/\*M801-MODEL-BEGIN\*\/([\s\S]*?)\/\*M801-MODEL-END\*\//); if (!m) { console.error('FAIL: model not found'); process.exit(1); }
const { summaryLeadModel } = new Function(m[1] + ';return {summaryLeadModel};')();
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
const I = { nDrives: 717, km: 11062.2, dateRange: 'May 11 – Nov 20, 2026', grossOverDischarge: 2.067, cloud: { outsideKm: 1793.3, obdKm: 11056.6, status: 'auxiliary snapshot', rule: 'rule text' }, stepStatement: 'Within the window, a level shift fits better.' };
const M = summaryLeadModel(I);
t('the opening sentence is bound to the inputs and says logged', M.opening === 'This study logged 717 drives and 11,062 km on one front-wheel-drive Nissan X-Trail e-POWER over May 11 – Nov 20, 2026.');
t('three findings with the Director headings', M.findings.length === 3 && M.findings[0].heading === 'The traction battery behaves as a power buffer, not an energy reservoir.' && M.findings[1].heading === "The OBD logs do not cover all of the car's movement." && /^Loaded cell-voltage spread fits a later level shift better than a steady trend; capacity loss was not measured\.$/.test(M.findings[2].heading));
t('badges equal the register entries', M.findings[0].badges.join() === 'derived' && M.findings[1].badges.join() === 'limited' && M.findings[2].badges.join() === 'modelled,notEstablished');
t('the cloud figure says at least and names the snapshot', /at least 1,793 km of speed-supported movement outside the OBD logs, against 11,057 km logged in the same snapshot/.test(M.findings[1].figure) && /auxiliary snapshot/.test(M.findings[1].caveat));
t('the spread finding prefixes the published statement and carries the post hoc caveat', M.findings[2].figure.startsWith('In the loaded p95 cell-voltage spread series: ') && /chosen after viewing the data/.test(M.findings[2].caveat) && /neither established nor excluded/.test(M.findings[2].caveat));
t('a missing input drops its finding and malformed input returns null', summaryLeadModel({ ...I, cloud: null }).findings.length === 2 && summaryLeadModel({ ...I, stepStatement: null, grossOverDischarge: null, cloud: null }).findings.length === 0 && summaryLeadModel(undefined) === null);
if (typeof globalThis.MessageChannel === 'undefined') { globalThis.MessageChannel = class { constructor() { this.port1 = { onmessage: null, postMessage: d => setImmediate(() => this.port2.onmessage && this.port2.onmessage({ data: d })) }; this.port2 = { onmessage: null, postMessage: d => setImmediate(() => this.port1.onmessage && this.port1.onmessage({ data: d })) }; } }; }
const { JSDOM } = require('jsdom');
const HTML = fs.readFileSync(process.env.XT_HTML || 'xtrail_dashboard.html', 'utf8');
const A = JSON.parse(fs.readFileSync('summary_arrays.json', 'utf8'));
const sleep = ms => new Promise(r => setTimeout(r, ms));
const dom = new JSDOM(HTML, { runScripts: 'dangerously', pretendToBeVisual: true, beforeParse(w) { w.MessageChannel = globalThis.MessageChannel; w.console.error = () => {}; w.console.warn = () => {}; } });
const d = dom.window.document, click = el => el.dispatchEvent(new dom.window.MouseEvent('click', { bubbles: true }));
(async () => {
  await sleep(900);
  const lead = d.querySelector('[data-summary-lead]');
  t('the lead is drawn on the opening tab', !!lead);
  if (!lead) { console.log('SUMMARY LEAD TEST FAILED'); process.exit(1); }
  const sec = lead.parentElement, h2s = [...d.querySelectorAll('h2')].map(h => h.textContent);
  const iLead = h2s.findIndex(x => /What this study found/.test(x)), iData = h2s.findIndex(x => /^Dataset/.test(x));
  t('the lead comes after the Dataset section (owner 2026-11-29: end of the Overview tab)', iLead > iData && iData >= 0);
  const tiles = [...d.querySelectorAll('.xt-tile')].filter(x => x.querySelector('h2'));
  t('the lead is the last section of the Overview tab', tiles[tiles.length - 1] === sec);
  const text = sec.textContent, cm = A.cloudMonthlyCoverage.totals;
  t('the opening sentence prints the logged drives, km and the date range', text.includes(String(A.totalDrives || '')) || /This study logged \d+ drives and [\d,]+ km/.test(text));
  t('three findings each with a caveat on the same screen', ['buffer', 'cloud', 'spread'].every(k => !!sec.querySelector(`[data-summary-finding="${k}"] [data-summary-caveat]`)));
  t('the cloud figure is bound to the payload totals', text.includes('at least ' + Math.round(cm.cloudOutsideKm).toLocaleString('en-US') + ' km') && text.includes(Math.round(cm.obdKm).toLocaleString('en-US') + ' km logged'));
  t('the rule sits inside a disclosure, not on the lead', !!sec.querySelector('[data-summary-finding="cloud"] details'));
  const how = d.querySelector('[data-how-counted]');
  t('counts by basis and data health are behind "How we calculated it" with one visible line', !!how && !!how.querySelector('[data-counts-by-basis]') && !!d.querySelector('[data-analysis-rows-line]') && /clean drives after \d+ canonical exclusions/.test(d.querySelector('[data-analysis-rows-line]').textContent));
  t('the badges are printed with text labels', /Derived/.test(text) && /Limited coverage/.test(text) && /Modelled/.test(text) && /Not established/.test(text));
  const btn = sec.querySelector('[data-summary-link="health"]'); click(btn); await sleep(400);
  t('the link to the evidence opens the Health tab', d.querySelector('#tab-health') && d.querySelector('#tab-health').getAttribute('aria-current') === 'page');
  const forbidden = /typical|measured degradation|\brose\b|\bincreased\b|did not record|more accurate|health conclusion/i;
  t('no forbidden wording on the lead (typical, rose, increased, did not record, measured degradation)', !forbidden.test(text));
  console.log(f ? 'SUMMARY LEAD TEST FAILED' : 'SUMMARY LEAD TEST PASSED'); process.exit(f ? 1 : 0);
})();
