// M798 (analyses/M798_spec.md Rev 2): known-answer test of the pure model cellSpreadWeeklyModel and a view test of the weekly adjusted cell-spread chart:
// estimate rows first, weekly dots and support bars bound to the payload, the straight fit and the level-shift fit drawn as three segments with the jump at the step date, thin weeks open, the two cards bound to S.cellSpreadStep, no forbidden wording.
const fs = require('fs');
const src = fs.readFileSync('xtrail_summary.jsx', 'utf8');
const m = src.match(/\/\*M798-MODEL-BEGIN\*\/([\s\S]*?)\/\*M798-MODEL-END\*\//); if (!m) { console.error('FAIL: model not found'); process.exit(1); }
const { cellSpreadWeeklyModel } = new Function(m[1] + ';return {cellSpreadWeeklyModel};')();
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
const B0 = { frame: { firstDate: '2026-05-11', lastDate: '2026-05-31' }, stepDate: '2026-05-21', chartFloor: { drawChart: true },
  weeks: [{ weekStart: '2026-05-11', n: 12, days: 5, median: 10, thin: false, supportOnly: false }, { weekStart: '2026-05-18', n: 2, days: 2, median: null, thin: true, supportOnly: true }],
  fits: { lines: { L: [{ date: '2026-05-11', y: 9 }, { date: '2026-05-31', y: 13 }], S: { pre: [{ date: '2026-05-11', y: 9 }, { date: '2026-05-21', y: 10 }], post: [{ date: '2026-05-21', y: 14 }, { date: '2026-05-31', y: 15 }] } } } };
const M = cellSpreadWeeklyModel(B0);
t('weeks become points at the week middle with their support', M.pts.length === 2 && M.pts[0].n === 12 && Math.abs(M.pts[0].x - (Date.parse('2026-05-11T00:00:00Z') / 86400000 + 3.5)) < 1e-9);
t('a support-only week has no y value', M.pts[1].y === null && M.pts[1].supportOnly === true);
t('the level-shift fit has a jump at the step date (post starts above pre ends)', M.lines.Spost[0].x === M.lines.Spre[1].x && M.lines.Spost[0].y > M.lines.Spre[1].y);
t('the y range contains every plotted value', M.yLo < 9 && M.yHi > 15);
t('the draw flag follows the payload floor and malformed input degrades', M.draw === true && cellSpreadWeeklyModel({ ...B0, chartFloor: { drawChart: false } }).draw === false && cellSpreadWeeklyModel(undefined).draw === false && cellSpreadWeeklyModel(undefined).pts.length === 0);
if (typeof globalThis.MessageChannel === 'undefined') { globalThis.MessageChannel = class { constructor() { this.port1 = { onmessage: null, postMessage: d => setImmediate(() => this.port2.onmessage && this.port2.onmessage({ data: d })) }; this.port2 = { onmessage: null, postMessage: d => setImmediate(() => this.port1.onmessage && this.port1.onmessage({ data: d })) }; } }; }
const { JSDOM } = require('jsdom');
const HTML = fs.readFileSync(process.env.XT_HTML || 'xtrail_dashboard.html', 'utf8');
const A = JSON.parse(fs.readFileSync('summary_arrays.json', 'utf8')), P = A.cellSpreadWeekly, C = A.cellSpreadStep;
const sleep = ms => new Promise(r => setTimeout(r, ms));
const dom = new JSDOM(HTML, { runScripts: 'dangerously', pretendToBeVisual: true, beforeParse(w) { w.MessageChannel = globalThis.MessageChannel; w.console.error = () => {}; w.console.warn = () => {}; } });
const d = dom.window.document, click = el => el.dispatchEvent(new dom.window.MouseEvent('click', { bubbles: true }));
(async () => {
  await sleep(900);
  let host = null, tab = null;
  for (const b of [...d.querySelectorAll('button')].filter(b => /^[a-z][a-z &]+$/.test(b.textContent.trim()) && b.textContent.trim().length <= 40)) {
    click(b); await sleep(300); const e = d.querySelector('[data-csweek-rows]'); if (e) { host = e.parentElement; tab = b.textContent.trim(); break; }
  }
  t('the chart section is drawn on a tab (' + tab + ')', !!host); if (!host) { console.log('CELLSPREAD WEEKLY TEST FAILED'); process.exit(1); }
  const rows = host.querySelector('[data-csweek-rows]'), chart = host.querySelector('[data-csweek-chart]');
  t('the two estimate rows come before the chart', !!rows && (!chart || (rows.compareDocumentPosition(chart) & 4) !== 0));
  t('estimate rows print the payload slopes and the step', rows.textContent.includes(P.fits.L.slopeMvPerMonth.toFixed(2)) && rows.textContent.includes(P.fits.S.stepMv.toFixed(2)) && rows.textContent.includes(P.stepDate));
  t('the page names the authoritative object and the two-stage estimand', host.textContent.includes('degradationTrends.cellSpread') && /two-stage/.test(host.textContent));
  if (P.chartFloor.drawChart) {
    const wk = [...host.querySelectorAll('[data-csweek-week]')];
    t('one bar per week with n equal to the payload', wk.length === P.weeks.length && wk.every((w, i) => Number(w.getAttribute('data-csweek-n')) === P.weeks[i].n));
    t('a dot exists exactly for the weeks with a median', wk.every((w, i) => (w.querySelectorAll('circle').length === 1) === (P.weeks[i].median !== null)));
    t('three fit segments and a labelled step line', ['L', 'Spre', 'Spost'].every(k => !!host.querySelector(`[data-csweek-line="${k}"]`)) && !!host.querySelector('[data-csweek-stepline]') && /chosen after viewing the data/.test(host.textContent));
  }
  const pre = P.preStepFirstStage;
  const pe = host.querySelector('[data-csweek-pre]');
  t('the pre-step sensitivity sits beside the shift-fit row, bound to the payload, and names the disagreement', !!pe && pe.textContent.includes(pre.S.slopeMvPerMonth.toFixed(2)) && pe.textContent.includes(String(pre.nOutsidePreStepTRange)) && /disagree on whether the slope interval includes zero/.test(pe.textContent) && /neither is preferred/.test(pe.textContent) && rows.textContent.includes(pre.L.slopeMvPerMonth.toFixed(2)));
  const inc = c => c[0] <= 0 && c[1] >= 0, fi = P.fits, ag = host.querySelector('[data-csweek-agree]').textContent;
  const allAgree = inc(fi.L.ci95TwoStageDay) === inc(fi.L.ci95TwoStageWeekBlock) && inc(fi.S.ci95TwoStageDay) === inc(fi.S.ci95TwoStageWeekBlock) && inc(fi.S.stepCi95TwoStageDay) === inc(fi.S.stepCi95TwoStageWeekBlock);
  t('the agreement line is generated from the payload intervals', allAgree ? /agree on whether zero is included/.test(ag) : /differ on whether zero is included/.test(ag));
  t('the month-fixed-effects limit is printed beside the step row', !!host.querySelector('[data-csweek-fe]') && /not uniquely supported/.test(host.querySelector('[data-csweek-fe]').textContent));
  t('the authoritative object has a readable label', /single-stage cluster-robust fit to the raw series/.test(host.textContent));
  const early = host.querySelector('[data-csweek-card="early"]'), later = host.querySelector('[data-csweek-card="later"]');
  t('the Early fit card prints the published covariate models and says they are not the fits above', !!early && early.textContent.includes(C.models.M0_linear_released.est.toFixed(2)) && early.textContent.includes(C.models.M3_step.est.toFixed(2)) && /not the fits above/.test(early.textContent));
  const tv = C.confirmatory.terminalEvaluation.values;
  t('the Later check card names the prediction and the post hoc date', /raised level, flat slope/.test(later.textContent) && /step date itself was chosen after viewing the data/.test(later.textContent));
  t('the Later check card prints the terminal look, the post-step slope and the cutoff caveat', !!later && later.textContent.includes(tv.postStepSlope.est.toFixed(2)) && later.textContent.includes(C.confirmatory.cutoff) && /not the strictly later residual comparison/.test(later.textContent) && /Later looks are descriptive/.test(later.textContent));
  t('no forbidden wording (confirmed, proven, degradation proves, ageing, health)', !/confirmed|proven|proves|\bageing\b|battery health/i.test(host.textContent));
  console.log(f ? 'CELLSPREAD WEEKLY TEST FAILED' : 'CELLSPREAD WEEKLY TEST PASSED'); process.exit(f ? 1 : 0);
})();
