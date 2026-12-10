// Render an SVG (or HTML) file to a PNG of an exact pixel size with headless Chrome over the DevTools protocol.
//   node render_svg.mjs <in.svg> <out.png|out.pdf> <width> <height> [scale]   (scale 2.5 = a 1240 px SVG as 3100 px)
// Needs Node.js 22+ (built-in fetch and WebSocket) and Chrome or Edge. Set CHROME to override the path.
import {spawn} from 'node:child_process';import fs from 'node:fs';import os from 'node:os';import path from 'node:path';import {pathToFileURL} from 'node:url';
const [inp,outp,w,h,sc]=process.argv.slice(2);const K=+(sc||1),W=+w/K,H=+h/K;
const cands=[process.env.CHROME,'C:/Program Files/Google/Chrome/Application/chrome.exe','C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe','/usr/bin/google-chrome','/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'].filter(Boolean);
const CH=cands.find(p=>fs.existsSync(p));if(!CH){console.error('Chrome or Edge not found; set CHROME');process.exit(1)}
const port=9500+Math.floor(Math.random()*400),prof=fs.mkdtempSync(path.join(os.tmpdir(),'svgpng-'));
const p=spawn(CH,['--headless=new','--disable-gpu','--hide-scrollbars',`--remote-debugging-port=${port}`,`--user-data-dir=${prof}`,'about:blank'],{stdio:'ignore'});
const sleep=ms=>new Promise(r=>setTimeout(r,ms));let ws;
for(let i=0;i<60&&!ws;i++){try{const l=await (await fetch(`http://127.0.0.1:${port}/json/list`)).json();ws=(l.find(x=>x.type==='page')||{}).webSocketDebuggerUrl}catch(e){}if(!ws)await sleep(250)}
const s=new WebSocket(ws);await new Promise(r=>s.onopen=r);let id=0;const pend={};
s.onmessage=e=>{const m=JSON.parse(e.data);if(m.id&&pend[m.id]){pend[m.id](m);delete pend[m.id]}};
const send=(method,params={})=>new Promise(r=>{const i=++id;pend[i]=r;s.send(JSON.stringify({id:i,method,params}))});
await send('Emulation.setDeviceMetricsOverride',{width:W,height:H,deviceScaleFactor:K,mobile:false});
await send('Page.navigate',{url:pathToFileURL(path.resolve(inp)).href});await sleep(1200);
// a .pdf output is one page of exactly W x H CSS pixels (vector), anything else a PNG
const r=outp.toLowerCase().endsWith('.pdf')?await send('Page.printToPDF',{paperWidth:W/96,paperHeight:H/96,marginTop:0,marginBottom:0,marginLeft:0,marginRight:0,printBackground:true,pageRanges:'1'})
:await send('Page.captureScreenshot',{format:'png',clip:{x:0,y:0,width:W,height:H,scale:1}});
fs.writeFileSync(outp,Buffer.from(r.result.data,'base64'));s.close();p.kill();
try{fs.rmSync(prof,{recursive:true,force:true})}catch(e){}process.exit(0);
