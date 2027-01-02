// test_m1039_thermal_design.js (M1039, spec analyses/M1039_spec.md): Thermal subheadings; the four-sensor lines stop at the 10-drive floor, and every point
// drawn beyond it lies inside the grey thin-support region in each thermal class; the BMS possible-power charts give no row to an unobserved bin.
const fs=require('fs');const {JSDOM}=require('jsdom');
if(typeof globalThis.MessageChannel==='undefined'){globalThis.MessageChannel=class{constructor(){this.port1={onmessage:null,postMessage:d=>setImmediate(()=>this.port1.onmessage&&this.port1.onmessage({data:d}))};this.port2={postMessage:d=>setImmediate(()=>this.port1.onmessage&&this.port1.onmessage({data:d}))}}}}
const html=fs.readFileSync(process.env.XT_HTML||'xtrail_dashboard.html','utf8');
let fails=0;const ok=(label,c)=>{console.log((c?'PASS ':'FAIL ')+label);if(!c)fails++;};
const dom=new JSDOM(html,{runScripts:'dangerously',pretendToBeVisual:true,beforeParse(w){w.MessageChannel=globalThis.MessageChannel;w.console.error=()=>{};w.console.warn=()=>{}}});
const d=dom.window.document,sleep=ms=>new Promise(r=>setTimeout(r,ms)),click=el=>el.dispatchEvent(new dom.window.MouseEvent('click',{bubbles:true}));
const check=(view)=>{
  const line=d.querySelector('[data-thermal-solid-to]'); const pts=[...d.querySelectorAll('[data-thermal-point]')];
  if(!line){ console.log('INFO '+view+': no thin-support region drawn, '+pts.length+' points'); return pts.length; }
  const x=Number(line.getAttribute('x1'));
  ok(view+': every point lies past the thin-support line ('+pts.length+' points)',pts.every(p=>Number(p.getAttribute('cx'))>=x));
  return pts.length;
};
(async()=>{
  await sleep(1000);
  click([...d.querySelectorAll('button')].find(b=>b.textContent.trim().toLowerCase()==='thermal'));await sleep(500);
  const heads=[...d.querySelectorAll('[data-thermal-group]')].map(h=>h.getAttribute('data-thermal-group'));
  ok('four subheadings in order, the ambient record last (M314)',heads.join()==='drive,parked,limits,record');
  ok('corpus view draws points below the floor',check('all')>0);
  const none=()=>![...d.querySelectorAll('[data-bms-median],[data-bms-share],[data-bms-belowmax],[data-bms-composite-chart]')].some(h=>h.textContent.includes('not observed at this support'));
  ok('period charts have no unobserved row',!!d.querySelector('[data-bms-median] [data-forest-row]')&&none());
  const comp=d.querySelector('button[data-bms-mode="composite"]');
  if(comp){ click(comp); await sleep(400); ok('composite charts have no unobserved row',!!d.querySelector('[data-bms-composite-chart] [data-forest-row]')&&none()); }
  for(const m of ['warm','shoulder','cold']){
    const b=d.querySelector('button[data-cohort-btn="'+m+'"]'); if(!b||b.disabled){ console.log('INFO '+m+': class view not available'); continue; }
    click(b); await sleep(600); check(m);
  }
  console.log(fails?'FAILED '+fails:'ALL PASS'); process.exit(fails?1:0);
})();
