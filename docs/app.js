(function(){
  var tabs=document.querySelectorAll('button.tab'),filters=document.querySelectorAll('button.f');
  var cards=document.querySelectorAll('#projects .card'),projects=document.getElementById('projects');
  var external=document.getElementById('external'),overall=document.getElementById('overall');
  var filterBar=document.getElementById('filterbar'),count=document.getElementById('count');
  var current='全部';
  function apply(){
    var shown=0;
    cards.forEach(function(c){
      var tags=(c.getAttribute('data-tags')||'').split('|');
      var ok=current==='全部'||tags.indexOf(current)>=0;
      c.hidden=!ok; if(ok) shown++;
    });
    if(count) count.textContent=shown+' / '+cards.length+' 个作品';
  }
  filters.forEach(function(b){b.addEventListener('click',function(){
    current=b.getAttribute('data-filter');
    filters.forEach(function(x){x.classList.toggle('on',x===b)});apply();
  });});
  tabs.forEach(function(t){t.addEventListener('click',function(){
    var v=t.getAttribute('data-tab');
    tabs.forEach(function(x){x.classList.toggle('on',x===t)});
    var isX=v==='x';
    external.hidden=!isX; projects.hidden=isX; filterBar.hidden=isX;
    if(overall) overall.hidden=isX;
    if(isX){history.replaceState(null,'','#external');}else{history.replaceState(null,'','#projects');}
  });});
  if(location.hash==='#external'){var x=document.querySelector('button.tab[data-tab="x"]'); if(x) x.click();}
  apply();
})();
