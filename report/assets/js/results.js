/*RESULTS*/(function(){if(!DATA||!DATA.meta)return;var m=DATA.meta,f3=function(v){return v.toFixed(3)},$=function(id){return document.getElementById(id)};
// runs saved before these features existed lack the keys: hide their blocks (heading + caption + body)
function hide(id){var e=$(id);e=e.closest('figure')||e;e.hidden=true;for(var i=0;i<2&&e.previousElementSibling;i++){e=e.previousElementSibling;e.hidden=true}}
// spread over region layouts (4th metrics column)
if(M[0]&&M[0][3]!=null){$('met').classList.add('sd');$('met').innerHTML=M.map(function(x){return '<div class="pair">'+bar(FL[x[0]]||x[0],x[1],1,'b',f3(x[1]))+bar('',x[2],1,'',f3(x[2])+' ± '+x[3].toFixed(3))+'</div>'}).join('');
$('plain').insertAdjacentHTML('beforeend','<p>The fair-test numbers are the average over '+m.repeats+' different region layouts; ± is how much they moved between layouts. A small spread means the result does not hang on one lucky layout.</p>')}
if(m.f1_honest!=null)$('plain').insertAdjacentHTML('beforeend','<p>To call a place “test” or “skip”, a cutoff is needed. Picked while looking at the answers, the best cutoff gives an F1 of '+m.best_f1.toFixed(2)+'. Picked on the other rounds only, which is the honest way, F1 is <b>'+m.f1_honest.toFixed(2)+'</b>.</p>');
var B=DATA.baselines;
if(!B){hide('base')}else{$('base').innerHTML='<table><thead><tr><th>Model</th><th class="n">ROC-AUC</th><th class="n">PR-AUC</th><th class="n">Hit rate, top 10%</th><th class="n">Found, top 20%</th></tr></thead><tbody>'+
B.map(function(b){return '<tr'+(b[0]==='Random forest'?' class="on"':'')+'><td>'+esc(b[0])+'</td>'+b.slice(1).map(function(v){return '<td class="n">'+f3(v)+'</td>'}).join('')+'</tr>'}).join('')+'</tbody></table>'}
var G=DATA.budget;
if(!G){$('bud').closest('.rbox').hidden=true}else{var tot=G[G.length-1][2],r=$('bud');
var draw=function(){var g=G[Math.round(r.value/5)];$('budpct').textContent=g[0]+'%';
$('budbars').innerHTML=bar('Following the model',g[2],tot,'',g[2].toLocaleString())+bar('Picking at random',g[3],tot,'b',g[3].toLocaleString());
$('budtxt').textContent='Testing '+g[1].toLocaleString()+' places ('+g[0]+'%) finds '+g[2].toLocaleString()+' of the '+tot.toLocaleString()+' unsafe places when you follow the ranking, against about '+g[3].toLocaleString()+' picking at random'+(g[3]?' ('+(g[2]/g[3]).toFixed(1)+' times as many).':'.')+' Scores come from regions the model never saw.'};
r.addEventListener('input',draw);draw()}
var K=DATA.calibration;
if(!K){$('calbox').hidden=true}else{$('cal').innerHTML=K.map(function(k,i){return '<div class="pair">'+bar('Tenth '+(i+1)+' (score '+k[0].toFixed(2)+')',k[1],1,'b',Math.round(k[1]*100)+'%')+bar('',k[2],1,'',Math.round(k[2]*100)+'%')+'</div>'}).join('');
$('calnote').textContent='Brier score (lower is better; 0 is perfect): raw scores '+m.brier_raw.toFixed(3)+', calibrated chances '+m.brier_cal.toFixed(3)+', always saying '+o(br)+'% '+m.brier_base.toFixed(3)+'. What if? shows the calibrated chance next to the score.'}
$('errnote').innerHTML=DATA.errors?'<b>Where is it wrong?</b> The map under Data can show, per square, the unsafe places the model missed and the safe places it flagged. Use the buttons above the map.':'';
var PU=m.published;
$('pubnote').innerHTML=PU?'<b>Against Eawag’s published map.</b> At the same '+PU.n.toLocaleString()+' places, our ranking and theirs agree with a rank correlation of '+PU.spearman.toFixed(2)+' (1 = same order); '+Math.round(PU.top10_overlap*100)+'% of our riskiest 10% are also in theirs. Average chance: ours '+Math.round(PU.mean_ours*100)+'%, theirs '+Math.round(PU.mean_published*100)+'%. Their map scores ROC-AUC '+PU.auc_published.toFixed(2)+' here, but their model was trained on these same places, so that is not a fair contest with our '+f3(pick('ROC-AUC')[2])+' on unseen regions.':'';
var PI=DATA.perm_importance;
if(!PI){hide('perm')}else{var pmax=Math.max.apply(0,PI.map(function(p){return p[1]}).concat([1e-9]));
$('perm').innerHTML=PI.map(function(p){return bar(FN[p[0]]||p[0],Math.max(p[1],0),pmax,'',(p[1]>=0?'−':'+')+Math.abs(p[1]).toFixed(3))}).join('')}
var A=pick('ROC-AUC'),P=pick('Precision @ top 10%');
$('cardres').innerHTML='On unseen regions: ranking skill (ROC-AUC) <b>'+f3(A[2])+(A[3]!=null?' ± '+A[3].toFixed(3):'')+'</b>; in the riskiest 10%, <b>'+o(P[2])+'</b> of every 100 places are unsafe, against '+o(br)+' by chance'+(m.f1_honest!=null?'; F1 with an honestly chosen cutoff '+m.f1_honest.toFixed(2):'')+'. On random rows the same model scores '+f3(A[1])+', which flatters it.'+(m.brier_cal!=null?' Calibrated chances: Brier score '+m.brier_cal.toFixed(3)+' against '+m.brier_base.toFixed(3)+' for always saying '+o(br)+'%.':'');
var V=m.versions;$('cardrep').textContent=V?'Run '+m.created+'. Data file checksum (SHA-256) '+m.data_sha256.slice(0,12)+'…; Python '+V.python+', pandas '+V.pandas+', NumPy '+V.numpy+', scikit-learn '+V['scikit-learn']+'. Fixed seeds; exact versions pinned in requirements.txt.':'This run was saved before checksums and versions were recorded.'
// class distribution (step 4) and one example tree (step 2); older runs lack the keys, so hide the boxes
var CB=DATA.class_balance;
if(!CB){$('cbbox').hidden=true}else{var cn=CB.safe+CB.unsafe,cpct=function(v){return (v/cn*100).toFixed(1)+'%'};
$('cbsafe').textContent=cpct(CB.safe);
$('cbar').innerHTML=bar('Safe (≤ '+m.threshold+' µg/L)',CB.safe,cn,'b',cpct(CB.safe))+bar('Unsafe (> '+m.threshold+' µg/L)',CB.unsafe,cn,'',cpct(CB.unsafe));
var rmax=Math.max.apply(0,CB.rounds.map(function(r){return r[2]}));
$('cbrounds').innerHTML=CB.rounds.map(function(r,i){return bar('Round '+(i+1),r[2],rmax,'',Math.round(r[2]*100)+'%')}).join('')+bar('All places',m.positive_rate,rmax,'b',Math.round(m.positive_rate*100)+'%');
var w1=cn/(2*CB.unsafe),w0=cn/(2*CB.safe);
$('cbnote').innerHTML='<b>How the model handles it.</b> Class weights make each unsafe place count '+w1.toFixed(2)+' and each safe place '+w0.toFixed(2)+' (w_c above), so both classes carry the same total weight. The fair test reports ranking scores (ROC-AUC, PR-AUC, hit rate) that do not depend on the class mix, and the cutoff is picked on other rounds. Undersampling, oversampling and stratified rounds were tested too (Documentations/experiments_panel.md).'}
var TR=DATA.example_tree;
if(!TR){$('treebox').hidden=true}else{var lv=[],dp={},px={},dmax=0;
(function walk(i,d){dp[i]=d;dmax=Math.max(dmax,d);if(TR[i].l<0){px[i]=lv.length;lv.push(i)}else{walk(TR[i].l,d+1);walk(TR[i].r,d+1);px[i]=(px[TR[i].l]+px[TR[i].r])/2}})(0,0);
var CW=150,RH=104,BH=44,TW=CW*lv.length,TH=RH*dmax+BH+12,ts='',X=function(i){return px[i]*CW+CW/2},Y=function(i){return dp[i]*RH+6};
var UN={temp:' °C',clay_topsoil:'%',fluvisols:'%',aet:' mm',pet:' mm',precip:' mm',sand_subsoil:'%',alpha_Priestley_Taylor:'%'};
// elbow connector: down, across, down, with rounded corners
var elb=function(x0,y0,x1,y1){var my=(y0+y1)/2,r=Math.min(10,Math.abs(x1-x0)/2),s=x1>x0?1:-1;
return 'M'+x0+','+y0+' L'+x0+','+(my-r)+' Q'+x0+','+my+' '+(x0+s*r)+','+my+' L'+(x1-s*r)+','+my+' Q'+x1+','+my+' '+x1+','+(my+r)+' L'+x1+','+y1};
// each box hugs its two lines with one small padding (12 px sides, 8 px top and bottom), measured in the same font
var mc=document.createElement('canvas').getContext('2d'),mw=function(s,f){mc.font=f;return mc.measureText(s).width*1.03};
TR.forEach(function(n,i){if(!(i in dp))return;var x=X(i),y=Y(i),leaf=n.l<0,hot=leaf&&n.unsafe>=.3,q;
if(leaf){q=Math.round(n.unsafe*100)+'% unsafe'}else{var tv=n.f==='pH_subsoil'?(n.t/10).toFixed(1):(n.t>=100?Math.round(n.t).toLocaleString():n.t);q=(n.f==='pH_subsoil'?'Subsoil pH':(FN[n.f]||n.f).replace(/ \(.*\)/,''))+' ≤ '+tv+(UN[n.f]||'')+'?'}
var sub=n.n.toLocaleString()+' places'+(leaf?'':' · '+Math.round(n.unsafe*100)+'% unsafe'),w=Math.max(mw(q,'700 13.5px Arial, Helvetica, sans-serif'),mw(sub,'12px Arial, Helvetica, sans-serif'))+24;
if(!leaf)[[n.l,'yes'],[n.r,'no']].forEach(function(c){var cx=X(c[0]),cy=Y(c[0]);ts+='<path d="'+elb(x,y+BH,cx,cy)+'" fill="none" stroke="#000" stroke-width="2" marker-end="url(#tah)"/><text x="'+(x+cx)/2+'" y="'+((y+BH+cy)/2-6)+'" font-size="12" font-style="italic" fill="#000" text-anchor="middle">'+c[1]+'</text>'});
ts+='<rect x="'+(x-w/2).toFixed(1)+'" y="'+y+'" width="'+w.toFixed(1)+'" height="'+BH+'" rx="6" fill="#fff" stroke="#000" stroke-width="'+(hot?4.5:2)+'"/>';
ts+='<text x="'+x+'" y="'+(y+19)+'" font-size="13.5" font-weight="700" fill="#000" text-anchor="middle">'+esc(q)+'</text>';
ts+='<text x="'+x+'" y="'+(y+35)+'" font-size="12" fill="#000" text-anchor="middle">'+esc(sub)+'</text>'});
$('tree').innerHTML='<svg viewBox="0 0 '+TW+' '+TH+'" role="img" aria-label="Example decision tree with '+lv.length+' end groups" font-family="Arial, Helvetica, sans-serif"><defs><marker id="tah" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto"><path d="M0,0 L10,5 L0,10 z" fill="#000"/></marker></defs><rect width="'+TW+'" height="'+TH+'" fill="#fff"/>'+ts+'</svg>';
var TB=(B||[]).filter(function(b){return /decision tree/i.test(b[0])}),RF=(B||[])[0];
$('treenote').textContent=TB.length&&RF?'On unseen regions, one pruned tree scores ROC-AUC '+f3(TB[0][1])+(TB[1]?' and one unpruned tree '+f3(TB[1][1]):'')+', against '+f3(RF[1])+' for the forest (see Results). One tree changes a lot when the data changes a little; averaging many trees fixes that.':''}
})();/*/RESULTS*/
