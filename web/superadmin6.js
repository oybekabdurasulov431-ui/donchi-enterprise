/* MEZON Super Admin 6.0 — tenant-safe control plane. */
const SA6={data:null,profiles:null,health:null,tickets:[],notifications:[],unread:0,store:null,tab:'overview',search:'',loading:false,error:''};
const SA6_TABS=[
 ['overview','Dashboard 360°','grid'],['stores','Do‘konlar 360°','store'],
 ['builder','Business Profile Builder','cube'],['modules','Module Control','gear'],
 ['billing','Tarif va Billing','wallet'],['support','Support Mode','users'],
 ['audit','Audit va xavfsizlik','shield'],['health','Backup va System Health','activity'],
 ['alerts','Xabarnomalar','bell'],['bot','Bot so‘rovlar','users']
];
async function sa6Load(){
 if(menuRole()!=='superadmin'||!navigator.onLine)return;
 SA6.error='';SA6.loading=true;
 const results=await Promise.allSettled([
  request('/v14/superadmin/overview',{storeId:null}).then(x=>SA6.data=x),
  request('/v14/superadmin/profiles',{storeId:null}).then(x=>SA6.profiles=x),
  request('/v14/superadmin/health',{storeId:null}).then(x=>SA6.health=x),
  request('/v14/superadmin/tickets',{storeId:null}).then(x=>SA6.tickets=x.items||[]),
  sa6RefreshNotifications()
 ]);
 if(results.some(x=>x.status==='rejected'))SA6.error='Ayrim bo‘limlar yuklanmadi. Yangilash orqali qayta urinib ko‘ring.';
 SA6.loading=false;
}
async function sa6RefreshNotifications(){
 if(menuRole()!=='superadmin'||!navigator.onLine)return;
 const data=await request('/v14/superadmin/notifications',{storeId:null});
 SA6.notifications=data.items||[];
 SA6.unread=Number(data.unread)||0;
}
function sa6NotificationPage(){
 const items=SA6.notifications||[];
 return '<div class="sa6-section"><div class="sa6-alerts-head"><div><h3>Super Admin xabarnomalari</h3><p class="sa6-muted">Yangi demo arizalari va ochiq support murojaatlari. O‘qilgan xabarlar saqlanadi.</p></div>'+
 '<button class="btn sm secondary" data-a="sa6-alert-read-all" '+(SA6.unread?'':'disabled')+'>Barchasini o‘qilgan qilish</button></div>'+
 '<div class="sa6-alert-count">'+badge(SA6.unread+' ta o‘qilmagan',SA6.unread?'warning':'blue')+'</div>'+
 (items.length?'<div class="sa6-notification-list">'+items.map(n=>'<div class="sa6-notification '+(n.read_at?'is-read':'is-unread')+'">'+
 '<div class="sa6-notification-icon">'+ico(n.kind==='demo'?'users':'bell',20)+'</div><div class="sa6-notification-body"><b>'+esc(n.kind==='demo'?'Yangi demo so‘rovi':'Support murojaati')+'</b><p>'+esc(n.title)+'</p><small>'+dt(n.created_at)+'</small></div>'+
 (n.read_at?badge('O‘qilgan','blue'):'<button class="btn sm secondary" data-a="sa6-alert-read" data-kind="'+esc(n.kind)+'" data-id="'+esc(n.id)+'">O‘qildi</button>')+
 '</div>').join('')+'</div>':'<p class="sa6-muted">Hozircha xabarlar yo‘q.</p>')+
 '<div class="sa6-flex"><button class="btn secondary" data-a="sa6-alert-refresh">Yangilash</button>'+
 '<button class="btn secondary" data-a="sa6-alert-open-inquiries">Demo so‘rovlari</button>'+
 '<button class="btn secondary" data-a="sa6-tab" data-v="support">Support Center</button></div></div>';
}
async function sa6Store(id){
 if(!id||menuRole()!=='superadmin')return;
 SA6.store=await request('/v14/superadmin/stores/'+encodeURIComponent(id),{storeId:null});
}
function sa6Stores(){
 const all=SA6.data?.stores||state.data?.platform||[];
 const search=SA6.search.trim().toLocaleLowerCase('uz-UZ');
 return all.filter(s=>(s.name+' '+s.plan+' '+s.id).toLocaleLowerCase('uz-UZ').includes(search));
}
function sa6Top(){
 const totals=SA6.data?.totals||{stores:(state.data?.platform||[]).length,
 active:(state.data?.platform||[]).filter(s=>s.status==='active').length,
 users:(state.data?.platform||[]).reduce((x,s)=>x+Number(s.users||0),0),
 total_sales:(state.data?.platform||[]).reduce((x,s)=>x+Number(s.revenue||0),0)};
 return '<div class="sa6-hero"><div><div class="sa6-kicker">MEZON · ENTERPRISE CONTROL CENTER</div>'+
 '<h2>Butun platforma bir joyda.</h2><p>Do‘konlar, obunalar, modullar, xodimlar va tizim xavfsizligini nazorat qiling.</p></div>'+
 '<button class="btn" data-a="new-store">'+ico('plus',17)+' Yangi do‘kon</button></div>'+
 '<div class="sa6-kpis">'+
 stat('Barcha do‘konlar',totals.stores,'Ro‘yxatdagi barcha do‘konlar','store')+
 stat('Faol do‘konlar',totals.active,'Hozirgi status','check','blue')+
 stat('Foydalanuvchilar',totals.users,'Barcha do‘konlar bo‘yicha','users')+
 stat('Jami savdo',som(totals.total_sales),'Obuna tushumi emas','chart','blue')+
 stat('Qo‘lda qayd etilgan obunalar',som(SA6.data?.receipts?.total||0),'To‘lov tizimi ulanmagan','wallet')+
 stat('Ochiq support',SA6.data?.open_support||0,'Yechim kutilmoqda','bell')+'</div>';
}
function sa6StoreTable(){
 const rows=sa6Stores();
 return '<div class="sa6-toolbar"><div class="search">'+ico('search',18)+
 '<input id="sa6-search" placeholder="Do‘kon nomi, ID yoki tarif..." value="'+esc(SA6.search)+'" aria-label="Do‘konlarni qidirish"></div>'+
 '<span class="sa6-muted">'+rows.length+' ta natija'+(SA6.data?.stores_truncated?' (dastlabki '+SA6.data.listed_stores+' do‘kon ichidan)':'')+'</span></div>'+
 (SA6.data?.stores_truncated?'<div class="notice-strip">Ro‘yxatda dastlabki 1000 ta do‘kon ko‘rsatilgan. Yuqoridagi umumiy statistika esa barcha do‘konlarni hisobga oladi.</div>':'')+
 table(['DO‘KON','TARIF','HOLAT','XODIM','SAVDO','BOSHQARUV'],rows.map(s=>'<tr>'+
 '<td><b>'+esc(s.name)+'</b><small>'+esc(s.id.slice(0,8))+'</small></td>'+
 '<td>'+badge(s.plan,'blue')+'</td>'+
 '<td>'+badge(s.status==='active'?'Faol':s.status==='deleted'?'Arxivlangan':'To‘xtatilgan',s.status==='active'?'blue':'warning')+'</td>'+
 '<td>'+fmt(s.staff??s.users??0)+'</td><td>'+som(s.gross_sales??s.revenue??0)+'</td>'+
 '<td><div class="actions" style="display:flex;gap:6px;flex-wrap:wrap">'+
 '<button class="btn sm secondary" data-a="sa6-store" data-id="'+esc(s.id)+'">360° profil</button>'+
 '<button class="btn sm secondary" data-a="sa6-status" data-id="'+esc(s.id)+'" data-name="'+esc(s.name)+'" data-status="'+esc(s.status)+'">'+(s.status==='active'?'To‘xtatish':'Faollashtirish')+'</button>'+
 (s.status!=='deleted'?'<button class="btn sm secondary" data-a="sa6-archive" data-id="'+esc(s.id)+'" data-name="'+esc(s.name)+'">O‘chirish</button>':'')+
 '</div></td></tr>'));
}
function sa6Detail(){
 const s=SA6.store;if(!s)return '';
 const shop=s.store;
 return '<div class="sa6-detail"><div class="panel-head"><div><h3>'+esc(shop.name)+' · 360°</h3>'+
 '<p>'+esc(shop.id)+' · '+esc(s.type)+'</p></div><button class="btn sm secondary" data-a="sa6-detail-close">Yopish</button></div>'+
 '<div class="stats-grid">'+stat('Sotuvlar',s.metrics.sales,'Operatsiyalar','receipt')+
 stat('Jami sotuv',som(s.metrics.gross_sales),'Qaytarishlar ayrilmagan','wallet')+
 stat('Xodimlar',s.users.length,'Do‘kon hisoblari','users')+
 stat('Tarif',shop.plan,'Obuna turi','chart')+'</div>'+
 '<div class="sa6-section"><h4>Xodimlar va ruxsatlar</h4>'+
 table(['ISM','LOGIN','ROL','HOLAT'],s.users.map(u=>'<tr><td>'+esc(u.full_name)+'</td>'+
 '<td>'+esc(u.username)+'</td><td>'+esc(u.role)+'</td><td>'+badge(u.active?'Faol':'O‘chirilgan')+'</td></tr>'))+
 '</div><div class="sa6-section"><h4>Tarif va modullar</h4>'+
 '<div class="sa6-flex">'+
 '<select id="sa6-plan" class="input" aria-label="Tarif">'+opts([['Start','Start'],['Business','Business'],['Premium','Premium'],['Enterprise','Enterprise']],shop.plan)+'</select>'+
 '<button class="btn sm" data-a="sa6-plan-save">Tarifni saqlash</button>'+
 '<button class="btn sm secondary" data-a="sa6-modules" data-id="'+esc(shop.id)+'">Modullarni boshqarish</button>'+
 '<button class="btn sm secondary" data-a="sa6-support-access">Yordam sessiyasi qaydi</button></div>'+
 '<p class="sa6-muted">Tarifni o‘zgartirish bank to‘lovini yechmaydi yoki obunani avtomatik uzaytirmaydi.</p></div>'+
 '<div class="sa6-section"><h4>Oxirgi o‘zgarishlar</h4>'+
 table(['AMAL','KIM','SANA'],s.audit.map(x=>'<tr><td>'+esc(x.action)+'</td><td>'+
 esc(x.username)+'</td><td>'+dt(x.created_at)+'</td></tr>'))+'</div></div>';
}
function sa6Builder(){
 const profiles=SA6.profiles?.profiles||{};
 return '<div class="sa6-section"><h3>Smart Business Profile Builder</h3>'+
 '<p class="sa6-muted">Yangi do‘konning faoliyatini tanlash uning birliklarini va mavjud maxsus modullarini belgilaydi.</p>'+
 '<div class="sa6-profile-grid">'+Object.entries(profiles).map(([key,x])=>
 '<button class="sa6-profile" data-a="sa6-select-profile" data-v="'+esc(key)+'">'+
 '<span>'+ico('store',22)+'</span><b>'+esc(x.label)+'</b>'+
 '<small>'+esc((x.units||[]).join(' · '))+'</small>'+
 '<small>'+esc((x.sector_features||[]).length)+' ta maxsus modul</small></button>').join('')+'</div>'+
 '<div class="notice-strip mt">Yangi biznes turining kodini bu interfeys avtomatik yaratmaydi. Faqat serverda mavjud profil turlari tanlanadi.</div></div>';
}
function sa6Billing(){
 const plans=SA6.data?.plans||[];
 return '<div class="sa6-section"><h3>Tarif va Billing Center</h3>'+
 '<div class="sa6-plans">'+plans.map(p=>'<div class="sa6-plan"><b>'+esc(p.name)+'</b>'+
 '<strong>'+som(p.price)+'</strong><small>'+fmt(p.days)+' kun · '+fmt(p.max_users)+
 ' foydalanuvchi · '+fmt(p.max_branches)+' filial</small></div>').join('')+'</div>'+
 '<p class="sa6-muted">Bu tarif katalogi. Haqiqiy billing integratsiyasi hali ulanmagan.</p></div>'+
 '<div class="sa6-section"><h3>Qo‘lda to‘lov qaydi</h3><form id="sa6-billing-form" class="pa-form">'+
 selField('store_id','Do‘kon',sa6Stores().map(s=>[s.id,s.name]),sa6Stores()[0]?.id||'')+
 '<div class="grid-half">'+formField('amount','To‘lov miqdori (so‘m)','number','',{min:1,step:'any',required:true})+
 selField('method','To‘lov usuli',[['cash','Naqd'],['card','Karta'],['bank','Bank'],['other','Boshqa']],'bank')+
 formField('reference','Kvitansiya raqami','text','',{required:true})+
 formField('paid_on','To‘lov sanasi','date',new Date().toISOString().slice(0,10),{required:true})+'</div>'+
 formField('note','Izoh','text','')+
 '<button class="btn" type="submit">To‘lov qaydini saqlash</button></form>'+
 '<div class="alert mt">Bu faqat qo‘lda kiritilgan yozuv: to‘lov haqiqatan kelganini bankdan tekshiring. Obuna avtomatik uzaytirilmaydi.</div></div>'+
 (SA6.store?'<div class="sa6-section"><h3>Tanlangan do‘kon kvitansiyalari</h3>'+
 table(['RAQAM','SUMMA','USUL','SANA'],(SA6.store.receipts||[]).map(r=>'<tr><td>'+esc(r.reference)+
 '</td><td>'+som(r.amount)+'</td><td>'+esc(r.method)+'</td><td>'+esc(r.paid_on)+'</td></tr>'))+'</div>':'');
}
function sa6Support(){
 return '<div class="sa6-section"><h3>Support Center</h3><p class="sa6-muted">'+
 'Murojaatlar, hal qilish holati va auditorlik qaydlari. Yordam rejimi xodimning shaxsiy parolini ochmaydi.</p>'+
 table(['DO‘KON','MUROJAAT','SANA','HOLAT','AMAL'],SA6.tickets.map(t=>'<tr><td>'+esc(t.store_name)+
 '</td><td><b>'+esc(t.subject)+'</b><small>'+esc(t.description.slice(0,120))+'</small></td>'+
 '<td>'+dt(t.created_at)+'</td><td>'+badge(t.status)+'</td>'+
 '<td><select class="storeselect" data-sa6-ticket="'+esc(t.id)+'">'+
 opts([['open','Yangi'],['in_progress','Jarayonda'],['closed','Yopildi']],t.status)+'</select></td></tr>'))+
 '<div class="sa6-section"><h4>Support qaydi yaratish</h4><form id="sa6-support-form" class="pa-form">'+
 selField('store_id','Do‘kon',sa6Stores().map(s=>[s.id,s.name]),sa6Stores()[0]?.id||'')+
 formField('subject','Murojaat mavzusi','text','',{required:true})+
 formField('description','Tafsilot','text','',{required:true})+
 '<button type="submit" class="btn">Murojaatni qayd etish</button></form></div></div>';
}
function sa6Audit(){
 const rows=PA.data?.audit||[];
 return '<div class="sa6-section"><h3>Audit & Security Center</h3>'+
 '<div class="sa6-flex"><button class="btn sm secondary" data-a="sa6-security">'+ico('shield',15)+
 '2FA va sessiyalar</button><button class="btn sm secondary" data-a="sa6-reload">Yangilash</button></div>'+
 table(['SANA','KIM','AMAL','TAFSILOT'],rows.map(a=>'<tr><td>'+dt(a.created_at)+
 '</td><td>'+esc(a.username)+'</td><td>'+esc(a.action)+'</td><td><code>'+
 esc((a.details||'').slice(0,130))+'</code></td></tr>'))+
 '<p class="sa6-muted">2FA, sessiyalarni bekor qilish va parol sozlamalari alohida xavfsiz Sozlamalar sahifasida boshqariladi.</p></div>';
}
function sa6Health(){
 const h=SA6.health;
 return '<div class="sa6-section"><h3>System Health & Backup</h3>'+
 (h?'<div class="sa6-health-grid">'+
 [['Baza',h.database_engine],['Baza ulanishi',h.database_reachable?'Online':'Xato'],
 ['Tashqi backup',h.backup_schedule_verified?'Tasdiqlangan':'Tasdiqlanmagan'],
 ['Restore testi',h.restore_drill_verified?'Tasdiqlangan':'O‘tkazilmagan'],
 ['To‘lov integratsiyasi',h.payment_gateway_connected?'Ulangan':'Ulanmagan'],
 ['Audit yozuvlari',h.counts.audit]].map(([k,v])=>'<div class="sa6-health"><small>'+esc(k)+'</small><b>'+
 esc(v)+'</b></div>').join('')+'</div>':'<p>Monitoring yuklanmadi.</p>')+
 '<div class="notice-strip mt">PostgreSQL bazasining haqiqiy zaxirasini pg_dump orqali yoki tasdiqlangan Railway backup xizmati yordamida olish kerak. Bu sahifa zaxira olish yoki tiklashni bajarmaydi.</div>'+
 '<div class="sa6-flex mt"><button class="btn sm secondary" data-a="sa6-settings-backup">Backup sozlamalari</button>'+
 '<button class="btn sm secondary" data-a="sa6-reload">Tizimni tekshirish</button></div></div>';
}
function superadmin6Page(){
 if(menuRole()!=='superadmin')return empty('Ruxsat yo‘q');
 const current=SA6.tab;
 return head('Super Admin 6.0','Enterprise Control Center · platforma nazorati')+
 sa6Top()+
 '<div class="sa6-tabstrip" role="navigation" aria-label="Super Admin bo‘limlari">'+
 SA6_TABS.map(([key,title,icon])=>'<button class="sa6-tab '+(key===current?'active':'')+
 '" data-a="sa6-tab" data-v="'+key+'">'+ico(icon,16)+' '+esc(title)+(key==='alerts'&&SA6.unread?' <span class="sa6-tab-count">'+(SA6.unread>99?'99+':SA6.unread)+'</span>':'')+'</button>').join('')+'</div>'+
 (SA6.error?'<div class="alert">'+esc(SA6.error)+'</div>':'')+
 '<div class="panel sa6-main"><div class="panel-body">'+
 (current==='overview'?'<div class="sa6-section"><h3>Do‘konlar holati</h3>'+sa6StoreTable()+'</div>'+
 '<div class="sa6-quick"><button class="btn secondary" data-a="sa6-tab" data-v="billing">Billing Center</button>'+
 '<button class="btn secondary" data-a="sa6-tab" data-v="support">Support Center</button>'+
 '<button class="btn secondary" data-a="sa6-tab" data-v="health">System Health</button>'+ 
 '<button class="btn" data-a="nav" data-v="bot-requests">'+ico('users',16)+' Bot so‘rovlar</button></div>':
 current==='stores'?'<div class="sa6-section"><h3>Do‘konlar 360°</h3>'+sa6StoreTable()+'</div>':
 current==='builder'?sa6Builder():current==='modules'?'<div class="sa6-section"><h3>Module Control Center</h3>'+
 '<p class="sa6-muted">Do‘konni tanlang, keyin modullarni boshqaring.</p>'+sa6StoreTable()+'</div>':
 current==='billing'?sa6Billing():current==='support'?sa6Support():current==='bot'?botRequestsPage():current==='audit'?sa6Audit():current==='alerts'?sa6NotificationPage():sa6Health())+
 (SA6.store&&['overview','stores','modules','billing'].includes(current)?sa6Detail():'')+'</div></div>';
}
async function sa6Action(el,a){
 if(menuRole()!=='superadmin')return false;
 if(a==='sa6-alert-read'){await request('/v14/superadmin/notifications/'+encodeURIComponent(el.dataset.kind)+'/'+encodeURIComponent(el.dataset.id)+'/read',{method:'POST',body:{},storeId:null});await sa6RefreshNotifications();render();return true}
 if(a==='sa6-alert-read-all'){await request('/v14/superadmin/notifications/read-all',{method:'POST',body:{},storeId:null});await sa6RefreshNotifications();render();return true}
 if(a==='sa6-alert-refresh'){await sa6RefreshNotifications();render();return true}
 if(a==='sa6-alert-open-inquiries'){state.view='inquiries';render();return true}
 if(a==='sa6-alerts-open'){state.view='platform';SA6.tab='alerts';await sa6RefreshNotifications();render();return true}
 if(a==='sa6-tab'){SA6.tab=el.dataset.v;if(SA6.tab==='bot')await window.botRequestsLoad();if(!SA6.data)await sa6Load();
   if(SA6.tab==='audit'&&!PA.data){try{PA.data=await request('/platform-admin/settings',{storeId:null})}catch(e){SA6.error=e.message}}render();return true}
 if(a==='sa6-status'){
  const id=el.dataset.id,current=el.dataset.status,name=el.dataset.name;
  const target=current==='active'?'paused':'active';
  if(!confirm(name+' — '+(target==='paused'?'do‘konni vaqtincha to‘xtatasizmi?':'do‘konni faollashtirasizmi?')))return true;
  await request('/stores/'+encodeURIComponent(id)+'/status',{method:'POST',body:{status:target},storeId:null});
  await sa6Load();if(SA6.store?.store?.id===id)await sa6Store(id);render();toast('Do‘kon holati yangilandi');return true
 }
 if(a==='sa6-archive'){
  const id=el.dataset.id,name=el.dataset.name;
  const confirmed=prompt(name+' do‘konini arxivlash uchun uning to‘liq nomini kiriting. Savdo va qarz ma’lumotlari saqlanadi:');
  if(confirmed===null)return true;
  if(confirmed.trim()!==name)throw new Error('Do‘kon nomi mos kelmadi. O‘chirish bekor qilindi.');
  await request('/stores/'+encodeURIComponent(id)+'/archive',{method:'POST',body:{confirm_name:confirmed.trim()},storeId:null});
  await sa6Load();if(SA6.store?.store?.id===id)await sa6Store(id);render();toast('Do‘kon arxivlandi, ma’lumotlar saqlandi');return true
 }
 if(a==='sa6-store'){await sa6Store(el.dataset.id);render();return true}
 if(a==='sa6-detail-close'){SA6.store=null;render();return true}
 if(a==='sa6-modules'){openModal('store-modules',el.dataset.id);return true}
 if(a==='sa6-select-profile'){openModal('new-store');const select=document.querySelector('#donchi-store-type');if(select){select.value=el.dataset.v;refreshStoreUnitPreview()}return true}
 if(a==='sa6-plan-save'){
   if(!SA6.store)return true;
   if(!confirm('Tanlangan do‘kon tarifini o‘zgartirasizmi?'))return true;
   await request('/stores/'+encodeURIComponent(SA6.store.store.id)+'/plan',{method:'POST',
     body:{plan:document.getElementById('sa6-plan').value},storeId:null});
   await load();await sa6Load();await sa6Store(SA6.store.store.id);render();return true
 }
 if(a==='sa6-support-access'){
   if(!SA6.store)return true;
   const reason=prompt('Yordam sessiyasi sababini yozing (kamida 12 belgi):');
   if(!reason)return true;
   const r=await request('/v14/superadmin/support-access',{method:'POST',
     body:{store_id:SA6.store.store.id,reason,minutes:15},storeId:null});
   toast('15 daqiqalik audit qaydi yaratildi. Bu do‘kon egasi nomidan tizimga kirmaydi.');return true
 }
 if(a==='sa6-security'){state.view='platform-settings';PA.tab='security';render();await platformSettingsLoad();return true}
 if(a==='sa6-settings-backup'){state.view='platform-settings';PA.tab='backup';render();await platformSettingsLoad();return true}
 if(a==='sa6-reload'){await sa6Load();render();return true}
 return false;
}
async function sa6Submit(form){
 if(menuRole()!=='superadmin'||!navigator.onLine)throw Error('Internet kerak');
 const x=Object.fromEntries(new FormData(form).entries());
 if(form.id==='sa6-billing-form'){
   x.amount=Number(x.amount);
   await request('/v14/superadmin/billing',{method:'POST',body:x,storeId:null});
   toast('Qo‘lda to‘lov qayd etildi. Obuna avtomatik uzaytirilmaydi.');
 }else if(form.id==='sa6-support-form'){
   await request('/v14/support/tickets',{method:'POST',body:x,storeId:null});
   toast('Murojaat yaratildi');
 }
 await sa6Load();
 if(SA6.store)await sa6Store(SA6.store.store.id);
 render();
}
async function sa6TicketStatus(el){
 const t=SA6.tickets.find(x=>x.id===el.dataset.sa6Ticket);
 if(!t)return;
 await request('/v14/superadmin/tickets/'+encodeURIComponent(t.id),
   {method:'PUT',body:{status:el.value,note:''},storeId:null});
 await sa6Load();render();toast('Murojaat holati saqlandi');
}
