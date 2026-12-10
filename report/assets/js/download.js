/*DL*/(function(){
var LIGHT={ink:'#201b17',paper:'#ffffff',accent:'#55652a','accent-ink':'#ffffff',tile:'#120f0a',muted:'#6a6357'};
function svgText(){var el=document.querySelector('.fc svg');if(!el)return null;var vb=el.viewBox.baseVal,s=new XMLSerializer().serializeToString(el);
s=s.replace(/var\(--([a-z-]+)\)/g,function(m,n){return LIGHT[n]||'#201b17'});
s=s.replace(/<svg([^>]*)>/,function(m,a){return '<svg'+a+' width="'+vb.width+'" height="'+vb.height+'"><rect width="'+vb.width+'" height="'+vb.height+'" fill="#ffffff"/>'});
return {s:s,w:vb.width,h:vb.height}}
function save(blob,name){var a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=name;document.body.appendChild(a);a.click();setTimeout(function(){URL.revokeObjectURL(a.href);a.remove()},500)}
document.getElementById('dlsvg').onclick=function(){var d=svgText();if(d)save(new Blob([d.s],{type:'image/svg+xml'}),'flowchart.svg')};
document.getElementById('dlpng').onclick=function(){var d=svgText();if(!d)return;var img=new Image();img.onload=function(){var k=2.5,c=document.createElement('canvas');c.width=d.w*k;c.height=d.h*k;var x=c.getContext('2d');x.fillStyle='#fff';x.fillRect(0,0,c.width,c.height);x.drawImage(img,0,0,c.width,c.height);c.toBlob(function(b){save(b,'flowchart.png')},'image/png')};img.src='data:image/svg+xml;charset=utf-8,'+encodeURIComponent(d.s)};
})();/*/DL*/
