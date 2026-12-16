/*RUN*/(function(){var b=document.getElementById('run'),st=document.getElementById('runst'),lg=document.getElementById('runlog'),clicked=false,t,el=function(id){return document.getElementById(id)},
sb=document.getElementById('status'),ss=document.getElementById('sstate'),sa=document.getElementById('sact'),newer=false,fails=0,m=DATA&&DATA.meta;
// section links land below the sticky header, whatever its height on this screen
var topEl=document.querySelector('.topbar');function toph(){document.documentElement.style.setProperty('--toph',topEl.offsetHeight+'px')}
if(window.ResizeObserver)new ResizeObserver(toph).observe(topEl);else addEventListener('resize',toph);
if(m)document.getElementById('srun').innerHTML='<b>AUC '+m.spatial_auc.toFixed(3)+(m.spatial_auc_sd!=null?' ± '+m.spatial_auc_sd.toFixed(3):'')+'</b><span class="sx"> · '+esc(m.created||'older run')+' · '+m.trees+' trees · '+m.blocks+' regions · unsafe if over '+m.threshold+' µg/L · '+m.n_features+' clues · '+m.rows.toLocaleString()+' of '+(m.rows_raw||m.rows).toLocaleString()+' locations used</span>';
if(m)document.getElementById('srun').title=document.getElementById('srun').textContent;toph();
// one status bar for every view; "new" means a run finished after this page loaded
function bar(s){var k=!s?'offline':s.state==='running'?'running':s.state==='error'?'failed':(newer&&!clicked)?'new':'ready',same=sb.dataset.s===k;sb.dataset.s=k;
ss.textContent={offline:'Server not running',running:'Running: '+(s&&s.step)+', '+(s&&s.elapsed)+' s',failed:'Last run failed',new:'New results ready',ready:'Ready'}[k];
// rebuild the action and announce only when the state changes: no lost clicks, no screen reader chatter
guide(k,s);if(!same)document.getElementById('slive').textContent=k==='running'?'Run started':ss.textContent;
if(!same)sa.innerHTML=k==='new'?'<button class="btn" type="button">Reload</button>':k==='running'||k==='failed'?'<a href="#/run">'+(k==='running'?'See progress':'See the log')+'</a>':''}
// the step guide shows a run from every page: step 2 counts the seconds, step 3 says when results are new
var s2=document.querySelector('#steps [data-step="2"]'),s3=document.querySelector('#steps [data-step="3"]');
function guide(k,s){s2.classList.toggle('busy',k==='running');var t=s2.querySelector('.slab'),h=k==='running'?'Run<span class="sx2">ning</span> <span class="stime">'+s.elapsed+' s</span>':'Run<span class="sx2"> the model</span>';if(t.innerHTML!==h)t.innerHTML=h;
s3.classList.toggle('fresh',k==='new');s3.querySelector('.slab').innerHTML=k==='new'?'New<span class="sx2"> results</span>':'Results'}
s3.addEventListener('click',function(e){if(!s3.classList.contains('fresh'))return;e.preventDefault();e.stopPropagation();history.replaceState(null,'','#/report/results');location.reload()});
// the three stages of a run, with the current one marked
function stages(s){var ol=el('rprog'),on=s&&s.state==='running';ol.classList.toggle('off',!on);if(!on)return;var ks=[].slice.call(ol.children),at=ks.map(function(x){return x.dataset.k}).indexOf(s.step||'training');
ks.forEach(function(x,i){x.className=i<at?'ok':i===at?'now':'';if(i===at)x.setAttribute('aria-current','step');else x.removeAttribute('aria-current')})}
function notice(html,bad){var n=el('notice');n.innerHTML=html;n.classList.toggle('bad',!!bad);n.classList.remove('off')}
// this tab started a run and the page was reloaded with its results: say so, and point to the next step
var just=null;try{just=sessionStorage.getItem('arsenic-run-done');sessionStorage.removeItem('arsenic-run-done')}catch(e){}
if(just&&m&&!ARCH)notice('<b>Run finished.</b> The report now shows it: ranking skill '+m.spatial_auc.toFixed(3)+' on unseen regions. <a class="btn primary" href="#/report/results">See the results</a> <a class="btn" href="#/history">Compare and export</a>');
else if(!m)notice('<b>No results yet.</b> The numbers on these pages are only examples. <a class="btn primary" href="#/run">Run the model first</a>');
addEventListener('hashchange',function(){if(m)el('notice').classList.add('off')});
sa.addEventListener('click',function(e){if(e.target.closest('button'))location.reload()});
if(ARCH){b.disabled=true;st.textContent='This is a saved run. Use "Back to latest" to run again.';sb.dataset.s='saved';ss.textContent='Saved run '+ARCH;sa.innerHTML='<a href="/'+esc(location.hash)+'">Back to latest</a>';return}
// every 1.5 s while a run is going, every 10 s otherwise, so a run started in another tab shows up; give up after 3 failures
function poll(){clearTimeout(t);fetch('/status',{cache:'no-store'}).then(function(r){return r.json()}).then(function(s){fails=0;
lg.textContent=s.log.slice(-18).join('\n');lg.scrollTop=lg.scrollHeight;lg.style.display=s.log.length?'block':'none';
stages(s);if(s.state==='running'){b.disabled=true;st.textContent='Running for '+s.elapsed+' s. This can take several minutes. You can read other pages meanwhile; step 2 at the top shows the progress.'}
else if(SET&&SET.can_run===false){b.disabled=true;st.textContent=SET.reason||'Live retraining is disabled on this server.'}
else if(s.state==='done'){if(clicked){st.textContent='Done. Loading the new results…';try{sessionStorage.setItem('arsenic-run-done','1')}catch(e){}location.reload()}else{b.disabled=false;st.textContent=newer?'A run finished. Reload to see its results.':READY}}
else if(s.state==='error'){b.disabled=false;st.textContent='The run failed, and your last good results are kept. The log below says why; change the settings and try again.'}
else{b.disabled=false;st.textContent=READY}
// compare the run the server shows now with this page's run: a short run can start and finish between two checks
if(s.state!=='running')newer=!!(m&&s.shown&&s.shown!==(m.created||null));
bar(s);t=setTimeout(poll,s.state==='running'?1500:10000)
}).catch(function(){b.disabled=true;st.textContent=NOSRV;stages(null);bar(null);if(++fails<3)t=setTimeout(poll,10000)})}
var READY='Ready. The report will show the new run; earlier runs stay in Run history.';
var SET=null;
function chosen(){return [].slice.call(document.querySelectorAll('#rsfeats input:checked')).map(function(c){return c.value})}
// size scales with trees (5.7 MB measured at 100, 30 places per leaf); time is a rough guide only
function hint(){var n=+el('rstrees').value||0;el('rsn').textContent=chosen().length;el('rshint').textContent=n?'Estimate: about '+Math.round(n*.057)+' MB model and roughly '+(n/100).toFixed(1)+'× the time of a 100-tree run.':''}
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
if(r.ok)return poll();return r.json().then(function(j){clicked=false;b.disabled=false;st.textContent='Not started: '+(j.error||'bad settings')})}).catch(function(){clicked=false;b.disabled=false;st.textContent='Not started. '+NOSRV})};
poll()})();/*/RUN*/
