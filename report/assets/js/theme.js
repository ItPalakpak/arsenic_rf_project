/*THEME*/(function(){var btn=document.getElementById('th'),pan=document.getElementById('tpanel');
// palette = hue (Draftline), mode = auto/light/dark; both are per-browser conveniences, so storage may fail quietly
function put(k,v){try{if(v)localStorage.setItem('arsenic-'+k,v);else localStorage.removeItem('arsenic-'+k)}catch(e){}}
function apply(){var pal=R.getAttribute('data-palette')||'paper',mode=R.getAttribute('data-theme')||'auto';
[].forEach.call(pan.querySelectorAll('[data-palette]'),function(b){b.setAttribute('aria-checked',b.dataset.palette===pal)});
[].forEach.call(pan.querySelectorAll('[data-mode]'),function(b){b.setAttribute('aria-checked',b.dataset.mode===mode)})}
pan.addEventListener('click',function(e){var b=e.target.closest('button');if(!b)return;
if(b.dataset.palette){if(b.dataset.palette==='paper')R.removeAttribute('data-palette');else R.setAttribute('data-palette',b.dataset.palette);put('palette',b.dataset.palette==='paper'?'':b.dataset.palette)}
if(b.dataset.mode){if(b.dataset.mode==='auto')R.removeAttribute('data-theme');else R.setAttribute('data-theme',b.dataset.mode);put('mode',b.dataset.mode==='auto'?'':b.dataset.mode)}
apply()});
function open(o){pan.hidden=!o;btn.setAttribute('aria-expanded',o);if(o){var c=pan.querySelector('[aria-checked="true"]');if(c)c.focus()}}
btn.onclick=function(){open(pan.hidden)};
document.addEventListener('click',function(e){if(!pan.hidden&&!pan.contains(e.target)&&e.target!==btn)open(false)});
addEventListener('keydown',function(e){if(e.key==='Escape'&&!pan.hidden){open(false);btn.focus()}});apply()})();/*/THEME*/
