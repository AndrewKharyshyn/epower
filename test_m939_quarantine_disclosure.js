// M939 (analyses/M939_spec.md): the Records tab states, from the payload disclosure, the samples quarantined at the source (count, drives, bound) instead of the retired whole-drive exclusion line; the
// manifold-pressure row says the maximum may be clipped at the one-byte ceiling; the old whole-drive wording is gone from the built page.
const fs = require('fs');
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
if (typeof globalThis.MessageChannel === 'undefined') { globalThis.MessageChannel = class { constructor() { this.port1 = { onmessage: null, postMessage: d => setImmediate(() => this.port2.onmessage && this.port2.onmessage({ data: d })) }; this.port2 = { onmessage: null, postMessage: d => setImmediate(() => this.port1.onmessage && this.port1.onmessage({ data: d })) }; } }; }
const { JSDOM } = require('jsdom');
const HTML = fs.readFileSync(process.env.XT_HTML || 'xtrail_dashboard.html', 'utf8');
const A = JSON.parse(fs.readFileSync('summary_arrays.json', 'utf8'));
const sleep = ms => new Promise(r => setTimeout(r, ms));
const rec = m => A.records.find(r => r.metric.startsWith(m));
const load = rec('Peak engine load'), map = rec('Peak intake manifold pressure'), intake = rec('Battery intake air temperature max');
for (const p of ['Highest in-range OBD Absolute Engine Load PID value', 'a drive whose maximum exceeds 80', 'excluded as out-of-range artefacts (> 300 % cap)']) t('old wording absent from the built page: ' + p.slice(0, 44), !HTML.includes(p));
t('payload: Peak engine load excludes no drive and carries the quarantine count (13 samples, 10 drives)', load.disclosure.excludedByCap === 0 && load.disclosure.quarantinedAtSource.nSamples === 13 && load.disclosure.quarantinedAtSource.nDrives === 10);
t('payload: the engine-load value is the largest retained value (216.5 %), unchanged by the quarantine', load.value === '216.5%' && load.disclosure.keptExtremum === 216.5);
t('payload: manifold pressure carries atPidCeiling (ceiling 255)', map.disclosure.atPidCeiling && map.disclosure.atPidCeiling.ceiling === 255);
t('payload: intake air splits the quarantined samples by reason (not-available code and above range)', intake.disclosure.quarantinedAtSource.reasons.not_available_code > 0 && intake.disclosure.quarantinedAtSource.reasons.above_range > 0);
(async () => {
  const dom = new JSDOM(HTML, { url: 'http://localhost/xtrail_dashboard.html#records', runScripts: 'dangerously', pretendToBeVisual: true, beforeParse(w) { w.MessageChannel = globalThis.MessageChannel; w.console.error = () => {}; w.console.warn = () => {}; } });
  await sleep(1000);
  const d = dom.window.document, click = el => el.dispatchEvent(new dom.window.MouseEvent('click', { bubbles: true }));
  click([...d.querySelectorAll('button')].find(b => b.textContent.trim().toLowerCase() === 'records')); await sleep(500);
  const q = m => d.querySelector('[data-record-quarantine="' + m + '"]');
  const L = q(load.metric);
  t('Peak engine load shows the quarantine line with the payload counts', !!L && L.getAttribute('data-quarantined-samples') === '13' && /13 out-of-range samples in 10 drives/.test(L.textContent));
  t('... states the drives stay in the record', !!L && /stay in the record/.test(L.textContent));
  t('Peak engine load no longer shows the whole-drive exclusion line', !d.querySelector('[data-record-disclosure="' + load.metric + '"]'));
  const I = q(intake.metric);
  t('intake air shows the not-available-code count from the payload', !!I && I.textContent.includes(intake.disclosure.quarantinedAtSource.reasons.not_available_code + ' of them are the not-available code'));
  const C = d.querySelector('[data-record-pid-ceiling="' + map.metric + '"]');
  t('manifold pressure shows the one-byte ceiling disclosure (255) and the lower-bound reading', !!C && /ceiling of 255/.test(C.textContent) && /lower bound/.test(C.textContent));
  t('no whole-drive exclusion line remains on the Records tab', d.querySelectorAll('[data-record-disclosure]').length === 0);
  console.log(f ? 'M939 TEST FAILED' : 'M939 TEST PASSED'); process.exit(f ? 1 : 0);
})();
