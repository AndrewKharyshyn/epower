// M931 (analyses/M931_spec.md Rev 2): the short-trip table beside the M926 section on the Fuel tab, checked on the rendered tab text against the payload block S.fuelShortTrips
// (all five cohort modes); dumps go to a temporary directory so the shared tabtext/ is never touched.
const fs = require('fs'), path = require('path'), os = require('os'), cp = require('child_process');
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
const HTML = process.env.XT_HTML || path.resolve('xtrail_dashboard.html');
const d = fs.mkdtempSync(path.join(os.tmpdir(), 'xt_m931_')); fs.mkdirSync(path.join(d, 'tabtext'));
cp.execFileSync(process.execPath, [path.resolve('dump_tabs.js')], { cwd: d, env: Object.assign({}, process.env, { XT_HTML: HTML }), stdio: 'ignore' });
const rd = (tab, m) => fs.readFileSync(path.join(d, 'tabtext', tab + '__' + (m || 'all') + '.txt'), 'utf8');
const A = JSON.parse(fs.readFileSync(path.resolve('summary_arrays.json'), 'utf8'));
const T = A.fuelShortTrips, MODES = ['all', 'warm', 'shoulder', 'cold', 'compare'];
const f2 = x => Number(x).toFixed(2), pc = x => (100 * x).toFixed(1) + ' %';
const est = e => f2(e.est) + (e.ci95 ? ' (' + f2(e.ci95[0]) + '\u2013' + f2(e.ci95[1]) + ')' : ' (no interval)');
const fuel = rd('fuel');
t('Payload: R1 and R2 exact, the legacy 226 / 61 counts reproduced', T.R1.exact === true && T.R2.exact === true && T.R3.matchesPayload === true && T.R3.legacyCountsReproduced === true);
t('Payload: every class is accounted for and the no-fuel-logged trips are rpm-corroborated', T.zEvidence.Z0 + T.zEvidence.Zunk + T.zEvidence.reclassifiedToQ === (T.R3.classTallyF.Z0 || 0) + (T.R3.classTallyF.Zunk || 0) + T.zEvidence.reclassifiedToQ);
t('Fuel: the table title and the no-fuel-logged definition are shown', fuel.includes('Short fuel-logged trips and the trips the counter-based rate leaves out') && fuel.includes('no fuel logged at counter resolution'));
t('Fuel: every band row shows the trips, the no-fuel-logged count, both rates and the battery drop of the shown trips from the payload', ['0.5-1', '1-2', '2-5', '5+', '0.5+'].every(k => { const R = T.rows[k]; return fuel.includes(R.nTripsShown + ' / ' + R.classCounts.Z0 + est(R.U) + ' on ' + R.U.nTrips + ' trips' + (k === '0.5-1' ? ', a selected subset' : '') + est(R.UplusZ0) + Number(R.socKwhSumShown).toFixed(1)); }));
t('Fuel: the shares of short trips and distance come from the payload', fuel.includes('Trips shorter than 2 km are ' + pc(T.shares.tripShareUnder2km) + ' of the ' + T.shares.nTripsF + ' fuel-logged trips and ' + pc(T.shares.kmShareUnder2km) + ' of their distance'));
t('Fuel: the flat counter is described as below one counter step, never a proven zero', fuel.includes('below one counter step') && fuel.includes('not a proven zero'));
t('Fuel: the not-included drives, the battery-energy caveat and the article restriction are stated', fuel.includes('are not included in any figure here') && fuel.includes('say nothing about how much fuel a short trip needs') && fuel.includes('Not cleared for the article') && !/fuel economy of short trips|short trips? fuel economy|zero fuel use/i.test(fuel));
t('Verdict: the pre-registered every-row rule is reported as not met and the pooled row separately', T.verdict.noMovementAtMargin === false && T.verdict.pooledWithinMargin === true && !/does not move the pooled rate/i.test(fuel));
t('Fuel: the trips whose fuel was not observed are a count only', fuel.includes('fuel not observed (no positive logged rate while the rpm shows the engine turning)'));
t('Fuel: the table is in every cohort mode', MODES.every(m => rd('fuel', m).includes('Short fuel-logged trips and the trips the counter-based rate leaves out')));
console.log(f ? 'M931 VIEW TEST FAILED' : 'M931 VIEW TEST PASSED');
process.exit(f ? 1 : 0);
