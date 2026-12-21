// Responsive check: loads every view at many widths in headless Chrome and lists problems.
//   node tools/check_responsive.mjs [base-url]      (start the server first: py src/serve.py --port 8040)
// Checks: page scrolls sideways; an element sticks out of the viewport (outside scrollable panels);
// a visible control smaller than 44 px tall; visible text under 13 px.
import {spawn} from 'node:child_process';import fs from 'node:fs';import os from 'node:os';import path from 'node:path';
const args=process.argv.slice(2),BASE=(args.find(a=>a.startsWith('http'))||'http://localhost:8040/'),si=args.indexOf('--shots'),SHOTS=si>=0?args[si+1]:null;
const CH=['C:/Program Files/Google/Chrome/Application/chrome.exe','C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe'].find(p=>fs.existsSync(p));
const port=9900+Math.floor(Math.random()*90),prof=fs.mkdtempSync(path.join(os.tmpdir(),'resp-'));
const proc=spawn(CH,['--headless=new','--disable-gpu','--hide-scrollbars',`--remote-debugging-port=${port}`,`--user-data-dir=${prof}`,'about:blank'],{stdio:'ignore'});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));let ws;
for(let i=0;i<60&&!ws;i++){try{const l=await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();ws=(l.find(x=>x.type==='page')||{}).webSocketDebuggerUrl}catch(e){}if(!ws)await sleep(250)}
const s=new WebSocket(ws);await new Promise(r=>s.onopen=r);let id=0;const pend={};
s.onmessage=e=>{const m=JSON.parse(e.data);if(m.id&&pend[m.id]){pend[m.id](m);delete pend[m.id]}};
const send=(method,params={})=>new Promise(r=>{const i=++id;pend[i]=r;s.send(JSON.stringify({id:i,method,params}))});
const views=['report/overview','report/purpose','report/data','report/method','report/results','report/limits','report/card','report/glossary','report/people','report/local','whatif','history','run'];
const sizes=[[320,640],[360,740],[375,812],[400,820],[480,860],[600,900],[768,1024],[1024,768],[1280,860],[740,360]];
const probe=`(()=>{const W=document.documentElement.clientWidth,out=[];
const inScroll=e=>{for(let p=e.parentElement;p&&p!==document.body;p=p.parentElement){const o=getComputedStyle(p).overflowX;if(o==='auto'||o==='scroll'||o==='hidden'||o==='clip')return true}return false};
const vis=e=>{const b=e.getBoundingClientRect();if(!b.width||!b.height)return false;const c=getComputedStyle(e);return c.visibility!=='hidden'&&c.display!=='none'&&!e.closest('[hidden],.desk,.sr,.leaflet-pane,svg.defs')};
if(document.documentElement.scrollWidth>W+1)out.push('page scrolls sideways: '+document.documentElement.scrollWidth+' > '+W);
for(const e of document.querySelectorAll('body *')){if(!vis(e)||getComputedStyle(e).position==='fixed'||inScroll(e))continue;const b=e.getBoundingClientRect();
if(b.right>W+1||b.left<-1)out.push('sticks out: '+e.tagName.toLowerCase()+(e.id?'#'+e.id:'')+'.'+String(e.className).split(' ')[0]+' '+Math.round(b.left)+'..'+Math.round(b.right))}
for(const e of document.querySelectorAll('button,a.btn,.toggle,.seg a,.labtabs a,.side a[data-r],select,input:not([type=checkbox]):not([type=radio]),.pager a,.leaflet-bar a,summary')){if(!vis(e))continue;const b=e.getBoundingClientRect();
if(b.height<43.5)out.push('small target: '+e.tagName.toLowerCase()+(e.id?'#'+e.id:'')+' "'+(e.textContent||e.value||'').trim().slice(0,24)+'" '+Math.round(b.width)+'x'+Math.round(b.height))}
for(const e of document.querySelectorAll('body *')){if(!vis(e)||e.closest('svg'))continue;const own=[...e.childNodes].some(n=>n.nodeType===3&&n.textContent.trim());if(!own)continue;const f=parseFloat(getComputedStyle(e).fontSize);
if(f<12.95)out.push('small text '+f.toFixed(1)+'px: '+e.tagName.toLowerCase()+'.'+String(e.className).split(' ')[0]+' "'+e.textContent.trim().slice(0,30)+'"')}
for(const e of document.querySelectorAll('input:not([type=checkbox]):not([type=radio]):not([type=range]),select')){if(!vis(e))continue;const f=parseFloat(getComputedStyle(e).fontSize);if(W<600&&f<16)out.push('input under 16px (iOS zooms): '+(e.id||e.tagName))}
return [...new Set(out)]})()`;
let fails=0;
for(const [w,h] of sizes)for(const v of views){
 await send('Emulation.setDeviceMetricsOverride',{width:w,height:h,deviceScaleFactor:1,mobile:w<800});
 await send('Emulation.setEmulatedMedia',{features:[{name:'prefers-reduced-motion',value:'reduce'}]});
 await send('Page.navigate',{url:'about:blank'});await sleep(100);await send('Page.navigate',{url:BASE+'#/'+v});await sleep(1700);
 const r=await send('Runtime.evaluate',{expression:probe,returnByValue:true});const list=r.result.result.value||[];
 if(list.length){fails+=list.length;console.log(`${w}x${h} #/${v}:`);list.slice(0,12).forEach(x=>console.log('   '+x));if(list.length>12)console.log('   ... '+(list.length-12)+' more')}}
console.log(fails?`${fails} problems`:'clean');s.close();proc.kill();try{fs.rmSync(prof,{recursive:true,force:true})}catch(e){}process.exit(0);
