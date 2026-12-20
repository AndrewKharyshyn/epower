// M923 (analyses/M923_spec.md Rev 2): the complete-set pack-mean record row on the Records tab and the gradient sentences. Known-answer checks on the rendered tab text (all five cohort modes)
// against the payload block S.temperatureRecordComplete; dumps go to a temporary directory so the shared tabtext/ is never touched.
const fs = require('fs'), path = require('path'), os = require('os'), cp = require('child_process');
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
const HTML = process.env.XT_HTML || path.resolve('xtrail_dashboard.html');
const d = fs.mkdtempSync(path.join(os.tmpdir(), 'xt_m923_')); fs.mkdirSync(path.join(d, 'tabtext'));
cp.execFileSync(process.execPath, [path.resolve('dump_tabs.js')], { cwd: d, env: Object.assign({}, process.env, { XT_HTML: HTML }), stdio: 'ignore' });
const rd = (tab, m) => fs.readFileSync(path.join(d, 'tabtext', tab + '__' + (m || 'all') + '.txt'), 'utf8');
const A = JSON.parse(fs.readFileSync(path.resolve('summary_arrays.json'), 'utf8'));
const T = A.temperatureRecordComplete, R = T.record.primary, L = T.legacyRecord, D = T.differences;
const MODES = ['all', 'warm', 'shoulder', 'cold', 'compare'];
const rec = rd('records');
t('Records: the row is present with the value from the payload', rec.includes('Battery temp (pack mean, all four probes): ' + R.value.toFixed(2) + '\u00b0C.'));
t('Records: day, clock, complete readings and tolerance come from the payload', rec.includes('on ' + R.day + ' at ' + R.clock) && rec.includes('(' + R.nComplete + ' complete readings') && rec.includes('within ' + T.rule.primaryToleranceS + ' s of each other'));
t('Records: it is a sensitivity beside the legacy row, and a definition difference', rec.includes('sensitivity beside the "Battery temp (pack mean)" row above, not a replacement') && rec.includes('the two rules differ by definition'));
t('Records: the legacy tie is named by count', rec.includes("The legacy row's value of " + L.value + '\u00b0C is shared by ' + L.drives.length + ' drives'));
t('Records: runner-up on another day and no interval on a maximum', R.runnerUpOtherDay ? rec.includes('The runner-up on another day is ' + R.runnerUpOtherDay.value + '\u00b0C') && rec.includes('sampled extremum, so it carries counts, not an interval') : true);
t('Records: counts higher / equal / lower and the cadence sentence', rec.includes('higher in ' + D.nLegacyHigher + ', equal in ' + D.nEqual + ' and lower in ' + D.nCompleteHigher) && /of the \d+ drives that differ by 0\.5\u00b0C or more are fast-polled/.test(rec));
t('Records: no "corrected", "true temperature" or "inflated" wording in the row', (() => { const i = rec.indexOf('Battery temp (pack mean, all four probes)'); const s = rec.slice(i, i + 2200); return !/corrected|true temperature|inflated|measured temperature/i.test(s) && s.includes('not a cell or battery temperature'); })());
t('Records: the row is in every cohort mode (the legacy rows are not cohort-filtered)', MODES.every(m => rd('records', m).includes('Battery temp (pack mean, all four probes)')));
const th = rd('thermal'), concl = rd('conclusions'), all = ['thermal', 'conclusions', 'charts', 'health', 'records'].map(x => rd(x)).join('\n');
t('Gradient: Sensor 1 minus the mean of the probes present, and the complete-set D1 / D3 from the payload',
  (th + concl + all).includes('Sensor 1 runs a median') && all.includes('above the mean of the probes present (up to four; maximum') && all.includes("the hottest probe's largest excess over the simultaneous mean is " + T.gradient.D1_maxHotMinusMeanC + '\u00b0C')
  && all.includes("each drive's largest excess is " + T.gradient.D3_medianPerDriveMax.estimate + '\u00b0C'));
t('Gradient: the old wording is gone in every mode of every tab that carried it', ['thermal', 'conclusions', 'charts', 'health', 'records', 'highway_vs_city', 'overview'].every(tab => MODES.every(m => { const s = rd(tab, m); return !/hottest probe runs a median/.test(s) && !/above the mean of the four pack sensors/.test(s) && !/running a small, consistent/.test(s); })));
console.log(f ? 'M923 RECORDS VIEW TEST FAILED' : 'M923 RECORDS VIEW TEST PASSED');
process.exit(f ? 1 : 0);
