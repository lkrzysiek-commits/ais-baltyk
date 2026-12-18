// Day / night theme shared by the portal pages and the map (localStorage key aisb-night).
(function(){
  var d=document.documentElement,night=false;
  try{night=localStorage.getItem('aisb-night')==='1'}catch(e){}
  function apply(n){
    d.classList.toggle('night',n);
    var m=document.querySelector('meta[name=theme-color]');if(m)m.content=n?'#11161a':'#faf8f5';
    var b=document.getElementById('themeToggle');
    if(b){b.textContent=n?'☀':'☾';b.setAttribute('aria-label',n?'Switch to day mode':'Switch to night mode');b.setAttribute('aria-pressed',n)}
  }
  apply(night);
  document.addEventListener('DOMContentLoaded',function(){
    apply(night);
    var b=document.getElementById('themeToggle');
    if(b)b.onclick=function(){night=!night;apply(night);try{localStorage.setItem('aisb-night',night?'1':'0')}catch(e){}};
  });
})();
