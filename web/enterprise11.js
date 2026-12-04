/* MEZON Enterprise 11.0 — staging panels. Requests are role-filtered by the API. */
'use strict';
const E11={view:'advisor',owner:null,detail:null,admin:null,adminStore:'',error:'',loading:false};
const E11_NAMES={ai_advisor:'AI Business Advisor',multi_branch:'Filiallar markazi',cashflow:'Smart Cash Flow',auto_reorder:'Auto Reorder',risk_monitor:'Risk Monitor',disaster_recovery:'Disaster Recovery'};
const e11Esc=v=>esc(v??'');
const e11Amount=v=>new Intl.NumberFormat('uz-UZ',{maximumFractionDigits:0}).format(Number(v)||0)+' so‘m';
const E11_PAGES=[['advisor','AI Advisor','brain'],['branches','Filiallar','store'],['cashflow','Cash Flow','wallet'],['reorder','Auto Reorder','cube'],['risk','Risk Monitor','shield']];
function enterprise11OwnerPage(){
 const d=E11.owner||{},enabled=d.enabled||{},v=E11.view,details=E11.detail;
 const nav=E11_PAGES.map(([key,name])=>'<button class="e11-tab '+(v===key?'is-active':'')+'" data-a="e11-tab" data-v="'+key+'">'+name+'</button>').join('');
 const stats=[['Savdo aylanmasi',e11Amount(d.turnover)],['Qabul qilingan',e11Amount(d.received)],['Qolgan qarz (taxminiy)',e11Amount(d.open_credit_estimate)],['Omborda kam',d.low_stock??0]].map(([k,n])=>'<div class="e11-stat"><small>'+e11Esc(k)+'</small><strong>'+e11Esc(n)+'</strong></div>').join('');
 let main='';
 const key={advisor:'ai_advisor',branches:'multi_branch',cashflow:'cashflow',reorder:'auto_reorder',risk:'risk_monitor'}[v];
 if(!enabled[key])main='<div class="e11-alert">Bu imkoniyat sizning do‘koningiz uchun hali yoqilmagan. Super Admin orqali faollashtiriladi.</div>';
 else if(!details)main='<div class="e11-alert">Bo‘lim ma’lumotlarini ko‘rish uchun “Yangilash”ni bosing.</div>';
 else if(v==='advisor')main='<div class="e11-callout">Qoidaviy tahlil: AI modeli ulanmagan. Tavsiyalar mavjud ma’lumotlarni avtomatik tekshiradi.</div>'+(details.items||[]).map(x=>'<article class="e11-insight"><strong>'+e11Esc(x.title)+'</strong><p>'+e11Esc(x.detail)+'</p><small>'+e11Esc(x.action)+'</small></article>').join('');
 else if(v==='cashflow')main='<div class="e11-stats"><div class="e11-stat"><small>Jami qayd etilgan kirim</small><strong>'+e11Amount(details.recorded_inflow)+'</strong></div><div class="e11-stat"><small>Xarajatlar</small><strong>'+e11Amount(details.recorded_expenses)+'</strong></div><div class="e11-stat"><small>Farq</small><strong>'+e11Amount(details.recorded_net)+'</strong></div></div><div class="e11-alert">'+e11Esc(details.note)+'</div>';
 else if(v==='branches')main='<div class="e11-callout">Filial reyestri. Filiallar kesimida alohida POS, kassa va ombor hali ulanmagan.</div>'+(details.items||[]).map(x=>'<div class="e11-row"><b>'+e11Esc(x.name)+'</b><small>'+e11Esc(x.address||'Manzil ko‘rsatilmagan')+'</small></div>').join('')+'<form id="e11-branch" class="e11-inline"><input class="input" name="name" placeholder="Yangi filial nomi" required minlength="2" maxlength="90"><input class="input" name="address" placeholder="Manzil (ixtiyoriy)" maxlength="160"><button class="btn" type="submit">Filial qo‘shish</button></form>';
 else if(v==='reorder')main='<div class="e11-callout">Faqat xarid loyihasi yaratiladi. Yetkazib beruvchiga avtomatik buyurtma yuborilmaydi.</div>'+(details.items||[]).map(x=>'<div class="e11-row"><div><b>'+e11Esc(x.name)+'</b><small>Qoldiq: '+e11Esc(x.stock)+' '+e11Esc(x.unit)+' · Minimal: '+e11Esc(x.min_stock)+'</small></div><button class="btn secondary sm" data-a="e11-propose" data-id="'+e11Esc(x.id)+'" data-qty="'+e11Esc(x.suggested_quantity)+'">Xarid loyihasi +'+e11Esc(x.suggested_quantity)+'</button></div>').join('')+(details.proposals?.length?'<h4>Xarid loyihalari</h4>'+details.proposals.map(x=>'<p class="e11-small">#'+e11Esc(x.id.slice(0,8))+' · '+e11Esc(x.quantity)+' · '+e11Esc(x.status)+'</p>').join(''):'');
 else if(v==='risk')main='<div class="e11-alert">'+e11Esc(details.notice)+'</div><div class="e11-stats"><div class="e11-stat"><small>Qaytarishlar</small><strong>'+e11Esc(details.return_count)+'</strong></div><div class="e11-stat"><small>Manfiy ombor harakati</small><strong>'+e11Esc(details.negative_stock_movements)+'</strong></div></div>'+(details.findings||[]).map(x=>'<div class="e11-row"><b>Kassa tafovuti</b><span>'+e11Amount(x.variance)+'</span></div>').join('');
 return head('Enterprise 11.0','MEZON Smart Business OS — do‘kon egasi uchun boshqaruv')+
 '<div class="e11-panel"><div class="e11-head"><div><h3>Biznes ko‘rsatkichlari</h3><small>Ma’lumotlar faqat o‘z do‘koningizga tegishli</small></div><button class="btn secondary" data-a="e11-refresh">Yangilash</button></div>'+
 (E11.error?'<div class="e11-alert">'+e11Esc(E11.error)+'</div>':'')+'<div class="e11-stats">'+stats+'</div><div class="e11-tabs">'+nav+'</div><section class="e11-body">'+(E11.loading?'Yuklanmoqda...':main)+'</section></div>';
}
async function enterprise11Load(){
 if(!['owner','manager'].includes(menuRole()))return;
 E11.error='';E11.loading=true;
 if(state.view==='enterprise11')render();
 try{
  E11.owner=await request('/enterprise11/overview');
  await enterprise11Detail(false);
 }catch(e){E11.error=e.message||'Ma’lumotlarni olishda xatolik';E11.detail=null}
 finally{E11.loading=false;if(state.view==='enterprise11')render()}
}
async function enterprise11Detail(repaint=true){
 const path={advisor:'advisor',branches:'branches',cashflow:'cashflow',reorder:'reorder',risk:'risk'}[E11.view];
 const key={advisor:'ai_advisor',branches:'multi_branch',cashflow:'cashflow',reorder:'auto_reorder',risk:'risk_monitor'}[E11.view];
 if(!E11.owner?.enabled?.[key])E11.detail=null;
 else E11.detail=await request('/enterprise11/'+path);
 if(repaint&&state.view==='enterprise11')render();
}
function enterprise11AdminPage(){
 const data=E11.admin||{},stores=SA6.data?.stores||state.data?.platform||[];
 const opts=stores.map(s=>'<option value="'+e11Esc(s.id)+'" '+(E11.adminStore===s.id?'selected':'')+'>'+e11Esc(s.name)+'</option>').join('');
 const active=(data.items||[]).filter(x=>x.store_id===E11.adminStore);
 const all=Object.keys(E11_NAMES);
 return '<section class="e11-panel"><div class="e11-head"><div><h3>Enterprise 11.0 — Module Control Center</h3><small>Modullar do‘konlar uchun sukut bo‘yicha o‘chirilgan; faqat Super Admin yoqadi.</small></div><button class="btn secondary" data-a="e11-admin-refresh">Yangilash</button></div>'+
 (E11.error?'<div class="e11-alert">'+e11Esc(E11.error)+'</div>':'')+
 '<div class="e11-adminbar"><label>Do‘konni tanlang<select id="e11-admin-store" class="input"><option value="">Do‘kon tanlang</option>'+opts+'</select></label><button class="btn secondary" data-a="e11-recovery">Recovery Status</button></div>'+
 (E11.detail?.database?'<div class="e11-callout">Baza: '+e11Esc(E11.detail.database)+' · Backup: '+e11Esc(E11.detail.backup_status)+' · Tiklash testi: '+e11Esc(E11.detail.last_restore_test)+' · Avtomatik restore mavjud emas</div>':'')+
 (E11.adminStore?'<div class="e11-flaggrid">'+all.map(k=>{
   const item=active.find(x=>x.flag===k),enabled=!!item?.enabled;
   return '<div class="e11-flag"><div><strong>'+e11Esc(E11_NAMES[k])+'</strong><small>'+(enabled?'Faol':'O‘chirilgan')+'</small></div><button class="btn sm '+(enabled?'secondary':'')+'" data-a="e11-toggle" data-flag="'+e11Esc(k)+'" data-v="'+(enabled?'false':'true')+'">'+(enabled?'O‘chirish':'Yoqish')+'</button></div>';
 }).join('')+'</div>':'<div class="e11-alert">Modullarni boshqarish uchun do‘konni tanlang.</div>')+
 '</section>';
}
async function enterprise11AdminLoad(){
 if(menuRole()!=='superadmin')return;
 E11.error='';
 try{E11.admin=await request('/enterprise11/flags',{storeId:null})}
 catch(e){E11.error=e.message}
 if(state.view==='platform'&&SA6.tab==='enterprise11')render();
}
async function enterprise11Action(el){
 const a=el.dataset.a;
 try{
  if(a==='e11-refresh')return await enterprise11Load();
  if(a==='e11-tab'){E11.view=el.dataset.v;E11.detail=null;await enterprise11Detail();return}
  if(a==='e11-admin-refresh')return await enterprise11AdminLoad();
  if(a==='e11-toggle'){
   if(!E11.adminStore)return toast('Do‘konni tanlang',true);
   const enabled=el.dataset.v==='true';
   if(!confirm('Ushbu do‘kon uchun '+E11_NAMES[el.dataset.flag]+' modulini '+(enabled?'yoqasizmi?':'o‘chirasizmi?')))return;
   await request('/enterprise11/flags/'+encodeURIComponent(E11.adminStore)+'/'+encodeURIComponent(el.dataset.flag),{method:'PUT',body:{enabled},storeId:null});
   toast('Modul holati yangilandi');await enterprise11AdminLoad();return;
  }
  if(a==='e11-recovery'){E11.detail=await request('/enterprise11/recovery',{storeId:null});render();return}
  if(a==='e11-propose'){
   const q=Number(el.dataset.qty);
   if(!Number.isFinite(q)||q<=0)return;
   if(!confirm('Xarid loyihasi yaratilsinmi? Hech kimga avtomatik yuborilmaydi.'))return;
   await request('/enterprise11/reorder/proposals',{method:'POST',body:{product_id:el.dataset.id,quantity:q}});
   toast('Xarid loyihasi saqlandi');await enterprise11Detail();return;
  }
 }catch(e){toast(e.message||'Amal bajarilmadi',true)}
}
async function enterprise11Submit(form){
 if(form.id==='e11-branch'){
  const data=new FormData(form);
  await request('/enterprise11/branches',{method:'POST',body:{name:String(data.get('name')||'').trim(),address:String(data.get('address')||'').trim()}});
  toast('Filial reyestrga qo‘shildi');await enterprise11Detail();
 }
}
window.enterprise11OwnerPage=enterprise11OwnerPage;
window.enterprise11Load=enterprise11Load;
window.enterprise11AdminPage=enterprise11AdminPage;
window.enterprise11AdminLoad=enterprise11AdminLoad;
window.enterprise11Action=enterprise11Action;
window.enterprise11Submit=enterprise11Submit;
window.enterprise11StoreChange=x=>{E11.adminStore=x;E11.detail=null;render()};
