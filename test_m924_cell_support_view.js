// M924 (analyses/M924_spec.md Rev 2): the support note under the cell-spread Records rows and the Health sentences, checked on the rendered tab text against the payload block S.cellSpreadSupport
// (all five cohort modes); dumps go to a temporary directory so the shared tabtext/ is never touched.
const fs = require('fs'), path = require('path'), os = require('os'), cp = require('child_process');
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
const HTML = process.env.XT_HTML || path.resolve('xtrail_dashboard.html');
const d = fs.mkdtempSync(path.join(os.tmpdir(), 'xt_m924_')); fs.mkdirSync(path.join(d, 'tabtext'));
cp.execFileSync(process.execPath, [path.resolve('dump_tabs.js')], { cwd: d, env: Object.assign({}, process.env, { XT_HTML: HTML }), stdio: 'ignore' });
const rd = (tab, m) => fs.readFileSync(path.join(d, 'tabtext', tab + '__' + (m || 'all') + '.txt'), 'utf8');
const A = JSON.parse(fs.readFileSync(path.resolve('summary_arrays.json'), 'utf8'));
const B = A.cellSpreadSupport, R = B.records, MODES = ['all', 'warm', 'shoulder', 'cold', 'compare'];
const rec = rd('records');
t('Records: the support note names the legacy row support from the payload', rec.includes('Cell spread under load, with support:') && rec.includes('the former per-drive p95 value (' + R.legacyNoFloor.value + ' mV) rests on ' + R.legacyNoFloor.nLoaded + ' loaded pair') && rec.includes('the former single-sample value (an inspectable transient) on ' + B.singleSample.nLoaded + ' loaded pair'));
t('Records: the floor-20 record, day and runner-up come from the payload', rec.includes('the highest per-drive p95 is ' + R.floor20.value + ' mV on ' + R.floor20.day) && (!R.floor20.runnerUpOtherDay || rec.includes('runner-up on another day ' + R.floor20.runnerUpOtherDay.marginMv + ' mV lower')));
t('Records: floor 50 is stated (same drive or its own value)', R.floor20EqualsFloor50 ? rec.includes('a minimum of 50 gives the same drive') : rec.includes('a minimum of 50 gives ' + R.floor50.value + ' mV'));
t('Records: the support classes are counted', rec.includes('Of ' + B.supportClasses.nDrives + ' drives with loaded pairs, ' + B.supportClasses.thin + ' have fewer than 20, ' + B.supportClasses.limited + ' have 20 to 49 and ' + B.supportClasses.supported + ' have 50 or more'));
t('Records: the single-sample row is an inspectable transient and the near-tie is stated', rec.includes('(an inspectable transient)') && (R.floor20.runnerUpOtherDay.marginMv < 1 ? rec.includes('within ' + R.floor20.runnerUpOtherDay.marginMv + ' mV of the runner-up on another day, which is below the resolution of the readings: the ranking is not resolved') : true));
t('Records: sampled extremum, no interval, no "error" or "corrected" wording', rec.includes('a ranked maximum is a sampled extremum') && rec.includes('Neither floor guarantees a precise tail') && (() => { const i = rec.indexOf('Cell spread under load, with support:'); return !/\bcorrected\b|measurement error|\bworst\b|degraded|divergence/i.test(rec.slice(i, i + 1400)); })());
t('Records: the note is in every cohort mode', MODES.every(m => rd('records', m).includes('Cell spread under load, with support:')));
const hl = rd('health'), concl = rd('conclusions');
const D = B.denominators;
t('Health: the loaded pairs name the drives that contribute them', (hl + concl).includes('paired samples from ' + D.drivesLoaded + ' drives with loaded pairs') && !/paired samples, \d+ drives/.test(hl + concl));
t('Health / Conclusions: the pooled-baseline sentence says how many of the paired drives contribute loaded pairs', (hl + concl + rd('methods') + rd('charts')).includes('of which ' + D.drivesLoaded + ' contribute loaded pairs'));
t('Health: the inversion sentence reads from the payload (count, share, interval, p95 without and with tight timing)', (hl + concl).includes(B.inversion.pooled.nInverted.toLocaleString('en-US') + ' of these pairs') && (hl + concl).includes('consistent with a timing artefact of asynchronous polling') && (hl + concl).includes('The pooled p95 of ' + B.pooled.all.p95 + ' mV (95% day-clustered interval ' + B.pooled.all.p95Interval.ci95[0] + '\u2013' + B.pooled.all.p95Interval.ci95[1] + ', ' + B.pooled.all.nDays + ' days) is ' + B.pooled.noInv.p95 + ' mV without them') && (hl + concl).includes(B.pooled.tight.p95 + ' mV (' + B.pooled.tight.p95Interval.ci95[0] + '\u2013' + B.pooled.tight.p95Interval.ci95[1] + ', ' + B.pooled.tight.nPairs.toLocaleString('en-US') + ' pairs, ' + B.pooled.tight.nDrives + ' drives, ' + B.pooled.tight.nDays + ' days) on the pairs with tight timing'));
t('Health: the old denominator wording is gone in every mode', ['health', 'conclusions', 'methods', 'charts'].every(tab => MODES.every(m => { const s = rd(tab, m); return !/paired samples, \d+ drives; pooled recomputation/.test(s) && !/with paired cell-voltage\+current, \d+ with all four/.test(s); })));
console.log(f ? 'M924 CELL SUPPORT VIEW TEST FAILED' : 'M924 CELL SUPPORT VIEW TEST PASSED');
process.exit(f ? 1 : 0);
