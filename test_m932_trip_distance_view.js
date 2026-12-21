// M932 (analyses/M932_spec.md Rev 2): the drives-per-trip-distance chart and its sentence, checked on the rendered tab text against the payload block S.tripDistanceBins
// (all five cohort modes); dumps go to a temporary directory so the shared tabtext/ is never touched.
const fs = require('fs'), path = require('path'), os = require('os'), cp = require('child_process');
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
const HTML = process.env.XT_HTML || path.resolve('xtrail_dashboard.html');
const d = fs.mkdtempSync(path.join(os.tmpdir(), 'xt_m932_')); fs.mkdirSync(path.join(d, 'tabtext'));
cp.execFileSync(process.execPath, [path.resolve('dump_tabs.js')], { cwd: d, env: Object.assign({}, process.env, { XT_HTML: HTML }), stdio: 'ignore' });
const rd = (tab, m) => fs.readFileSync(path.join(d, 'tabtext', tab + '__' + (m || 'all') + '.txt'), 'utf8');
const A = JSON.parse(fs.readFileSync(path.resolve('summary_arrays.json'), 'utf8'));
const B = A.tripDistanceBins, P = B.population, COH = ['warm', 'shoulder', 'cold'];
const pc = x => (100 * x).toFixed(1) + ' %';
const TABS = fs.readdirSync(path.join(d, 'tabtext')).filter(n => n.endsWith('__all.txt')).map(n => n.replace('__all.txt', ''));
const host = TABS.find(tb => rd(tb).includes('Drives per trip distance ('));
t('Payload: the bins add up to the population and the cohorts plus the drives without a regime add up to all drives', B.byCohort.all.bins.reduce((a, b) => a + b.nDrives, 0) === P.nDrives && COH.reduce((a, c) => a + B.byCohort[c].nDrives, 0) + P.nNoRegime === P.nDrives);
t('Display: the chart is rendered on a tab', !!host);
const all = host ? rd(host) : '';
const C = B.byCohort.all;
t('All: the title names the drive count and the sentence the flagged count, the outlier-test scope and the duration-box difference', all.includes('Drives per trip distance (' + C.nDrives + ' drives)') && all.includes(C.nFlagged + ' of them flagged by the energy-balance outlier test, which applies to energy rates only') && all.includes('the duration boxes above use the ensemble-clean set'));
t('All: the shares under 2 km and under 1 km come from the payload and name their population', all.includes('drives shorter than 2 km are ' + pc(C.under2km.shareDrives) + ' of the drives and ' + pc(C.under2km.shareKm) + ' of the distance') && all.includes('drives shorter than 1 km are ' + pc(C.under1km.shareDrives) + ' of the drives and ' + pc(C.under1km.shareKm) + ' of the distance') && all.includes('the fuel tables cover fuel-logged trips only'));
t('All: every bin label and drive count is drawn', C.bins.every(b => all.includes(b.short) && all.includes(String(b.nDrives))));
const top = C.bins[C.bins.length - 1], nm = x => Number(x).toLocaleString('en-US', { maximumFractionDigits: 0 });
t('All: the y-axis label, the 100 % legend note, the open-bin note with its km, the distance basis, the page limit and the fallback statement are stated', all.includes('Share of all drives / of total distance (%)') && all.includes('Each series sums to 100 % across the bins') && all.includes('unequal widths and the last one is open (50 km and longer: ' + nm(top.km) + ' km in ' + top.nDrives + ' drives') && all.includes('logged trip meter (full resolution)') && all.includes(P.nOdometerFallback > 0 ? P.nOdometerFallback + ' drives on the odometer fallback' : 'no drive in the chart uses the odometer fallback') && all.includes('differs from the master kilometres shown elsewhere') && all.includes('not an article figure'));
t('All: the bin-change count against the master distance is printed', all.includes(C.nChangeBinAgainstMasterDistance + ' drives change bin against the 0.1 km master distance'));
for (const c of COH) {
  const txt = host ? rd(host, c) : '', X = B.byCohort[c];
  const xt = X.bins[X.bins.length - 1];
  t(c + ': bars (not the no-data panel) with the cohort count, its shares and its own labels and open-bin note', txt.includes('Drives per trip distance (' + X.nDrives + ' drives, ' + c + ' cohort)') && txt.includes('The ' + c + ' cohort, ' + X.nDrives + ' drives') && txt.includes('drives shorter than 2 km are ' + pc(X.under2km.shareDrives)) && txt.includes("Share of the cohort's drives") && txt.includes('for all drives of the cohort') && txt.includes('50 km and longer: ' + nm(xt.km) + ' km in ' + xt.nDrives + ' drives, this cohort'));
}
const cmp = host ? rd(host, 'compare') : '';
const lab = v => { const x = 100 * v; return x === 0 ? '0' : x < 0.1 ? '<0.1' : x.toFixed(1); };
t('All: every bar carries its share as a small label (one decimal) in the chart text, and the labels are in the source', C.bins.every(b => all.includes(lab(b.shareDrives)) && all.includes(lab(b.shareKm))) && fs.readFileSync('xtrail_summary.jsx', 'utf8').includes('data-tdb-value="1"'));
t('Cohort: the cold view labels its own shares', (() => { const X = B.byCohort.cold, txt = rd(host, 'cold'); return X.bins.every(b => txt.includes(lab(b.shareDrives)) && txt.includes(lab(b.shareKm))); })());
t('Compare: the two small-multiple panels read the payload, one series per active cohort, without a difference or an interval', cmp.includes("Share of each cohort's drives") && cmp.includes("Share of each cohort's total distance") && cmp.includes('(' + B.byCohort.warm.nDrives + ' drives)') && !/difference from warm|95 ?% interval/i.test(cmp.slice(cmp.indexOf("Share of each cohort's drives"), cmp.indexOf("Share of each cohort's drives") + 900)));
const own = all.slice(all.indexOf('Drives per trip distance ('), all.indexOf('Drives per trip distance (') + 3500);
t('Wording: no typical, average-driver, efficiency or measured-distance claim in the chart text', own.length > 500 && !/typical (trip|drive)|average driver|wasteful|inefficient|measured distance|fuel economy of short/i.test(own));
console.log(f ? 'M932 VIEW TEST FAILED' : 'M932 VIEW TEST PASSED');
process.exit(f ? 1 : 0);
