const form=document.querySelector('#demo-form');const result=document.querySelector('#form-result');
form.addEventListener('submit',async e=>{e.preventDefault();const btn=form.querySelector('button[type="submit"]');btn.disabled=true;result.textContent='Yuborilmoqda…';
const body=Object.fromEntries(new FormData(form).entries());body.consent=!!form.elements.consent.checked;
try{const resp=await fetch('/api/public/inquiries',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});const data=await resp.json();if(!resp.ok){throw new Error(typeof data.detail==='string'?data.detail:'Murojaat yuborilmadi')};form.reset();result.textContent='✓ Murojaatingiz qabul qilindi. Bog‘lanish uchun ma’lumot saqlandi.';result.style.color='#087e61';}
catch(error){result.textContent=error.message||'Ulanishni tekshiring';result.style.color='#a23c2f';}finally{btn.disabled=false;}});


/* Progressive enhancement: keep content visible when JS or observers fail. */
(function initLandingMotion(){
  const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
  const nav = document.querySelector('.navigation');
  if(nav){
    const updateNav = () => nav.classList.toggle('is-scrolled', window.scrollY > 14);
    updateNav();
    window.addEventListener('scroll', updateNav, {passive:true});
  }
  if(reducedMotion.matches || !('IntersectionObserver' in window)) return;
  const targets = document.querySelectorAll(
    '.features .section-intro, .features .feature, .showcase-copy, .showcase-art, .industries .section-intro, .industry-grid > div, .process .section-intro, .steps > div, .pricing .section-intro, .pricing .plan, .faq .section-intro, .faq-list > details, .contact-side, .contact-form'
  );
  const motionTypes = ['rise','slide-left','slide-right','scale','tilt'];
  const motionFor = (item,index) => {
    if(item.classList.contains('showcase-art') || item.classList.contains('contact-form')) return 'slide-right';
    if(item.classList.contains('showcase-copy') || item.classList.contains('contact-side')) return 'slide-left';
    if(item.matches('.section-intro')) return 'rise';
    if(item.matches('.faq-list > details')) return 'scale';
    return motionTypes[index % motionTypes.length];
  };
  const observer = new IntersectionObserver(entries=>{
    for(const entry of entries){
      // Replay as sections enter in either scroll direction.
      // Keep the last visible frame until an element actually leaves the viewport.
      entry.target.classList.toggle('is-visible',entry.isIntersecting);
    }
  }, {rootMargin:'-6% 0px -6% 0px',threshold:0.06});
  targets.forEach((item,index)=>{
    item.classList.add('reveal-on-scroll');
    item.dataset.motion=motionFor(item,index);
    const section=item.closest('section');
    const siblings=section ? Array.from(section.querySelectorAll('.feature, .industry-grid > div, .steps > div, .plan')):[];
    const position=siblings.indexOf(item);
    if(position>=0)item.dataset.stagger=String(position%4);
    observer.observe(item);
  });
  // Do not conceal content until observers are registered.
  document.documentElement.classList.add('motion-ready');
  requestAnimationFrame(()=>{
    for(const item of targets){
      const rect=item.getBoundingClientRect();
      if(rect.top < window.innerHeight && rect.bottom > 0)item.classList.add('is-visible');
    }
  });
  // Section rail indicates the user's progress but does not intercept scrolling.
  const progress=document.querySelector('.page-progress');
  if(progress){
    let scheduled=false;
    const update=()=>{
      scheduled=false;
      const max=Math.max(1,document.documentElement.scrollHeight-innerHeight);
      progress.style.transform='scaleX('+Math.min(1,Math.max(0,scrollY/max))+')';
    };
    update();
    window.addEventListener('scroll',()=>{if(!scheduled){scheduled=true;requestAnimationFrame(update)}},{passive:true});
    window.addEventListener('resize',update,{passive:true});
  }
})();


/* Accessible mobile navigation, independent of animation support. */
(function initMobileMenu(){
  const header=document.querySelector('.navigation');
  const toggle=header?.querySelector('.menu-toggle');
  const navigation=header?.querySelector('#site-navigation');
  if(!header || !toggle || !navigation)return;
  const close=()=>{
    header.classList.remove('menu-open');
    toggle.setAttribute('aria-expanded','false');
    toggle.setAttribute('aria-label','Menyuni ochish');
  };
  toggle.addEventListener('click',()=>{
    const open=!header.classList.contains('menu-open');
    header.classList.toggle('menu-open',open);
    toggle.setAttribute('aria-expanded',String(open));
    toggle.setAttribute('aria-label',open?'Menyuni yopish':'Menyuni ochish');
  });
  navigation.addEventListener('click',event=>{
    if(event.target.closest('a'))close();
  });
  document.addEventListener('keydown',event=>{
    if(event.key==='Escape' && header.classList.contains('menu-open')){
      close();
      toggle.focus();
    }
  });
  document.addEventListener('pointerdown',event=>{
    if(header.classList.contains('menu-open')&&!header.contains(event.target))close();
  });
  const desktop=window.matchMedia('(min-width: 961px)');
  const onBreakpoint=()=>{if(desktop.matches)close();};
  if(desktop.addEventListener)desktop.addEventListener('change',onBreakpoint);
  else if(desktop.addListener)desktop.addListener(onBreakpoint);
})();
