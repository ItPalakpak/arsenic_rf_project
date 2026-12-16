var R=document.documentElement,RM=matchMedia('(prefers-reduced-motion: reduce)').matches;
var NOSRV='The app’s server is not running. Double-click start_server.bat in the project folder, then reload this page.';
// PDF exports are made by the server. Fetch first, so a problem shows as a message and not as a broken file
function saveBlob(blob,name){var a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=name;document.body.appendChild(a);a.click();setTimeout(function(){URL.revokeObjectURL(a.href);a.remove()},500)}
function savePdf(btn,url,name,opts){var msg=btn.closest('.exports').querySelector('.exmsg');if(btn.dataset.busy)return;btn.dataset.busy='1';msg.textContent='Making the PDF…';
fetch(url,Object.assign({cache:'no-store'},opts||{})).then(function(r){if(r.ok)return r.blob().then(function(b){saveBlob(b,name);msg.textContent='Downloaded '+name+'.'});
return r.json().then(function(j){msg.textContent='PDF not made: '+(j.error||'unknown problem')})}).catch(function(){msg.textContent='PDF not made. '+NOSRV}).then(function(){delete btn.dataset.busy})}
document.addEventListener('click',function(e){var a=e.target.closest&&e.target.closest('a[data-pdf]');if(a){e.preventDefault();savePdf(a,a.getAttribute('href'),a.dataset.pdf)}});
var FL={"ROC-AUC":"Ranking skill (ROC-AUC)","PR-AUC":"Unsafe-near-top score (PR-AUC)","Precision @ top 10%":"Hit rate in riskiest 10%","Recall @ top 20%":"Unsafe found in riskiest 20%"};
var FN={twi:"Ground wetness (TWI)",fluvisols:"River-deposit soils",pet:"Potential evaporation (PET)",aet:"Actual evaporation (AET)",pH_subsoil:"Subsoil acidity (pH)",aridity:"Dryness index (aridity)",precip:"Rainfall",sand_subsoil:"Sand in subsoil",clay_topsoil:"Clay in topsoil",alpha_Priestley_Taylor:"Evaporation ratio (α)",temp:"Temperature"};
