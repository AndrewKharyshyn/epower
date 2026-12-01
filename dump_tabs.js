// dump_tabs.js — render xtrail_dashboard.html in jsdom and write per-tab/per-mode visible text
// to tabtext/<tab>__<mode>.txt (used by the M299 semantic gate and for prose review).
const fs=require('fs');const {JSDOM}=require('jsdom');
if(typeof globalThis.MessageChannel==='undefined'){globalThis.MessageChannel=class{constructor(){this.port1={onmessage:null,postMessage:d=>setImmediate(()=>this.port1.onmessage&&this.port1.onmessage({data:d}))};this.port2={postMessage:d=>setImmediate(()=>this.port1.onmessage&&this.port1.onmessage({data:d}))};}};}
const html=fs.readFileSync(process.env.XT_HTML||'xtrail_dashboard.html','utf8');const errs=[];
const dom=new JSDOM(html,{runScripts:'dangerously',pretendToBeVisual:true,beforeParse(w){w.MessageChannel=globalThis.MessageChannel;w.console.error=(...a)=>errs.push(a.join(' '));w.console.warn=()=>{};}});
const d=dom.window.document,sleep=ms=>new Promise(r=>setTimeout(r,ms)),click=el=>el.dispatchEvent(new dom.window.MouseEvent('click',{bubbles:true}));
const TABS=['overview','charts','fuel','distribution','highway vs city','thermal','records','health','conclusions','methods'];
const leaves=[];const LT=require('./leak_tokens.js');const cand={statesScanned:0,states:[],elementsScanned:0,candidates:[]};   // M826: leaf-level leak candidates for the Python gate
(async()=>{await sleep(800);fs.mkdirSync('tabtext',{recursive:true});
 const btns=()=>[...d.querySelectorAll('button')];
 for(const t of TABS){click(btns().find(b=>b.textContent.trim().toLowerCase()===t));await sleep(250);
  // expand collapsibles (non-nav, non-cohort buttons that look like toggles)
  for(const b of btns().filter(b=>!TABS.includes(b.textContent.trim().toLowerCase())&&!b.hasAttribute('data-cohort-btn')&&!b.hasAttribute('data-cmp-btn')&&/▸|▶|show|expand|more|details/i.test(b.textContent)).slice(0,150)){click(b);await sleep(3);}
  await sleep(120);
  for(const m of ['all','warm','shoulder','cold','compare']){const b=d.querySelector(`button[data-cohort-btn="${m}"]`);if(!b||b.disabled)continue;click(b);await sleep(180);
   const cl=d.getElementById('root').cloneNode(true);cl.querySelectorAll('script,style').forEach(x=>x.remove());
   fs.writeFileSync(`tabtext/${t.replace(/ /g,'_')}__${m}.txt`,cl.textContent);
   cand.statesScanned++;cand.states.push(`${t.replace(/ /g,'_')}__${m}`);LT.leafCandidates(d.getElementById('root'),t,m,cand);   // M826
   // M368 (gate A3): per-LEAF own text (table cells are not concatenated) carrying a number with >=5 decimals
   for(const el of d.getElementById('root').querySelectorAll('*')){if(el.tagName==='SCRIPT'||el.tagName==='STYLE')continue;
    const own=[...el.childNodes].filter(n=>n.nodeType===3).map(n=>n.nodeValue).join(' ').trim();
    if(own&&/(?<![\w.])-?\d[\d,]*\.\d{5,}(?!\d)/.test(own)||/\bp=0\.0{3}/.test(own))leaves.push({tab:t,mode:m,text:own});}}
  const a=d.querySelector('button[data-cohort-btn="all"]');click(a);await sleep(120);}
 fs.writeFileSync('tabtext/_precision_leaves.json',JSON.stringify(leaves));
 fs.writeFileSync('tabtext/_leaf_candidates.json',JSON.stringify(cand));
 console.log('dumped',fs.readdirSync('tabtext').length,'files; console errors',errs.length);process.exit(0);})();
