function bar(l,v,max,cls,txt){return '<div class="row"><span>'+l+'</span><div class="track"><div class="fill '+(cls||'')+'" style="width:'+(v/max*100)+'%"></div></div><span>'+txt+'</span></div>'}
var H=(DATA&&DATA.hist)||[["0–1",22522],["1–2",7727],["2–5",8665],["5–10",5287],["10–50",8147],["50–100",1756],["100+",2071]];
// scale to the tallest bar and colour bars from the run's threshold, since both change with run settings
var hmax=Math.max.apply(0,H.map(function(h){return h[1]})),hthr=(DATA&&DATA.meta&&DATA.meta.threshold)||10;
document.getElementById('hist').innerHTML=H.map(function(h){return bar(h[0].replace(/[-–]/,' to ')+(parseFloat(h[0])>=hthr?' · over':''),h[1],hmax,parseFloat(h[0])>=hthr?'over':'b',h[1].toLocaleString())}).join('');
var M=(DATA&&DATA.metrics)||[["ROC-AUC",.871,.716],["PR-AUC",.651,.331],["Precision @ top 10%",.738,.382],["Recall @ top 20%",.621,.377]];
document.getElementById('met').innerHTML=M.map(function(m){return '<div class="pair">'+bar(FL[m[0]]||m[0],m[1],1,'b',m[1].toFixed(3))+bar('',m[2],1,'',m[2].toFixed(3))+'</div>'}).join('');
var I=(DATA&&DATA.importance)||[["twi",.141],["fluvisols",.119],["pet",.102],["aet",.099],["pH_subsoil",.096],["aridity",.092],["precip",.088],["sand_subsoil",.085],["clay_topsoil",.085],["alpha_Priestley_Taylor",.051],["temp",.043]];
// importances sum to 1, so fewer clues means longer bars: scale to the largest one
var imax=Math.max.apply(0,I.map(function(i){return i[1]}));
document.getElementById('imp').innerHTML=I.map(function(i){return bar(FN[i[0]]||i[0],i[1],imax,'',i[1].toFixed(3))}).join('');
var C=(DATA&&DATA.cells)||[],AR=(DATA&&DATA.areas)||[],CD=(DATA&&DATA.meta&&DATA.meta.cell_deg)||10,thr=(DATA&&DATA.meta&&DATA.meta.threshold)||10,S=10;
// fixed risk ramp for the share over the limit (0, under 10%, under 25%, under 50%, 50% and more): same in every theme
var RAMP=['#efe4c4','#e8b860','#d9772f','#b23a22','#6e1424'],RLAB=['0%','under 10%','10 to 25%','25 to 50%','50% or more'];
function rs(v){return v<=0?0:v<.1?1:v<.25?2:v<.5?3:4}function rc(v){return RAMP[rs(v)]}
var mp=document.getElementById('map'),mx=Math.round(360/CD),my=Math.round(180/CD),s='';
function esc(t){return String(t).replace(/&/g,'&amp;').replace(/</g,'&lt;')}
function vb(a,b,t,u){mp.setAttribute('viewBox',((a+180)/CD*S)+' '+((90-t)/CD*S)+' '+((b-a)/CD*S)+' '+((t-u)/CD*S));
LB=[[Math.max(u,-85),a],[Math.min(t,85),b]];fitted=false;if(LM&&BASE&&lmEl.clientWidth){LM.fitBounds(LB);fitted=true}}
for(var g=1;g<mx;g++)s+='<line x1="'+g*S+'" y1="0" x2="'+g*S+'" y2="'+my*S+'" stroke="var(--grid)" stroke-opacity=".5"/>';
for(g=1;g<my;g++)s+='<line x1="0" y1="'+g*S+'" x2="'+mx*S+'" y2="'+g*S+'" stroke="var(--grid)" stroke-opacity=".5"/>';
s+='<rect x="0" y="0" width="'+mx*S+'" height="'+my*S+'" fill="none" stroke="var(--ink)" stroke-width="1.5"/>';
C.forEach(function(c,i){s+='<rect x="'+(c[0]*S+.5)+'" y="'+(c[1]*S+.5)+'" width="'+(S-1)+'" height="'+(S-1)+'" fill="'+rc(c[3])+'" fill-opacity=".92" stroke="#201b17" stroke-width=".4" stroke-opacity="'+(c[2]<5?.15:.5)+'" data-i="'+i+'"/>'});
// half or more over the limit: a hatch on top, so those squares stand out without colour
C.forEach(function(c){if(c[3]>=.5)s+='<rect class="hx" x="'+(c[0]*S+.5)+'" y="'+(c[1]*S+.5)+'" width="'+(S-1)+'" height="'+(S-1)+'" fill="url(#hxg)" pointer-events="none"/>'});
mp.innerHTML=s;
// real map: the same squares on a pannable basemap (Leaflet). Without Leaflet (offline) only the grid shows.
// Tile sources need no API key. If one keeps failing (blocked, retired), the next style is tried.
var LM=null,LB=null,fitted=false,BASE='',lmEl=document.getElementById('lmap'),mb=document.getElementById('mapbase');
function cells(){return document.querySelectorAll('#map rect[data-i],#lmap path[data-i]')}
var ESRI='https://server.arcgisonline.com/ArcGIS/rest/services/',EA='Tiles &copy; <a href="https://www.esri.com">Esri</a>',OSMA='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors';
var STY={gray:['Gray map',function(dk){var g=dk?'Dark':'Light';return [ESRI+'Canvas/World_'+g+'_Gray_Base/MapServer/tile/{z}/{y}/{x}',ESRI+'Canvas/World_'+g+'_Gray_Reference/MapServer/tile/{z}/{y}/{x}',EA+' &mdash; Esri, HERE, Garmin, '+OSMA,16]}],
streets:['Street map',function(){return ['https://tile.openstreetmap.org/{z}/{x}/{y}.png',null,OSMA,19]}],
satellite:['Satellite',function(){return [ESRI+'World_Imagery/MapServer/tile/{z}/{y}/{x}',ESRI+'Reference/World_Boundaries_and_Places/MapServer/tile/{z}/{y}/{x}',EA+' &mdash; Esri, Maxar, Earthstar Geographics',18]}]},SK=Object.keys(STY);
if(window.L&&lmEl){
LM=L.map(lmEl,{center:[20,0],zoom:1,minZoom:1,maxZoom:10,zoomSnap:.25,worldCopyJump:true,maxBounds:[[-85,-200],[85,200]],maxBoundsViscosity:.8});
LM.createPane('labels').style.zIndex=450;LM.getPane('labels').style.pointerEvents='none';// place names above the squares
var tl=[],tk='';
function lum(h){h=h.replace('#','');if(h.length===3)h=h.replace(/./g,'$&$&');var n=parseInt(h,16);return isNaN(n)?0:((n>>16&255)*.299+(n>>8&255)*.587+(n&255)*.114)/255}
// gray map follows the page: dark tiles when the paper color is dark (checked on every theme change)
function tiles(){if(!BASE)return;var dk=lum(getComputedStyle(R).getPropertyValue('--paper').trim())<.5,k=BASE+dk;if(k===tk)return;tk=k;
tl.forEach(function(t){LM.removeLayer(t)});var d=STY[BASE][1](dk),bad=0,ok=0,st=BASE;
var base=L.tileLayer(d[0],{maxNativeZoom:d[3],maxZoom:20,attribution:d[2]});
base.on('tileload',function(){ok++});base.on('tileerror',function(){if(++bad>=4&&!ok&&BASE===st){var n=SK[(SK.indexOf(st)+1)%SK.length];if(!fails[n]){fails[st]=1;setBase(n,1)}}});
tl=[base.addTo(LM)];if(d[1])tl.push(L.tileLayer(d[1],{pane:'labels',maxNativeZoom:d[3],maxZoom:20}).addTo(LM))}
var fails={};
new MutationObserver(tiles).observe(R,{attributes:true,attributeFilter:['data-theme','data-palette']});
matchMedia('(prefers-color-scheme: dark)').addEventListener('change',tiles);
C.forEach(function(c,i){var lo=c[0]*CD-180,la=90-c[1]*CD;
L.rectangle([[la-CD,lo],[la,lo+CD]],{color:'#201b17',weight:.6,opacity:c[2]<5?.2:.5,fillColor:rc(c[3]),fillOpacity:.85}).addTo(LM).getElement().setAttribute('data-i',i)});
C.forEach(function(c){if(c[3]<.5)return;var lo=c[0]*CD-180,la=90-c[1]*CD;L.rectangle([[la-CD,lo],[la,lo+CD]],{stroke:false,fillColor:'url(#hx)',fillOpacity:1,interactive:false}).addTo(LM).getElement().classList.add('hx')});
// the map may start hidden (one report section at a time, or moved into What if?): resize and fit once it has a size
new ResizeObserver(function(){if(!lmEl.clientWidth)return;LM.invalidateSize();if(!fitted&&LB){LM.fitBounds(LB);fitted=true}}).observe(lmEl);
mb.innerHTML=SK.map(function(k){return '<button class="toggle" type="button" data-b="'+k+'">'+STY[k][0]+'</button>'}).join('')+'<button class="toggle" type="button" data-b="">Grid only</button>';mb.classList.remove('off');
mb.addEventListener('click',function(e){var b=e.target.closest('button');if(b)setBase(b.dataset.b)})}
// auto = switched by the fallback, so the saved choice stays what the person picked
function setBase(b,auto){BASE=LM&&STY[b]?b:'';if(lmEl)lmEl.hidden=!BASE;mp.style.display=BASE?'none':'';if(tip)hide();
[].forEach.call(mb.children,function(x){x.classList.toggle('on',x.dataset.b===BASE);x.setAttribute('aria-pressed',x.dataset.b===BASE)});
if(!auto)try{localStorage.setItem('arsenic-basemap',BASE||'grid')}catch(e){}
if(BASE){tiles();if(lmEl.clientWidth){LM.invalidateSize();if(!fitted&&LB){LM.fitBounds(LB);fitted=true}}}}
var gxs=C.map(function(c){return c[0]}),gys=C.map(function(c){return c[1]});
var W=C.length?[Math.max(-180,Math.min.apply(0,gxs)*CD-180-CD),Math.min(180,(Math.max.apply(0,gxs)+1)*CD-180+CD),Math.min(90,90-Math.min.apply(0,gys)*CD+CD),Math.max(-90,90-(Math.max.apply(0,gys)+1)*CD-CD)]:[-180,180,90,-90];
var V=[['World',W],['Americas',[-170,-30,72,-45]],['Europe and Africa',[-25,65,72,-40]],['South and East Asia',[60,150,55,-12]],['Oceania',[110,180,5,-48]]];
var vw=document.getElementById('views');
vw.innerHTML=V.map(function(v,i){return '<button class="toggle" type="button" data-v="'+i+'">'+v[0]+'</button>'}).join('');
function setView(i){vb.apply(0,V[i][1]);[].forEach.call(vw.children,function(b,j){b.classList.toggle('on',i===j);b.setAttribute('aria-pressed',i===j)})}
vw.addEventListener('click',function(e){var b=e.target.closest('button');if(b)setView(+b.dataset.v)});
setView(0);
var sb='';try{sb=localStorage.getItem('arsenic-basemap')||''}catch(e){}setBase(sb==='grid'?'':STY[sb]?sb:'gray');
// what the colour shows: the share over the limit, or where the model goes wrong (out-of-fold scores, at the best-F1 cutoff)
var E=(DATA&&DATA.errors&&DATA.errors.length===C.length)?DATA.errors:null,MODE=0,ecut=DATA&&DATA.meta&&DATA.meta.best_f1_cutoff;
var PB=(DATA&&DATA.published_cells&&DATA.published_cells.length===C.length)?DATA.published_cells:null;
var MODES=[['Share over the limit',function(c){return c[3]},'over the limit'],
['Unsafe places the model missed',function(c,e){return e[0]?e[1]/e[0]:null},'of unsafe places missed'],
['Safe places it flagged',function(c,e){var safe=c[2]-e[0];return safe?e[2]/safe:null},'of safe places flagged'],
['Eawag’s published map',function(c,e,i){return PB?PB[i]:null},'published probability']];
var CAPS=['Darker squares have a larger share of their measured locations over '+thr+' µg/L; hatched squares have half or more over.',
'Darker squares mean the model missed more of the unsafe places there: it scored them below the cutoff ('+ecut+') when tested on unseen regions. Dashed squares have no unsafe places, so there is nothing to miss.',
'Darker squares mean the model flagged more of the safe places there (score at or above the cutoff, '+ecut+'), which would waste tests. Dashed squares have no safe places, so there is nothing to flag.',
'Eawag’s own published probability of arsenic over 10 µg/L (Podgorski & Berg 2020), averaged over the places in each square. Compare it with the first view.'];
function paint(m){MODE=m;document.getElementById('mapbox').setAttribute('data-mode',m);
var nil=0;[].forEach.call(cells(),function(r){var i=+r.dataset.i,v=MODES[m][1](C[i],E?E[i]:null,i);if(v==null)nil++;
// nothing to count (no unsafe places to miss, no safe places to flag): no fill, dashed outline
r.classList.toggle('nil',v==null);r.setAttribute('fill-opacity',v==null?0:r.tagName==='path'?.85:.92);r.setAttribute('fill',v==null?'none':rc(v))});
document.getElementById('mapcap').textContent='Each square is '+CD+'° × '+CD+'° (about '+Math.round(CD*111)+' km across). '+CAPS[m]+' A faint outline means fewer than 5 measurements, so treat it with care. Area names come from the nearest populated place and can be off near borders and coasts. Hover or tap a square for details. '+(LM?'On the real map, drag to move and scroll or pinch to zoom; the buttons jump to a region.':'Use the buttons to zoom.');
var LT=['Share over the limit','Share of unsafe places the model missed','Share of safe places the model flagged','Published probability'][m];
document.getElementById('mapleg').innerHTML='<span class="k">'+LT+'</span>'+RAMP.map(function(c,j){var h=j===4&&m===0;return '<span><i style="background:'+c+'"'+(h?' class="hxs"':'')+'></i>'+RLAB[j]+(h?', hatched':'')+'</span>'}).join('')+(nil?'<span><i class="nils"></i>none to count</span>':'');
[].forEach.call(document.getElementById('mapmode').children,function(b,j){b.classList.toggle('on',j===m);b.setAttribute('aria-pressed',j===m)})}
var mm=document.getElementById('mapmode');
if(E){mm.innerHTML=MODES.filter(function(x,i){return i<3||PB}).map(function(x,i){return '<button class="toggle" type="button" data-m="'+i+'">'+x[0]+'</button>'}).join('');mm.classList.remove('off');
mm.addEventListener('click',function(e){var b=e.target.closest('button');if(b)paint(+b.dataset.m)})}
paint(0);
var tip=document.createElement('div');tip.id='tip';document.body.appendChild(tip);
var cur=null;
function hide(){tip.style.display='none';if(cur){cur.classList.remove('on');cur=null}}
function fm(v){return v>=100?Math.round(v):v>=10?v.toFixed(1):v.toFixed(2)}
function show(e){var r=e.target.closest&&e.target.closest('[data-i]');if(!r){hide();return}
if(cur!==r){if(cur)cur.classList.remove('on');cur=r;r.classList.add('on')}
var c=C[r.dataset.i],lo=c[0]*CD-180,la=90-c[1]*CD,nm=AR[c[6]];
tip.innerHTML=(nm?'<strong>'+esc(nm)+'</strong>'+(c[7]?'<span>+ '+c[7]+' nearby area'+(c[7]>1?'s':'')+'</span><br>':''):'')+'<b>'+Math.round(c[3]*100)+'%</b> over the limit<br>'+c[2].toLocaleString()+' measurements'+(c[2]<5?' (few, so less reliable)':'')+'<br>median '+fm(c[4])+' · highest '+fm(c[5])+' µg/L<br>'+(E?'model missed '+E[r.dataset.i][1]+' of '+E[r.dataset.i][0]+' unsafe · flagged '+E[r.dataset.i][2]+' of '+(c[2]-E[r.dataset.i][0])+' safe<br>':'')+'<span>lon '+lo+'° to '+(lo+CD)+'° · lat '+(la-CD)+'° to '+la+'°</span>';
tip.style.display='block';var w=tip.offsetWidth,h=tip.offsetHeight,x=e.clientX+14,y=e.clientY+14;
if(x+w>innerWidth-8)x=e.clientX-w-14;if(y+h>innerHeight-8)y=e.clientY-h-14;tip.style.left=x+'px';tip.style.top=y+'px'}
[mp,LM&&lmEl].forEach(function(el){if(!el)return;el.addEventListener('pointermove',show);el.addEventListener('pointerdown',show);el.addEventListener('pointerleave',hide)});
if(LM)LM.on('movestart zoomstart',hide);
var HS=(DATA&&DATA.hotspots)||[],hotEl=document.getElementById('hot');
document.getElementById('hotcap').textContent=HS.length?'Named areas with at least '+((DATA.meta&&DATA.meta.min_n)||30)+' measurements, ranked by the share over '+thr+' µg/L. Hover or tap a row to outline its squares on the map; press Enter or click to zoom to it. Shares describe grid-cell areas, not individual wells, and area names are approximate.':'The area ranking needs the optional reverse_geocoder and pycountry packages.';
hotEl.innerHTML=HS.map(function(h,i){return '<div class="hr" role="listitem" tabindex="0" data-r="'+i+'"><span class="k">'+(i+1)+'</span><span><b>'+esc(h[0])+'</b><br><span class="small">'+h[1].toLocaleString()+' measurements · median '+fm(h[3])+' · highest '+fm(h[4])+' µg/L</span></span><div class="track"><div class="fill'+(h[2]>=.5?' hatch':'')+'" style="width:'+h[2]*100+'%;background-color:'+rc(h[2])+(h[2]>=.5?'':';background-image:none')+'"></div></div><span>'+Math.round(h[2]*100)+'%</span></div>'}).join('');
function cellsOf(i){var ix=AR.indexOf(HS[i][0]);return C.filter(function(c){return c[6]===ix})}
function hl(i){var ix=i==null?-2:AR.indexOf(HS[i][0]);[].forEach.call(cells(),function(r){r.classList.toggle('hot',C[r.dataset.i][6]===ix)})}
function zoomTo(i){var a=cellsOf(i);if(!a.length)return;var xs=a.map(function(c){return c[0]}),ys=a.map(function(c){return c[1]});
var x0=Math.min.apply(0,xs),x1=Math.max.apply(0,xs)+1,y0=Math.min.apply(0,ys),y1=Math.max.apply(0,ys)+1;
var cx=(x0+x1)/2*CD-180,cy=90-(y0+y1)/2*CD,w=Math.max((x1-x0+6)*CD,(y1-y0+6)*CD*1.6,16*CD),h=w/1.6;
vb(cx-w/2,cx+w/2,cy+h/2,cy-h/2);[].forEach.call(vw.children,function(b){b.classList.remove('on');b.setAttribute('aria-pressed','false')});(BASE?lmEl:mp).scrollIntoView({block:'center',behavior:RM?'auto':'smooth'})}
function rowOf(e){return e.target.closest&&e.target.closest('.hr')}
hotEl.addEventListener('mouseover',function(e){var r=rowOf(e);if(r)hl(+r.dataset.r)});
hotEl.addEventListener('mouseleave',function(){hl(null)});
hotEl.addEventListener('focusin',function(e){var r=rowOf(e);if(r)hl(+r.dataset.r)});
hotEl.addEventListener('focusout',function(){hl(null)});
hotEl.addEventListener('click',function(e){var r=rowOf(e);if(r){hl(+r.dataset.r);zoomTo(+r.dataset.r)}});
hotEl.addEventListener('keydown',function(e){var r=rowOf(e);if(r&&(e.key==='Enter'||e.key===' ')){e.preventDefault();hl(+r.dataset.r);zoomTo(+r.dataset.r)}});
var CT=(DATA&&DATA.countries)||[],cw=document.getElementById('cwrap');
function pc(v){return v==null?'\u2014':Math.round(v*100)+'%'}
if(!CT.length){document.getElementById('ccap').textContent='The country table needs the optional reverse_geocoder and pycountry packages (pip install -r requirements.txt), then a new run.';document.getElementById('ctbl').hidden=true}else{
var cols=['Country','Locations','Over limit','Median (\u00b5g/L)','Highest (\u00b5g/L)','Unmanaged groundwater, rural','Unmanaged groundwater, urban'],sk=1,sd=-1,ct=document.getElementById('ctbl');
document.getElementById('ccap').textContent='All '+CT.length+' countries in the data set. Dimmed rows have fewer than 30 measurements, so their shares are unreliable. The last two columns are the share of municipal water that comes from unmanaged groundwater, from the second data file (116 countries; UNICEF/WHO JMP reports, or FAO AQUASTAT withdrawal where those are missing, with rural and urban then equal). A dash means the country is not in it. Click a column heading to sort.';
var drawC=function(){var rows=CT.slice().sort(function(a,b){var x=a[sk],y=b[sk];if(x==null)return 1;if(y==null)return -1;return (typeof x==='string'?x.localeCompare(y):x-y)*sd});
ct.innerHTML='<table><thead><tr>'+cols.map(function(c,i){return '<th tabindex="0" class="'+(i?'n':'')+'" data-k="'+i+'" aria-sort="'+(i===sk?(sd>0?'ascending':'descending'):'none')+'">'+c+(i===sk?(sd>0?' \u25b2':' \u25bc'):'')+'</th>'}).join('')+'</tr></thead><tbody>'+rows.map(function(r){return '<tr'+(r[1]<30?' class="dim"':'')+'><td>'+esc(r[0])+'</td><td class="n">'+r[1].toLocaleString()+'</td><td class="n">'+pc(r[2])+'</td><td class="n">'+fm(r[3])+'</td><td class="n">'+fm(r[4])+'</td><td class="n">'+pc(r[5])+'</td><td class="n">'+pc(r[6])+'</td></tr>'}).join('')+'</tbody></table>'};
var sortBy=function(e){var h=e.target.closest&&e.target.closest('th');if(!h)return;var k=+h.dataset.k;if(k===sk)sd=-sd;else{sk=k;sd=k?-1:1}drawC();var n=ct.querySelector('th[data-k="'+k+'"]');if(n&&e.type==='keydown')n.focus()};
ct.addEventListener('click',sortBy);ct.addEventListener('keydown',function(e){if(e.key==='Enter'||e.key===' '){e.preventDefault();sortBy(e)}});
drawC()}
var PH=(DATA&&DATA.ph)||[],pw=document.getElementById('phwrap');
if(!PH.length){pw.style.display='none'}else{
var gp=Math.round(((DATA.meta&&DATA.meta.positive_rate)||0)*100),dk=PH.map(function(p){return p.nearest_km}),mn=Math.min.apply(0,dk),mxk=Math.max.apply(0,dk),rk=PH[0].within.km;
document.getElementById('phcap').textContent='Local well studies in the Philippines, set beside the closest data in this data set. The data set itself has no Philippine locations.';
document.getElementById('ph').innerHTML=PH.map(function(p){
var rep=p.reports.map(function(r){return '<p><b>'+(Math.round(r[1]*1000)/10)+'%</b> '+esc(r[2])+' <span class="small">('+esc(r[0])+')</span></p>'}).join('');
var w=p.within,wt=w.n?'<b>'+Math.round(w.share*100)+'%</b> of '+w.n+' locations within '+w.km.toLocaleString()+' km were over '+thr+' µg/L <span class="small">('+w.areas.map(esc).join('; ')+')</span>':'No data set locations within '+w.km.toLocaleString()+' km.';
return '<div class="card"><h3>'+esc(p.label)+'</h3><p class="k">Local study</p>'+rep+'<p class="small">'+esc(p.source)+' · <a href="https://doi.org/'+p.doi+'">doi.org/'+p.doi+'</a></p><p class="k" style="margin-top:12px">Closest data in this set</p><p>Nearest location: <b>'+p.nearest_km.toLocaleString()+' km</b> away'+(p.nearest_area?' ('+esc(p.nearest_area)+')':'')+'</p><p>'+wt+'</p>'+(p.published_prob!=null?'<p class="k ph-pub">Eawag’s published map at this site</p><p><b>'+Math.round(p.published_prob*100)+'%</b> probability of arsenic over 10 µg/L <span class="small">(Podgorski &amp; Berg 2020, Fig. 2; a model estimate, not a measurement)</span></p>':'')+'</div>'}).join('');
document.getElementById('phnote').innerHTML='<h3>How to read this</h3><p>Across the whole data set, '+gp+'% of locations are over the limit. The closest data set locations to these study sites are '+mn.toLocaleString()+' to '+mxk.toLocaleString()+' km away, and only a handful lie within '+rk.toLocaleString()+' km, so their shares are unstable.</p>'+(DATA.ph_util?'<p>The second data file lists the Philippines: '+pc(DATA.ph_util[0])+' of rural and '+pc(DATA.ph_util[1])+' of urban municipal water comes from unmanaged groundwater.</p>':'')+'<p>The studies count wells (10 ppb is about 10 µg/L). The data set counts grid-cell areas, and the sampling differs, so the numbers are not directly comparable.</p><p>This shows where local studies report high shares while the data set has almost no data. It is not a test of the model. A real test needs Philippine measurements together with the 11 predictor layers at those sites.</p>'}
if(DATA&&DATA.meta){var m=DATA.meta,SV={rows:m.rows!=null?m.rows.toLocaleString():null,share:m.positive_rate!=null?(m.positive_rate*100).toFixed(1)+'%':null,n_features:m.n_features,spatial_auc:m.spatial_auc!=null?m.spatial_auc.toFixed(3):null};
[].forEach.call(document.querySelectorAll('[data-stat]'),function(e){var v=SV[e.dataset.stat];if(v!=null)e.textContent=v});var cg=document.getElementById('cfg');if(cg)cg.textContent=m.trees+' trees, '+m.blocks+' regions';
// numbers in the text that depend on the run; older runs without a key keep the text written in the template
[].forEach.call(document.querySelectorAll('[data-m]'),function(e){var k=e.dataset.m,v=k==='pct'?Math.round(m.positive_rate*100):m[k];if(v!=null)e.textContent=v.toLocaleString()})}
function pick(n){return M.filter(function(x){return x[0]===n})[0]||[n,0,0]}
var br=(DATA&&DATA.meta)?DATA.meta.positive_rate:.191,o=function(v){return Math.round(v*100)};
var A=pick('ROC-AUC'),P=pick('Precision @ top 10%'),Rc=pick('Recall @ top 20%');
var T=['If you picked locations at random, about '+o(br)+' out of every 100 would be over the safe limit.',
'If you tested only the 10% of locations the model ranks riskiest, about <b>'+o(P[2])+' out of every 100</b> would be over the limit, which is '+(P[2]/br).toFixed(1)+' times better than random. This is measured on regions the model had not seen.',
'Testing the riskiest 20% would find about <b>'+o(Rc[2])+'%</b> of all unsafe locations.',
'Ranking skill (ROC-AUC) of '+A[2].toFixed(2)+' means that, given one unsafe and one safe location, the model scores the unsafe one higher about '+o(A[2])+' times out of 100. A coin flip would score 50.',
'On the easy test (random split) the same model looks much better: '+o(P[1])+' out of 100 in the top 10%. That flatters it, because nearby places are alike and the model partly remembers its neighbours. The fair test on unseen regions is the one to trust.'];
document.getElementById('plain').innerHTML=T.map(function(t){return '<p>'+t+'</p>'}).join('');
document.getElementById('sum').innerHTML='<b>What we found.</b> Testing the riskiest 10% of places picked by the model would be over the limit for about '+o(P[2])+' in every 100, against '+o(br)+' in 100 by chance, even in regions it had never seen.';

// Overview: lead with the finding, then a dumbbell of random split against unseen regions (scaled to this run's numbers)
(function(){var A=pick('ROC-AUC'),t=document.getElementById('ovtitle'),d=document.getElementById('dumb');
if(A[2]&&A[1])t.innerHTML='Tested on unseen regions, the model scores <em>'+A[2].toFixed(3)+'</em>, not '+A[1].toFixed(3);
var lo=Math.max(0,Math.floor(Math.min.apply(0,M.map(function(m){return Math.min(m[1],m[2])}))*10-.5)/10),hi=Math.min(1,Math.ceil(Math.max.apply(0,M.map(function(m){return Math.max(m[1],m[2])}))*10+.5)/10),
x=function(v){return ((v-lo)/(hi-lo)*100).toFixed(2)},ax='',k;
for(k=lo;k<=hi+1e-9;k+=.1)ax+='<span style="left:'+x(k)+'%">'+k.toFixed(1)+'</span>';
d.setAttribute('aria-label','Random split against unseen regions: '+M.map(function(m){return (FL[m[0]]||m[0])+' '+m[1].toFixed(3)+' against '+m[2].toFixed(3)}).join('; '));
d.innerHTML=M.map(function(m){var a=Math.min(m[1],m[2]),b=Math.max(m[1],m[2]);
return '<div class="db-row"><span class="db-l">'+esc(FL[m[0]]||m[0])+'</span><div class="db-t"><i class="db-bar" style="left:'+x(a)+'%;width:'+(x(b)-x(a))+'%"></i>'
+'<b class="db-d r" style="left:'+x(m[1])+'%"></b><b class="db-d u" style="left:'+x(m[2])+'%"></b>'
+'<span class="db-v r" style="left:'+x(m[1])+'%">'+m[1].toFixed(3)+'</span><span class="db-v u" style="left:'+x(m[2])+'%">'+m[2].toFixed(3)+'</span></div></div>'}).join('')
+'<div class="db-row db-ax" aria-hidden="true"><span></span><div class="db-axis">'+ax+'</div></div>'})();
