(function(){
  var tabs=document.querySelectorAll('button.tab'),filters=document.querySelectorAll('button.f');
  var works=document.getElementById('works'),xlikes=document.getElementById('xlikes');
  var current='All',tab='works';
  function apply(){
    var scope=tab==='works'?works:xlikes;
    scope.querySelectorAll('.work').forEach(function(c){
      var tags=(c.getAttribute('data-tags')||'').split('|');
      c.hidden=!(current==='All'||tags.indexOf(current)>=0);
    });
  }
  filters.forEach(function(b){b.addEventListener('click',function(){
    current=b.getAttribute('data-filter');
    filters.forEach(function(x){x.classList.toggle('on',x===b)});apply();
  });});
  tabs.forEach(function(t){t.addEventListener('click',function(){
    tab=t.getAttribute('data-tab');
    tabs.forEach(function(x){x.classList.toggle('on',x===t)});
    works.hidden=tab!=='works';xlikes.hidden=tab!=='xlikes';
    history.replaceState(null,'',tab==='xlikes'?'#xlikes':'#works');
    apply();
  });});
  function fallback(text){
    var ta=document.createElement('textarea');ta.value=text;ta.style.position='fixed';ta.style.opacity='0';
    document.body.appendChild(ta);ta.select();try{document.execCommand('copy');}catch(e){}document.body.removeChild(ta);
  }
  document.querySelectorAll('button.copy').forEach(function(b){
    b.addEventListener('click',function(){
      var box=b.closest('.prompt').querySelector('.prompt-text');
      var text=Array.prototype.map.call(box.querySelectorAll('p'),function(p){return p.textContent;}).join('\n\n');
      var done=function(){b.textContent='Copied';setTimeout(function(){b.textContent='Copy';},1400);};
      if(navigator.clipboard&&navigator.clipboard.writeText){navigator.clipboard.writeText(text).then(done,function(){fallback(text);done();});}
      else{fallback(text);done();}
    });
  });
  if(location.hash==='#xlikes'){var x=document.querySelector('button.tab[data-tab="xlikes"]');if(x)x.click();}
})();
