'use strict';
const $=id=>document.getElementById(id);
const fmt=n=>Number(n||0).toLocaleString('ru-RU',{maximumFractionDigits:2});
const som=n=>fmt(n)+' so‘m';
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const dt=x=>x?new Date(x).toLocaleDateString('uz-UZ'):'—';
const navItems=[['dashboard','layout-dashboard','Boshqaruv paneli','ASOSIY'],['ingredients','package','Xomashyo ombori'],['products','cake-slice','Mahsulotlar va retsept'],['batches','factory','Ishlab chiqarish'],['orders','clipboard-list','Buyurtmalar','SAVDO VA LOGISTIKA'],['customers','contact-round','Mijozlar'],['deliveries','truck','Yetkazib berish'],['finance','wallet','Kassa va qarzlar'],['expenses','receipt','Xarajatlar nazorati'],['cameras','camera','Kameralar'],['staff','users','Xodimlar va davomat','BOSHQARUV'],['workday','history','Ish kuni va oylik'],['tasks','list-checks','Xodim topshiriqlari'],['salaries','badge-dollar-sign','Maosh va to‘lovlar'],['quality','shield-check','Sifat nazorati'],['insights','sparkles','Smart AI tahlil'],['telegram','send','Telegram xabarlari'],['dispatch13','truck','Do‘konlarga tarqatish','QANDOLAT 1.3'],['plan13','factory','Bugungi reja'],['shifts13','wallet','Kassir smenasi'],['debts13','history','Qarz muddatlari'],['waste13','package','Brak va chiqindi'],['suppliers13','contact-round','Yetkazib beruvchilar'],['piece13','users','Ishbay maosh'],['profit13','badge-dollar-sign','Foyda tahlili'],['reports13','receipt','PDF / Excel hisobot'],['alerts13','send','Smart Alerts'],['audit','history','Audit tarixi'],['admin','settings','Super Admin']];

const ICON_PATHS={
'layout-dashboard':'<rect x="3" y="3" width="7" height="9" rx="1"/><rect x="14" y="3" width="7" height="5" rx="1"/><rect x="14" y="12" width="7" height="9" rx="1"/><rect x="3" y="16" width="7" height="5" rx="1"/>',
'package':'<path d="m12 3 9 5-9 5-9-5 9-5Z"/><path d="M3 8v9l9 5 9-5V8M12 13v9"/>',
'cake-slice':'<path d="M2 20h20M3 20V8l15-5 3 9v8M3 14h18M7 8v3M12 6v5"/>',
'camera':'<path d="M14 4H3a2 2 0 0 0-2 2v12a2 2 0 0 0 2 2h11a2 2 0 0 0 2-2V6a2 2 0 0 0-2-2ZM15 10l7-4v12l-7-4"/>',
'factory':'<path d="M2 21V9l6 3V9l6 3V4h8v17H2Z"/><path d="M6 17h1m4 0h1m4 0h1m0-9h2"/>',
'clipboard-list':'<rect x="6" y="4" width="14" height="18" rx="2"/><path d="M9 4.5V3h8v1.5M10 11h6M10 15h6M10 19h4"/>',
'contact-round':'<circle cx="12" cy="8" r="3"/><path d="M4 20c1-6 15-6 16 0M3 3h18v18H3z"/>',
'users':'<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2M16 3a4 4 0 0 1 0 8m6 10v-2a4 4 0 0 0-3-3.87"/><circle cx="9" cy="7" r="4"/>',
'wallet':'<rect x="2" y="5" width="20" height="15" rx="3"/><path d="M2 9h20M16 14h2"/>',
'receipt':'<path d="M4 3v18l4-2 4 2 4-2 4 2V3H4Z M8 8h8M8 12h8M8 16h5"/>',
'list-checks':'<path d="m3 7 2 2 4-4M13 7h8M3 17l2 2 4-4M13 17h8"/>',
'badge-dollar-sign':'<circle cx="12" cy="12" r="9"/><path d="M15 9c-1-2-6-2-6 1 0 4 6 1 6 5 0 3-5 3-6 1M12 6v12"/>',
'truck':'<path d="M3 6h12v12H3zM15 11h4l3 4v3h-7M7 18h2m8 0h2"/><circle cx="8" cy="18" r="2"/><circle cx="18" cy="18" r="2"/>',
'shield-check':'<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10Z m-4-10 3 3 5-6"/>',
'sparkles':'<path d="m12 3 2 6 6 2-6 2-2 6-2-6-6-2 6-2 2-6ZM20 19l1 2m-3-2 2-1"/>',
'send':'<path d="m22 2-7 20-4-9-9-4 20-7Z M11 13 22 2"/>',
'history':'<path d="M3 12a9 9 0 1 0 2-6M3 3v6h6M12 7v5l4 2"/>',
'settings':'<circle cx="12" cy="12" r="3"/><path d="M19 12a7 7 0 0 0-.2-2l2-2-2-3-3 1A8 8 0 0 0 13 5l-1-3h-2L9 5a8 8 0 0 0-3 1L3 5 1 8l2 2a8 8 0 0 0 0 4l-2 2 2 3 3-1a8 8 0 0 0 3 1l1 3h2l1-3a8 8 0 0 0 3-1l3 1 2-3-2-2a7 7 0 0 0 .2-2Z"/>',
'menu':'<path d="M4 6h16M4 12h16M4 18h16"/>',
'log-out':'<path d="M10 17l5-5-5-5M15 12H3M12 3h7a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2h-7"/>'};
function ico(name,size=19){return '<svg class="lucide" width="'+size+'" height="'+size+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">'+(ICON_PATHS[name]||ICON_PATHS['layout-dashboard'])+'</svg>'}
const names=Object.fromEntries(navItems.map(x=>[x[0],x[2]]));
let user=null,section='dashboard',cache={},modalHandler=null;
function toast(s,error=false){const e=document.createElement('div');e.className='toast'+(error?' error':'');e.textContent=s;$('notice').append(e);setTimeout(()=>e.remove(),4500)}
async function api(url,opts={}){if(!navigator.onLine)throw Error('Internet uzilgan. Hisob amallari uchun internetga ulaning.');const config={credentials:'same-origin',cache:'no-store',...opts,headers:{'Accept':'application/json',...(opts.body?{'Content-Type':'application/json'}:{}),...(opts.headers||{})}};const r=await fetch(url,config);const data=await r.json().catch(()=>({}));if(!r.ok)throw Error(typeof data.detail==='string'?data.detail:('So‘rov bajarilmadi: '+r.status));return data}
const send=(url,body)=>api(url,{method:'POST',body:JSON.stringify(body)});
async function get(key,url){cache[key]=await api(url);return cache[key]}
function badge(s){const cls=({'delivered':'','completed':'','passed':'','new':'warn','planned':'warn','rejected':'red','needs_review':'warn'}[s]??'grey');const names={delivered:'Yetkazildi',completed:'Tayyor',passed:'Tekshirildi',new:'Yangi',planned:'Rejada',rejected:'Rad etilgan',needs_review:'Tekshirish kerak'};return '<span class="pill '+cls+'">'+esc(names[s]||s)+'</span>'}
function table(headers,rows){return '<div class="table-scroll"><table><thead><tr>'+headers.map(x=>'<th>'+x+'</th>').join('')+'</tr></thead><tbody>'+(rows.length?rows.join(''):'<tr><td colspan="'+headers.length+'" class="placeholder">Hozircha ma’lumot yo‘q</td></tr>')+'</tbody></table></div>'}
function stat(title,value,note,icon){return '<div class="stat"><div class="stat-top"><span>'+esc(title)+'</span><div class="stat-icon">'+icon+'</div></div><strong>'+esc(value)+'</strong><small>'+esc(note)+'</small></div>'}
function panel(title,note,html){return '<section class="panel"><div class="panel-head"><div><h2>'+title+'</h2><p>'+note+'</p></div></div>'+html+'</section>'}
function action(title,command,klass='primary'){return '<button type="button" class="'+klass+'" data-action="'+esc(command)+'">'+esc(title)+'</button>'}
function head(title,button){return '<div class="toolbar"><div><h2>'+esc(title)+'</h2></div><div>'+button+'</div></div>'}
let workdayMonth='',workdayData=null;
function qpLocalDate(){return new Date().toLocaleDateString('sv-SE',{timeZone:'Asia/Tashkent'})}
function qpClock(value){return value?new Date(value).toLocaleTimeString('uz-UZ',{timeZone:'Asia/Tashkent',hour:'2-digit',minute:'2-digit'}):'—'}
function qpWorkdayPage(d){
 const edit=['owner','manager'].includes(user.role),labels={present:'Kelgan',excused:'Sababli',absent:'Sababsiz',paid_leave:'Pullik ta’til'};
 const buttons=(x)=>{if(!edit)return '—';const r=x.today;if(r?.entered&&!r.exited)return '<button class="secondary smallbtn" data-action="wd-out" data-id="'+esc(x.id)+'">Ketdi</button>';if(r?.exited)return 'Yakunlandi';if(r&&r.status!=='present')return '<button class="secondary smallbtn" data-action="wd-reason" data-id="'+esc(x.id)+'">Holatni tahrirlash</button>';return '<button class="primary smallbtn" data-action="wd-in" data-id="'+esc(x.id)+'">Keldi</button> <button class="secondary smallbtn" data-action="wd-reason" data-id="'+esc(x.id)+'">Sababli / kelmadi</button>'};
 return head('Ish kuni va oylik','<label class="qp-month-label">Hisobot oyi <input type="month" id="workdayMonth" value="'+esc(d.month)+'"></label>'+action('Ko‘rish','wd-month','secondary'))+
 '<div class="stat-grid">'+stat('Xodimlar',d.employees.length,'Faol jamoa',ico('users'))+stat('Bugun ishda',d.employees.filter(x=>x.today?.entered&&!x.today.exited).length,'Ochiq davomat',ico('history'))+stat('Ishni yakunladi',d.employees.filter(x=>x.today?.exited).length,'Bugun',ico('shield-check'))+stat('Kelmagan',d.employees.filter(x=>['excused','absent'].includes(x.today?.status)).length,'Tasdiqlangan',ico('list-checks'))+'</div>'+
 panel('Bugungi davomat','Kelish va ketish server vaqti bilan belgilanadi · '+esc(d.today),table(['XODIM','KELDI','KETDI','HOLAT','AMAL'],d.employees.map(x=>'<tr><td><strong>'+esc(x.name)+'</strong></td><td>'+qpClock(x.today?.entered)+'</td><td>'+qpClock(x.today?.exited)+'</td><td>'+badge(labels[x.today?.status]||'Qayd yo‘q')+'</td><td>'+buttons(x)+'</td></tr>')))+
 panel('Ish jadvali va hisoblangan maosh','Oylik stavkasi Maosh bo‘limida belgilanadi',table(['XODIM','ISH VAQTI','OYLIK','TO‘LANMAYDIGAN KUN','HISOBLANGAN','KECHIKISH','TO‘LANGAN','AMAL'],d.employees.map(x=>'<tr><td><strong>'+esc(x.name)+'</strong><small class="subtext">'+esc(x.profile?.duties||'Vazifa belgilanmagan')+'</small></td><td>'+esc((x.profile?.start||'08:00')+' – '+(x.profile?.end||'18:00'))+'</td><td>'+(x.preview?som(x.preview.salary):'—')+'</td><td>'+(x.preview?fmt(x.preview.unpaid_days):'—')+'</td><td>'+(x.preview?som(x.preview.gross_preview):'—')+'</td><td>'+(x.preview?som(x.preview.late_suggested):'—')+'</td><td>'+(x.paid!==null?som(x.paid):'—')+'</td><td>'+(edit?'<button class="secondary smallbtn" data-action="wd-profile" data-id="'+esc(x.id)+'">Ish jadvali</button>':'—')+'</td></tr>'))+'<p class="qp-info">'+esc(d.note)+'</p>')+
 panel('Davomat tarixi','Tanlangan oy',table(['XODIM','SANA','KELDI','KETDI','HOLAT','IZOH'],d.logs.map(x=>'<tr><td>'+esc(d.employees.find(e=>e.id===x.user_id)?.name||'Xodim')+'</td><td>'+esc(x.work_date)+'</td><td>'+qpClock(x.entered)+'</td><td>'+qpClock(x.exited)+'</td><td>'+esc(labels[x.status]||x.status)+'</td><td>'+esc(x.note||'—')+'</td></tr>')));
}
function qpWorkdayForm(id,kind){
 const e=workdayData?.employees.find(x=>x.id===id);if(!e)return;const p=e.profile||{};
 $('modalTitle').textContent=kind==='profile'?'Ish jadvali — '+e.name:'Davomat — '+e.name;
 $('fields').innerHTML=kind==='profile'?'<label>Vazifasi<input name="duties" maxlength="500" value="'+esc(p.duties||'')+'"></label><label>Ish boshlanishi<input type="time" name="start" required value="'+esc(p.start||'08:00')+'"></label><label>Ish tugashi<input type="time" name="end" required value="'+esc(p.end||'18:00')+'"></label><label>Kechikish summasi / soat<input type="number" name="late_rate" min="0" max="1000000" required value="'+esc(p.late_rate??10000)+'"></label><fieldset class="qp-weekdays"><legend>Ish kunlari</legend>'+['Du','Se','Ch','Pa','Ju','Sh','Ya'].map((day,i)=>'<label><input type="checkbox" name="weekdays" value="'+(i+1)+'" '+((p.weekdays||'1,2,3,4,5,6').split(',').includes(String(i+1))?'checked':'')+'> '+day+'</label>').join('')+'</fieldset>':'<label>Sana<input type="date" name="work_date" required max="'+esc(qpLocalDate())+'" value="'+esc(qpLocalDate())+'"></label><label>Holat<select name="action"><option value="excused">Sababli, to‘lanmaydi</option><option value="absent">Sababsiz</option><option value="paid_leave">Pullik ta’til</option></select></label><label>Sabab / izoh<input name="note" maxlength="500"></label>';
 $('modal').hidden=false;
 $('entryForm').onsubmit=async ev=>{ev.preventDefault();const b=ev.target.querySelector('[type=submit]');if(b.disabled)return;b.disabled=true;const fd=new FormData(ev.target),v=Object.fromEntries(fd.entries());try{if(kind==='profile'){v.weekdays=fd.getAll('weekdays').map(Number);v.late_rate=Number(v.late_rate);await api('/api/workday/profile/'+encodeURIComponent(id),{method:'PUT',body:JSON.stringify(v)})}else{await send('/api/workday',{...v,user_id:id})}$('modal').hidden=true;toast('Saqlandi');await show('workday')}catch(err){toast(err.message,true)}finally{b.disabled=false}};
}
function friendlyUser(){return user?.full_name?.split(' ')[0]||'Boshqaruvchi'}
function quickWorkspace(){
 const tiles=[
 ['dispatch13-create','truck','Mahsulot berish','Do‘konga yangi tarqatish',['owner','manager','warehouse']],
 ['nav:customers','wallet','Do‘konlar / qarzlar','Mijoz va qarz tarixi',['owner','manager','cashier','accountant']],
 ['order-create','clipboard-list','Buyurtma olish','Yangi mijoz buyurtmasi',['owner','manager','cashier']],
 ['nav:plan13','factory','Ishlab chiqarish rejasi','Bugungi va ertangi reja',['owner','manager','warehouse','baker']],
 ['nav:dispatch13','truck','Do‘konlarga berish','Tarqatish va qaytarish',['owner','manager','warehouse','cashier','courier','accountant']],
 ['nav:debts13','wallet','Qarz daftari','Qarz va muddatlar',['owner','manager','cashier','accountant']],
 ['nav:ingredients','package','Xomashyo ombori','Qoldiq va kirim',['owner','manager','warehouse','baker']],
 ['expense-create','receipt','Xarajat kiritish','Kunlik chiqimlar',['owner','manager','accountant']],
 ['nav:workday','users','Xodimlar va davomat','Jamoa boshqaruvi',['owner','manager','accountant']],
 ['nav:shifts13','wallet','Kassa va smena','Kassa nazorati',['owner','manager','cashier','accountant']],
 ['nav:products','cake-slice','Retseptlar','Mahsulot va tannarx',['owner','manager','baker']],
 ['nav:waste13','package','Qaytgan / brak','Yo‘qotishlar hisobi',['owner','manager','warehouse']],
 ['nav:reports13','receipt','Hisobotlar','PDF va Excel',['owner','manager','accountant']],
 ['nav:salaries','badge-dollar-sign','Oyliklar','Maosh va avanslar',['owner','accountant']]
 ];
 return '<section class="quick-panel"><div class="quick-title"><h2>Tezkor amallar</h2><span>Kundalik ishlar bir bosishda</span></div><div class="quick-grid">'+tiles.filter(x=>x[4].includes(user.role)).map(([cmd,icon,label,desc])=>'<button type="button" class="quick-card" data-action="'+esc(cmd)+'"><span class="quick-icon">'+ico(icon,21)+'</span><span class="quick-copy"><b>'+esc(label)+'</b><small>'+esc(desc)+'</small></span></button>').join('')+'</div></section>';
}
function allowedPages(){
 const rolePages={
   finance:['owner','manager','cashier','accountant'],
   expenses:['owner','manager','accountant'],
   staff:['owner','manager','accountant'],workday:['owner','manager','accountant'],
   salaries:['owner','accountant'],
   audit:['owner','manager'],
   telegram:['owner','manager'],
   cameras:['owner','manager'],dispatch13:['owner','manager','warehouse','cashier','courier','accountant'],plan13:['owner','manager','warehouse','baker'],shifts13:['owner','manager','cashier','accountant'],debts13:['owner','manager','cashier','accountant'],suppliers13:['owner','manager','warehouse','accountant'],piece13:['owner','manager','accountant'],profit13:['owner','manager','accountant'],reports13:['owner','manager','accountant'],alerts13:['owner','manager']
 };

 return navItems.filter(x=>user.role==='superadmin'?x[0]==='admin':x[0]!=='admin'&&(!rolePages[x[0]]||rolePages[x[0]].includes(user.role)));
}
const qpGroups=[
 ['ASOSIY',['dashboard']],
 ['ISHLAB CHIQARISH',['plan13','batches','products','ingredients','quality','waste13','suppliers13']],
 ['SAVDO VA TARQATISH',['orders','customers','dispatch13','deliveries','finance','shifts13','debts13']],
 ['JAMOA VA MOLIYA',['expenses','staff','workday','tasks','salaries','piece13','profit13']],
 ['NAZORAT VA SOZLAMALAR',['reports13','insights','alerts13','telegram','cameras','audit','admin']]
];
const roleLabels={owner:'Sex egasi',manager:'Menejer',baker:'Pishiruvchi',warehouse:'Omborchi',courier:'Haydovchi',cashier:'Kassir',accountant:'Hisobchi',superadmin:'Super Admin'};
const roleHomes={owner:'dashboard',manager:'dashboard',baker:'plan13',warehouse:'ingredients',courier:'dispatch13',cashier:'orders',accountant:'finance',superadmin:'admin'};
const mobileSets={owner:['dashboard','orders','batches','finance'],manager:['dashboard','orders','batches','workday'],baker:['dashboard','plan13','batches','products'],warehouse:['dashboard','ingredients','products','dispatch13'],courier:['dashboard','dispatch13','deliveries'],cashier:['dashboard','orders','finance','shifts13'],accountant:['dashboard','finance','expenses','salaries'],superadmin:['admin']};
function menu(){
 const items=allowedPages(),lookup=new Map(items.map(x=>[x[0],x]));
 $('nav').innerHTML=qpGroups.map(([label,keys])=>{const rows=keys.map(k=>lookup.get(k)).filter(Boolean);if(!rows.length)return '';return '<div class="group">'+esc(label)+'</div>'+rows.map(x=>'<button title="'+esc(x[2])+'" data-nav="'+x[0]+'" class="'+(x[0]===section?'active':'')+'" '+(x[0]===section?'aria-current="page"':'')+'><i>'+ico(x[1],19)+'</i><span>'+esc(x[2])+'</span></button>').join('')}).join('');
 const mobile=$('mobileNav');if(mobile){const ids=mobileSets[user.role]||mobileSets.owner;const rows=ids.map(k=>lookup.get(k)).filter(Boolean).slice(0,4);mobile.innerHTML=rows.map(x=>'<button data-nav="'+x[0]+'" class="'+(section===x[0]?'active':'')+'">'+ico(x[1],20)+'<span>'+esc(({dashboard:'Asosiy',orders:'Buyurtma',batches:'Ishlab chiqarish',finance:'Kassa',staff:'Jamoa',workday:'Davomat',plan13:'Reja',ingredients:'Ombor',products:'Retsept',dispatch13:'Tarqatish',deliveries:'Yetkazish',shifts13:'Smena',expenses:'Xarajat',salaries:'Oylik',admin:'Admin'})[x[0]]||x[2])+'</span></button>').join('')+'<button data-more="1">'+ico('menu',20)+'<span>Menyu</span></button>'}
}
function searchPages(){
 const input=$('pageSearch'),list=$('searchResults');const q=input.value.trim().toLocaleLowerCase('uz');
 const results=allowedPages().filter(x=>!q||x[2].toLocaleLowerCase('uz').includes(q));
 list.replaceChildren();for(const x of results){const b=document.createElement('button');b.type='button';b.className='search-result';b.textContent=x[2];b.onclick=()=>{$('searchDialog').close();show(x[0])};list.append(b)}
 if(!results.length){const empty=document.createElement('p');empty.className='placeholder';empty.textContent='Mos bo‘lim topilmadi';list.append(empty)}
}
function openPageSearch(){if(!user)return;const dialog=$('searchDialog');if(dialog.open)return;$('pageSearch').value='';searchPages();dialog.showModal();$('pageSearch').focus()}
let qpViewRequest=0;
async function show(to){if(!allowedPages().some(x=>x[0]===to)){toast('Bu bo‘lim uchun ruxsat yo‘q',true);return}const ticket=++qpViewRequest;section=to;$('pageTitle').textContent=names[to];$('sectionLabel').textContent=names[to];menu();$('sidebar').classList.remove('visible');$('backdrop')?.classList.remove('visible');$('menuBtn').setAttribute('aria-expanded','false');$('view').innerHTML='<div class="placeholder">Yuklanmoqda...</div>';try{await render(ticket,to)}catch(e){if(ticket!==qpViewRequest)return;$('view').innerHTML='<div class="panel"><div class="placeholder">'+esc(e.message)+'</div></div>';toast(e.message,true)}}
async function render(ticket,activeSection){let body='';switch(activeSection){
 case 'workday':{const month=workdayMonth||qpLocalDate().slice(0,7);const d=await api('/api/workday?month='+encodeURIComponent(month));if(ticket!==qpViewRequest)return;workdayData=d;body=qpWorkdayPage(d);break}

 case 'dispatch13':{
  const [rows,shops,products,staff,drivers]=await Promise.all([api('/api/v13/dispatches'),api('/api/customers'),api('/api/products'),api('/api/staff').catch(()=>[]),api('/api/v13/drivers/summary').catch(()=>[])]);
  const cn=Object.fromEntries(shops.map(x=>[x.id,x.name])),pn=Object.fromEntries(products.map(x=>[x.id,x.name])),dn=Object.fromEntries(staff.map(x=>[x.id,x.full_name]));
  body=head('Do‘konlarga tarqatish',['owner','manager','warehouse'].includes(user.role)?action('+ Tarqatish','dispatch13-create'):'')+panel('Tarqatish va do‘kon qarz daftari','Sotilgan, qaytgan, pul yig‘ilgan va qoldiq',table(['DO‘KON','PISHIRIQ','HAYDOVCHI','BERILDI','SOTILDI','QAYTDI','QARZ','AMAL'],rows.map(x=>'<tr><td>'+esc(cn[x.customer_id]||'—')+'</td><td>'+esc(pn[x.product_id]||'—')+'</td><td>'+esc(dn[x.driver_id]||'—')+'</td><td>'+x.qty+'</td><td>'+x.sold_qty+'</td><td>'+x.returned_qty+'</td><td>'+som(x.debt)+'</td><td><button class="secondary smallbtn" data-action="dispatch13-sold" data-id="'+x.id+'">Sotildi</button> <button class="secondary smallbtn" data-action="dispatch13-return" data-id="'+x.id+'">Qaytdi</button> <button class="secondary smallbtn" data-action="dispatch13-paid" data-id="'+x.id+'">Pul oldik</button> <button class="secondary smallbtn" data-action="dispatch13-ledger" data-id="'+x.id+'">Tarix</button></td></tr>')))+panel('Haydovchilar natijasi','Tarqatilgan, sotilgan, qaytgan va yig‘ilgan pul',table(['HAYDOVCHI','BERILDI','SOTILDI','QAYTDI','PUL YIG‘DI','QARZ'],drivers.map(x=>'<tr><td>'+esc(dn[x.driver_id]||'Biriktirilmagan')+'</td><td>'+x.delivered_qty+'</td><td>'+x.sold_qty+'</td><td>'+x.returned_qty+'</td><td>'+som(x.money_collected)+'</td><td>'+som(x.unpaid)+'</td></tr>')));break}
 case 'plan13':{const day=qpLocalDate();const d=await api('/api/v13/production/plan?on='+encodeURIComponent(day));body=head('Bugungi ishlab chiqarish rejasi',(['owner','manager','baker'].includes(user.role)?action('+ Partiya yaratish','batch-create'):'') )+panel('Buyurtmaga qarab ishlab chiqarish',d.date,table(['MAHSULOT','BUYURTMA','OMBORDA','TAYYORLASH KERAK'],d.products.map(x=>'<tr><td>'+esc(x.name)+'</td><td>'+x.ordered+'</td><td>'+x.ready_stock+'</td><td><strong>'+x.produce+'</strong></td></tr>')))+panel('Yetishmaydigan masalliqlar','Retsept asosidagi taxminiy talab',table(['MASALLIQ','KERAK','OMBORDA','YETISHMAYDI'],d.ingredients.map(x=>'<tr><td>'+esc(x.name)+'</td><td>'+fmt(x.needed)+'</td><td>'+fmt(x.stock)+'</td><td>'+fmt(x.shortage)+'</td></tr>')));break}
 case 'shifts13':{const d=await api('/api/v13/shifts');body=head('Kassir smenalari',action('+ Smena ochish','shift13-open'))+panel('Smenalar tarixi','Naqd pul farqi va audit',table(['KASSIR','OCHILGAN','BOSHLANG‘ICH','KUTILGAN','YAKUNIY','HOLAT','AMAL'],d.map(x=>'<tr><td>#'+esc(x.cashier_id.slice(0,8))+'</td><td>'+dt(x.opened_at)+'</td><td>'+som(x.opening_cash)+'</td><td>'+som(x.expected_cash)+'</td><td>'+som(x.closing_cash)+'</td><td>'+badge(x.closed_at?'Yopiq':'Ochiq')+'</td><td>'+(!x.closed_at?'<button class="secondary smallbtn" data-action="shift13-close" data-id="'+x.id+'">Yopish</button>':'—')+'</td></tr>')))+'<div class="role-message">Smena faqat unga yozilgan naqd operatsiyalarni qamraydi; eski to‘lovlar avtomatik o‘tmaydi.</div>';break}
 case 'debts13':{const d=await api('/api/v13/debt-schedules');body=head('Qarz to‘lash muddatlari',action('+ Muddat qo‘shish','debt13-create'))+panel('To‘lov jadvali','Kechikkan qarzlar',table(['BUYURTMA','SANA','REJA SUMMA','HOZIR QOLDIQ','HOLAT'],d.map(x=>'<tr><td>#'+esc(x.order_id.slice(0,8))+'</td><td>'+esc(x.due_on)+'</td><td>'+som(x.amount)+'</td><td>'+som(x.order_remaining)+'</td><td>'+badge(x.overdue?'Kechikkan':'Rejada')+'</td></tr>')));break}
 case 'waste13':{const [d,p]=await Promise.all([api('/api/v13/waste'),api('/api/products')]);const pn=Object.fromEntries(p.map(x=>[x.id,x.name]));body=head('Brak va chiqindi nazorati',action('+ Brak yozish','waste13-create'))+panel('Mahsulot chiqimlari','Chiqim tayyor mahsulot qoldig‘idan kamayadi',table(['MAHSULOT','MIQDOR','TAHMINIY ZARAR','SABAB','SANA'],d.map(x=>'<tr><td>'+esc(pn[x.product_id]||'—')+'</td><td>'+x.qty+'</td><td>'+som(x.estimated_loss)+'</td><td>'+esc(x.reason)+'</td><td>'+dt(x.created_at)+'</td></tr>')));break}
 case 'suppliers13':{const d=await api('/api/v13/suppliers');body=head('Yetkazib beruvchilar qarzi',action('+ Korxona qo‘shish','supplier13-create'))+panel('Korxonalar daftari','Qarz, to‘lov va tarix',table(['KORXONA','TELEFON','QOLGAN QARZ','AMALLAR'],d.map(x=>'<tr><td>'+esc(x.name)+'</td><td>'+esc(x.phone)+'</td><td>'+som(x.balance)+'</td><td><button class="secondary smallbtn" data-action="supplier13-bill" data-id="'+x.id+'">Qarz qo‘shish</button> <button class="secondary smallbtn" data-action="supplier13-pay" data-id="'+x.id+'">To‘lov</button> <button class="secondary smallbtn" data-action="supplier13-history" data-id="'+x.id+'">Tarix</button></td></tr>')));break}
 case 'piece13':{const [d,staff,prod]=await Promise.all([api('/api/v13/piecework'),api('/api/staff'),api('/api/products')]);const sn=Object.fromEntries(staff.map(x=>[x.id,x.full_name])),pn=Object.fromEntries(prod.map(x=>[x.id,x.name]));body=head('Ishbay maosh',action('+ Ish yozish','piece13-create'))+'<div class="stat-grid">'+stat('Hisoblangan ishbay summa',som(d.total_accrued),'To‘langan pul emas',ico('wallet'))+'</div>'+panel('Xodim ishi va hisob','Tasdiqlangan yozuvlar',table(['XODIM','MAHSULOT','DONA','STAVKA','HISOBLANDI','SANA'],d.items.map(x=>'<tr><td>'+esc(sn[x.staff_id]||'—')+'</td><td>'+esc(pn[x.product_id]||'—')+'</td><td>'+x.qty+'</td><td>'+som(x.rate)+'</td><td>'+som(x.qty*x.rate)+'</td><td>'+esc(x.work_date)+'</td></tr>')));break}
 case 'profit13':{const d=await api('/api/v13/profit');body=head('Foyda va xarajatlar tahlili','')+'<div class="stat-grid">'+stat('Sotilgan savdo',som(d.sales_net),'Yetkazilgan buyurtmalar',ico('wallet'))+stat('Ishlab chiqarish tannarxi',som(d.production_cost),'Barcha tayyor partiyalar',ico('factory'))+stat('Xarajatlar',som(d.expenses),'Barcha davr',ico('receipt'))+stat('Taxminiy farq',som(d.illustrative_margin),'Sof foyda emas',ico('badge-dollar-sign'))+'</div><div class="role-message">'+esc(d.notice)+'</div>';break}
 case 'reports13':{const d=await api('/api/v13/reports');body=head('CSV / Excel / PDF hisobotlar','')+panel('Hisobotlarni yuklash','Haqiqiy bazadagi yozuvlar',table(['BO‘LIM','YOZUVLAR','CSV','EXCEL','PDF'],Object.entries(d).map(([k,v])=>'<tr><td>'+esc(k)+'</td><td>'+v+'</td>'+['csv','xlsx','pdf'].map(t=>'<td><a class="secondary smallbtn" href="/api/v13/reports/export/'+encodeURIComponent(k)+'?format='+t+'">'+t.toUpperCase()+'</a></td>').join('')+'</tr>')));break}
 case 'alerts13':{const d=await api('/api/v13/alerts');body=head('Smart ogohlantirishlar',action('Telegramga yuborish','alerts13-send'))+panel('Xavf va eslatmalar','Xomashyo, buyurtma, qarz muddati',table(['TURI','XABAR'],d.items.map(x=>'<tr><td>'+badge(x.kind)+'</td><td>'+esc(x.message)+'</td></tr>')));break}

 case 'dashboard':{let d=await get('dashboard','/api/dashboard');let insights=await get('insights','/api/insights').catch(()=>({alerts:[]}));body='<div class="welcome"><div><div class="eyebrow">BIZNESINGIZ · BIR QADAM OLDINDA</div><h2>Xush kelibsiz, '+esc(friendlyUser())+'!</h2><p>Ishlab chiqarish va savdolaringiz holati bir qarashda.</p></div>'+(['owner','manager','cashier'].includes(user.role)?action('Buyurtma olish +','order-create','secondary'):'')+'</div>'+quickWorkspace()+'<div class="stat-grid">'+stat('Jami buyurtmalar',fmt(d.orders),'Barcha davr',ico('clipboard-list'))+stat('Kutilayotgan',fmt(d.pending_orders),'Bajarilmagan buyurtmalar',ico('history'))+stat('Yakunlangan yetkazmalar',fmt(d.deliveries_completed),'Muvaffaqiyatli',ico('truck'))+stat('Yetkazilgan savdo',som(d.delivered_sales),'Barcha davr tushumi emas',ico('wallet'))+'</div><div class="grid2">'+panel('Ishlab chiqarish ko‘rsatkichlari','Joriy sexdagi asosiy ma’lumotlar','<div class="item-list">'+[['Tayyor mahsulot turlari',d.products,'▦'],['Retsept xomashyolari',d.ingredients,'◈'],['Ishlab chiqarish partiyalari',d.batches,'♨'],['Mijozlar bazasi',d.customers,'♙']].map(x=>'<div class="item"><span>'+x[2]+'</span><div><b>'+x[0]+'</b><p>Joriy sex</p></div><small>'+fmt(x[1])+'</small></div>').join('')+'</div>')+panel('Aqlli ogohlantirishlar','Real ma’lumotlar asosidagi qoidalar','<div class="panel-body">'+(insights.alerts.length?insights.alerts.slice(0,5).map(x=>'<div class="insight"><strong>'+esc(x.title)+'</strong><p>'+esc(x.description)+'</p></div>').join(''):'<div class="placeholder">Hozircha ogohlantirish yo‘q</div>')+'</div>')+'</div>';break}
 case 'ingredients':{const list=await get('ingredients','/api/ingredients');body=head('Xomashyo ro‘yxati',action('+ Xomashyo qo‘shish','ingredient-create'))+panel('Ombordagi masalliqlar','Qoldiq va kirim narxlari, barcha harakatlar serverda qayd etiladi',table(['XOMASHYO','QOLDIQ','MINIMUM','NARX','AMAL'],list.map(x=>'<tr><td><strong>'+esc(x.name)+'</strong></td><td>'+fmt(x.stock)+' '+esc(x.unit)+'</td><td>'+fmt(x.min_stock)+'</td><td>'+som(x.cost_per_unit)+' / '+esc(x.unit)+'</td><td><button class="secondary smallbtn" data-action="ingredient-restock" data-id="'+x.id+'">Kirim +</button></td></tr>')));break}
 case 'products':{const [list]=await Promise.all([get('products','/api/products'),get('ingredients','/api/ingredients')]);body=head('Mahsulotlar va retseptlar',action('+ Yangi pishiriq','product-create'))+panel('Mahsulot katalogi','Bir dona uchun retsept va ishlab chiqarish tannarxi',table(['MAHSULOT','KOD','NARX','QOLDIQ','YAROQLILIK','RETSEPT'],list.map(x=>'<tr><td><strong>'+esc(x.name)+'</strong></td><td>'+esc(x.sku)+'</td><td>'+som(x.price)+'</td><td>'+fmt(x.stock)+' ta</td><td>'+x.shelf_life_days+' kun</td><td><button class="secondary smallbtn" data-action="recipe-show" data-id="'+x.id+'">Retsept ◈</button></td></tr>')));break}
 case 'batches':{const [list,prods]=await Promise.all([get('batches','/api/batches'),get('products','/api/products')]);const pm=Object.fromEntries(prods.map(x=>[x.id,x.name]));body=head('Ishlab chiqarish partiyalari',action('+ Partiya rejalash','batch-create'))+panel('Sex ish jarayoni','Xomashyo faqat tayyorlash tasdiqlanganda chiqim qilinadi',table(['PARTIYA','MAHSULOT','MIQDOR','TANNARX','YAROQLILIK','HOLAT / AMAL'],list.map(x=>'<tr><td><strong>'+esc(x.lot_code)+'</strong></td><td>'+esc(pm[x.product_id]||'—')+'</td><td>'+x.qty+' ta</td><td>'+som(x.cost_total)+'</td><td>'+dt(x.expiry_at)+'</td><td>'+badge(x.status)+' <button class="secondary smallbtn" data-action="label13-print" data-id="'+x.id+'">QR Etiketka</button> '+(x.status==='planned'?'<button class="primary smallbtn" data-action="batch-complete" data-id="'+x.id+'">Tayyorlandi ✓</button>':'')+'</td></tr>')));break}
 case 'customers':{const list=await get('customers','/api/customers');body=head('Mijozlar bazasi',action('+ Yangi mijoz','customer-create'))+panel('Mijozlar va savdo hamkorlari','Do‘kon, restoran va jismoniy mijozlar',table(['MIJOZ','TURI','TELEFON','MANZIL','QARZ TARIXI'],list.map(x=>'<tr><td><strong>'+esc(x.name)+'</strong></td><td>'+esc(x.customer_type)+'</td><td>'+esc(x.phone||'—')+'</td><td>'+esc(x.address||'—')+'</td><td><button class="secondary smallbtn" data-action="customer-debt-ledger" data-id="'+x.id+'">Qarz tarixi</button></td></tr>')));break}
 case 'orders':{const [list,prods,customers]=await Promise.all([get('orders','/api/orders'),get('products','/api/products'),get('customers','/api/customers')]);const pm=Object.fromEntries(prods.map(x=>[x.id,x.name])),cm=Object.fromEntries(customers.map(x=>[x.id,x.name]));body=head('Buyurtmalar reyestri',action('+ Yangi buyurtma','order-create'))+panel('Savdo buyurtmalari','To‘lov, nasiya, yetkazish va qaytarish holatlari',table(['MIJOZ','MAHSULOT','MIQDOR','SUMMA','STATUS','AMALLAR'],list.map(x=>'<tr><td><strong>'+esc(cm[x.customer_id]||'—')+'</strong></td><td>'+esc(pm[x.product_id]||'—')+'</td><td>'+x.qty+' ta</td><td>'+som(x.qty*x.unit_price)+'</td><td>'+badge(x.status)+'</td><td><button class="secondary smallbtn" data-action="order-ledger" data-id="'+x.id+'">Hisob</button> <button class="secondary smallbtn" data-action="receipt-print" data-id="'+x.id+'">Chek 🖨</button> <button class="secondary smallbtn" data-action="order-pay" data-id="'+x.id+'">To‘lov</button> '+(x.status==='delivered'?'<button class="secondary smallbtn" data-action="order-return" data-id="'+x.id+'">Qaytarish</button>':'')+(x.status==='delivered'&&['owner','manager'].includes(user.role)?'<button class="secondary smallbtn" data-action="order-refund" data-id="'+x.id+'">Pul qaytarish</button> <button class="secondary smallbtn" data-action="return-receipt-latest" data-id="'+x.id+'">Qaytarish cheki</button>':'')+(['owner','manager'].includes(user.role)&&['new','ready'].includes(x.status)?'<button class="secondary smallbtn" data-action="order-cancel" data-id="'+x.id+'">Bekor qilish</button>':'')+'</td></tr>')));break}
 case 'deliveries':{const [list,orders]=await Promise.all([get('deliveries','/api/deliveries'),get('orders','/api/orders')]);const om=Object.fromEntries(orders.map(x=>[x.id,x]));body=head('Yetkazib berish',action('+ Yetkazma yaratish','delivery-create'))+panel('Buyurtma yetkazmalari','Topshirish tasdiqlanganda tayyor mahsulot ombordan chiqadi',table(['BUYURTMA','HAYDOVCHI','MANZIL','HOLAT','AMAL'],list.map(x=>'<tr><td><strong>#'+esc(x.order_id.slice(0,8))+'</strong></td><td>'+esc(x.driver_name||'—')+'</td><td>'+esc(x.address)+'</td><td>'+badge(x.status)+'</td><td>'+(x.status==='planned'?'<button class="primary smallbtn" data-action="delivery-complete" data-id="'+x.id+'">Yetkazildi ✓</button>':'—')+'</td></tr>')));break}
 case 'finance':{const [d,orders]=await Promise.all([get('finance','/api/finance'),get('orders','/api/orders')]);body=head('Kassa, qarz va cheklar',action('58 / 80 mm qog‘oz','paper-width','secondary'))+'<div class="stat-grid">'+stat('Yetkazilgan savdolar',som(d.delivered_sales),'Brutto','▤')+stat('Qabul qilingan',som(d.received_on_delivered_orders),'Topshirilgan buyurtmalardan','▣')+stat('Qaytarishlar',som(d.returns),'Hisobdan chegirilgan','↶')+stat('Olinishi kerak',som(d.receivable),'Manfiy bo‘lsa avans/ortiqcha','◷')+stat('Qaytarilgan pul',som(d.refunds_total||0),'Mijozlarga qaytarilgan','↶')+'</div>'+panel('Kassa va to‘lovlar','Naqd / karta / o‘tkazma; barcha operatsiyalar buyurtmaga bog‘lanadi',table(['SUMMA','USUL','BUYURTMA','SANA','CHEK'],d.payments.map(x=>'<tr><td><strong>'+som(x.amount)+'</strong></td><td>'+esc(x.method)+'</td><td>#'+esc(x.order_id.slice(0,8))+'</td><td>'+dt(x.created_at)+'</td><td><button class="secondary smallbtn" data-action="payment-receipt" data-id="'+x.order_id+'|'+x.id+'">Chek</button></td></tr>')))+panel('Pul qaytarishlar','Qaytgan mahsulot uchun mijozga qaytarilgan haqiqiy pul',table(['SUMMA','USUL','BUYURTMA','SANA','CHEK'],(d.refunds||[]).map(x=>'<tr><td><strong>'+som(x.amount)+'</strong></td><td>'+esc(x.method)+'</td><td>#'+esc(x.order_id.slice(0,8))+'</td><td>'+dt(x.created_at)+'</td><td><button class="secondary smallbtn" data-action="refund-receipt" data-id="'+x.order_id+'|'+x.id+'">Chek</button></td></tr>')))+'<div class="role-message">'+esc(d.note)+' Avanslar faqat buyurtma topshirilgandan keyin savdo tushumiga kiritiladi.</div>';break}
 case 'expenses':{
  const month=qpLocalDate().slice(0,7);
  const [summary,rows]=await Promise.all([get('expenseSummary','/api/expenses/summary?month='+month),get('expenses','/api/expenses?month='+month)]);
  const cats={rent:'Ijara',utilities:'Elektr, gaz va suv',transport:'Transport',packaging:'Qadoqlash',maintenance:'Ta’mirlash',marketing:'Reklama',other:'Boshqa'};
  body=head('Xarajatlar jurnali',action('+ Xarajat kiritish','expense-create'))+
    '<div class="stat-grid">'+stat('Joriy oy xarajatlari',som(summary.expenses),'Maoshdan tashqari',ico('receipt'))+stat('Maosh to‘lovlari',som(summary.salary_payments),'Joriy oy uchun',ico('badge-dollar-sign'))+stat('Jami pul chiqimi',som(summary.cash_out),'Xarajat + maosh',ico('wallet'))+stat('Operatsiyalar',rows.length+' ta','Oxirgi 500 ta',ico('history'))+'</div>'+
    panel('Xarajatlar nazorati','Ijara, kommunal, qadoqlash, reklama va boshqa xarajatlar',table(['SANA','TUR','SUMMA','TO‘LOV','IZOH'],rows.map(x=>'<tr><td>'+esc(x.spent_on)+'</td><td><strong>'+esc(cats[x.category]||x.category)+'</strong></td><td>'+som(x.amount)+'</td><td>'+esc(x.method)+'</td><td>'+esc(x.note||'—')+'</td></tr>')))+
    '<div class="role-message">'+esc(summary.note)+'</div>';
  break;
 }
 case 'tasks':{
  const tasks=await get('tasks','/api/staff/tasks'); const staff=await get('staff','/api/staff').catch(()=>[]);
  const byId=Object.fromEntries(staff.map(x=>[x.id,x.full_name]));
  body=head('Xodimlar topshiriqlari',['owner','manager'].includes(user.role)?action('+ Topshiriq berish','task-create'):'')+
  '<div class="stat-grid">'+stat('Jami topshiriqlar',tasks.length,'Kiritilgan vazifalar',ico('list-checks'))+
  stat('Jarayonda',tasks.filter(x=>x.status==='open'||x.status==='in_progress').length,'Bajarilmoqda',ico('factory'))+
  stat('Yakunlangan',tasks.filter(x=>x.status==='done').length,'Bajarildi',ico('shield-check'))+'</div>'+
  panel('Vazifalar reyestri','Xodim, bajarish muddati, holat va harakatlar',table(['TOPSHIRIQ','XODIM','MUDDAT','HOLAT','AMALLAR'],tasks.map(x=>'<tr><td><strong>'+esc(x.title)+'</strong><small class="subtext">'+esc(x.note||'')+'</small></td><td>'+esc(byId[x.assignee_id]||'Menga berilgan')+'</td><td>'+esc(x.due_on||'—')+'</td><td>'+badge(x.status)+'</td><td>'+(x.status!=='done'?'<button class="secondary smallbtn" data-action="task-done" data-id="'+esc(x.id)+'">Bajarildi ✓</button>':'—')+'</td></tr>')));
  break;
 }
 case 'salaries':{
  const [r,staff]=await Promise.all([get('salaries','/api/staff/salaries'),get('staff','/api/staff')]);
  const names=Object.fromEntries(staff.map(x=>[x.id,x.full_name]));
  body=head('Maosh va to‘lovlar',user.role==='owner'?action('+ Maosh stavkasi','salary-setting'):'')+
  '<div class="stat-grid">'+stat('Xodimlar',staff.length,'Sex tarkibi',ico('users'))+
  stat('Oylik stavkalar',som(r.settings.reduce((t,x)=>t+x.monthly_amount,0)),'Rejadagi oylik',ico('badge-dollar-sign'))+
  stat('To‘langan jami',som(r.payments.reduce((t,x)=>t+x.amount,0)),'Barcha yozuvlar',ico('wallet'))+'</div>'+
  panel('Maosh stavkalari','Xodimlar va belgilangan oylik miqdorlar',table(['XODIM','OYLIK STAVKA','AMAL'],staff.filter(x=>x.role!=='owner').map(x=>'<tr><td><strong>'+esc(x.full_name)+'</strong></td><td>'+som(r.settings.find(y=>y.user_id===x.id)?.monthly_amount||0)+'</td><td><button class="secondary smallbtn" data-action="salary-pay" data-id="'+esc(x.id)+'">To‘lov yozish</button></td></tr>')))+
  panel('Maosh to‘lovlari tarixi',r.note,table(['XODIM','DAVR','MIQDOR','USUL','SANA'],r.payments.map(x=>'<tr><td>'+esc(names[x.user_id]||'—')+'</td><td>'+esc(x.period)+'</td><td><strong>'+som(x.amount)+'</strong></td><td>'+esc(x.method)+'</td><td>'+dt(x.created_at)+'</td></tr>')));
  break;
 }
 case 'cameras':{
 const list=await get('cameras','/api/cameras');
 body=head('Kameralar nazorati',action('+ Kamera qo‘shish','camera-create'))+
 panel('Kamera qurilmalari','Har xil brend uchun ro‘yxat; jonli tasvir uchun xavfsiz video-shlyuz va qurilma sozlamalari kerak',table(['KAMERA','BREND / MODEL','JOYLASHUV','PROTOKOL','ULANISH','AMAL'],list.map(x=>'<tr><td><strong>'+esc(x.name)+'</strong></td><td>'+esc(x.brand+' '+(x.model||''))+'</td><td>'+esc(x.location||'—')+'</td><td>'+esc(x.protocol.toUpperCase())+'</td><td>'+badge('Hali ulanmagan')+'</td><td><button class="secondary smallbtn" data-action="camera-remove" data-id="'+esc(x.id)+'">O‘chirish</button></td></tr>')))+
 '<div class="role-message">Xavfsizlik: kamera paroli va RTSP havolalarini bu bo‘limga kiritmang. Jonli video ko‘rsatish keyingi integratsiya bosqichidir.</div>';break
 }
 case 'staff':{const [list,att,ov]=await Promise.all([get('staff','/api/staff'),get('attendance','/api/attendance'),get('staffOverview','/api/staff/overview')]);const nm=Object.fromEntries(list.map(x=>[x.id,x.full_name]));body=head('Xodimlar 360°',action('+ Xodim qo‘shish','staff-create'))+'<div class="stat-grid">'+stat('Xodimlar',ov.total,'Jami hisoblar',ico('users'))+stat('Faol',ov.active,'Faol xodimlar',ico('shield-check'))+stat('Davomat',ov.present_days,'Shu oy kelgan kunlar',ico('history'))+stat('Ochiq vazifalar',ov.open_tasks,'Bajarilishi kerak',ico('list-checks'))+'</div>'+panel('Sex jamoasi','Lavozim, kirish holati va davomat nazorati',table(['XODIM','EMAIL','LAVOZIM','HOLAT','AMALLAR'],list.map(x=>'<tr><td><strong>'+esc(x.full_name)+'</strong></td><td>'+esc(x.email)+'</td><td>'+esc(x.role)+'</td><td>'+badge(x.active?'Faol':'Nofaol')+'</td><td><button class="secondary smallbtn" data-action="attendance-create" data-id="'+esc(x.id)+'">Davomat</button> '+(user.role==='owner'&&x.id!==user.id&&x.role!=='owner'?'<button class="secondary smallbtn" data-action="staff-toggle" data-id="'+esc(x.id)+'" data-active="'+(x.active?'1':'0')+'">'+(x.active?'Bloklash':'Faollashtirish')+'</button>':'')+'</td></tr>')))+panel('Davomat jurnali','So‘nggi 30 ta qayd',table(['XODIM','SANA','HOLAT'],att.slice(0,30).map(x=>'<tr><td>'+esc(nm[x.user_id]||'—')+'</td><td>'+esc(x.work_date)+'</td><td>'+esc(x.status)+'</td></tr>')));break}
 case 'quality':{const [list,batches]=await Promise.all([get('quality','/api/quality'),get('batches','/api/batches')]);const bm=Object.fromEntries(batches.map(x=>[x.id,x.lot_code]));body=head('Partiya sifat nazorati',action('+ Tekshiruv yozish','quality-create'))+panel('Sifat tekshiruvlari','Partiya bo‘yicha sifat qaydlari; rasmiy HACCP sertifikati emas',table(['PARTIYA','NATiJA','IZOH','SANA'],list.map(x=>'<tr><td>'+esc(bm[x.batch_id]||x.batch_id.slice(0,8))+'</td><td>'+badge(x.status)+'</td><td>'+esc(x.note||'—')+'</td><td>'+dt(x.created_at)+'</td></tr>')));break}
 case 'insights':{const d=await get('insights','/api/insights');body=panel('Smart ishlab chiqarish tahlili','Haqiqiy ma’lumotlarga asoslangan tushuntiriladigan qoidalar','<div class="panel-body">'+(d.alerts.length?d.alerts.map(x=>'<div class="insight"><strong>'+esc(x.title)+'</strong><p>'+esc(x.description)+'</p></div>').join(''):'<div class="placeholder">Hozircha xavfli holatlar topilmadi</div>')+'<div class="role-message">'+esc(d.note)+'</div></div>');break}
 case 'telegram':{body=panel('Telegram xabarnomalari','Tizimning Telegram bot orqali qisqa hisobot yuborish funksiyasi','<div class="panel-body"><div class="insight"><strong>Telegram xabarlari</strong><p>Bot tokeni va chat ID serverning maxfiy environment sozlamalarida bo‘lishi kerak. Xabar faqat "Yuborish" bosilganda jo‘natiladi.</p></div>'+action('📨 Hisobotni Telegramga yuborish','telegram-send')+'</div>');break}
 case 'audit':{const list=await get('audit','/api/audit');body=panel('Audit Center','Xodimlar bajargan amallar tarixi',table(['AMAL','XODIM ID','TAFSILOT','VAQT'],list.map(x=>'<tr><td><strong>'+esc(x.action)+'</strong></td><td>#'+esc(x.actor_id.slice(0,8))+'</td><td>'+esc(x.detail)+'</td><td>'+dt(x.created_at)+'</td></tr>')));break}
 case 'admin':{const list=await get('tenants','/api/admin/tenants');body=head('Super Admin 360°',action('+ Yangi sex yaratish','tenant-create'))+'<div class="stat-grid">'+stat('Jami sexlar',list.length,'Platformadagi tashkilotlar',ico('factory'))+stat('Faol sexlar',list.filter(x=>x.active).length,'Ishlayotgan hisoblar',ico('shield-check'))+stat('Nofaol sexlar',list.filter(x=>!x.active).length,'Faol bo‘lmagan hisoblar',ico('history'))+'</div>'+panel('Platformadagi sexlar','Har bir sex uchun mustaqil boshqaruv va ma’lumot izolyatsiyasi',table(['SEX','HOLAT','YARATILGAN'],list.map(x=>'<tr><td><strong>'+esc(x.name)+'</strong></td><td>'+badge(x.active?'Faol':'Nofaol')+'</td><td>'+dt(x.created_at)+'</td></tr>')));break}
}
 // Cash-out is not net profit: inventory cost and advances are accounted for separately.
 if(['dashboard','finance'].includes(section) && ['owner','manager','accountant'].includes(user.role)){
   try{const e=await api('/api/expenses/summary');
       body+='<div class="stat-grid cash-summary">'+
       stat('Oydagi xarajatlar',som(e.expenses),'Xodim maoshidan tashqari',ico('receipt'))+
       stat('Oydagi maosh to‘lovlari',som(e.salary_payments),'Haqiqatan to‘langan',ico('badge-dollar-sign'))+
       stat('Oydagi pul chiqimi',som(e.cash_out),'Xarajatlar va maoshlar',ico('wallet'))+'</div>';
   }catch(err){console.warn('Xarajatlar xulosasini yuklashda xato:',err.message)}
 }
 if(ticket!==qpViewRequest)return;$('view').innerHTML=body;enhanceTables()}


const forms={
 'dispatch13-create':{title:'Do‘konga tarqatish',url:'/api/v13/dispatches',fields:[['customer_id','Do‘kon / restoran','customers'],['product_id','Pishiriq','products'],['driver_id','Haydovchi (ixtiyoriy)','staff'],['qty','Miqdor (dona)','number'],['unit_price','Bir dona narxi','number'],['due_on','To‘lov muddati','date']]},
 'dispatch13-sold':{title:'Sotilgan dona',url:x=>'/api/v13/dispatches/'+x+'/events',fields:[['kind','Harakat turi','select',['sold']],['qty','Sotilgan dona','number'],['note','Izoh','text']]},
 'dispatch13-return':{title:'Qaytgan dona',url:x=>'/api/v13/dispatches/'+x+'/events',fields:[['kind','Harakat turi','select',['return']],['qty','Qaytgan dona','number'],['note','Izoh','text']]},
 'dispatch13-paid':{title:'Do‘kon qarzini to‘lash',url:x=>'/api/v13/dispatches/'+x+'/events',fields:[['kind','Harakat turi','select',['paid']],['amount','To‘lov (so‘m)','number'],['note','Izoh','text']]},
 'shift13-open':{title:'Smenani ochish',url:'/api/v13/shifts/open',fields:[['opening_cash','Boshlang‘ich naqd pul','number']]},
 'shift13-close':{title:'Smenani yopish',url:x=>'/api/v13/shifts/'+x+'/close',fields:[['actual_cash','Sanab olingan naqd pul','number'],['note','Izoh','text']]},
 'debt13-create':{title:'Qarz muddati',url:'/api/v13/debt-schedules',fields:[['order_id','Buyurtma','orders'],['due_on','To‘lov sanasi','date'],['amount','To‘lanadigan summa','number'],['note','Izoh','text']]},
 'waste13-create':{title:'Brak va chiqindi',url:'/api/v13/waste',fields:[['product_id','Mahsulot','products'],['qty','Chiqindi (dona)','number'],['reason','Sababi','text']]},
 'supplier13-create':{title:'Yetkazib beruvchi',url:'/api/v13/suppliers',fields:[['name','Korxona nomi','text'],['phone','Telefon','text']]},
 'supplier13-bill':{title:'Xomashyo bo‘yicha qarz',url:x=>'/api/v13/suppliers/'+x+'/transactions',fields:[['kind','Turi','select',['bill']],['amount','Qarz summasi','number'],['note','Izoh','text']]},
 'supplier13-pay':{title:'Yetkazib beruvchiga to‘lov',url:x=>'/api/v13/suppliers/'+x+'/transactions',fields:[['kind','Turi','select',['payment']],['amount','To‘langan summa','number'],['note','Izoh','text']]},
 'piece13-create':{title:'Ishbay maosh yozish',url:'/api/v13/piecework',fields:[['staff_id','Xodim','staff'],['product_id','Mahsulot','products'],['qty','Ishlab chiqargan dona','number'],['rate','1 dona ish haqi (so‘m)','number'],['work_date','Sana','date']]},

 'ingredient-create':{title:'Yangi xomashyo',url:'/api/ingredients',fields:[['name','Nomi','text'],['unit','O‘lchov birligi','select',['kg','g','l','ml','dona','qop','paket']],['cost_per_unit','Birlik tannarxi (so‘m)','number'],['min_stock','Minimal zaxira','number']]},
 'ingredient-restock':{title:'Xomashyo kirimi',url:x=>'/api/ingredients/'+x+'/restock',fields:[['amount','Kirim miqdori','number'],['cost_per_unit','Yangi birlik narxi (ixtiyoriy)','number']]},
 'product-create':{title:'Yangi pishiriq',url:'/api/products',fields:[['name','Pishiriq nomi','text'],['sku','Mahsulot kodi','text'],['price','Sotish narxi','number'],['shelf_life_days','Yaroqlilik (kun)','number']]},
 'recipe-add':{title:'Retseptga masalliq qo‘shish',url:x=>'/api/products/'+x+'/recipe',fields:[['ingredient_id','Masalliq','ingredients'],['qty_per_product','1 dona uchun miqdor','number']]},
 'batch-create':{title:'Ishlab chiqarishni rejalash',url:'/api/batches',fields:[['product_id','Mahsulot','products'],['qty','Dona','number'],['lot_code','Partiya kodi','text']]},
 'customer-create':{title:'Yangi mijoz',url:'/api/customers',fields:[['name','Ism yoki do‘kon','text'],['phone','Telefon','text'],['address','Manzil','text'],['customer_type','Turi','select',['person','shop','restaurant']]]},
 'order-create':{title:'Yangi buyurtma',url:'/api/orders',fields:[['customer_id','Mijoz','customers'],['product_id','Mahsulot','products'],['qty','Dona','number'],['unit_price','Sotish narxi (bo‘sh — katalog narxi)','number']]},
 'order-pay':{title:'Buyurtma to‘lovi',url:x=>'/api/orders/'+x+'/payments',fields:[['amount','To‘lov summasi','number'],['method','To‘lov usuli','select',['cash','card','transfer']]]},
 'delivery-create':{title:'Yetkazma yaratish',url:'/api/deliveries',fields:[['order_id','Buyurtma','orders'],['driver_name','Haydovchi','text'],['address','Yetkazish manzili','text']]},
 'order-refund':{title:'Mijozga pul qaytarish',url:x=>'/api/orders/'+x+'/refunds',fields:[['amount','Qaytariladigan pul (so‘m)','number'],['method','To‘lov usuli','select',['cash','card','transfer']],['reason','Qaytarish sababi','text']]},
 'order-return':{title:'Buyurtma qaytarishi',url:x=>'/api/orders/'+x+'/returns',fields:[['qty','Qaytgan dona','number'],['reason','Sabab','text']]},
 'expense-create':{title:'Xarajat yozish',url:'/api/expenses',fields:[['category','Xarajat turi','select',['rent','utilities','transport','packaging','maintenance','marketing','other']],['amount','Summa (so‘m)','number'],['method','To‘lov usuli','select',['cash','card','transfer']],['spent_on','Xarajat sanasi','date'],['note','Izoh','text']]},
 'task-create':{title:'Xodimga topshiriq',url:'/api/staff/tasks',fields:[['assignee_id','Xodim','staff'],['title','Topshiriq nomi','text'],['due_on','Bajarish sanasi','date'],['note','Izoh','text']]},
 'salary-setting':{title:'Xodim maosh stavkasi',url:'/api/staff/unused',fields:[['staff_id','Xodim','staff'],['monthly_amount','Oyiga so‘m','number']]},
 'salary-pay':{title:'Maosh to‘lovi',url:id=>'/api/staff/'+id+'/salary-payments',fields:[['period','Oy (YYYY-MM)','month'],['amount','To‘langan (so‘m)','number'],['method','To‘lov usuli','select',['cash','card','transfer']],['note','Izoh','text']]},
 'camera-create':{title:'Kamerani ro‘yxatga olish',url:'/api/cameras',fields:[['name','Kamera nomi','text'],['brand','Brend','select',['Hikvision','Dahua','IMOU','Ezviz','TP-Link','Uniview','Boshqa']],['model','Model','text'],['location','Joylashuv','text'],['protocol','Ulanish turi','select',['onvif','rtsp','vendor']]]},
 'staff-create':{title:'Yangi xodim',url:'/api/staff',fields:[['full_name','F.I.Sh.','text'],['email','Email','email'],['password','Parol (kamida 12 belgi)','password'],['role','Lavozim','select',['manager','baker','warehouse','cashier','courier','accountant']]]},
 'attendance-create':{title:'Davomat qaydi',url:'/api/attendance',fields:[['work_date','Sana','date'],['status','Holat','select',['present','absent','leave']]]},
 'quality-create':{title:'Partiya tekshiruvi',url:'/api/quality',fields:[['batch_id','Partiya','batches'],['status','Natija','select',['passed','rejected','needs_review']],['note','Izoh','text']]},
 'tenant-create':{title:'Yangi sex yaratish',url:'/api/admin/tenants',fields:[['name','Sex nomi','text'],['owner_name','Egasi F.I.Sh.','text'],['owner_email','Egasi email','email'],['owner_password','Egasi paroli (12+ belgi)','password']]}
};
async function openForm(type,id){let config=forms[type];if(!config)return;const options={};for(const f of config.fields){if(['ingredients','products','customers','orders','batches','staff'].includes(f[2])){try{options[f[2]]=await api('/api/'+f[2])}catch(e){toast(e.message,true);return}}} $('modalTitle').textContent=config.title;$('fields').innerHTML=config.fields.map(([key,label,type,values])=>{const optionset=options[type];let widget;if(type==='select'||optionset){let choices=type==='select'?values.map(v=>key==='category'?({value:v,label:({rent:'Ijara',utilities:'Elektr / gaz / suv',transport:'Transport',packaging:'Qadoqlash',maintenance:'Ta’mirlash',marketing:'Reklama',other:'Boshqa'}[v]||v)}):v):optionset.map(x=>({value:x.id,label:x.name||x.full_name||x.lot_code||('#'+x.id.slice(0,8))}));widget='<select name="'+key+'" required><option value="">Tanlang...</option>'+choices.map(x=>'<option value="'+esc(x.value||x)+'">'+esc(x.label||x)+'</option>').join('')+'</select>'}else{const req=['driver_id','due_on','phone','address','driver_name','note','due_on','cost_per_unit','unit_price','model','location'].includes(key)?'':'required';widget='<input name="'+key+'" type="'+type+'" '+req+(type==='number'?' min="0" step="any"':'')+(type==='date'?' value="'+qpLocalDate()+'"':'')+(type==='month'?' value="'+qpLocalDate().slice(0,7)+'"':'')+'>'}return '<label>'+esc(label)+widget+'</label>'}).join('');$('modal').hidden=false;$('entryForm').onsubmit=async ev=>{ev.preventDefault();const submit=ev.target.querySelector('[type=submit]');if(submit.disabled)return;submit.disabled=true;const fields=Object.fromEntries(new FormData(ev.target).entries());for(const [key,,type] of config.fields){if(fields[key]===''){delete fields[key];continue}if(type==='number')fields[key]=Number(fields[key])}if(type==='attendance'){fields.user_id=id}if(type==='attendance-create'){fields.user_id=id}const url=type==='salary-setting'?'/api/staff/'+fields.staff_id+'/salary':(typeof config.url==='function'?config.url(id):config.url);if(type==='salary-setting')delete fields.staff_id;try{if(type==='salary-setting')await api(url,{method:'PUT',body:JSON.stringify(fields)});else await send(url,fields);$('modal').hidden=true;toast('Muvaffaqiyatli saqlandi');await show(section)}catch(e){toast(e.message,true)}finally{submit.disabled=false}}}
// Internal account document only; fiscal receipts require an official fiscal integration.
async function printReceipt(url){
 const pop=window.open('','_blank','width=480,height=700');
 if(!pop){toast('Chek oynasiga brauzer ruxsat bering',true);return}
 try{
  const r=await api(url);const width=localStorage.getItem('qandolat-paper')==='80'?'80':'58';
  const rows=[['Buyurtma raqami',r.order.id.slice(0,8).toUpperCase()],['Mahsulot',r.product.name],['Miqdor',r.order.qty+' dona'],['Birlik narxi',som(r.order.unit_price)],['Jami',som(r.summary.total)],['To‘langan',som(r.summary.paid)],['Qaytarish',som(r.summary.returned)],['Pul qaytarildi',som(r.summary.refunded)],['Qolgan qarz',som(r.summary.remaining)]];
  if(r.payment_receipt){rows.push(['To‘lov cheki',som(r.payment_receipt.amount)],['To‘lov usuli',r.payment_receipt.method],['To‘lov vaqti',dt(r.payment_receipt.created_at)])}
  if(r.return_receipt){rows.push(['Qaytgan miqdor',r.return_receipt.qty+' dona'],['Qaytarish summasi',som(r.return_receipt.amount)],['Sabab',r.return_receipt.reason])}
  if(r.refund_receipt){rows.push(['Pul qaytarish cheki',som(r.refund_receipt.amount)],['Pul qaytarish usuli',r.refund_receipt.method],['Sabab',r.refund_receipt.reason])}
  const html='<!doctype html><html lang="uz"><meta charset="utf-8"><title>QANDOLAT PRO — chek</title><style>@page{size:'+width+'mm auto;margin:2mm}body{font:12px system-ui,Arial,sans-serif;color:#000;width:'+ (width==='80'?'72':'50') +'mm;margin:0 auto}h2{text-align:center;font-size:16px;margin:12px 0 4px}small,p{text-align:center;display:block}.line{display:flex;justify-content:space-between;gap:8px;padding:5px 0;border-bottom:1px dotted #888}.line span:last-child{text-align:right;font-weight:600}button{padding:10px;margin:10px}@media print{button{display:none}} </style><h2>QANDOLAT PRO</h2><p>'+esc(r.tenant)+'</p><p>ICHKI HISOB CHEKI — FISKAL EMAS</p><hr><div class="line"><span>Mijoz</span><span>'+esc(r.customer.name)+'</span></div>'+rows.map(([a,b])=>'<div class="line"><span>'+esc(a)+'</span><span>'+esc(b)+'</span></div>').join('')+'<small>Chop etilgan: '+esc(new Date().toLocaleString('uz-UZ'))+'</small><small>'+esc(r.message)+'</small><button onclick="window.print()">Chop etish</button></html>';
  pop.document.open();pop.document.write(html);pop.document.close();pop.focus();
 }catch(e){pop.close();toast(e.message,true)}
}
async function handleAction(action,id){if(action==='wd-month'){workdayMonth=$('workdayMonth').value||qpLocalDate().slice(0,7);return show('workday')}if(action==='wd-profile'||action==='wd-reason')return qpWorkdayForm(id,action==='wd-profile'?'profile':'reason');if(action==='wd-in'||action==='wd-out'){try{await send('/api/workday',{user_id:id,work_date:qpLocalDate(),action:action==='wd-in'?'in':'out'});toast('Davomat saqlandi');await show('workday')}catch(e){toast(e.message,true)}return}if(action.startsWith('nav:'))return show(action.slice(4));if(forms[action])return openForm(action,id);try{
if(action==='label13-print'){window.open('/api/v13/batches/'+encodeURIComponent(id)+'/label/print','_blank','width=600,height=600');return}
if(action==='dispatch13-ledger'){const d=await api('/api/v13/dispatches/'+encodeURIComponent(id)+'/ledger');alert('TARQATISH TARIXI\n'+d.events.map(x=>dt(x.created_at)+' / '+x.kind+' / '+x.qty+' dona / '+som(x.amount)).join('\n'));return}
if(action==='supplier13-history'){const d=await api('/api/v13/suppliers/'+encodeURIComponent(id)+'/transactions');alert('KORXONA TARIXI\n'+d.map(x=>dt(x.created_at)+' / '+x.kind+' / '+som(x.amount)).join('\n'));return}
if(action==='alerts13-send'){await send('/api/v13/telegram/send-alerts',{});toast('Telegramga yuborildi');return}
if(action==='paper-width'){const w=prompt('Chek qog‘ozi (58 yoki 80 mm)',localStorage.getItem('qandolat-paper')||'58');if(w==='58'||w==='80'){localStorage.setItem('qandolat-paper',w);toast(w+' mm chek formati tanlandi')}return}
if(action==='payment-receipt'){const parts=id.split('|');await printReceipt('/api/orders/'+encodeURIComponent(parts[0])+'/payments/'+encodeURIComponent(parts[1])+'/receipt');return}
if(action==='return-receipt-latest'){
 const r=await api('/api/orders/'+encodeURIComponent(id)+'/ledger');const x=r.returns.at(-1);
 if(!x){toast('Qaytarish qaydi mavjud emas',true);return}
 await printReceipt('/api/orders/'+encodeURIComponent(id)+'/returns/'+encodeURIComponent(x.id)+'/receipt');return
}
if(action==='refund-receipt'){
 const [orderId,refundId]=id.split('|');await printReceipt('/api/orders/'+encodeURIComponent(orderId)+'/refunds/'+encodeURIComponent(refundId)+'/receipt');return
}
if(action==='camera-remove'){if(!confirm('Kamerani ro‘yxatdan o‘chirasizmi?'))return;await api('/api/cameras/'+encodeURIComponent(id),{method:'DELETE'});toast('Kamera ro‘yxatdan o‘chirildi');await show('cameras');return}
if(action==='receipt-print'){await printReceipt('/api/orders/'+encodeURIComponent(id)+'/receipt');return}
if(action==='order-cancel'){
  const reason=prompt('Bekor qilish sababi (kamida 3 belgi):');
  if(reason===null)return;
  if(reason.trim().length<3){toast('Sababni to‘liq yozing',true);return}
  if(!confirm('Buyurtma bekor qilinsinmi? Bu amal audit tarixida saqlanadi.'))return;
  await send('/api/orders/'+encodeURIComponent(id)+'/cancel',{reason:reason.trim()});toast('Buyurtma bekor qilindi');await show('orders');return
}
if(action==='customer-debt-ledger'){
  const d=await api('/api/customers/'+encodeURIComponent(id)+'/debt-ledger');
  const t=d.totals;alert('QARZ DAFTARI · '+d.customer.name+'\nTopshirilgan savdo: '+som(t.sales)+'\nTo‘lov: '+som(t.paid)+'\nQaytarish: '+som(t.returns)+'\nQoldiq: '+som(t.remaining)+'\n\n'+d.orders.slice(0,20).map(x=>new Date(x.created_at).toLocaleDateString('uz-UZ')+' / '+x.status+' / '+som(x.remaining)).join('\n'));return
}
if(action==='task-done'){await api('/api/staff/tasks/'+id,{method:'PATCH',body:JSON.stringify({status:'done'})});toast('Vazifa yakunlandi');await show('tasks');return}
if(action==='staff-toggle'){const row=cache.staff?.find(x=>x.id===id);if(!row)return;const active=!row.active;if(!confirm(row.full_name+' — '+(active?'faollashtirilsinmi?':'bloklansinmi?')))return;await api('/api/staff/'+id+'/status',{method:'PATCH',body:JSON.stringify({active})});toast('Xodim holati yangilandi');await show('staff');return}

if(action==='recipe-show'){const r=await api('/api/products/'+id+'/recipe');const text=r.lines.map(x=>x.name+': '+fmt(x.qty_per_product)+' '+x.unit+' ('+som(x.cost)+')').join('\n')||'Hali retsept kiritilmagan';if(confirm('RETSEPT\n'+text+'\n\nTaxminiy masalliq tannarxi: '+som(r.unit_cost)+'\n\nYangi masalliq qo‘shilsinmi?'))return openForm('recipe-add',id);return}
if(action==='batch-complete'){if(!confirm('Ushbu partiyani tayyor deb belgilaysizmi? Retseptdagi masalliqlar ombordan chiqadi.'))return;await send('/api/batches/'+id+'/complete',{});toast('Partiya tayyorlandi')}
else if(action==='delivery-complete'){if(!confirm('Mahsulot mijozga topshirildimi? Ombor qoldig‘i kamayadi.'))return;await send('/api/deliveries/'+id+'/complete',{});toast('Yetkazma bajarildi')}
else if(action==='order-ledger'){
 const r=await api('/api/orders/'+id+'/ledger');
 alert('BUYURTMA TARIXI\nJami: '+som(r.summary.total)+'\nTo‘langan: '+som(r.summary.paid)+'\nQaytarish: '+som(r.summary.returned)+'\nQoldiq: '+som(r.summary.remaining)+'\n\nTO‘LOVLAR\n'+(r.payments.map(x=>dt(x.created_at)+' · '+som(x.amount)+' · '+x.method).join('\n')||'Yozuv yo‘q')+'\n\nQAYTARISHLAR\n'+(r.returns.map(x=>dt(x.created_at)+' · '+x.qty+' dona · '+som(x.amount)+' · '+x.reason).join('\n')||'Yozuv yo‘q')+'\n\nQAYTARILGAN PUL\n'+(r.refunds.map(x=>dt(x.created_at)+' · '+som(x.amount)+' · '+x.method).join('\n')||'Yozuv yo‘q'));
 return
 }
else if(action==='telegram-send'){await send('/api/telegram/send-summary',{});toast('Telegram hisoboti yuborildi')}
await show(section)
}catch(e){toast(e.message,true)}}
$('nav').addEventListener('click',e=>{const b=e.target.closest('[data-nav]');if(b)show(b.dataset.nav)});
$('view').addEventListener('click',e=>{const b=e.target.closest('[data-action]');if(b)handleAction(b.dataset.action,b.dataset.id)});
$('menuBtn').addEventListener('click',()=>{const open=$('sidebar').classList.toggle('visible');$('backdrop')?.classList.toggle('visible',open);$('menuBtn').setAttribute('aria-expanded',String(open))});$('backdrop')?.addEventListener('click',()=>{$('sidebar').classList.remove('visible');$('backdrop').classList.remove('visible');$('menuBtn').setAttribute('aria-expanded','false')});
$('closeModal').onclick=$('cancelModal').onclick=()=>$('modal').hidden=true;
$('modal').addEventListener('click',e=>{if(e.target===$('modal'))$('modal').hidden=true});
$('logout').onclick=async()=>{try{await api('/api/auth/logout',{method:'POST'})}catch(e){}location.reload()};
$('loginForm').addEventListener('submit',async e=>{e.preventDefault();$('loginError').textContent='';const values=Object.fromEntries(new FormData(e.target).entries());try{await send('/api/auth/login',values);await boot()}catch(err){$('loginError').textContent=err.message}});
async function boot(){try{user=await api('/api/auth/me');$('login').style.display='none';$('shell').hidden=false;$('tenantName').textContent=user.tenant_name;$('username').textContent=user.full_name;$('userrole').textContent=roleLabels[user.role]||user.role;$('avatar').textContent=user.full_name.split(' ').map(x=>x[0]).slice(0,2).join('').toUpperCase();$('today').textContent=new Date().toLocaleDateString('uz-UZ',{year:'numeric',month:'long',day:'numeric'});await show(roleHomes[user.role]||'dashboard')}catch(e){$('shell').hidden=true;$('login').style.display='grid'}}
function enhanceTables(){
 for(const wrap of $('view').querySelectorAll('.table-scroll')){
  const table=wrap.querySelector('table'),headers=Array.from(wrap.querySelectorAll('thead th')).map(th=>th.textContent.trim());
  const rows=Array.from(wrap.querySelectorAll('tbody tr')).filter(r=>!r.querySelector('.placeholder'));
  wrap.tabIndex=0;wrap.setAttribute('role','region');wrap.setAttribute('aria-label','Ma’lumotlar jadvali');
  if(!rows.length)continue;
  const canCards=headers.length>1&&rows.every(r=>r.cells.length===headers.length&&Array.from(r.cells).every(td=>td.colSpan===1&&td.rowSpan===1));
  if(canCards){
   table.setAttribute('role','table');table.querySelector('thead')?.setAttribute('role','rowgroup');table.querySelector('tbody')?.setAttribute('role','rowgroup');
   for(const r of table.rows){r.setAttribute('role','row');for(const cell of r.cells)cell.setAttribute('role',cell.tagName==='TH'?'columnheader':'cell')}
   for(const r of rows)Array.from(r.cells).forEach((cell,n)=>{cell.dataset.label=headers[n];cell.classList.add('qp-cell');if(cell.querySelector('button,a,input,select'))cell.classList.add('qp-cell-actions')});
   wrap.classList.add('qp-adaptive');
  }
  const tools=document.createElement('div');tools.className='table-tools';
  const input=document.createElement('input');input.type='search';input.placeholder='Jadvaldan qidirish…';input.setAttribute('aria-label','Jadvaldan qidirish');
  const count=document.createElement('span');count.className='table-count';count.setAttribute('aria-live','polite');
  const empty=document.createElement('div');empty.className='table-no-results placeholder';empty.textContent='Mos yozuv topilmadi';empty.hidden=true;wrap.after(empty);
  function filter(){const q=input.value.trim().toLocaleLowerCase('uz');let n=0;for(const r of rows){const ok=!q||r.textContent.toLocaleLowerCase('uz').includes(q);r.hidden=!ok;if(ok)n++}count.textContent=n+' / '+rows.length+' ta yozuv';empty.hidden=n!==0}
  input.addEventListener('input',filter);tools.append(input,count);
  if(canCards){const toggle=document.createElement('button');toggle.type='button';toggle.className='secondary table-mode';toggle.textContent='Jadval';toggle.setAttribute('aria-pressed','false');toggle.onclick=()=>{const active=wrap.classList.toggle('qp-force-table');toggle.textContent=active?'Kartochka':'Jadval';toggle.setAttribute('aria-pressed',String(active))};tools.append(toggle)}
  wrap.before(tools);filter();
 }
}
$('searchBtn').addEventListener('click',openPageSearch);
$('pageSearch').addEventListener('input',searchPages);
$('closeSearch').onclick=()=>$('searchDialog').close();
document.addEventListener('keydown',e=>{if(user&&(e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){e.preventDefault();openPageSearch()}});
$('mobileNav').addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;if(b.dataset.more){$('sidebar').classList.add('visible');$('backdrop').classList.add('visible');$('menuBtn').setAttribute('aria-expanded','true')}else if(b.dataset.nav)show(b.dataset.nav)});
function setCompactSidebar(on){document.documentElement.classList.toggle('qp-compact-sidebar',on);$('collapseSidebar').setAttribute('aria-pressed',String(on));$('collapseSidebar').setAttribute('aria-label',on?'Menyuni kengaytirish':'Menyuni yig‘ish');try{localStorage.setItem('qp-sidebar',on?'compact':'full')}catch(e){}}
let compact=false;try{compact=localStorage.getItem('qp-sidebar')==='compact'}catch(e){}setCompactSidebar(compact);
$('collapseSidebar').addEventListener('click',()=>setCompactSidebar(!document.documentElement.classList.contains('qp-compact-sidebar')));
function syncConnection(){const online=navigator.onLine;const el=$('networkState');el.classList.toggle('offline',!online);el.textContent=online?'Internet ulangan':'Internet uzilgan'}
window.addEventListener('online',syncConnection);window.addEventListener('offline',syncConnection);syncConnection();
const themeBtn=$('themeToggle');
const systemTheme=matchMedia('(prefers-color-scheme: dark)');let themeMode='auto';
function applyTheme(mode){themeMode=['auto','light','dark'].includes(mode)?mode:'auto';const dark=themeMode==='dark'||(themeMode==='auto'&&systemTheme.matches);document.documentElement.dataset.theme=dark?'dark':'light';if(themeBtn){themeBtn.textContent={auto:'Avto',light:'Yorug‘',dark:'Tungi'}[themeMode];themeBtn.setAttribute('aria-label','Rang rejimi: '+themeBtn.textContent)}}
try{themeMode=localStorage.getItem('qp-theme')||'auto'}catch(e){}applyTheme(themeMode);
systemTheme.addEventListener?.('change',()=>{if(themeMode==='auto')applyTheme('auto')});
themeBtn?.addEventListener('click',()=>{const modes=['auto','light','dark'];applyTheme(modes[(modes.indexOf(themeMode)+1)%3]);try{localStorage.setItem('qp-theme',themeMode)}catch(e){}});
if('serviceWorker' in navigator){navigator.serviceWorker.register('/sw.js').catch(()=>{})}
let installPrompt=null;window.addEventListener('beforeinstallprompt',e=>{e.preventDefault();installPrompt=e;$('installApp').hidden=false});$('installApp').addEventListener('click',async()=>{if(!installPrompt)return;await installPrompt.prompt();installPrompt=null;$('installApp').hidden=true});window.addEventListener('appinstalled',()=>{$('installApp').hidden=true});

boot();
