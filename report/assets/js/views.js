/*VIEWS*/(function(){var secs=[].slice.call(document.querySelectorAll('.sheet')),links=[].slice.call(document.querySelectorAll('#side a[data-r]')),
sn=document.getElementById('sn'),se=document.getElementById('sec'),side=document.getElementById('side'),scrim=document.getElementById('scrim'),mb=document.getElementById('menu'),view='',cur=null,
reps=secs.filter(function(s){return s.dataset.view==='report'}),allBox=document.getElementById('rall'),pagers=[],all=false;
// "Show all on one page" is a per-browser convenience, so storage may fail quietly
try{all=localStorage.getItem('arsenic-report-all')==='1'}catch(e){}
allBox.checked=all;
function mark(key,sec){links.forEach(function(a){if(a.dataset.r===key)a.setAttribute('aria-current','page');else a.removeAttribute('aria-current')});
if(sec){sn.textContent=sec.dataset.n;se.innerHTML=(sec.dataset.view==='report'?'':'<span class="sxp">Lab · </span>')+esc(sec.dataset.name)}}
function drawer(open){side.classList.toggle('open',open);scrim.hidden=!open;mb.setAttribute('aria-expanded',open);if(open){var a=side.querySelector('a');if(a)a.focus()}}
// Previous / Next at the bottom of every Report section, used when sections show one at a time
reps.forEach(function(s,i){var p=reps[i-1],n=reps[i+1],nav=document.createElement('nav');nav.className='pager';nav.setAttribute('aria-label','Report sections');
nav.innerHTML=(p?'<a href="#/report/'+p.id+'" rel="prev">← '+esc(p.dataset.name)+'</a>':'')+'<span>'+(i+1)+' of '+reps.length+'</span>'
+(n?'<a class="pnext" href="#/report/'+n.id+'" rel="next">'+esc(n.dataset.name)+' →</a>':'');s.appendChild(nav);pagers.push(nav)});
// #/report, #/report/<section>, #/whatif, #/history, #/run (old #whatif links still work)
function route(force){var p=location.hash.replace(/^#\/?/,'').split('/'),v=p[0]||'report',sub=p[1],target=null;
if(!secs.some(function(s){return s.dataset.view===v})){v='report';sub=null}
if(v==='report'){var t=sub&&document.getElementById(sub);if(t&&t.dataset.view!=='report')t=null;target=t||(all?null:reps[0])}
else target=secs.filter(function(s){return s.dataset.view===v})[0];
// one Report section at a time, unless "Show all" is on; Lab views are always one section
secs.forEach(function(s){s.hidden=v==='report'?(s.dataset.view!=='report'||(!all&&s!==target)):s.dataset.view!==v});
pagers.forEach(function(n){n.hidden=all});
var shown=target||reps[0],changed=v!==view||(v==='report'&&!all&&shown!==cur);
mark(v==='report'?'report/'+shown.id:v,shown);
if(v==='report'&&all){if(target)target.scrollIntoView();else if(v!==view)scrollTo(0,0)}
else if(changed||force)scrollTo(0,0);
if(view&&changed){var h=shown.querySelector('h1,h2');if(h){h.tabIndex=-1;h.focus({preventScroll:true})}}
view=v;cur=shown;drawer(false);placeMap()}
// one map: shown in What if? while What if? works, otherwise in Data (moving it keeps its handlers and zoom)
window.placeMap=function(){var mbx=document.getElementById('mapbox'),inWi=view==='whatif'&&!document.getElementById('wi').classList.contains('off'),
slot=document.getElementById(inWi?'mapslot-wi':'mapslot-data');if(mbx.parentElement!==slot){slot.appendChild(mbx);document.getElementById('wimap').textContent=''}
document.getElementById('wimaphint').hidden=!inWi};
// with all sections on one page, the strip and sidebar follow the section being read
var io=new IntersectionObserver(function(e){e.forEach(function(x){if(x.isIntersecting&&view==='report'&&all&&x.target.dataset.view==='report')mark('report/'+x.target.id,x.target)})},{rootMargin:'-30% 0px -60% 0px'});
secs.forEach(function(x){io.observe(x)});
allBox.addEventListener('change',function(){all=allBox.checked;try{localStorage.setItem('arsenic-report-all',all?'1':'0')}catch(e){}
if(view!=='report')location.hash='#/report/'+(cur&&cur.dataset.view==='report'?cur.id:'overview');else route(true)});
// arrow keys page through the Report, but never while typing, choosing or moving a slider
addEventListener('keydown',function(e){if(view!=='report'||all||e.altKey||e.ctrlKey||e.metaKey||e.shiftKey||(e.key!=='ArrowLeft'&&e.key!=='ArrowRight'))return;
var el=e.target,tag=el&&el.tagName;if(tag==='INPUT'||tag==='TEXTAREA'||tag==='SELECT'||(el&&el.isContentEditable)||side.classList.contains('open'))return;
var i=reps.indexOf(cur)+(e.key==='ArrowRight'?1:-1);if(i>=0&&i<reps.length){e.preventDefault();location.hash='#/report/'+reps[i].id}});
// skip link: jump to the current view's heading without changing the #/ route
document.getElementById('skip').addEventListener('click',function(e){e.preventDefault();var s=secs.filter(function(x){return !x.hidden})[0],h=s&&s.querySelector('h1,h2');if(h){h.tabIndex=-1;h.focus()}});
// clicking the link you are already on fires no hashchange, so route by hand
side.addEventListener('click',function(e){var a=e.target.closest('a');if(a&&a.getAttribute('href')===location.hash){e.preventDefault();route(true)}});
mb.onclick=function(){drawer(!side.classList.contains('open'))};scrim.onclick=function(){drawer(false);mb.focus()};
addEventListener('keydown',function(e){if(e.key==='Escape'&&side.classList.contains('open')){drawer(false);mb.focus()}});
// the router decides where each view scrolls; the browser's restore would fight it on reload
if('scrollRestoration' in history)history.scrollRestoration='manual';
addEventListener('hashchange',route);route()})();/*/VIEWS*/
