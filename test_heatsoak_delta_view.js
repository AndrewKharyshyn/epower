// M797 (analyses/M797_spec.md Rev 2): known-answer test of the pure models heatSoakDeltaModel / heatSoakDumbbellModel and a view test of the heat-soak delta chart:
// one dot per gap bin bound to the payload, set switch (All gaps / set C / set B) with coverage, n printed per bin, no interval below the support rule, dumbbell values bound to S.heatSoakGapSensitivity, no forbidden wording.
const fs = require('fs');
const src = fs.readFileSync('xtrail_summary.jsx', 'utf8');
const m = src.match(/\/\*M797-MODEL-BEGIN\*\/([\s\S]*?)\/\*M797-MODEL-END\*\//); if (!m) { console.error('FAIL: model not found'); process.exit(1); }
// M855: the marked block now also holds the JSX component HeatSoakDots; only the pure models are evaluated here.
const { heatSoakDeltaModel, heatSoakDumbbellModel } = new Function(m[1].slice(m[1].indexOf('function heatSoakDeltaModel')) + ';return {heatSoakDeltaModel,heatSoakDumbbellModel};')();
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
const cl = (n, med, ci) => ({ n, days: n, median: med, p25: med - 2, p75: med + 2, ci95: ci || null, supported: !!ci, countListOnly: n < 10, fewPairs: false, values: n < 10 ? [1, 2] : null });
const D = { setLabels: { A: 'All gaps', C: 'C', B: 'B' }, coverage: { A: { pairs: 10, share: 1 }, C: { pairs: 8, share: 0.8 }, B: { pairs: 5, share: 0.5 } },
  bins: [{ label: '0-1 h', sets: { A: cl(30, 0, [0, 1]), C: cl(20, 0, [0, 1]), B: cl(3, 0) } }, { label: '6-12 h', sets: { A: cl(12, -9), C: cl(12, -13), B: cl(12, -12) } }] };
const M = heatSoakDeltaModel(D, 'A');
t('one row per bin with the payload n and median', M.rows.length === 2 && M.rows[0].n === 30 && M.rows[1].med === -9);
t('the interval is carried only where the payload has it', Array.isArray(M.rows[0].ci) && M.rows[1].ci === null);
t('a count-list cell is flagged and ignored by the axis', heatSoakDeltaModel(D, 'B').rows[0].listOnly === true && heatSoakDeltaModel(D, 'B').lo <= -12 + -2);
t('the axis always includes zero', M.lo <= 0 && M.hi >= 0);
t('coverage is bound to the payload', M.cover.pairs === 10 && heatSoakDeltaModel(D, 'B').cover.pct === 50);
const D2 = { ...D, sensitivityAllSensors: { bins: [{ pairsChangedVsPrimary: 7, sets: { A: cl(30, -1, [-1, 0]), C: cl(20, -1), B: cl(3, -1) } }, { pairsChangedVsPrimary: 2, sets: { A: cl(12, -10), C: cl(12, -10), B: cl(12, -10) } }] } };
t('the sensitivity convention swaps the cells and carries the changed-pair count', heatSoakDeltaModel(D2, 'A', 'allSensors').rows[0].med === -1 && heatSoakDeltaModel(D2, 'A', 'allSensors').rows[0].changed === 7 && heatSoakDeltaModel(D2, 'A', 'primary').rows[0].med === 0 && heatSoakDeltaModel(D2, 'A').rows[0].changed === null);
t('without a sensitivity block the model falls back to the primary', heatSoakDeltaModel(D, 'A', 'allSensors').rows[0].med === 0);
t('an unknown set or malformed input degrades', heatSoakDeltaModel(D, 'Z').rows.length === 0 && heatSoakDeltaModel(undefined, 'A').rows.length === 0);
const G = { bins: [{ label: '0-1 h', allPairs: { med: 1, nAmb: 5 }, B: { med: 1, nAmb: 4, days: 3, supported: false } }, { label: '6-12 h', allPairs: { med: 0.35, nAmb: 66 }, B: { med: 0.27, nAmb: 32, days: 29, supported: true, shiftPp: 8.1, ci95Pp: [2.85, 17.97], verdict: 'material' } }] };
const DB = heatSoakDumbbellModel(G);
t('the dumbbell keeps only bins whose set B cell is supported', DB.rows.length === 1 && DB.rows[0].label === '6-12 h' && DB.rows[0].shift === 8.1 && DB.rows[0].nA === 66);
t('malformed dumbbell input degrades', heatSoakDumbbellModel(undefined).rows.length === 0);
if (typeof globalThis.MessageChannel === 'undefined') { globalThis.MessageChannel = class { constructor() { this.port1 = { onmessage: null, postMessage: d => setImmediate(() => this.port2.onmessage && this.port2.onmessage({ data: d })) }; this.port2 = { onmessage: null, postMessage: d => setImmediate(() => this.port1.onmessage && this.port1.onmessage({ data: d })) }; } }; }
const { JSDOM } = require('jsdom');
const HTML = fs.readFileSync(process.env.XT_HTML || 'xtrail_dashboard.html', 'utf8');
const A = JSON.parse(fs.readFileSync('summary_arrays.json', 'utf8')), P = A.heatSoakDelta, GS = A.heatSoakGapSensitivity;
const sleep = ms => new Promise(r => setTimeout(r, ms));
const dom = new JSDOM(HTML, { runScripts: 'dangerously', pretendToBeVisual: true, beforeParse(w) { w.MessageChannel = globalThis.MessageChannel; w.console.error = () => {}; w.console.warn = () => {}; } });
const d = dom.window.document, click = el => el.dispatchEvent(new dom.window.MouseEvent('click', { bubbles: true }));
(async () => {
  await sleep(900);
  let host = null, tab = null;
  for (const b of [...d.querySelectorAll('button')].filter(b => /^[a-z][a-z &]+$/.test(b.textContent.trim()) && b.textContent.trim().length <= 40)) {
    click(b); await sleep(300); const e = d.querySelector('[data-heatsoak-delta]'); if (e) { host = e; tab = b.textContent.trim(); break; }
  }
  t('the delta chart is drawn on a tab (' + tab + ')', !!host); if (!host) { console.log('HEATSOAK DELTA TEST FAILED'); process.exit(1); }
  for (const k of ['A', 'C', 'B']) {
    click(host.querySelector(`[data-delta-set="${k}"]`)); await sleep(150);
    const bins = [...host.querySelectorAll('[data-delta-bin]')];
    t(k + ': six bins whose n equals the payload', bins.length === P.bins.length && bins.every((b, i) => Number(b.getAttribute('data-delta-n')) === P.bins[i].sets[k].n));
    t(k + ': coverage printed from the payload', host.querySelector('[data-delta-coverage]').textContent.includes(P.coverage[k].pairs + ' of ' + P.reconciliation.pairs));
    const nDots = host.querySelectorAll('[data-delta-bin] circle').length, want = P.bins.filter(b => !b.sets[k].countListOnly && b.sets[k].median !== null).length;
    t(k + ': one dot per bin with a median (' + want + ')', nDots === want);
  }
  const S0 = P.sensitivityAllSensors;
  t('the primary convention is named on the page', /first logged grid second/.test(host.querySelector('[data-delta-conv-note]').textContent));
  click(host.querySelector('[data-delta-conv="allSensors"]')); await sleep(150);
  const sbins = [...host.querySelectorAll('[data-delta-bin]')];
  t('sensitivity: six bins whose n equals the payload sensitivity', sbins.length === S0.bins.length && sbins.every((b, i) => Number(b.getAttribute('data-delta-n')) === S0.bins[i].sets.B.n));
  const cn = host.querySelector('[data-delta-conv-note]').textContent;
  t('sensitivity: the note prints the changed-pair total and the sensitivity label, not "corrected"', cn.includes(S0.pairsChangedTotal + ' of ' + S0.pairsUsed + ' pairs') && /sensitivity/.test(cn) && !/correct|more accurate|true value/i.test(cn));
  click(host.querySelector('[data-delta-conv="primary"]')); await sleep(150);
  const db = host.querySelector('[data-delta-dumbbell]'); const wantDb = GS.bins.filter(b => b.B && b.B.supported).length;
  t('the dumbbell has one row per supported set-B bin (' + wantDb + ')', !!db && db.querySelectorAll('[data-delta-db-row]').length === wantDb);
  const b612 = GS.bins.find(b => /^6/.test(b.label)); const note = db ? db.querySelector('[data-delta-db-note]').textContent : '';
  t('the 6-12 h annotation prints the M751 shift and interval, not a bare pair of numbers', note.includes('shift ' + b612.B.shiftPp + ' pp') && note.includes('[' + b612.B.ci95Pp[0] + ', ' + b612.B.ci95Pp[1] + ']') && /lower bound/.test(note));
  const txt = host.textContent;
  t('the note says spread is not an interval and no contrast is drawn', /spread, not an interval/.test(txt) && /No contrast between sets is drawn/.test(txt));
  t('no forbidden wording (typical, parked, parking consistent, car stood still, measured)', !/typical|parking.consistent|stood still|measured|\bparked\b/i.test(txt));
  console.log(f ? 'HEATSOAK DELTA TEST FAILED' : 'HEATSOAK DELTA TEST PASSED'); process.exit(f ? 1 : 0);
})();
