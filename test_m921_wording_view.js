// M921 wave A (analyses/M921_spec.md Rev 2): wording and caption pass. Known-answer checks on the rendered tab text of the built dashboard and, for the Health chips, on synthetic intervals
// (a copy of the HTML with the cellHealthTrend interval and slope replaced). Dumps go to a temporary directory so the shared tabtext/ is never touched.
const fs = require('fs'), path = require('path'), os = require('os'), cp = require('child_process');
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
const HTML = process.env.XT_HTML || path.resolve('xtrail_dashboard.html');
const DUMP = path.resolve('dump_tabs.js');
function dump(htmlPath) {
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'xt_m921_')); fs.mkdirSync(path.join(d, 'tabtext'));
  cp.execFileSync(process.execPath, [DUMP], { cwd: d, env: Object.assign({}, process.env, { XT_HTML: htmlPath }), stdio: 'ignore' });
  return tab => fs.readFileSync(path.join(d, 'tabtext', tab + '__all.txt'), 'utf8');
}
const count = (s, x) => s.split(x).length - 1;
const rd = dump(HTML);
const health = rd('health'), concl = rd('conclusions'), dist = rd('distribution'), fuel = rd('fuel'), charts = rd('charts');
// A1 starts legend at the one project threshold
t('Charts: the starts legend uses RPM above 400 for at least 2 s', charts.includes('RPM above 400 for at least 2 s') && !charts.includes('RPM above 300 for at least 2 s'));
// A2 the shared Urban winner is printed once
t('Distribution: the Urban sentence is printed once', count(dist, 'Urban = 89% of trips but') === 1);
// A3 Health chips (real payload: interval excludes zero, positive slope)
t('Health: positive conditional slope chips', health.includes('Loaded spread: positive conditional slope (season-confounded)') && health.includes('Battery deterioration not established') && !health.includes('NONECONFIRMED'));
// A4 winter sentences, low-current wording, no perceived-performance claim
t('Conclusions: no complete winter season is logged, bound to the sub-zero start-ambient day count', concl.includes('No complete winter season is logged') && /sub-zero start ambients exist on \d+ days?/.test(concl) && !concl.includes('excluded entirely') && !concl.includes('not yet captured'));
t('Conclusions: low-current, not resting; available power, not driver-perceived performance', concl.includes('p95 low-current (') && !concl.includes('p95 resting (') && concl.includes('limit available power (hypothesis; perceived performance is not measured)') && !concl.includes('affect driver-perceived performance'));
// A5 Fuel names its population
t('Fuel: the energy flow names its clean fuel drives', /Energy flow \(\d+ clean fuel drives, per 100 km\)/.test(fuel) && !fuel.includes('Energy flow (whole corpus'));
// synthetic intervals for the Health chips
const h = fs.readFileSync(HTML, 'utf8');
const i = h.indexOf('"cellHealthTrend":{');
const end = h.indexOf('"authoritative"', i);
function variant(name, edit) {
  const seg = h.slice(i, i + 4000);
  const m = seg.match(/"ci95":\[[^\]]*\]/), s = seg.match(/"olsSlopeMvPerMo":-?[0-9.]+/);
  if (!m || !s) return null;
  const seg2 = edit(seg.replace(m[0], '"ci95":@@CI@@').replace(s[0], '@@SLOPE@@'));
  const p = path.join(os.tmpdir(), 'xt_m921_' + name + '.html');
  fs.writeFileSync(p, h.slice(0, i) + seg2 + h.slice(i + 4000)); return p;
}
const spans = variant('spans', s => s.replace('@@CI@@', '[-1,1]').replace('@@SLOPE@@', '"olsSlopeMvPerMo":0.2'));
const neg = variant('neg', s => s.replace('@@CI@@', '[-2,-1]').replace('@@SLOPE@@', '"olsSlopeMvPerMo":-1.5'));
t('Health: an interval spanning zero reads "trend not resolved" / "not established"', !!spans && dump(spans)('health').includes('Loaded-spread trend not resolved') && !dump(spans)('health').includes('NONECONFIRMED'));
t('Health: a negative interval reads the mirror wording', !!neg && dump(neg)('health').includes('Loaded spread: negative conditional slope (season-confounded)'));
console.log(f ? 'M921 WORDING TEST FAILED' : 'M921 WORDING TEST PASSED');
process.exit(f ? 1 : 0);
