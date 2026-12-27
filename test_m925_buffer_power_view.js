// M925 (analyses/M925_spec.md Rev 2): the buffer power table beside the M792 strip and the strict 130+ record row on the Records tab, checked on the rendered tab text against the payload block
// S.bufferPowerBand (all five cohort modes); dumps go to a temporary directory so the shared tabtext/ is never touched.
const fs = require('fs'), path = require('path'), os = require('os'), cp = require('child_process');
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
const HTML = process.env.XT_HTML || path.resolve('xtrail_dashboard.html');
const d = fs.mkdtempSync(path.join(os.tmpdir(), 'xt_m925_')); fs.mkdirSync(path.join(d, 'tabtext'));
cp.execFileSync(process.execPath, [path.resolve('dump_tabs.js')], { cwd: d, env: Object.assign({}, process.env, { XT_HTML: HTML }), stdio: 'ignore' });
const rd = (tab, m) => fs.readFileSync(path.join(d, 'tabtext', tab + '__' + (m || 'all') + '.txt'), 'utf8');
const A = JSON.parse(fs.readFileSync(path.resolve('summary_arrays.json'), 'utf8'));
const B = A.bufferPowerBand, M = B.regions['80-120'], MODES = ['all', 'warm', 'shoulder', 'cold', 'compare'];
const f1 = x => Number(x).toFixed(1);
const hv = rd('highway_vs_city'), rec = rd('records');
t('Highway: the table headline names the drives and days from the payload', hv.includes('How often, how much power, how much energy (80-120 km/h, ' + M.nDrives + ' drives, ' + M.nDays + ' days)'));
t('Highway: every threshold row shows the pooled share with its interval, the powers and the energies from the payload', ['0', '5', '10'].every(k => { const T = M.tau[k]; return hv.includes(k + ' A' + f1(100 * T.joint.pooled.est) + ' % (' + f1(100 * T.joint.pooled.ci95[0]) + '\u2013' + f1(100 * T.joint.pooled.ci95[1]) + ')') && hv.includes(f1(T.ePlusKwh.rotating)); }));
t('Highway: the three thresholds are shown side by side and the energy is sign-aware', hv.includes('never netted') && hv.includes('battery power computed from the logged pack voltage and current'));
t('Highway: the one-sample shift and the cadence strata are stated, with no contrast', hv.includes('previous sample (+1) or of the next sample (-1)') && hv.includes('do not include this alignment uncertainty') && hv.includes('no contrast is drawn') && !/(higher|lower) than slow|fast-polled drives (are|were) (more|less)/.test(hv));
t('Highway: no generator-command or saturation claim beyond the disclaimer', hv.includes('does not reveal the generator command and does not establish saturation') && !/generator (was|is) (commanded|saturated)/i.test(hv));
const X = B.strictRecord['2.5'].canonicalCleanLegacyPopulation.record;
t('Records: the strict row names value, day, clock and the former rule', rec.includes('Longest contiguous 130+ km/h discharge run, strict: ' + X.value.toFixed(1) + ' s') && rec.includes('on ' + X.day + ' at ' + X.clock) && rec.includes('it checks the state only at the end of each time step and counts steps of up to 5 s') && !rec.includes('across log gaps'));
t('Records: the gap-limit sensitivity, the runner-up and the lower-bound wording come from the payload', rec.includes('same for gap limits of 1.6 s and 5 s') && (!X.runnerUpOtherDay || rec.includes('runner-up on another day is ' + X.runnerUpOtherDay.value.toFixed(1) + ' s')) && rec.includes('the state between samples is not observed') && rec.includes('The row above shows this value. The former value uses a less strict rule') && rec.includes('Winner validity: canonical-clean') && rec.includes('Among fast-polled drives the strict maximum is'));
t('Records: not-eligible drives are counted and never zero', rec.includes('not eligible for a strict run') && rec.includes('not counted as zero'));
t('Records and Highway: the strict row and the table are in every cohort mode', MODES.every(m => rd('records', m).includes('Longest contiguous 130+ km/h discharge run, strict') && rd('highway_vs_city', m).includes('How often, how much power, how much energy')));
console.log(f ? 'M925 VIEW TEST FAILED' : 'M925 VIEW TEST PASSED');
process.exit(f ? 1 : 0);
