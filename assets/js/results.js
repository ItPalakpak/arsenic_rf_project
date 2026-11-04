/*RESULTS*/(function(){if(!DATA||!DATA.meta)return;var m=DATA.meta,f3=function(v){return v.toFixed(3)},$=function(id){return document.getElementById(id)};
// runs saved before these features existed lack the keys: hide their blocks (heading + caption + body)
function hide(id){var e=$(id);e.hidden=true;for(var i=0;i<2&&e.previousElementSibling;i++){e=e.previousElementSibling;e.hidden=true}}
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
var V=m.versions;$('cardrep').textContent=V?'Run '+m.created+'. Data file checksum (SHA-256) '+m.data_sha256.slice(0,12)+'…; Python '+V.python+', pandas '+V.pandas+', NumPy '+V.numpy+', scikit-learn '+V['scikit-learn']+'. Fixed seeds; exact versions pinned in requirements.txt.':'This run was saved before checksums and versions were recorded.'})();/*/RESULTS*/
