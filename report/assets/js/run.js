/*RUN*/(function(){var b=document.getElementById('run'),st=document.getElementById('runst'),lg=document.getElementById('runlog'),clicked=false,t,
sb=document.getElementById('status'),ss=document.getElementById('sstate'),sa=document.getElementById('sact'),sawRun=false,newer=false,lastTail=null,fails=0,m=DATA&&DATA.meta;
// section links land below the sticky header, whatever its height on this screen
var topEl=document.querySelector('.topbar');function toph(){document.documentElement.style.setProperty('--toph',topEl.offsetHeight+'px')}
if(window.ResizeObserver)new ResizeObserver(toph).observe(topEl);else addEventListener('resize',toph);
if(m)document.getElementById('srun').innerHTML='<b>AUC '+m.spatial_auc.toFixed(3)+(m.spatial_auc_sd!=null?' ± '+m.spatial_auc_sd.toFixed(3):'')+'</b><span class="sx"> · '+esc(m.created||'older run')+' · '+m.trees+' trees · '+m.blocks+' regions · unsafe if over '+m.threshold+' µg/L · '+m.n_features+' clues · '+m.rows.toLocaleString()+' of '+(m.rows_raw||m.rows).toLocaleString()+' locations used</span>';
if(m)document.getElementById('srun').title=document.getElementById('srun').textContent;toph();
// one status bar for every view; "new" means a run finished after this page loaded
function bar(s){var k=!s?'offline':s.state==='running'?'running':s.state==='error'?'failed':(s.state!=='running'&&(sawRun||newer)&&!clicked)?'new':'ready',same=sb.dataset.s===k;sb.dataset.s=k;
ss.textContent={offline:'Offline: start serve.py to run or predict',running:'Running: '+(s&&s.step)+', '+(s&&s.elapsed)+' s',failed:'Last run failed',new:'New results ready',ready:'Ready'}[k];
// rebuild the action and announce only when the state changes: no lost clicks, no screen reader chatter
if(!same)document.getElementById('slive').textContent=k==='running'?'Run started':ss.textContent;
if(!same)sa.innerHTML=k==='new'?'<button class="btn" type="button">Reload</button>':k==='offline'?'':'<a href="#/run">'+(k==='ready'?'Change settings':'See log')+'</a>'}
sa.addEventListener('click',function(e){if(e.target.closest('button'))location.reload()});
if(ARCH){b.disabled=true;st.textContent='This is a saved run. Use "Back to latest" to run again.';sb.dataset.s='saved';ss.textContent='Saved run '+ARCH;sa.innerHTML='<a href="/'+esc(location.hash)+'">Back to latest</a>';return}
// every 1.5 s while a run is going, every 10 s otherwise, so a run started in another tab shows up; give up after 3 failures
function poll(){clearTimeout(t);fetch('/status',{cache:'no-store'}).then(function(r){return r.json()}).then(function(s){fails=0;
lg.textContent=s.log.slice(-18).join('\n');lg.scrollTop=lg.scrollHeight;lg.style.display=s.log.length?'block':'none';
if(s.state==='running'){sawRun=true;b.disabled=true;st.textContent='Running ('+s.step+'), '+s.elapsed+'s. This can take several minutes.'}
else if(SET&&SET.can_run===false){b.disabled=true;st.textContent=SET.reason||'Live retraining is disabled on this server.'}
else if(s.state==='done'){if(clicked){st.textContent='Done. Reloading…';location.reload()}else{b.disabled=false;st.textContent=sawRun||newer?'A run finished. Reload to see its results.':'Ready. A previous run finished.'}}
else if(s.state==='error'){b.disabled=false;st.textContent='Run failed. See the log below.'}
else{b.disabled=false;st.textContent='Ready.'}
// a short run can start and finish between two checks: compare the newest saved run with this page's run, once per finished run
var tail=s.log[s.log.length-1]||'';if(s.state!=='running'&&m&&m.created&&tail!==lastTail){lastTail=tail;
fetch('/runs',{cache:'no-store'}).then(function(r){return r.json()}).then(function(R){newer=!!(R[0]&&R[0].meta.created&&R[0].meta.created!==m.created);bar(s)}).catch(function(){})}
bar(s);t=setTimeout(poll,s.state==='running'?1500:10000)
}).catch(function(){b.disabled=true;st.textContent='No local server found. Run: python serve.py (button works only on that page).';bar(null);if(++fails<3)t=setTimeout(poll,10000)})}
var SET=null,el=function(id){return document.getElementById(id)};
function chosen(){return [].slice.call(document.querySelectorAll('#rsfeats input:checked')).map(function(c){return c.value})}
// size scales with trees (19.2 MB measured at 100); time is a rough guide only
function hint(){var n=+el('rstrees').value||0;el('rsn').textContent=chosen().length;el('rshint').textContent=n?'Estimate: about '+Math.round(n*.192)+' MB model and roughly '+(n/100).toFixed(1)+'× the time of a 100-tree run.':''}
function tick(list){[].forEach.call(document.querySelectorAll('#rsfeats input'),function(c){c.checked=list.indexOf(c.value)>=0});hint()}
fetch('/settings',{cache:'no-store'}).then(function(r){return r.json()}).then(function(s){SET=s;var m=(DATA&&DATA.meta)||{},L=s.limits;
[['rstrees','trees'],['rsblocks','blocks'],['rsthr','threshold']].forEach(function(x){var i=el(x[0]);i.min=L[x[1]][0];i.max=L[x[1]][1];i.value=m[x[1]]!=null?m[x[1]]:s.defaults[x[1]]});
el('rsfeats').innerHTML=s.allowed.map(function(f){return '<label><input type="checkbox" value="'+esc(f)+'"><span>'+esc(FN[f]?FN[f]+' ('+f+')':f)+'</span></label>'}).join('');
tick(m.features||s.defaults.features);el('rset').classList.remove('off');
if(s.can_run===false){b.disabled=true;st.textContent=s.reason||'Live retraining is disabled on this server.'}
el('rset').addEventListener('input',hint);el('rsdef').onclick=function(){tick(s.defaults.features)};el('rsall').onclick=function(){tick(s.allowed)}}).catch(function(){});
b.onclick=function(){clicked=true;b.disabled=true;st.textContent='Starting…';
var body=SET?JSON.stringify({trees:+el('rstrees').value,blocks:+el('rsblocks').value,threshold:+el('rsthr').value,features:chosen()}):undefined;
fetch('/run',{method:'POST',headers:{'X-Requested-With':'report','Content-Type':'application/json'},body:body}).then(function(r){
if(r.ok)return poll();return r.json().then(function(j){clicked=false;b.disabled=false;st.textContent='Not started: '+(j.error||'bad settings')})}).catch(function(){clicked=false;b.disabled=false;st.textContent='Not started: is serve.py still running?'})};
poll()})();/*/RUN*/
