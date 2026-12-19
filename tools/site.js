(function(){
var audio=null,cur=null;
function st(b,on){if(!b)return;b.classList.toggle('is-playing',on);b.setAttribute('aria-label',(on?'Пауза: ':'Слушать: ')+(b.dataset.t||''));}
function stop(){if(audio){audio.pause();audio=null;}if(cur){st(cur,false);cur=null;}}
document.addEventListener('click',function(e){
 var y=e.target.closest('.yt[data-id]');
 if(y){e.preventDefault();stop();var d=document.createElement('div');d.className='yt';var f=document.createElement('iframe');
  f.src='https://www.youtube-nocookie.com/embed/'+y.dataset.id+'?autoplay=1&rel=0';f.allow='autoplay; encrypted-media; picture-in-picture; fullscreen';f.allowFullscreen=true;f.title=y.dataset.t||'YouTube';d.appendChild(f);y.replaceWith(d);return;}
 var b=e.target.closest('.play[data-src]');if(!b)return;
 if(b===cur){if(audio.paused){audio.play();}else{audio.pause();}return;}
 stop();var a=new Audio(b.dataset.src);audio=a;cur=b;
 a.addEventListener('play',function(){st(b,true)});a.addEventListener('pause',function(){st(b,false)});a.addEventListener('ended',function(){st(b,false)});a.addEventListener('error',function(){st(b,false)});
 var p=a.play();if(p&&p.catch)p.catch(function(){st(b,false)});
});
var c=document.querySelectorAll('.chip');if(!c.length)return;var items=document.querySelectorAll('.songs li[data-g]');
c.forEach(function(b){b.addEventListener('click',function(){c.forEach(function(x){x.setAttribute('aria-pressed','false')});b.setAttribute('aria-pressed','true');var f=b.dataset.f;
items.forEach(function(li){li.hidden=!(f==='all'||(f==='en'?li.dataset.en==='1':li.dataset.g.split('|').indexOf(f)>-1))})})})})();
