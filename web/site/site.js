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
  const observer = new IntersectionObserver(entries=>{
    entries.forEach(entry=>{
      if(!entry.isIntersecting) return;
      entry.target.classList.add('is-visible');
      observer.unobserve(entry.target);
    });
  }, {rootMargin:'0px 0px -34px 0px', threshold:0.08});
  targets.forEach((item, index)=>{
    item.classList.add('reveal-on-scroll');
    const section=item.closest('section');
    const siblings=section ? Array.from(section.querySelectorAll('.feature, .industry-grid > div, .steps > div, .plan')):[];
    const position=siblings.indexOf(item);
    if(position>=0)item.dataset.stagger=String(position%4);
    observer.observe(item);
  });
  document.documentElement.classList.add('motion-ready');
  // Elements already in viewport must not remain hidden after initialization.
  requestAnimationFrame(()=>{
    targets.forEach(item=>{
      const rect=item.getBoundingClientRect();
      if(rect.top < window.innerHeight && rect.bottom > 0)item.classList.add('is-visible');
    });
  });
})();
