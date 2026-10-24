/*HISTORY*/var ARCH=(location.pathname.match(/^\/runs\/([^\/]+)\/?$/)||[])[1];
(function(){var cap=document.getElementById('hcap'),pick=document.getElementById('hpick'),wrap=document.getElementById('hwrap'),sa=document.getElementById('ha'),sb=document.getElementById('hb'),R=[],D='—';
if(ARCH){var ab=document.getElementById('arch');ab.innerHTML='Viewing saved run <b>'+esc(ARCH)+'</b> · <a href="/'+esc(location.hash)+'">Back to latest</a>';ab.classList.remove('off')}
function td(v){return '<td class="n">'+(v==null?D:esc(v))+'</td>'}
function grp(t){return '<tr class="grp"><td colspan="4">'+t+'</td></tr>'}
// good=true colours the change: higher is better for every metric shown
function num(name,a,b,good){var d=(a==null||b==null)?null:b-a,c=good&&d!=null&&Math.abs(d)>=.0005?(d>0?' up':' dn'):'';
return '<tr><td>'+esc(name)+'</td>'+td(a==null?null:a.toFixed(3))+td(b==null?null:b.toFixed(3))+'<td class="n'+c+'">'+(d==null?D:(d>0?'+':'')+d.toFixed(3))+'</td></tr>'}
function byName(list){var o={};(list||[]).forEach(function(x){o[x[0]]=x});return o}
function draw(){var A=R[sa.selectedIndex],B=R[sb.selectedIndex],ma=A.meta||{},mb=B.meta||{},h=grp('Settings');
document.getElementById('hoa').href='/runs/'+A.id+'/';document.getElementById('hob').href='/runs/'+B.id+'/';
[['Created','created'],['Trees','trees'],['Regions','blocks'],['Folds','folds'],['Threshold (µg/L)','threshold'],['Locations used','rows'],['Features','n_features']].forEach(function(s){
var a=ma[s[1]],b=mb[s[1]],ch=a!=null&&b!=null&&a!==b;h+='<tr'+(ch?' class="chg"':'')+'><td>'+s[0]+'</td>'+td(a)+td(b)+'<td class="n">'+(ch?'changed':'')+'</td></tr>'});
if(ma.features&&mb.features){var onlyA=ma.features.filter(function(f){return mb.features.indexOf(f)<0}),onlyB=mb.features.filter(function(f){return ma.features.indexOf(f)<0});
if(onlyA.length||onlyB.length)h+='<tr class="chg"><td>Feature list</td><td>'+esc(onlyA.join(', ')||D)+'</td><td>'+esc(onlyB.join(', ')||D)+'</td><td class="n">changed</td></tr>'}
var xa=byName(A.metrics),xb=byName(B.metrics),names=Object.keys(xb).concat(Object.keys(xa).filter(function(k){return !xb[k]}));
h+=grp('Fair test: new regions (spatial CV)');names.forEach(function(k){h+=num(k,xa[k]&&xa[k][2],xb[k]&&xb[k][2],true)});
h+=num('Best F1',ma.best_f1,mb.best_f1,true);
h+=grp('Easy test: random split');names.forEach(function(k){h+=num(k,xa[k]&&xa[k][1],xb[k]&&xb[k][1],true)});
var ia=byName(A.importance),ib=byName(B.importance),fs=Object.keys(ib).concat(Object.keys(ia).filter(function(k){return !ib[k]}));
h+=grp('Clue importance (not better or worse, just different)');fs.forEach(function(k){h+=num(FN[k]||k,ia[k]&&ia[k][1],ib[k]&&ib[k][1],false)});
wrap.innerHTML='<table><thead><tr><th>Item</th><th class="n">Run A</th><th class="n">Run B</th><th class="n">B − A</th></tr></thead><tbody>'+h+'</tbody></table>'}
fetch('/runs',{cache:'no-store'}).then(function(r){return r.json()}).then(function(list){R=list;
if(!R.length){cap.textContent='No saved runs yet. Click "Run experiment" at the top; each finished run is saved here.';return}
var opts=R.map(function(r){var m=r.meta||{};return '<option>'+esc(r.id)+(m.spatial_auc!=null?' · AUC '+m.spatial_auc.toFixed(3):'')+(m.trees?' · '+m.trees+' trees':'')+'</option>'}).join('');
sa.innerHTML=sb.innerHTML=opts;sa.selectedIndex=Math.min(1,R.length-1);sb.selectedIndex=0;
for(var i=0;i<R.length;i++)if(R[i].id===ARCH)sa.selectedIndex=i;
cap.textContent=R.length+' saved run'+(R.length>1?'s':'')+', newest first. Pick two runs to compare. B − A is the change: green is better, red is worse. "Open" shows that run’s full page.';
pick.classList.remove('off');wrap.classList.remove('off');sa.onchange=sb.onchange=draw;draw()
}).catch(function(){cap.textContent='Run history needs the local server: run python serve.py, then open http://localhost:8000.'})})();/*/HISTORY*/
