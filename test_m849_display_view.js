// M849 (analyses/M849_spec.md Rev 2): D1 aux-load bins with day-clustered intervals, support marks and the binned profile; D2 grey thin regeneration cells and the levels note; D4 skew note bound to engineStartsByType.
const fs = require('fs'); const { JSDOM } = require('jsdom');
if (typeof globalThis.MessageChannel === 'undefined') { globalThis.MessageChannel = class { constructor() { this.port1 = { onmessage: null, postMessage: d => setImmediate(() => this.port2.onmessage && this.port2.onmessage({ data: d })) }; this.port2 = { onmessage: null, postMessage: d => setImmediate(() => this.port1.onmessage && this.port1.onmessage({ data: d })) }; } }; }
const HTML = fs.readFileSync(process.env.XT_HTML || 'xtrail_dashboard.html', 'utf8');
const A = JSON.parse(fs.readFileSync('summary_arrays.json', 'utf8')), X = A.auxLoadAmbient, ST = A.engineStartsByType;
const sleep = ms => new Promise(r => setTimeout(r, ms)); let fails = 0; const ok = (l, c) => { console.log((c ? 'PASS ' : 'FAIL ') + l); if (!c) fails++; };
const dom = new JSDOM(HTML, { runScripts: 'dangerously', pretendToBeVisual: true, beforeParse(w) { w.MessageChannel = globalThis.MessageChannel; w.console.error = () => {}; } });
const d = dom.window.document, click = el => el.dispatchEvent(new dom.window.MouseEvent('click', { bubbles: true }));
(async () => {
  await sleep(900);
  const seen = { ci: 0, profile: 0, levels: 0, skew: 0, text: '' };
  for (const tab of ['overview', 'charts', 'distribution', 'fuel', 'highway vs city', 'thermal', 'records', 'health']) {
    const b = [...d.querySelectorAll('button')].find(x => x.textContent.trim().toLowerCase() === tab); if (!b) continue; click(b); await sleep(450);
    seen.ci += d.querySelectorAll('[data-aux-ci]').length; seen.profile += d.querySelectorAll('[data-aux-profile]').length;
    seen.levels += d.querySelectorAll('[data-regen-note="levels"]').length; seen.skew += d.querySelectorAll('[data-starts-skew]').length; seen.text += d.body.textContent;
  }
  const withCi = X.byAmbientBin.filter(b => b.ci95Kw).length;
  ok('D1: every bin with an interval draws its whisker (' + withCi + ')', seen.ci >= withCi && withCi > 0);
  ok('D1: no bin reported below the former "<5" label; sub-zero bins are in the payload', X.byAmbientBin.some(b => b.ambientBinC === '-5 to 0') && !X.byAmbientBin.some(b => b.ambientBinC === '<5'));
  ok('D1: profile sentence names the minimum bin and median from the payload', seen.profile > 0 && X.profile && seen.text.includes(X.profile.minimumBinC + ' °C') && seen.text.includes(String(X.profile.minimumMedianKw)));
  ok('D1: the slope is labelled a sensitivity', seen.text.includes('linear slope (sensitivity)'));
  ok('D1: bins below the reporting minimum are listed, not dropped', (X.omittedBelowReportingMinimum || []).every(o => seen.text.includes(o.ambientBinC + ' °C: ' + o.n + ', ' + o.nDays)));
  ok('D2: the levels note is present (not an efficiency; grey = thin without interval)', seen.levels > 0 && seen.text.includes('a level near 100 % is not an efficiency') && seen.text.includes('does not account for aerodynamic drag'));
  const u = ST.find(r => r.nShort > 0);
  ok('D4: the skew note is bound to the per-drive counts (' + (u && u.label) + ')', seen.skew > 0 && u && seen.text.includes(u.nShort + ' of ' + u.n + ' drives are shorter than') && seen.text.includes('right-skewed (P90') && seen.text.includes('consistent with the pooled ratio sitting above the median') && !seen.text.includes('explains the pooled'));
  console.log(fails ? 'M849 DISPLAY TEST FAILED' : 'M849 DISPLAY TEST PASSED'); process.exit(fails ? 1 : 0);
})();
