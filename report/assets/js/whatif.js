/*WHATIF*/(function(){var W=DATA&&DATA.whatif,box=document.getElementById('wi'),cap=document.getElementById('wicap'),sl=document.getElementById('wisl'),cut=DATA&&DATA.meta&&DATA.meta.best_f1_cutoff,V={},seq=0,t,src='',edited=false,PL=[],listed=false;
if(!W){cap.innerHTML='What if? needs a trained model. <a href="#/run">Run the model first</a>.';return}
if(ARCH){cap.textContent='What if? always uses the latest model. Use "Back to latest" to try it.';return}
var F=W.features,R=W.ranges;
// sliders use step="any" so a map square's exact values are not snapped to a grid
function dp(r){var s=(r[4]-r[0])/200;return s>=1?0:s>=.1?1:s>=.01?2:3}
function fx(v,r){return (+v).toFixed(dp(r))}
// units from the paper's supplementary Table S2 and its sources (SoilGrids250m, CGIAR, WorldClim, MERIT DEM);
// aridity and α were also checked against the data's own PET, AET and rainfall columns
var UNIT={pet:'mm/year',aet:'mm/year',precip:'mm/year',temp:'°C',aridity:'PET ÷ rainfall, higher = drier',
alpha_Priestley_Taylor:'AET ÷ PET, in %',twi:'index; source scale not stated',clay_topsoil:'% by weight, at the surface',
sand_subsoil:'% by weight, 2 m deep',pH_subsoil:'pH × 10, 2 m deep: 65 = pH 6.5',fluvisols:'% likelihood the soil is a fluvisol'};
function name(f){return (FN[f]||f)+(UNIT[f]?' · '+UNIT[f]:'')}
sl.innerHTML=F.map(function(f){var r=R[f];return '<label class="wirow"><span class="top"><span>'+esc(name(f))+'</span><b></b></span><input type="range" min="'+r[0]+'" max="'+r[4]+'" step="any"><span class="small">typical '+fx(r[2],r)+' · most places '+fx(r[1],r)+' to '+fx(r[3],r)+'</span></label>'}).join('');
var rows=[].slice.call(sl.children);
function sync(){var odd=[];rows.forEach(function(row,i){var f=F[i],r=R[f],v=+row.querySelector('input').value,o=v<r[1]||v>r[3];V[f]=v;row.querySelector('b').textContent=fx(v,r);row.classList.toggle('out',o);if(o)odd.push(FN[f]||f)});
document.getElementById('wiwarn').textContent=odd.length?'Unusual value for: '+odd.join(', ')+'. Few or no real places look like this, so the model is guessing.':''}
function pc(v){return Math.round(v*100)+'%'}
// the score counts to its new value (the bar slides by CSS); no animation under reduced motion
var shownS=null,raf=0;function tween(to){var el=document.getElementById('wiscore');cancelAnimationFrame(raf);
if(RM||shownS==null){shownS=to;el.textContent=to.toFixed(2);return}var from=shownS,t0=performance.now();
(function st(now){var k=Math.min(1,(now-t0)/260),v=from+(to-from)*(1-Math.pow(1-k,3));shownS=v;el.textContent=v.toFixed(2);if(k<1)raf=requestAnimationFrame(st)})(t0)}
function show(s,ch){document.getElementById('wichance').textContent=ch==null?'':'As a chance: about '+pc(ch)+' that a place like this is over the limit (calibrated on regions the model never saw). For a real square, use the tested chance below.';
tween(s);document.getElementById('wifill').style.width=(s*100)+'%';
document.getElementById('wiread').textContent=s>=cut?'Above the cutoff ('+cut+'): the model would put a place like this on the "test first" list.':'Below the cutoff ('+cut+'): the model would not put a place like this on the "test first" list.'}
// the final model trained on every map square, so a square's honest score is its out-of-fold one
var oo=document.getElementById('wioof'),sq=null;
function tested(i){sq=i;var o=W.oof?W.oof[i]:null;if(o==null){oo.textContent='';return}
var ch=W.oof_chance?W.oof_chance[i]:null;
oo.innerHTML='<b>Tested score for this square: '+o.toFixed(2)+'</b> ('+(o>=cut?'above':'below')+' the cutoff)'+(ch==null?'':'; about <b>'+pc(ch)+'</b> of its places expected over the limit')+'. Its places got these from models that never saw their region. Use them for this real place: the live score above comes from a model that trained on it.'}
function untested(){if(sq!==null&&oo.textContent)oo.textContent='Sliders changed: the tested score no longer applies. The live score is the final model\'s estimate.';sq=null}
function fail(msg){box.classList.add('off');cap.textContent=msg;placeMap()}
// wait until the slider rests, and ignore answers to older requests
function ask(){clearTimeout(t);t=setTimeout(function(){var my=++seq;
fetch('/predict',{method:'POST',headers:{'X-Requested-With':'report','Content-Type':'application/json'},body:JSON.stringify(V)}).then(function(r){return r.json().then(function(j){return [r.status,j]})}).then(function(x){if(my!==seq)return;
if(x[0]===409){fail('');cap.innerHTML='What if? needs a trained model. <a href="#/run">Run the model first</a>.';return}
if(x[0]!==200)return fail(x[1].error||'Prediction failed.');
if(box.classList.contains('off')){box.classList.remove('off');placeMap()}cap.textContent='Move a slider or click a square on the map. The score updates as you go. A red value means few real places look like that.';show(x[1].score,x[1].chance);if(!listed){listed=true;list()}
}).catch(function(){if(my===seq)fail('What if? is not available. '+NOSRV)})},150)}
function set(vals){rows.forEach(function(row,i){row.querySelector('input').value=vals[i]});sync();ask()}
sl.addEventListener('input',function(){edited=true;untested();sync();ask()});
document.getElementById('wicut').style.left=(cut*100)+'%';
document.getElementById('wireset').onclick=function(){set(F.map(function(f){return R[f][2]}));src='';edited=false;sq=null;oo.textContent='';document.getElementById('wimap').textContent=''};
// where the slider values came from, saved with the prediction
function origin(){return src?src+(edited?' (changed)':''):(edited?'custom values':'typical values')}
var lt=document.getElementById('wiltbl'),D='—';
function list(){fetch('/predictions',{cache:'no-store'}).then(function(r){return r.json()}).then(function(L){PL=L;
var lc=document.getElementById('wilcap'),csv=document.getElementById('wiexp');document.getElementById('wilist').classList.remove('off');
if(!L.length){lc.textContent='Nothing saved yet. Set the sliders and click "Save this prediction"; then you can export the list to Excel or PDF here.';lt.classList.add('off');csv.classList.add('off');return}
lc.textContent=L.length+' saved, newest first. "Load" puts the values back into the sliders. "Hide" removes one from this list and the exports; it stays in predictions.jsonl. The live score always uses the latest model, so it can differ from the saved score after a new run.';
lt.classList.remove('off');csv.classList.remove('off');
lt.innerHTML='<table><thead><tr><th>Saved</th><th>Note</th><th>Starting point</th><th class="n">Score</th><th class="n">Chance</th><th>Cutoff</th><th>Run</th><th></th></tr></thead><tbody>'+L.map(function(p,i){
return '<tr><td>'+esc(p.saved_at)+'</td><td>'+esc(p.note||D)+'</td><td>'+esc(p.source||D)+'</td><td class="n">'+p.score.toFixed(2)+'</td><td class="n">'+(p.chance==null?D:pc(p.chance))+'</td><td>'+(p.above_cutoff==null?D:(p.above_cutoff?'above ':'below ')+p.cutoff)+'</td><td>'+esc(p.run_id||D)+'</td><td class="wiact"><button class="btn" type="button" data-p="'+i+'">Load</button> <button class="btn" type="button" data-h="'+p.line+'" aria-label="Hide the prediction saved '+esc(p.saved_at)+'">Hide</button></td></tr>'}).join('')+'</tbody></table>'
}).catch(function(){document.getElementById('wilcap').textContent='Could not read saved predictions. '+NOSRV})}
lt.addEventListener('click',function(e){var h=e.target.closest('button[data-h]');if(h){hideOne(h);return}
var b=e.target.closest('button[data-p]');if(!b)return;var p=PL[+b.dataset.p];
set(F.map(function(f){return p.values[f]!=null?p.values[f]:R[f][2]}));src=p.source||'saved prediction';edited=false;sq=null;oo.textContent='';
document.getElementById('wimap').textContent='';document.getElementById('whatif').scrollIntoView({behavior:RM?'auto':'smooth'})});
function hideOne(btn){if(!confirm('Hide this saved prediction? It stays in predictions.jsonl, so it can be brought back.'))return;btn.disabled=true;
fetch('/predictions/hide',{method:'POST',headers:{'X-Requested-With':'report','Content-Type':'application/json'},body:JSON.stringify({line:+btn.dataset.h})}).then(function(r){return r.json().then(function(j){return [r.status,j]})}).then(function(x){
if(x[0]!==200){btn.disabled=false;document.getElementById('wilcap').textContent=x[1].error||'Hide failed.';return}list()}).catch(function(){btn.disabled=false;document.getElementById('wilcap').textContent='Hide failed. '+NOSRV})}
document.getElementById('wisave').onclick=function(){var b=this,st=document.getElementById('wisaved'),nt=document.getElementById('winote');b.disabled=true;st.textContent='Saving…';
fetch('/predictions',{method:'POST',headers:{'X-Requested-With':'report','Content-Type':'application/json'},body:JSON.stringify({values:V,note:nt.value,source:origin()})}).then(function(r){return r.json().then(function(j){return [r.status,j]})}).then(function(x){b.disabled=false;
if(x[0]!==200){st.textContent=x[1].error||'Save failed.';return}st.textContent='Saved (score '+x[1].score.toFixed(2)+').';nt.value='';list()
}).catch(function(){b.disabled=false;st.textContent='Save failed. '+NOSRV})};
function load(i){var c=C[i],nm=AR[c[6]];set(W.cells[i]);src=nm||'map square';edited=false;tested(i);
var here=document.getElementById('mapbox').parentElement.id==='mapslot-wi';
document.getElementById('wimap').innerHTML='Loaded '+(nm?esc(nm):'this square')+' (typical values of its '+c[2].toLocaleString()+' locations)'+(here?'.':' into What if? <a href="#/whatif">Open What if?</a>')}
if(W.cells.length===C.length){[mp,LM&&lmEl].forEach(function(el){if(el)el.addEventListener('click',function(e){var r=e.target.closest&&e.target.closest('[data-i]');
if(!r||box.classList.contains('off')||(LM&&LM.dragging.moved()))return;load(+r.dataset.i)})});
// keyboard and screen-reader route to the same squares: one entry per named area, its busiest square
var best={};C.forEach(function(c,i){var a=c[6];if(AR[a]&&(best[a]==null||c[2]>C[best[a]][2]))best[a]=i});
var opts=Object.keys(best).map(function(a){return [AR[a],best[a]]}).sort(function(x,y){return x[0].localeCompare(y[0])});
if(opts.length){var ap=document.getElementById('wiarea');ap.innerHTML='<option value="">Choose an area…</option>'+opts.map(function(o){return '<option value="'+o[1]+'">'+esc(o[0])+' ('+C[o[1]][2].toLocaleString()+' places)</option>'}).join('');
ap.addEventListener('change',function(){if(ap.value!==''&&!box.classList.contains('off'))load(+ap.value)});document.getElementById('wipick').classList.remove('off')}}
set(F.map(function(f){return R[f][2]}))})();/*/WHATIF*/
