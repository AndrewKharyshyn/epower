// M926 (analyses/M926_spec.md Rev 2): the full-resolution fuel table beside the 2 km set on the Fuel tab, checked on the rendered tab text against the payload block S.fuelTripEligibility
// (all five cohort modes); dumps go to a temporary directory so the shared tabtext/ is never touched.
const fs = require('fs'), path = require('path'), os = require('os'), cp = require('child_process');
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
const HTML = process.env.XT_HTML || path.resolve('xtrail_dashboard.html');
const d = fs.mkdtempSync(path.join(os.tmpdir(), 'xt_m926_')); fs.mkdirSync(path.join(d, 'tabtext'));
cp.execFileSync(process.execPath, [path.resolve('dump_tabs.js')], { cwd: d, env: Object.assign({}, process.env, { XT_HTML: HTML }), stdio: 'ignore' });
const rd = (tab, m) => fs.readFileSync(path.join(d, 'tabtext', tab + '__' + (m || 'all') + '.txt'), 'utf8');
const A = JSON.parse(fs.readFileSync(path.resolve('summary_arrays.json'), 'utf8'));
const T = A.fuelTripEligibility, MODES = ['all', 'warm', 'shoulder', 'cold', 'compare'];
const f3 = x => Number(x).toFixed(3);
const fuel = rd('fuel');
t('Payload: R1 exact, the legacy arm equals fuelAnalytics', T.R1.exact === true && T.arms.L.nTrips === A.fuelAnalytics.reconciliation.fuel11PrimaryTrips && T.arms.L.est === A.fuelAnalytics.headline2km.e1.est);
t('Fuel: the four rows show trips, days, the rate and its interval from the payload', ['L', 'S', 'N', 'P'].every(k => { const a = T.arms[k]; return fuel.includes(a.nTrips + ' / ' + a.nDays + f3(a.est) + ' (' + f3(a.ci95[0]) + '\u2013' + f3(a.ci95[1]) + ')'); }));
t('Fuel: the paired difference to the legacy set is shown, with the basis-difference wording', fuel.includes('Difference to the legacy set') && fuel.includes('not a correction of the legacy figure') || fuel.includes('no practical difference at this margin'));
t('Fuel: the side-change count and the resolution classes come from the payload', fuel.includes(T.inventory.sideChangeAt2km.n + ' of ' + T.inventory.nWithFullResDistance + ' drives change side of 2 km') && fuel.includes('labelled not full-resolution'));
t('Fuel: the side-change asymmetry sentence comes from the payload', fuel.includes('Why all of them fall below 2 km: ' + T.sideChangeAsymmetry));
t('Fuel: the reset case says the odometer falls while the trip meter does not', fuel.includes('the total odometer falls while the trip meter and the fuel counter do not'));
t('Fuel: logged / app-calculated wording and the article restriction are stated', fuel.includes('logged / app-calculated') && fuel.includes('Not cleared for the article') && !/corrected figure|true distance|more accurate/i.test(fuel));
t('Fuel: the table is in every cohort mode', MODES.every(m => rd('fuel', m).includes('Fuel rate of logged trips of 2 km or more on full-resolution distance')));
console.log(f ? 'M926 VIEW TEST FAILED' : 'M926 VIEW TEST PASSED');
process.exit(f ? 1 : 0);
