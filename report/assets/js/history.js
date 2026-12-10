/*HISTORY*/var ARCH=(location.pathname.match(/^\/runs\/([^\/]+)\/?$/)||[])[1];
(function(){var cap=document.getElementById('hcap'),pick=document.getElementById('hpick'),wrap=document.getElementById('hwrap'),sa=document.getElementById('ha'),sb=document.getElementById('hb'),R=[],D='—';
if(ARCH){var ab=document.getElementById('arch');ab.innerHTML='Viewing saved run <b>'+esc(ARCH)+'</b> · <a href="/'+esc(location.hash)+'">Back to latest</a>';ab.classList.remove('off')}
function td(v){return '<td class="n">'+(v==null?D:esc(v))+'</td>'}
function grp(t){return '<tr class="grp"><td colspan="4">'+t+'</td></tr>'}
// good=true colours the change: higher is better for every metric shown
function num(name,a,b,good){var d=(a==null||b==null)?null:b-a,c=good&&d!=null&&Math.abs(d)>=.0005?(d>0?' up':' dn'):'';
return '<tr><td>'+esc(name)+'</td>'+td(a==null?null:a.toFixed(3))+td(b==null?null:b.toFixed(3))+'<td class="n'+c+'">'+(d==null?D:(d>0?'+':'')+d.toFixed(3))+'</td></tr>'}
// runs saved before 'created' was recorded: their folder name is the save time
function when(r){var m=r.meta||{};return m.created||r.id.replace(/_(\d\d)(\d\d)(\d\d)$/,' $1:$2:$3')+' (saved)'}
function byName(list){var o={};(list||[]).forEach(function(x){o[x[0]]=x});return o}
function draw(){var A=R[sa.selectedIndex],B=R[sb.selectedIndex],ma=Object.assign({},A.meta,{created:when(A)}),mb=Object.assign({},B.meta,{created:when(B)}),h=grp('Settings');
h+='<tr><td>Note</td><td>'+esc(A.note||D)+'</td><td>'+esc(B.note||D)+'</td><td></td></tr>';
document.getElementById('hnote').value=B.note||'';document.getElementById('hsaved').textContent='';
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
function fill(){var ia=sa.selectedIndex,ib=sb.selectedIndex;sa.innerHTML=sb.innerHTML=R.map(function(r){var m=r.meta||{};return '<option>'+esc(r.id)+(m.spatial_auc!=null?' · AUC '+m.spatial_auc.toFixed(3):'')+(m.trees?' · '+m.trees+' trees':'')+(r.note?' · '+esc(r.note.slice(0,40)):'')+'</option>'}).join('');if(ia>=0){sa.selectedIndex=ia;sb.selectedIndex=ib}}
document.getElementById('hsave').onclick=function(){var b=this,B=R[sb.selectedIndex],st=document.getElementById('hsaved'),nt=document.getElementById('hnote').value;b.disabled=true;st.textContent='Saving…';
fetch('/runs/'+B.id+'/note',{method:'POST',headers:{'X-Requested-With':'report','Content-Type':'application/json'},body:JSON.stringify({note:nt})}).then(function(r){return r.json().then(function(j){return [r.status,j]})}).then(function(x){b.disabled=false;
if(x[0]!==200){st.textContent=x[1].error||'Save failed.';return}B.note=nt.trim();fill();draw();st.textContent='Saved.'}).catch(function(){b.disabled=false;st.textContent='Save failed. Is serve.py still running?'})};
// export the A/B table exactly as shown; the guard stops Excel running a note as a formula
document.getElementById('hcmp').onclick=function(){var q=function(v){v=String(v).replace(/\u2212/g,'-');if(/^[=+@\t\r]/.test(v)||/^-[^0-9.]/.test(v))v="'"+v;return /[",\n]/.test(v)?'"'+v.replace(/"/g,'""')+'"':v};
var A=R[sa.selectedIndex],B=R[sb.selectedIndex],rows=[['Item','Run A ('+A.id+')','Run B ('+B.id+')','B - A']];
[].forEach.call(wrap.querySelectorAll('tbody tr'),function(tr){var c=[].map.call(tr.cells,function(x){return x.textContent});rows.push(tr.classList.contains('grp')?[c[0],'','','']:c)});
var a=document.createElement('a');a.href=URL.createObjectURL(new Blob(['\ufeff'+rows.map(function(r){return r.map(q).join(',')}).join('\n')],{type:'text/csv'}));
a.download='compare_'+A.id+'_vs_'+B.id+'.csv';document.body.appendChild(a);a.click();setTimeout(function(){URL.revokeObjectURL(a.href);a.remove()},500)};
fetch('/runs',{cache:'no-store'}).then(function(r){return r.json()}).then(function(list){R=list;
if(!R.length){cap.textContent='No saved runs yet. Click "Run experiment" at the top; each finished run is saved here.';return}
fill();sa.selectedIndex=Math.min(1,R.length-1);sb.selectedIndex=0;
for(var i=0;i<R.length;i++)if(R[i].id===ARCH)sa.selectedIndex=i;
cap.textContent=R.length+' saved run'+(R.length>1?'s':'')+', newest first. Pick two runs to compare. B − A is the change: green is better, red is worse. "Open" shows that run’s full page.';
pick.classList.remove('off');wrap.classList.remove('off');document.getElementById('hexp').classList.remove('off');document.getElementById('hnotebox').classList.remove('off');sa.onchange=sb.onchange=draw;draw()
}).catch(function(){cap.textContent='Run history needs the local server: run python serve.py, then open http://localhost:8000.'})})();/*/HISTORY*/
