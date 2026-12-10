// Screenshots of the web report for the Word document (Figures 14-16), light mode, device scale 2.
//   node tools/doc_screens.mjs <out-folder> [base-url]
// Serve the page first with the run the document quotes, e.g. a copy of the project with that run's
// results.json in outputs/ (python src/serve.py --port 8050). Each view is captured 1280 px wide,
// from the top of the page down to the height listed below (CSS px).
import {spawn} from 'node:child_process';import fs from 'node:fs';import os from 'node:os';import path from 'node:path';
const out=process.argv[2],BASE=process.argv[3]||'http://localhost:8050/';fs.mkdirSync(out,{recursive:true});
const CH=['C:/Program Files/Google/Chrome/Application/chrome.exe','C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'].find(p=>fs.existsSync(p));
const port=9700+Math.floor(Math.random()*90),prof=fs.mkdtempSync(path.join(os.tmpdir(),'docshot-'));
const proc=spawn(CH,['--headless=new','--disable-gpu','--hide-scrollbars',`--remote-debugging-port=${port}`,`--user-data-dir=${prof}`,'about:blank'],{stdio:'ignore'});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));let ws;
for(let i=0;i<60&&!ws;i++){try{const l=await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();ws=(l.find(x=>x.type==='page')||{}).webSocketDebuggerUrl}catch(e){}if(!ws)await sleep(250)}
const s=new WebSocket(ws);await new Promise(r=>s.onopen=r);let id=0;const pend={};
s.onmessage=e=>{const m=JSON.parse(e.data);if(m.id&&pend[m.id]){pend[m.id](m);delete pend[m.id]}};
const send=(method,params={})=>new Promise(r=>{const i=++id;pend[i]=r;s.send(JSON.stringify({id:i,method,params}))});
const ev=async x=>(await send('Runtime.evaluate',{expression:x,awaitPromise:true,returnByValue:true})).result.result.value;
// name, route, height, setup run in the page before the picture (same states as the first screenshots)
const shots=[
 ['14a_overview','#/report/overview',2030,''],
 ['14b_data','#/report/data',2150,''],
 ['15a_results','#/report/results',2080,''],
 ['15b_whatif','#/whatif',1660,`(async()=>{const a=document.getElementById('wiarea');const o=[...a.options].find(o=>/Chittagong/.test(o.text))||a.options[1];a.value=o.value;a.dispatchEvent(new Event('change'));await new Promise(r=>setTimeout(r,1500))})()`],
 ['16a_history','#/history',860,`(async()=>{const a=document.getElementById('ha'),b=document.getElementById('hb');const i=[...a.options].findIndex(o=>/2026-11-04_125240/.test(o.text)),j=[...b.options].findIndex(o=>/2026-11-04_131925/.test(o.text));if(i>=0){a.selectedIndex=i;b.selectedIndex=j;a.dispatchEvent(new Event('change'))}await new Promise(r=>setTimeout(r,500))})()`],
 ['16b_run','#/run',880,''],
];
await send('Page.enable');await send('Runtime.enable');
await send('Emulation.setEmulatedMedia',{features:[{name:'prefers-color-scheme',value:'light'},{name:'prefers-reduced-motion',value:'reduce'}]});
for(const [name,route,h,setup] of shots){
 await send('Emulation.setDeviceMetricsOverride',{width:1280,height:h,deviceScaleFactor:2,mobile:false});
 await send('Page.navigate',{url:'about:blank'});await sleep(150);await send('Page.navigate',{url:BASE+route});await sleep(3500);
 await ev(`try{localStorage.setItem('arsenic-basemap','gray')}catch(e){};1`);
 if(setup)await ev(setup);await sleep(1500);
 const r=await send('Page.captureScreenshot',{format:'png',clip:{x:0,y:0,width:1280,height:h,scale:1}});
 const f=path.join(out,`fig${name}.png`);fs.writeFileSync(f,Buffer.from(r.result.data,'base64'));console.log('wrote',f)}
s.close();proc.kill();try{fs.rmSync(prof,{recursive:true,force:true})}catch(e){}process.exit(0);
