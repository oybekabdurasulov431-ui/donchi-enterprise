/* MEZON UI 10 — interfeys yordamchilari: ixcham summalar, yig'iladigan menyu,
   foydalanuvchi belgisi, "Bugun" vazifalar kartasi, yuklanish chizig'i, POS tugmalari.
   app.js'dagi yordamchilardan foydalanadi (state, session, menus, canMenu, ico, esc, fmt, som, request, render). */
document.documentElement.classList.add('ui10');
const UI10={today:null,todayAt:0,loading:false,busy:0};
const UI10_ROLES={superadmin:'Super Admin',owner:'Do‘kon egasi',manager:'Menejer',seller:'Sotuvchi',warehouse:'Omborchi'};

/* ---------- loading bar ---------- */
function ui10Busy(d){UI10.busy=Math.max(0,UI10.busy+d);clearTimeout(UI10.busyT);
  if(UI10.busy)UI10.busyT=setTimeout(()=>document.documentElement.classList.toggle('ui10-busy',UI10.busy>0),180);
  else document.documentElement.classList.remove('ui10-busy')}
window.ui10Busy=ui10Busy;

/* ---------- compact money in KPI cards ---------- */
function ui10Short(n,min=1e7){const a=Math.abs(n),s=n<0?'-':'';const f=(v,u)=>s+String(Math.round(v*10)/10).replace('.',',')+' '+u;
  if(a>=1e9)return f(a/1e9,'mlrd');if(a>=min)return f(a/1e6,'mln');return s+fmt(a)}
function ui10Value(value){
  const str=String(value??''),m=str.match(/^(-?[\d\s  ,.]+)\s*so‘m$/);
  if(!m)return {html:str,title:''};
  const n=Number(m[1].replace(/[\s  ]/g,'').replace(',','.'));
  if(!isFinite(n))return {html:str,title:''};
  // To'liq summa (qisqartirmasdan): 280 147 680 so'm
  return {html:esc((n<0?'-':'')+fmt(Math.abs(n)))+'<span class="unit">so‘m</span>',title:''}
}

/* ---------- sidebar groups ---------- */
function ui10Collapsed(){try{const v=JSON.parse(localStorage.getItem('mezon-nav-collapsed')||'null');return Array.isArray(v)?v:['TIZIM']}catch{return ['TIZIM']}}
function ui10Toggle(name){const c=ui10Collapsed(),i=c.indexOf(name);if(i>=0)c.splice(i,1);else c.push(name);try{localStorage.setItem('mezon-nav-collapsed',JSON.stringify(c))}catch{}}

/* ---------- user chip ---------- */
function ui10UserChip(){const u=session?.user;if(!u)return '';const name=u.full_name||u.username||'';
  const ini=name.split(/\s+/).filter(Boolean).slice(0,2).map(x=>x[0]).join('').toUpperCase()||'M';
  return `<div class="ui10-user" title="${esc(name)}"><span class="av">${esc(ini)}</span><span style="min-width:0"><b>${esc(name)}</b><small>${esc(UI10_ROLES[u.role]||u.role)}</small></span></div>`}

/* ---------- "Bugun" card on the dashboard ---------- */
async function ui10LoadToday(){
  if(UI10.loading||!navigator.onLine||!state.data)return;
  UI10.loading=true;UI10.todayAt=Date.now();
  try{UI10.today={aging:state.data.features?.debts===false?null:await request('/v17/debts/aging')}}
  catch(e){console.warn('Today card',e);UI10.today={}}
  finally{UI10.loading=false}
  if(state.view==='dashboard')render();
}
function ui10Greeting(){const h=new Date().getHours();return h<5?'Xayrli tun':h<11?'Xayrli tong':h<17?'Xayrli kun':'Xayrli kech'}
function ui10TodayCard(){
  const d=state.data;if(!d||!session)return '';
  if(!UI10.loading&&Date.now()-UI10.todayAt>60000)setTimeout(ui10LoadToday,0);
  const ok=v=>{const m=menus.find(x=>x[0]===v);return m&&canMenu(m)};
  const tasks=[];
  const sh=(d.shifts||[]).find(s=>s.status==='open'&&s.cashier_id===session.user.id);
  if(ok('shifts')&&!sh)tasks.push(['warn','clock','Kassa smenangiz yopiq','Savdo qilish uchun smenani oching','shifts']);
  if(sh&&ok('cash-ops')&&Number(sh.expected_live)>=10e6)tasks.push(['warn','wallet','Kassada '+ui10Short(sh.expected_live,1e6)+' so‘m','Inkassatsiya qilish tavsiya etiladi','cash-ops']);
  const a=UI10.today?.aging;
  if(a&&ok('debt-aging')){
    if(a.overdue_promises)tasks.push(['bad','alert',a.overdue_promises+' ta mijoz va’dasini buzdi','To‘lov muddati o‘tdi — qo‘ng‘iroq qiling','debt-aging']);
    if(a.due_today)tasks.push(['warn','clock',a.due_today+' ta mijoz bugun to‘lashi kerak','Va’da qilingan to‘lovlar','debt-aging']);
    if(a.buckets?.['90_plus']>0)tasks.push(['bad','wallet','90 kundan eski qarz: '+ui10Short(a.buckets['90_plus'],1e6)+' so‘m','Undirish qiyinlashmoqda','debt-aging']);
  }
  const prods=d.products||[],out=prods.filter(p=>p.stock<=0).length,low=prods.filter(p=>p.stock>0&&p.stock<=p.min_stock).length;
  if(ok('reorder')){if(out)tasks.push(['bad','cube',out+' ta mahsulot tugagan','Xarid ro‘yxatini tuzing','reorder']);if(low)tasks.push(['warn','cube',low+' ta mahsulot kam qoldi','Aqlli buyurtmani ko‘ring','reorder'])}
  const sup=Number(state.dayOverview?.supplier_debt||0);
  if(sup>0&&ok('companies'))tasks.push(['warn','truck','Korxonalarga qarz: '+ui10Short(sup,1e6)+' so‘m','Ta’minotchilar bilan hisob-kitob','companies']);
  if(state.notificationUnread&&ok('notifications'))tasks.push(['','alert',state.notificationUnread+' ta o‘qilmagan xabarnoma','Xabarnomalarni ko‘rish','notifications']);
  const q=typeof visibleOutbox==='function'?visibleOutbox().length:0;
  if(q&&ok('sync'))tasks.push(['warn','refresh',q+' ta amal serverga yuborilmagan','Internet ulanishini tekshiring','sync']);
  const now=new Date(),days=['Yakshanba','Dushanba','Seshanba','Chorshanba','Payshanba','Juma','Shanba'],mon=['yanvar','fevral','mart','aprel','may','iyun','iyul','avgust','sentabr','oktabr','noyabr','dekabr'];
  const first=(session.user.full_name||'').split(/\s+/)[0];
  const list=tasks.length?`<div class="ui10-tasks">${tasks.map(([cls,icon,title,sub,view])=>`<button type="button" class="ui10-task ${cls}" data-a="nav" data-v="${view}"><span class="ti">${ico(icon,17)}</span><span style="min-width:0"><b>${esc(title)}</b><small>${esc(sub)}</small></span><span class="go">${ico('arrow',15)}</span></button>`).join('')}</div>`
    :`<div class="ui10-allgood">${ico('check',18)} ${UI10.loading?'Tekshirilmoqda…':'Hammasi joyida — shoshilinch ish yo‘q'}</div>`;
  return `<section class="panel ui10-today"><div><h3>${ui10Greeting()}${first?', '+esc(first):''}</h3><p class="sub">${days[now.getDay()]}, ${now.getDate()}-${mon[now.getMonth()]} · ${tasks.length?tasks.length+' ta ish e’tiboringizni kutmoqda':'bugungi holat'}</p></div>${list}</section>`;
}
function ui10Dashboard(){
  const html=dashboard();
  if(typeof isKilyonka==='function'&&isKilyonka())return html;
  const t=document.createElement('template');t.innerHTML=html;
  // The "Bugun" card replaces the old notifications panel (same facts, now actionable).
  t.content.querySelectorAll('.panel').forEach(p=>{if(/Bugungi xabarnomalar/.test(p.querySelector('h3')?.textContent||''))p.remove()});
  const h=t.content.querySelector('.page-head');
  if(h)h.insertAdjacentHTML('afterend',ui10TodayCard());
  return t.innerHTML;
}
/* Boshqaruv paneli eski (klassik) ko'rinishida: hero banner va «Bugungi xabarnomalar» paneli joyida qoladi. */
function ui10Pages(){return {}}

/* ---------- actions ---------- */
async function ui10Action(el,a){
  if(a==='nav-group'){ui10Toggle(el.dataset.g);render();return true}
  return false;
}

/* ---------- POS keyboard: F2 search, F9 finish sale ---------- */
document.addEventListener('keydown',e=>{
  if(typeof state==='undefined'||state.view!=='pos'||document.querySelector('.modal-overlay'))return;
  if(e.key==='F2'){e.preventDefault();const s=document.getElementById('pos-search');if(s){s.focus();s.select()}}
  if(e.key==='F9'){const b=document.querySelector('[data-a=make-sale]');if(b&&!b.disabled){e.preventDefault();b.click()}}
});

/* Page-enter animation: only when the view changes, not on every re-render (e.g. typing in search). */
(function(){
  let last=null;
  const run=()=>{
    if(typeof state==='undefined')return;
    const v=state.view;if(document.documentElement.dataset.mzView!==v)document.documentElement.dataset.mzView=v||'';
    if(v===last)return;last=v;
    const c=document.querySelector('.content');if(!c)return;
    c.classList.remove('ui10-enter');void c.offsetWidth;c.classList.add('ui10-enter');
    clearTimeout(run.t);run.t=setTimeout(()=>c.classList.remove('ui10-enter'),900);
  };
  const start=()=>{const app=document.getElementById('app');if(!app)return;new MutationObserver(run).observe(app,{childList:true,subtree:true});run()};
  if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',start);else start();
})();
