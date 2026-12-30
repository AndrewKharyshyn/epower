// M993 (analyses/M993_spec.md Rev 2): the Records-tab section on window use across linked drives reads S.windowUseEpisodes; two quantities, neither a bound; a single-cadence default.
const fs=require('fs');const {JSDOM}=require('jsdom');
if(typeof globalThis.MessageChannel==='undefined'){globalThis.MessageChannel=class{constructor(){this.port1={onmessage:null,postMessage:d=>setImmediate(()=>this.port2.onmessage&&this.port2.onmessage({data:d}))};this.port2={onmessage:null,postMessage:d=>setImmediate(()=>this.port1.onmessage&&this.port1.onmessage({data:d}))};}};}
const HTML=fs.readFileSync(process.env.XT_HTML||'xtrail_dashboard.html','utf8');
const B=JSON.parse(fs.readFileSync('summary_arrays.json','utf8')).windowUseEpisodes;
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
let fails=0;const ok=(label,c,extra)=>{console.log((c?'PASS ':'FAIL ')+label+((!c&&extra)?' - '+extra:''));if(!c)fails++;};
const errs=[];
const dom=new JSDOM(HTML,{runScripts:'dangerously',pretendToBeVisual:true,beforeParse(w){w.MessageChannel=globalThis.MessageChannel;w.console.error=(...a)=>errs.push(a.join(' '));}});
const d=dom.window.document;const click=el=>el.dispatchEvent(new dom.window.MouseEvent('click',{bubbles:true}));
(async()=>{
  await sleep(900);
  click([...d.querySelectorAll('button')].find(b=>b.textContent.trim().toLowerCase()==='records'));await sleep(400);
  const H=B.configs[B.headline];
  const sup=()=>d.querySelector('[data-episode-window-support]');
  ok('section rendered on the Records tab',!!sup());
  if(sup()){
    ok('default is the fast-polled group, not the compiled one',sup().textContent.startsWith(H.fast.nEpisodes+' linked episodes'),sup().textContent.slice(0,80));
    for(const g of ['fast','slow','all']){
      click(d.querySelector(`[data-episode-window-group="${g}"]`));await sleep(250);
      const D=H[g],sec=sup().parentElement;
      ok(g+': support counts',sup().textContent.includes(`${D.nEpisodes} linked episodes, ${D.nDrives} drives, ${D.nDays} days`));
      for(const k of Object.keys(D.variants)){
        const r=d.querySelector(`[data-episode-window-row="${k}"]`),v=D.variants[k];
        ok(g+' '+k+': count and verdict',!!r&&r.textContent.includes(`${v.atLeastWindow.count} of ${v.atLeastWindow.n}`)&&r.textContent.endsWith(v.verdict),r&&r.textContent);
      }
      ok(g+': no bound, capacity or pooled wording',!/upper bound|window used|capacity|pooled|comparable|depth of discharge/i.test(sec.textContent.replace(/neither one limits/i,'')));
    }
    ok('compiled label on the all-episode button',d.querySelector('[data-episode-window-group="all"]').textContent==='Both cadences (compiled)');
  }
  ok('no console errors',errs.length===0,errs.slice(0,2).join(' | '));
  console.log(fails?`test_window_use_episodes_view: ${fails} FAIL`:'test_window_use_episodes_view: OK');process.exit(fails?1:0);
})();
