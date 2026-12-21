// Day / night theme shared by the portal pages and the map (localStorage key aisb-night).
// Also remembers the portal language (aisb-lang) so the map's Home link returns to it.
// And loads Cloudflare Web Analytics (free, no cookies) on every page that includes this file.
(function(){
  var d=document.documentElement,night=false,pl=d.lang==='pl';
  try{night=localStorage.getItem('aisb-night')==='1'}catch(e){}
  function apply(n){
    d.classList.toggle('night',n);
    var m=document.querySelector('meta[name=theme-color]');if(m)m.content=n?'#11161a':'#faf8f5';
    var b=document.getElementById('themeToggle');
    if(b){b.textContent=n?'☀':'☾';b.setAttribute('aria-label',pl?(n?'Włącz tryb dzienny':'Włącz tryb nocny'):(n?'Switch to day mode':'Switch to night mode'));b.setAttribute('aria-pressed',n)}
  }
  apply(night);
  if(d.lang==='pl'||d.lang==='en'){try{localStorage.setItem('aisb-lang',d.lang)}catch(e){}}
  document.addEventListener('DOMContentLoaded',function(){
    apply(night);
    var b=document.getElementById('themeToggle');
    if(b)b.onclick=function(){night=!night;apply(night);try{localStorage.setItem('aisb-night',night?'1':'0')}catch(e){}};
  });
})();

// Cloudflare Web Analytics. Paste the token from Cloudflare > Web Analytics > Manage site (JS snippet).
// The token is public (it is visible in every page's source). Empty = analytics off. Same as Cloudflare's snippet (type=module).
// Not loaded on localhost, so local tests are not counted.
(function(){
  var TOKEN='90890476842b4061b180e8e88f0b5afb';
  var h=location.hostname;
  if(!TOKEN||h==='localhost'||h==='127.0.0.1'||location.protocol==='file:')return;
  var s=document.createElement('script');
  s.type='module';
  s.src='https://static.cloudflareinsights.com/beacon.min.js';
  s.setAttribute('data-cf-beacon',JSON.stringify({token:TOKEN}));
  document.head.appendChild(s);
})();
