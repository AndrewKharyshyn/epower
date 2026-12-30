// test_fuelcoverage_chart.js (M664, UI-05; chart removed in M991 by owner request 2026-12-30): the Fuel-tab banner draws no coverage chart; the text and the month table still state the coverage from the payload.
const fs=require('fs');const {JSDOM}=require('jsdom');
if(typeof globalThis.MessageChannel==='undefined'){globalThis.MessageChannel=class{constructor(){this.port1={onmessage:null,postMessage:d=>setImmediate(()=>this.port1.onmessage&&this.port1.onmessage({data:d}))};this.port2={postMessage:d=>setImmediate(()=>this.port1.onmessage&&this.port1.onmessage({data:d}))}}}}
const html=fs.readFileSync(process.env.XT_HTML||'xtrail_dashboard.html','utf8');
const A=JSON.parse(fs.readFileSync('summary_arrays.json','utf8'));
let fails=0;const ok=(label,c)=>{console.log((c?'PASS ':'FAIL ')+label);if(!c)fails++;};
const dom=new JSDOM(html,{runScripts:'dangerously',pretendToBeVisual:true,beforeParse(w){w.MessageChannel=globalThis.MessageChannel;w.console.error=()=>{};w.console.warn=()=>{}}});
const d=dom.window.document,sleep=ms=>new Promise(r=>setTimeout(r,ms)),click=el=>el.dispatchEvent(new dom.window.MouseEvent('click',{bubbles:true}));
const cv=A.fuelContract.coverage, mo=cv.byMonth, months=Object.keys(mo).sort();
(async()=>{
  await sleep(1000);
  click([...d.querySelectorAll('button')].find(b=>b.textContent.trim().toLowerCase()==='fuel'));await sleep(500);
  ok('no coverage chart',!d.querySelector('[data-fuel-coverage-chart]'));
  const banner=d.querySelector('[data-fuel-banner]'); ok('banner present',!!banner); if(!banner){process.exit(1);}
  ok('text states the files with fuel columns',banner.textContent.includes('present in '+cv.rate.columnPresent+' of '+cv.nCanonical+' canonical files'));
  const rows=[...banner.querySelectorAll('[data-fuel-coverage-table] tbody tr')];
  ok('month table: one row per month with the payload counts',rows.length===months.length&&rows.every((r,i)=>r.textContent===months[i]+mo[months[i]].files+mo[months[i]].withFuelColumns+mo[months[i]].usableBoth));
  console.log(fails?'FAILED '+fails:'ALL PASS'); process.exit(fails?1:0);
})();
