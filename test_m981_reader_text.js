// M981 (analyses/M981_spec.md Rev 1): readerBasis removes only hashes, milestone codes and their labels from the live basis strings (any other lost word fails), and the reworded sentences bind to the payload.
const fs = require('fs'), path = require('path'), os = require('os'), cp = require('child_process');
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
const src = fs.readFileSync(path.resolve('xtrail_summary.jsx'), 'utf8'), A = JSON.parse(fs.readFileSync(path.resolve('summary_arrays.json'), 'utf8'));
const m = src.match(/function readerBasis\(s\)\{[\s\S]*?\n  \.replace\([^\n]*; \}/);
t('readerBasis is in the source', !!m);
const rb = new Function(m[0] + '; return readerBasis;')();
const C = A.cloudCrossChecks, N = A.cloudSignalLookup.provenance.notes;
const LIVE = [C.basis, C.x1LoggedDistance.basisLabel, C.x2BetweenDriveLogging.basisLabel, C.x3Ambient.basisLabel, C.x4Timestamps.basisLabel, N.X1.basisLabel, N.X2.basisLabel, N.X3.basisLabel, N.X4.basisLabel,
  A.cloudMonthlyCoverage.status, A.gradeClassShares.basis, A.heatSoakGapSensitivity.basis, A.generatorTractionRecon.gtrClosure._staleness];
// independent oracle: word lists. Allowed to leave: hashes, milestone codes, and the labels that belong to them. One ruled replacement: the note X2 wording.
const X2 = 'note X2 from an earlier version of the per-drive table, same drives', X2OLD = /note X2 from the identical drive set on master [0-9a-f]{8}/g;
const isHash = w => /^[0-9a-f]{8,64}$/.test(w) && /\d/.test(w), isCode = w => /^M\d+[a-z]?$/.test(w), LABEL = new Set(['master', 'MD5', 'sha256', 'DEM', 'manifest', 'stage']);
const words = s => s.split(/[^A-Za-z0-9_\/-]+/).filter(Boolean);
function lost(full, shown) { // words of `full` that are not in `shown`, in order; null if `shown` has a word that `full` has not
  const a = words(full.replace(X2OLD, X2)), b = words(shown), out = []; let j = 0;
  for (const w of a) { if (j < b.length && b[j] === w) j++; else out.push(w); }
  return j === b.length ? out : null;
}
const clean = l => l !== null && l.every(w => isHash(w) || isCode(w) || LABEL.has(w)) && (l.length === 0 || l.some(w => isHash(w) || isCode(w)));
LIVE.forEach((s, i) => { const l = lost(s, rb(s)); t('live string ' + i + ': only hashes, codes and their labels leave: ' + JSON.stringify(l), clean(l)); });
t('no hash is left in any live string', LIVE.every(s => !words(rb(s)).some(isHash)));
t('no empty bracket, double space or dangling separator', LIVE.every(s => !/\(\s*[;,)]|  | [;,]/.test(rb(s))));
t('the note X2 caveat is shown', LIVE.filter(s => /note X2/.test(s)).length > 0 && LIVE.filter(s => /note X2/.test(s)).every(s => rb(s).includes(X2)));
t('a string without a hash is unchanged', ['auxiliary; not an article figure', 'export span 2026-05-10 to 2026-12-14 (878 drives)', A.cloudSignalLookup.basis].every(s => rb(s) === s) && rb(null) === '');
t('the check itself fails when a caveat word is dropped', !clean(lost('refreshed on 878 drives (master 91c147b1; first run only)', 'refreshed on 878 drives')) && !clean(lost(C.x1LoggedDistance.basisLabel, 'basis: refreshed on 878 drives')));
// rendered text
const d = fs.mkdtempSync(path.join(os.tmpdir(), 'xt_m981_')); fs.mkdirSync(path.join(d, 'tabtext'));
cp.execFileSync(process.execPath, [path.resolve('dump_tabs.js')], { cwd: d, env: Object.assign({}, process.env, { XT_HTML: process.env.XT_HTML || path.resolve('xtrail_dashboard.html') }), stdio: 'ignore' });
const T = fs.readdirSync(path.join(d, 'tabtext')).filter(n => n.endsWith('__all.txt')).map(n => fs.readFileSync(path.join(d, 'tabtext', n), 'utf8')), has = s => T.some(x => x.includes(s));
const H = A.highSpeedEngineLoad, D = H.discharge, q = H.steadyDischargeCurrent;
t('Conclusions: the engine load binds to the block', has(`transient blending, at a mean calculated engine load of ${D.meanPct.toFixed(1)}% (95% CI ${D.ci95[0].toFixed(1)} to ${D.ci95[1].toFixed(1)}, day-clustered; ${D.nDrives} drives, ${D.nDays} days).`));
t('Health: the risk text is the payload text', has(A.riskDischargeShare.detail));
t('Highway vs city: the steady current binds to the block', has(`time-weighted median ${q.medianA.est.toFixed(1)} A, 95% CI ${q.medianA.ci95[0].toFixed(1)} to ${q.medianA.ci95[1].toFixed(1)}, day-clustered`) && !has('median 9-17 A'));
const X = H.differenceOfMeans;
t('Highway vs city: the load comparison binds to the block and claims no equality', has(`no event meets the declared saturation screen (below). Mean calculated engine load is ${D.meanPct.toFixed(1)}% in these discharge seconds and ${H.charge.meanPct.toFixed(1)}% in engine-on charging seconds; the difference is ${X.est.toFixed(2)} points (95% CI ${X.ci95[0].toFixed(2)} to ${X.ci95[1].toFixed(2)}, day-clustered; ${X.nDrives} drives, ${X.nDays} days)${X.ci95[0] <= 0 && X.ci95[1] >= 0 ? ', so no difference of the means is resolved' : ''}. This does not show that the two are equal. Generator output and reserve are not logged, so a generator limit is not excluded.`));
t('no "three signs", "SoC steering" (other than the setpoint line) or acceleration claim', !T.some(x => /three signs argue|SoC[- ]steering(?! setpoint)|(?:negative|positive) mean acceleration/i.test(x)));
const B = A.socHysteresis.stopProbBySoc.filter(b => b.n >= 200), p = B.reduce((x, y) => y.prob > x.prob ? y : x), z = B[B.length - 1], xe = A.socHysteresisV2.medianProfileCaptionStats.stop.soc.xEnd;
const bin = b => `${(100 * b.prob).toFixed(2)}% in the ${b.socBin}-${b.socBin + 5}% bin`;
t('Highway vs city: the stop sentence names the highest and the last supported bin', has(`its highest value, ${bin(p)}`) && (p === z || has(`and is lower above that (${bin(z)})`)));
t('Highway vs city: the fitted-curve sentence', has(`The fitted curve below holds the other inputs at their medians and ends at ${xe.toFixed(0)}% SoC, so it can differ from these pooled bins.`));
t('no typed load, withdrawn SoC wording or master hash in the text', !T.some(x => /about 38% engine load|averages ~38%|p95 ~43%|signature of steering toward|unused generator headroom|architectural shortfall/.test(x) || /\bmaster (?:MD5 )?(?=[0-9]*[a-f])(?=[a-f]*[0-9])[0-9a-f]{8}\b/i.test(x)));
// companion page: both counts of values outside the drawn range say so
const g = fs.readFileSync(path.resolve('build_seasonal_dashboard.py'), 'utf8');
t('companion histogram legend: below and above counts, each with "not drawn"', g.includes('nBelow} below the range, not drawn') && g.includes('nAbove} above the range, not drawn'));
console.log(f ? 'M981 READER TEXT TEST FAILED' : 'M981 READER TEXT TEST PASSED');
process.exit(f ? 1 : 0);
