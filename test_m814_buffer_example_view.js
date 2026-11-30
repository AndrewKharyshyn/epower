// M814 (analyses/M814_spec.md Rev 2): the Summary lead shows one frozen drive window (exampleTraces.T7) as an illustration of sign alternation: three panels (rpm, pack power, target torque),
// caption bound to the payload (month, eligible of candidates, seconds), generator output not logged, no forbidden wording, month only; absent when T7 is absent; the Methods-tab T7 is unchanged.
const fs = require('fs');
let f = 0; const t = (n, c) => { if (!c) { f++; console.log('FAIL', n); } else console.log('  ok:', n); };
if (typeof globalThis.MessageChannel === 'undefined') { globalThis.MessageChannel = class { constructor() { this.port1 = { onmessage: null, postMessage: d => setImmediate(() => this.port2.onmessage && this.port2.onmessage({ data: d })) }; this.port2 = { onmessage: null, postMessage: d => setImmediate(() => this.port1.onmessage && this.port1.onmessage({ data: d })) }; } }; }
const { JSDOM } = require('jsdom');
const HTML = fs.readFileSync(process.env.XT_HTML || 'xtrail_dashboard.html', 'utf8');
const A = JSON.parse(fs.readFileSync('summary_arrays.json', 'utf8')), B = A.exampleTraces, T = B.traces.T7, sel = B.selection.T7;
const sleep = ms => new Promise(r => setTimeout(r, ms));
const mk = (html, hash) => new JSDOM(html, { url: 'http://localhost/xtrail_dashboard.html' + (hash || ''), runScripts: 'dangerously', pretendToBeVisual: true, beforeParse(w) { w.MessageChannel = globalThis.MessageChannel; w.console.error = () => {}; w.console.warn = () => {}; } });
(async () => {
  const dom = mk(HTML); await sleep(900);
  const d = dom.window.document, click = el => el.dispatchEvent(new dom.window.MouseEvent('click', { bubbles: true }));
  const lead = d.querySelector('[data-summary-lead]'), sec = lead && lead.parentElement, ex = sec && sec.querySelector('[data-summary-example]');
  t('the example block is drawn inside the lead section', !!ex);
  if (!ex) { console.log('M814 BUFFER EXAMPLE TEST FAILED'); process.exit(1); }
  const where = sec.querySelector('[data-summary-where]');
  t('the example sits below the findings grid and above "Where to look"', !!where && (lead.compareDocumentPosition(ex) & 4) !== 0 && (ex.compareDocumentPosition(where) & 4) !== 0);
  t('the heading is a plain div (no new h2) and says illustration, sign alternation, one drive', !ex.querySelector('h2') && /^Illustration of the buffer finding: pack power changes sign while the engine rotates \(one drive\)/.test(ex.firstElementChild.textContent));
  const tr = ex.querySelector('[data-example-trace="T7-buffer"]'); t('one T7-buffer drawing', !!tr && ex.querySelectorAll('[data-trace]').length === 1);
  const panels = [...ex.querySelectorAll('[data-trace-panel]')];
  t('three panels: engine rpm, logged pack power, target torque (no coolant panel)', panels.length === 3 && /Engine rpm/.test(panels[0].textContent) && /Logged pack power/.test(panels[1].textContent) && /Target torque/.test(panels[2].textContent) && !/coolant/i.test(ex.querySelector('svg').textContent));
  const svg = ex.querySelector('svg').textContent;
  t('the 400 rpm cutoff and the two zero lines are drawn', /400 rpm cutoff/.test(svg) && (svg.match(/zero/g) || []).length >= 2);
  const cap = (ex.querySelector('[data-trace-caption="T7-buffer"]') || {}).textContent || '';
  const need = ['One drive from ' + T.month, sel.eligible + ' of ' + sel.candidates + ' windows qualify', T.engineRotationSeconds + ' s of rotation, closest to the median', 'above +1 kW for ' + T.dischargeSeconds + ' s', 'for ' + T.chargeSeconds + ' s'];
  t('the caption is bound to the payload (month, eligible of candidates, rotation, discharge and charge seconds)', need.every(x => cap.includes(x)), need.filter(x => !cap.includes(x)).join(' | '));
  t('the caption says not representative, not evidence of frequency or energy balance, rotation is not combustion, generator output is not logged, pack power = current x voltage',
    /not an average or representative drive and not evidence of how often this occurs or of the energy balance/.test(cap) && /Rotation is not combustion/.test(cap) && /Generator output is not logged, so reading this as the pack absorbing and supplying the engine-traction difference is an interpretation/.test(cap) && /Pack power = logged current x voltage/.test(cap));
  const all = ex.textContent;
  t('no forbidden wording (typical, measured, engine runs, worked example, demonstrates, proves, confirms)', !/typical|measured|engine runs|worked example|demonstrates|proves|confirms/i.test(all));
  t('month only: no date, file name or clock time', !/20\d\d-\d\d-\d\d/.test(all) && !/\.csv/.test(all) && !/\b\d{8}_\d{6}\b/.test(all) && !/\b\d{1,2}:\d{2}(:\d{2})?\b/.test(all));
  // the Methods-tab T7 is unchanged (three panels with coolant)
  click([...d.querySelectorAll('nav.xt-nav button')].find(b => b.textContent.trim().toLowerCase() === 'methods')); await sleep(500);
  const m7 = d.querySelector('[data-example-trace="T7"]');
  t('the Methods-tab T7 drawing is unchanged: three panels including coolant', !!m7 && m7.querySelectorAll('[data-trace-panel]').length === 3 && /Engine coolant temperature/.test(m7.textContent));
  // absent when T7 is absent
  const html2 = HTML.replace(/"T7"\s*:\s*\{/g, '"T7x":{'); const dm2 = mk(html2); await sleep(900);
  t('without T7 in the payload the example block is not drawn (no placeholder)', html2 !== HTML && !dm2.window.document.querySelector('[data-summary-example]') && !dm2.window.document.querySelector('[data-example-trace="T7-buffer"]'));
  console.log(f ? 'M814 BUFFER EXAMPLE TEST FAILED' : 'M814 BUFFER EXAMPLE TEST PASSED'); process.exit(f ? 1 : 0);
})();
