// M1013: pins re-pinned (fuel headline row order and labels); old pins are the ones that pass on the origin/main build.
// M1013: pins re-pinned (fuel headline row order and labels); old pins are the ones that pass on the origin/main build.
// M1012: pins re-pinned (audit 2026-12-31 wording corrections and corrected peak table); old pins are the ones that pass on the origin/main build.
// M1012: pins re-pinned (audit 2026-12-31 wording corrections and corrected peak table); old pins are the ones that pass on the origin/main build.
// M999: pins re-pinned for the integration-rule switch (data-bound figures, the zero-crossing totals beside throughput / GTC / FCE, the rule-choice sentence; analyses/M999_spec.md); old pins differ only there.
// M802 (analyses/M802_spec.md Rev 2, Wave D Conclusions): structure test. Statement source (text, status, metric) is byte-identical to the pre-M802 hashes; synthesis comes before the register; the register is collapsed and opens on a link click; every GeneralGroup links to an existing register group.
// M981: pins re-pinned (wording: plainer text, unsupported claims withdrawn (analyses/M981_spec.md)); old pins reproduced from the origin/main build.
// M980: pins re-pinned (SoC ceiling wording, Records 130+ note, rpm-unknown charge note (analyses/M980_spec.md)); old pins reproduced from the origin/main build.
// M977: statement pins re-pinned (plainer wording (analyses/M977_spec.md)); the old pins were reproduced from the committed M976 source.
// M957: pins re-pinned (value-consistency wording, fuel table and regeneration line (analyses/M957_spec.md)); old pins reproduced from the origin/main build.
// M960: pins re-pinned (energy-balance closure term wording); old pins reproduced from the origin/main build.
// M956: pins re-pinned after the text-consistency wording changes (analyses/M956_spec.md); old pins reproduced from the origin/main build.
// M977: pins re-pinned for the plainer wording (analyses/M977_spec.md, M977_changes.md).
const fs = require('fs'), crypto = require('crypto');
const src = fs.readFileSync('xtrail_summary.jsx', 'utf8').split('\n');
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
const idx = (re, from = 0) => { for (let i = from; i < src.length; i++) if (re.test(src[i])) return i; return -1; };
const hash = lines => crypto.createHash('sha256').update(lines.filter(x => !/^\s*<\/?(Evidence|General)Group/.test(x)).join('\n').replace(/ items=\{\[.*?\]\} \/>/g, ' />'), 'utf8').digest('hex');
const tab = idx(/tab==="conclusions"&&/);
const gg1 = idx(/<GeneralGroup title=/, tab), eg1 = idx(/<EvidenceGroup title=/, tab);
const lastIdx = (re, from, to) => { let r = -1; for (let i = from; i < to; i++) if (re.test(src[i])) r = i; return r; };
const regEnd = lastIdx(/^\s*<\/EvidenceGroup>/, eg1, eg1 + 400), genEnd = lastIdx(/^\s*<\/GeneralGroup>/, gg1, gg1 + 100);
t('synthesis comes before the register in the source', gg1 > 0 && eg1 > gg1);
t('register statements (text, status, metric) are pinned (M802 hashes, re-pinned by M803, M804, M805, M813, M817, M818 and M819)', hash(src.slice(eg1, regEnd + 1)) === 'aa1e762fb87219b7b96fe44c9b109736f0dd47010c258d26ad80500125448d50');
t('synthesis statements (text, status, metric) are pinned (M802 hashes, re-pinned by M803, M804 and M805)', hash(src.slice(gg1, genEnd + 1)) === 'b8e179099386379ad44e6777a6503e82cd871a97f05bd0c2b0889f25d55af4f7');
const regTitles = src.slice(eg1, regEnd + 1).map(x => (x.match(/<EvidenceGroup title="([^"]+)"/) || [])[1]).filter(Boolean);
const gens = src.slice(gg1, genEnd + 1).map(x => x.match(/<GeneralGroup title="([^"]+)" evidence=\{\["([^"]+)"\]\}>/)).filter(Boolean);
const nGen = src.slice(gg1, genEnd + 1).filter(x => /<GeneralGroup title=/.test(x)).length;
t('10 register groups and 12 synthesis groups', regTitles.length === 10 && nGen === 12);
t('every synthesis group has a link and its target is a register group', gens.length === nGen && gens.every(g => regTitles.includes(g[2])));
if (typeof globalThis.MessageChannel === 'undefined') { globalThis.MessageChannel = class { constructor() { this.port1 = { onmessage: null, postMessage: d => setImmediate(() => this.port2.onmessage && this.port2.onmessage({ data: d })) }; this.port2 = { onmessage: null, postMessage: d => setImmediate(() => this.port1.onmessage && this.port1.onmessage({ data: d })) }; } }; }
const { JSDOM } = require('jsdom');
const HTML = fs.readFileSync(process.env.XT_HTML || 'xtrail_dashboard.html', 'utf8');
const sleep = ms => new Promise(r => setTimeout(r, ms));
const dom = new JSDOM(HTML, { runScripts: 'dangerously', pretendToBeVisual: true, beforeParse(w) { w.MessageChannel = globalThis.MessageChannel; w.console.error = () => {}; w.console.warn = () => {}; w.HTMLElement.prototype.scrollIntoView = function () { w.__scrolled = this.id; }; } });
const d = dom.window.document, click = el => el.dispatchEvent(new dom.window.MouseEvent('click', { bubbles: true }));
(async () => {
  await sleep(900);
  click([...d.querySelectorAll('button')].find(b => b.textContent.trim().toLowerCase() === 'conclusions')); await sleep(500);
  const h2 = [...d.querySelectorAll('h2')].map(h => h.textContent);
  const iS = h2.findIndex(x => /What the evidence supports/.test(x)), iR = h2.findIndex(x => /^Evidence register/.test(x));
  t('the synthesis section precedes the evidence register section', iS >= 0 && iR > iS);
  t('the old titles are gone', !h2.some(x => /General Conclusions|What Was Observed and What Remains Inferred/.test(x)));
  const det = d.querySelector('[data-register-details]');
  t('the register is collapsed by default', !!det && !det.open);
  const caveat = d.querySelector('[data-conclusions-caveat]');
  t('the legend and the one-line caveat sit above the synthesis', !!caveat && /evidence tier, not a confidence level/.test(caveat.textContent) && /Derived/.test(caveat.textContent) && /Not established/.test(caveat.textContent));
  const links = [...d.querySelectorAll('[data-evidence-link]')];
  t('all 12 synthesis groups show an evidence link', d.querySelectorAll('[data-evidence-links]').length === 12 && links.length === 12);
  const target = links.find(b => b.getAttribute('data-evidence-link') === 'Battery-health indicators'); click(target); await sleep(200);
  t('a link click opens the register and scrolls to the group', det.open && dom.window.__scrolled === 'reg-battery-health-indicators' && !!d.getElementById('reg-battery-health-indicators'));
  const text = d.getElementById('reg-battery-health-indicators') ? d.getElementById('reg-battery-health-indicators').textContent : '';
  t('the register group carries its entries after opening', text.length > 200);
  const syn = d.querySelector('[data-conclusions-caveat]').parentElement.textContent;
  t('no new wording of stable, no degradation or battery life in the lead and caveat', !/\bstable\b|no degradation|battery life|\btypical\b|\bproven\b/i.test(d.querySelector('[data-section-lead]') ? d.querySelector('[data-section-lead]').textContent + caveat.textContent : caveat.textContent));
  // M803 (spec Rev 2): W1 tier, W2 bound cold-coverage sentence, W3 removed second-vehicle entry, no stale wording
  const A = JSON.parse(fs.readFileSync('summary_arrays.json', 'utf8')), cm = A.cohortMeta.cold, rg = A.ambientTable.rangeC;
  const all = d.getElementById('root').textContent;
  t('the cold-coverage sentence is bound to cohortMeta.cold and the ambient floor', all.includes('The Cold thermal class is observed on ' + cm.observed + ' drives on ' + cm.nDaysObserved + ' days (' + cm.dateFrom + ' to ' + cm.dateTo + ') and is exploratory; ' + cm.routeMix.urban + ' % of them are urban by drive type and account for ' + cm.routeMixKm.urban + ' % of the Cold-class distance (rounded). No drive has a recorded start ambient below ' + rg[0] + ' °C'));
  t('the stale winter, single-season and second-vehicle wordings are gone', !/highest-priority gap|single-season|sparse second-vehicle|consistent with the primary vehicle|e-4ORCE AWD appears only/.test(all));
  const reg = d.querySelector('[data-register-group="Validation, uncertainty & evidence limits"]');
  t('the regime-sequencing register entry carries the Derived badge', !!d.getElementById('root') && /Operating-regime sequencing is not memoryless[\s\S]{0,40}Derived/.test(all));
  // M804 (spec Rev 2): bound cold wording, coldNote follows inferenceAvailable, no-data rule agrees with the payload
  const rec = (r => r.former || r)(A.records.find(r => r.metric === 'Battery temp min'));      // M976: the lowest logged reading is the former value of the row when the support rule shows another one
  t('the coldest probe sentence is bound to the records row', all.includes('The coldest single pack-probe reading logged was ' + rec.value) && all.includes('(drive ' + rec.drive) && /pack behaviour below that is not observed/.test(all));
  t('the cold note names the observed Cold class as exploratory when inference is available', cm.inferenceAvailable === true && all.includes(cm.observed + ' observed drives on ' + cm.nDaysObserved + ' days (' + cm.dateFrom + ' to ' + cm.dateTo + '); exploratory') && !/below the minimum support \(descriptive only/.test(all));
  const sz = A.ambientTable.rows.filter(r => r.m != null && r.m < 0);
  t('the sub-zero start count is bound to the ambient rows', all.includes(sz.length + ' recorded sub-zero starts on ' + new Set(sz.map(r => r.d)).size + ' day'));
  const minN = A.seasonalCharts._meta.cohortSuppressedBelowMinSupport.minDrivesForStatistics;
  const mm = /const COHORT_MIN_SUPPORT_DRIVES = (\d+);/.exec(src.join(String.fromCharCode(10)));
  t('the page no-data rule (COHORT_MIN_SUPPORT_DRIVES) equals the payload minimum, so it agrees with inferenceAvailable', !!mm && Number(mm[1]) === minN);
  console.log(f ? 'CONCLUSIONS STRUCTURE TEST FAILED' : 'CONCLUSIONS STRUCTURE TEST PASSED'); process.exit(f ? 1 : 0);
})();
