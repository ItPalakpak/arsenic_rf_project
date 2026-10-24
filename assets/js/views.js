/*VIEWS*/(function(){var secs=[].slice.call(document.querySelectorAll('.sheet')),links=[].slice.call(document.querySelectorAll('#side a[data-r]')),
sn=document.getElementById('sn'),se=document.getElementById('sec'),side=document.getElementById('side'),scrim=document.getElementById('scrim'),mb=document.getElementById('menu'),view='';
function mark(key,sec){links.forEach(function(a){if(a.dataset.r===key)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current')});
if(sec){sn.textContent=sec.dataset.n;se.innerHTML=(sec.dataset.view==='report'?'':'<span class="sxp">Lab · </span>')+esc(sec.dataset.name)}}
function drawer(open){side.classList.toggle('open',open);scrim.hidden=!open;mb.setAttribute('aria-expanded',open);if(open){var a=side.querySelector('a');if(a)a.focus()}}
// #/report, #/report/<section>, #/whatif, #/history, #/run (old #whatif links still work)
function route(force){var p=location.hash.replace(/^#\/?/,'').split('/'),v=p[0]||'report',sub=p[1];
if(!secs.some(function(s){return s.dataset.view===v})){v='report';sub=null}
secs.forEach(function(s){s.hidden=s.dataset.view!==v});
var target=v==='report'?(sub&&document.getElementById(sub))||null:secs.filter(function(s){return s.dataset.view===v})[0];
if(v==='report'&&target&&target.dataset.view!=='report')target=null;
mark(v==='report'?'report/'+(target?target.id:'overview'):v,target||secs[0]);
if(target&&(v==='report'||v!==view||force))target.scrollIntoView();else if(v!==view)scrollTo(0,0);
if(view&&v!==view){var h=(target||secs[0]).querySelector('h1,h2');if(h){h.tabIndex=-1;h.focus({preventScroll:true})}}
view=v;drawer(false);placeMap()}
// one map: shown in What if? while What if? works, otherwise in Data (moving it keeps its handlers and zoom)
window.placeMap=function(){var mbx=document.getElementById('mapbox'),inWi=view==='whatif'&&!document.getElementById('wi').classList.contains('off'),
slot=document.getElementById(inWi?'mapslot-wi':'mapslot-data');if(mbx.parentElement!==slot){slot.appendChild(mbx);document.getElementById('wimap').textContent=''}
document.getElementById('wimaphint').hidden=!inWi};
// in the Report, the strip and sidebar follow the section being read
var io=new IntersectionObserver(function(e){e.forEach(function(x){if(x.isIntersecting&&view==='report'&&x.target.dataset.view==='report')mark('report/'+x.target.id,x.target)})},{rootMargin:'-30% 0px -60% 0px'});
secs.forEach(function(x){io.observe(x)});
// skip link: jump to the current view's heading without changing the #/ route
document.getElementById('skip').addEventListener('click',function(e){e.preventDefault();var s=secs.filter(function(x){return !x.hidden})[0],h=s&&s.querySelector('h1,h2');if(h){h.tabIndex=-1;h.focus()}});
// clicking the link you are already on fires no hashchange, so route by hand
side.addEventListener('click',function(e){var a=e.target.closest('a');if(a&&a.getAttribute('href')===location.hash){e.preventDefault();route(true)}});
mb.onclick=function(){drawer(!side.classList.contains('open'))};scrim.onclick=function(){drawer(false);mb.focus()};
addEventListener('keydown',function(e){if(e.key==='Escape'&&side.classList.contains('open')){drawer(false);mb.focus()}});
// the router decides where each view scrolls; the browser's restore would fight it on reload
if('scrollRestoration' in history)history.scrollRestoration='manual';
addEventListener('hashchange',route);route()})();/*/VIEWS*/
