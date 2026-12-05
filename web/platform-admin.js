/* MEZON Super Admin settings (only /platform/). No external dependencies. */
'use strict';
const PA={data:null,tab:'profile',secret:null,logo:null};
const PA_TABS=[['profile','Profil'],['security','Xavfsizlik'],['brand','Platforma'],['plans','Tariflar'],['notifications','Bildirishnomalar'],['audit','Audit'],['backup','Zaxira nusxa'],['monitor','Monitoring']];
const field=(name,label,value='',type='text',attrs='')=>'<div class="form-group"><label>'+esc(label)+'</label><input class="input" name="'+name+'" type="'+type+'" value="'+esc(value)+'" '+attrs+'></div>';
const chk=(key,label,v)=>'<label class="pa-check"><input type="checkbox" name="'+key+'" '+(v?'checked':'')+'>'+esc(label)+'</label>';
const form=(id,fields,button='Saqlash')=>'<form id="pa-'+id+'" class="pa-form">'+fields+'<button type="submit" class="btn">'+ico('save',16)+' '+esc(button)+'</button></form>';
const panel=(title,body,subtitle='')=>'<section class="panel panelpad pa-panel"><h3>'+title+'</h3>'+(subtitle?'<p class="subtitle">'+subtitle+'</p>':'')+body+'</section>';
const note=t=>'<div class="alert mt">'+ico('alert',16)+' '+t+'</div>';
const sessionTime=t=>t?new Date(t*1000).toLocaleString('uz-UZ'):'—';
function platformSettingsPage(){
 const d=PA.data;let body='';
 if(!d){body=panel('Sozlamalar yuklanmoqda','<button class="btn secondary" data-a="pa-refresh">Yangilash</button>');}
 else {
 const p=d.profile,b=d.brand,n=d.notifications;
 switch(PA.tab){
 case 'profile':
  body=panel('Shaxsiy profil',form('profile',field('username','Login',p.username,'text','minlength="4" maxlength="60" required')+field('full_name','Ism va familiya',p.full_name,'text','required')+field('current_password','Tasdiqlash uchun joriy parol','','password','autocomplete="current-password" required')),'Login va ismni o‘zgartirishda joriy parol talab qilinadi.');break;
 case 'security':
  body='<div class="grid-half">'+panel('Parolni almashtirish',form('password',field('old_password','Eski parol','','password','required')+field('new_password','Yangi parol (12+ belgi)','','password','minlength="12" required')+(d.totp_enabled?field('totp','2FA kodi','','text','inputmode="numeric" pattern="[0-9]{6}" required'):''),'Parolni yangilash'),'Yangilanishdan keyin barcha sessiyalardan chiqiladi.')+
   panel('Ikki bosqichli himoya',d.totp_enabled?'<p>'+badge('2FA faol')+'</p>'+form('disable-2fa',field('current_password','Joriy parol','','password','required')+field('code','Authenticator kodi','','text','inputmode="numeric" pattern="[0-9]{6}" required'),'2FA’ni o‘chirish'):
   PA.secret?'<p>Authenticator dasturiga quyidagi maxfiy kalitni kiriting:</p><code class="pa-secret">'+esc(PA.secret)+'</code><p class="subtitle">Ushbu kalitni boshqalarga yubormang.</p>'+form('confirm-2fa',field('code','6 raqamli kod','','text','inputmode="numeric" pattern="[0-9]{6}" required'),'Faollashtirish'):
   '<p>Google Authenticator yoki boshqa TOTP ilovasi bilan ishlaydi.</p><button class="btn secondary" data-a="pa-start-2fa">2FA ni sozlash</button>')+'</div>'+
   panel('Faol qurilmalar',(d.sessions||[]).map(s=>'<div class="pa-row"><span>'+(s.current?'Joriy qurilma':'Boshqa qurilma')+'<small>Oxirgi kirish: '+sessionTime(s.last_seen)+'</small></span>'+badge(s.current?'Siz':'Faol','blue')+'</div>').join('')+'<button class="btn secondary mt" data-a="pa-revoke">Boshqa qurilmalardan chiqish</button>');break;
 case 'brand':
  body=panel('Platforma brendi',form('brand',field('brand_name','Platforma nomi',b.brand_name,'text','required')+field('tagline','Shior',b.tagline)+field('support_phone','Telefon',b.support_phone,'tel')+field('support_email','Email',b.support_email,'email')+'<div class="form-group"><label>Logo PNG/JPG/WEBP, 180 KB gacha</label><img class="pa-logo" id="pa-logo-preview" alt="Logo" src="'+esc(PA.logo===null?(b.logo||'/icon.svg'):(PA.logo||'/icon.svg'))+'"><input id="pa-logo-file" type="file" accept="image/png,image/jpeg,image/webp"><button type="button" class="btn sm secondary" data-a="pa-clear-logo">Logoni o‘chirish</button></div>'),'Super Admin platforma nomi va brend sozlamalari.');break;
 case 'plans':
  body='<div class="grid-half">'+(d.plans||[]).map(p=>panel(esc(p.name),form('plan-'+p.name,field('price','Narx (so‘m)',p.price,'number','min="0" required')+field('days','Muddat (kun)',p.days,'number','min="1" required')+field('max_users','Xodim limiti',p.max_users,'number','min="1" required')+field('max_branches','Filial limiti',p.max_branches,'number','min="1" required')))).join('')+'</div>'+note('Tarif katalogi ishlaydi. Avtomatik to‘lovlar va limitni majburiy qo‘llash hali ulanmagan.');break;
 case 'notifications':
  body=panel('Telegram bildirishnomalari',form('notifications',chk('telegram_enabled','Telegram xabarlarini yoqish',n.telegram_enabled)+field('telegram_chat_id','Telegram Chat ID',n.telegram_chat_id)+chk('notify_new_store','Yangi do‘kon xabari',n.notify_new_store)+chk('notify_service_errors','Server xatosi xabari',n.notify_service_errors))+'<p class="subtitle">Bot tokeni: '+(d.telegram_token_configured?'Render’da mavjud':'Render Environment’da kiritilmagan')+'</p><button class="btn secondary" data-a="pa-telegram-test">Test xabar yuborish</button>','Telegram bot tokenini Railway server muhitida sozlang. Mavjud texnik o‘zgaruvchi nomini almashtirmang.')+note('Real hodisalar bo‘yicha avtomatik Telegram jo‘natish hali integratsiya qilinmagan.');break;
 case 'audit':
  body=panel('Audit tarixi','<div class="pa-table-scroll"><table class="pa-table"><thead><tr><th>Sana</th><th>Kim</th><th>Amal</th><th>Tafsilot</th></tr></thead><tbody>'+(d.audit||[]).map(a=>'<tr><td>'+esc(dt(a.created_at))+'</td><td>'+esc(a.username)+'</td><td>'+esc(a.action)+'</td><td><code>'+esc((a.details||'').slice(0,180))+'</code></td></tr>').join('')+'</tbody></table></div>');break;
 case 'backup':
  body=panel('To‘liq zaxira nusxa','<p>Joriy bazani izchil SQLite backup sifatida yuklab olish mumkin. Faylda parol xeshlari va mijoz ma’lumotlari mavjud — faqat ishonchli joyda saqlang.</p><button class="btn" data-a="pa-backup">'+ico('download',16)+' SQLite nusxani yuklash</button>'+note('Render Free diski vaqtinchalik. Avtomatik zaxira jadvali va backupdan tiklash hali mavjud emas.'));break;
 case 'monitor':
  body=panel('Server monitoringi','<div class="pa-monitor">'+Object.entries({'Ish vaqti (soniya)':d.monitor.uptime_seconds,'Baza (KB)':Math.round(d.monitor.database_bytes/1024),'Disk bo‘sh (MB)':Math.round(d.monitor.disk_available_bytes/1024/1024),'Do‘konlar':d.monitor.counts.stores,'Foydalanuvchilar':d.monitor.counts.users,'Savdolar':d.monitor.counts.sales,'Mahsulotlar':d.monitor.counts.products,'Audit yozuvlari':d.monitor.counts.audit}).map(([k,v])=>'<div class="pa-stat"><small>'+esc(k)+'</small><strong>'+esc(v)+'</strong></div>').join('')+'</div><p class="subtitle">'+esc(d.monitor.mode)+' · '+esc(d.monitor.server_time)+'</p><p>'+esc(d.monitor.storage_warning||'Doimiy saqlash tekshirilmagan')+'</p><p>Baza yaxlitligi: '+esc(d.monitor.integrity_check||'noma’lum')+' | Tashqi backup: '+(d.monitor.automatic_offsite_backup?'mavjud':'ulanmagan')+'</p><button class="btn secondary" data-a="pa-refresh">Yangilash</button>');break;
 }
 }
 return head('Super Admin sozlamalari','Profil, xavfsizlik, platforma, tarif, audit va monitoring')+'<nav class="pa-tabs">'+PA_TABS.map(([k,v])=>'<button class="pa-tab '+(PA.tab===k?'active':'')+'" data-a="pa-tab" data-v="'+k+'">'+v+'</button>').join('')+'</nav>'+body;
}
async function platformSettingsLoad(){try{PA.data=await request('/platform-admin/settings',{storeId:null});render()}catch(e){toast(e.message,true);render()}}
async function platformSettingsAction(el){
 try{
 const a=el.dataset.a;
 if(a==='pa-tab'){PA.tab=el.dataset.v;PA.secret=null;render();return}
 if(a==='pa-refresh'){await platformSettingsLoad();return}
 if(a==='pa-clear-logo'){PA.logo='';const img=document.getElementById('pa-logo-preview');if(img)img.src='/icon.svg';return}
 if(a==='pa-revoke'){if(!confirm('Boshqa qurilmalarni chiqarasizmi?'))return;await request('/platform-admin/sessions/revoke-others',{method:'POST',storeId:null});toast('Boshqa qurilmalar chiqarildi');await platformSettingsLoad();return}
 if(a==='pa-start-2fa'){const r=await request('/platform-admin/2fa/start',{method:'POST',storeId:null});PA.secret=r.secret;render();return}
 if(a==='pa-telegram-test'){await request('/platform-admin/notifications/test',{method:'POST',storeId:null});toast('Xabar yuborildi');return}
 if(a==='pa-backup'){
   if(!confirm('Backup ichida maxfiy ma’lumotlar bo‘lishi mumkin. Yuklab olasizmi?'))return;
   const resp=await fetch('/api/platform-admin/backup',{credentials:'same-origin',cache:'no-store'});
   if(!resp.ok){let err='Backup xatosi';try{err=(await resp.json()).detail||err}catch{}throw Error(err)}
   const url=URL.createObjectURL(await resp.blob()),link=document.createElement('a');
   link.href=url;link.download='MEZON-backup-'+new Date().toISOString().slice(0,10)+'.sqlite3';link.click();
   setTimeout(()=>URL.revokeObjectURL(url),8000);toast('Backup yuklandi');await platformSettingsLoad();return;
 }
 }catch(e){toast(e.message||'Xatolik',true)}
}
async function platformSettingsSubmit(formEl){
 const name=formEl.id;
 const x=Object.fromEntries(new FormData(formEl).entries());
 try{
 if(name==='pa-profile'){
   const r=await request('/platform-admin/profile',{method:'PUT',body:x,storeId:null});
   session.user.username=r.user.username;session.user.full_name=r.user.full_name;rememberUser(session.user);
 }else if(name==='pa-brand'){
   x.logo=PA.logo===null?PA.data.brand.logo:PA.logo;
   await request('/platform-admin/brand',{method:'PUT',body:x,storeId:null});PA.logo=null;
 }else if(name.startsWith('pa-plan-')){
   const plan=name.slice('pa-plan-'.length);
   const body=Object.fromEntries(Object.entries(x).map(([k,v])=>[k,Number(v)]));
   await request('/platform-admin/plans/'+encodeURIComponent(plan),{method:'PUT',body,storeId:null});
 }else if(name==='pa-notifications'){
   ['telegram_enabled','notify_new_store','notify_service_errors'].forEach(k=>x[k]=!!formEl.elements[k]?.checked);
   await request('/platform-admin/notifications',{method:'PUT',body:x,storeId:null});
 }else if(name==='pa-password'){
   if(x.new_password.length<12)throw Error('Kamida 12 belgili parol tanlang');
   await request('/account/password',{method:'POST',body:x,storeId:null});
   logout('Parol o‘zgardi, qayta kiring');return;
 }else if(name==='pa-confirm-2fa'){
   await request('/platform-admin/2fa/confirm',{method:'POST',body:x,storeId:null});PA.secret=null;
 }else if(name==='pa-disable-2fa'){
   if(!confirm('2FA himoyasini o‘chirasizmi?'))return;
   await request('/platform-admin/2fa/disable',{method:'POST',body:x,storeId:null});
 }else return;
 toast('Sozlamalar saqlandi');await platformSettingsLoad();
 }catch(e){toast(e.message||'Xatolik',true)}
}
async function platformSettingsLogoChange(file){
 if(!file)return;
 if(!['image/png','image/jpeg','image/webp'].includes(file.type)||file.size>180000){toast('PNG/JPG/WEBP 180KB gacha',true);return}
 const r=new FileReader();r.onload=()=>{PA.logo=r.result;const img=document.getElementById('pa-logo-preview');if(img)img.src=r.result};r.readAsDataURL(file);
}
window.platformSettingsPage=platformSettingsPage;
window.platformSettingsLoad=platformSettingsLoad;
window.platformSettingsAction=platformSettingsAction;
window.platformSettingsSubmit=platformSettingsSubmit;
window.platformSettingsLogoChange=platformSettingsLogoChange;
window.platformAdmin=PA;

/* MEZON Super Admin: Telegram Bot so‘rovlar — access enforced server side. */
const BR={data:null,status:"all",q:"",page:1,selected:null,loading:false,error:"",view:"requests",users:null,usersPage:1,usersQuery:"",usersLoading:false,usersError:""};
const BR_STATUSES={all:"Barchasi",new:"Yangi",contacted:"Aloqada",demo:"Demo belgilandi",won:"Mijoz bo‘ldi",closed:"Yopildi"};
const botCrmNav=()=>'<div class="br-mode-tabs" role="group" aria-label="Telegram bot boshqaruvi">'+
 '<button class="btn '+(BR.view==='requests'?'':'secondary')+'" data-a="br-mode-requests">📋 Demo so‘rovlar</button>'+
 '<button class="btn '+(BR.view==='users'?'':'secondary')+'" data-a="br-mode-users">👥 Bot foydalanuvchilari</button></div>';
function botUsersPage(){
 const d=BR.users||{items:[],stats:{unique_users:0,total_starts:0,phones:0},limit:20};
 const stats=d.stats||{};
 const cards='<div class="br-stats">'+[
  ['Botdan foydalanganlar',stats.unique_users||0],
  ['/start bosishlar',stats.total_starts||0],
  ['Raqam ulashganlar',stats.phones||0]
 ].map(([k,v])=>'<div class="panel panelpad br-stat"><small>'+esc(k)+'</small><strong>'+esc(v)+'</strong></div>').join('')+'</div>';
 const rows=(d.items||[]).map(x=>{
   const username=x.username?'@'+x.username:'Ko‘rsatilmagan';
   const name=[x.first_name,x.last_name].filter(Boolean).join(' ')||'Ism ko‘rsatilmagan';
   const phone=x.phone?'<a href="tel:'+esc(String(x.phone).replace(/[^+\d]/g,''))+'">'+esc(x.phone)+'</a>':'Ulashilmagan';
   return '<tr><td><code>'+esc(x.telegram_user_id)+'</code></td><td><strong>'+esc(name)+'</strong><small>'+esc(username)+'</small></td>'+
   '<td>'+phone+'</td><td>'+esc(x.start_count||0)+'</td><td>'+esc(dt(x.first_started_at||''))+'</td><td>'+esc(dt(x.last_started_at||''))+'</td></tr>';
 }).join('');
 return head('Bot so‘rovlar','Telegram botdagi faoliyat va mijoz arizalari — faqat Super Admin uchun')+
 botCrmNav()+cards+
 '<p class="br-note">Telegram ID, ism va @username /start bosilganda saqlanadi. Telefon faqat foydalanuvchi o‘zi ulashganda yoziladi. Hisoblagich faqat kuzatish yoqilganidan keyingi voqealarni hisoblaydi.</p>'+
 '<form id="br-users-search" class="br-search br-search-users"><input class="input" name="q" value="'+esc(BR.usersQuery)+'" placeholder="Telegram ID, ism, @username yoki telefon"><button class="btn" type="submit">Qidirish</button><button class="btn secondary" type="button" data-a="br-users-refresh">Yangilash</button></form>'+
 (BR.usersError?'<div class="alert">'+esc(BR.usersError)+'</div>':'')+
 '<div class="panel panelpad"><div class="pa-table-scroll"><table class="pa-table"><thead><tr><th>Telegram ID</th><th>Ism / Username</th><th>Telefon (ixtiyoriy)</th><th>/start soni</th><th>Birinchi /start</th><th>Oxirgi /start</th></tr></thead><tbody>'+
 (BR.usersLoading?'<tr><td colspan="6">Yuklanmoqda...</td></tr>':rows||'<tr><td colspan="6">Hozircha foydalanuvchi qayd etilmagan.</td></tr>')+
 '</tbody></table></div><div class="br-pagination"><button class="btn secondary sm" data-a="br-users-prev" '+(BR.usersPage<=1?'disabled':'')+'>← Oldingi</button><span>'+BR.usersPage+'-sahifa</span><button class="btn secondary sm" data-a="br-users-next" '+((d.items||[]).length<(d.limit||20)?'disabled':'')+'>Keyingi →</button></div></div>';
}
async function botUsersLoad(){
 BR.usersLoading=true;BR.usersError='';
 if(state.view==='bot-requests'||(state.view==='platform'&&SA6.tab==='bot'))render();
 try{
  const qs=new URLSearchParams({q:BR.usersQuery,page:String(BR.usersPage)});
  BR.users=await request('/platform-admin/bot-users?'+qs,{storeId:null});
 }catch(e){BR.usersError=e.message||'Foydalanuvchilar ro‘yxatini olishda xatolik';BR.users=null}
 finally{BR.usersLoading=false;if(state.view==='bot-requests'||(state.view==='platform'&&SA6.tab==='bot'))render()}
}
async function botUsersSearch(form){
 BR.usersQuery=String(new FormData(form).get('q')||'').trim().slice(0,100);
 BR.usersPage=1;
 await botUsersLoad();
}
function botRequestsPage(){
 if(BR.view==='users')return botUsersPage();
 const d=BR.data||{items:[],stats:{},total:0,page:1,limit:20};
 const total=d.total||0,stats=d.stats||{};
 const cards='<div class="br-stats">'+[
  ['Jami so‘rovlar',total],['Yangi',stats.new||0],['Aloqada',stats.contacted||0],['Demo',stats.demo||0],['Mijoz bo‘ldi',stats.won||0]
 ].map(([label,n])=>'<div class="panel panelpad br-stat"><small>'+esc(label)+'</small><strong>'+esc(n)+'</strong></div>').join('')+'</div>';
 const rows=(d.items||[]).map(x=>'<tr><td><strong>#'+esc(x.id)+'</strong><small>'+esc(dt(x.created_at))+'</small></td><td><strong>'+esc(x.full_name)+'</strong><small>'+esc(x.shop_name)+'</small></td><td>'+esc(x.shop_type)+'</td><td><a href="tel:'+esc(String(x.phone).replace(/[^+\d]/g,''))+'">'+esc(x.phone)+'</a></td><td><span class="br-status br-'+esc(x.status)+'">'+esc(BR_STATUSES[x.status]||x.status)+'</span></td><td><button class="btn sm secondary" data-a="br-view" data-v="'+esc(x.id)+'">Batafsil</button></td></tr>').join('');
 const pagination='<div class="br-pagination"><button class="btn secondary sm" data-a="br-prev" '+(BR.page<=1?'disabled':'')+'>← Oldingi</button><span>Sahifa '+BR.page+'</span><button class="btn secondary sm" data-a="br-next" '+((d.items||[]).length<20?'disabled':'')+'>Keyingi →</button></div>';
 const filters='<div class="br-toolbar"><form id="br-search" class="br-search"><input class="input" name="q" value="'+esc(BR.q)+'" placeholder="Ism, do‘kon yoki telefon qidirish"><button class="btn" type="submit">Qidirish</button></form><select id="br-status" class="input" aria-label="Ariza holati">'+Object.entries(BR_STATUSES).map(([v,label])=>'<option value="'+v+'" '+(v===BR.status?'selected':'')+'>'+esc(label)+'</option>').join('')+'</select><button class="btn secondary" data-a="br-refresh">Yangilash</button></div>';
 const selected=BR.selected?'<section class="panel panelpad br-detail"><h3>Ariza #'+esc(BR.selected.id)+'</h3><div class="br-fields">'+[
  ['Ism-familiya',BR.selected.full_name],['Do‘kon',BR.selected.shop_name],['Yo‘nalish',BR.selected.shop_type],['Telefon',BR.selected.phone],['Manzil',BR.selected.location||'Ko‘rsatilmagan'],['Kelgan sana',dt(BR.selected.created_at)]
 ].map(([label,value])=>'<div><small>'+esc(label)+'</small><strong>'+esc(value)+'</strong></div>').join('')+'</div><label for="br-change-status">Ariza holati</label><div class="br-actions"><select id="br-change-status" class="input">'+Object.entries(BR_STATUSES).filter(([v])=>v!=='all').map(([v,label])=>'<option value="'+v+'" '+(v===BR.selected.status?'selected':'')+'>'+esc(label)+'</option>').join('')+'</select><button class="btn" data-a="br-save" data-v="'+esc(BR.selected.id)+'">Holatni saqlash</button><button class="btn secondary" data-a="br-close">Yopish</button></div></section>':'';
 return head('Bot so‘rovlar','Telegram botdan kelgan demo arizalar — faqat Super Admin uchun')+
 botCrmNav()+cards+filters+(BR.error?'<div class="alert mt">'+esc(BR.error)+'</div>':'')+
 '<section class="panel panelpad"><div class="pa-table-scroll"><table class="pa-table"><thead><tr><th>Raqam / vaqt</th><th>Mijoz / do‘kon</th><th>Yo‘nalish</th><th>Telefon</th><th>Holat</th><th>Amal</th></tr></thead><tbody>'+ (BR.loading?'<tr><td colspan="6">Yuklanmoqda...</td></tr>':rows||'<tr><td colspan="6">Hozircha so‘rov yo‘q</td></tr>')+'</tbody></table></div>'+pagination+'</section>'+selected;
}
async function botRequestsLoad(){
 if(BR.view==='users')return botUsersLoad();
 BR.loading=true;BR.error='';if(state.view==='bot-requests'||(state.view==='platform'&&SA6.tab==='bot'))render();
 try{
  const qs=new URLSearchParams({status:BR.status,q:BR.q,page:String(BR.page)});
  BR.data=await request('/platform-admin/bot-requests?'+qs,{storeId:null});
  if(BR.selected)BR.selected=(BR.data.items||[]).find(x=>String(x.id)===String(BR.selected.id))||null;
 }catch(e){BR.error=e.message||'Bot so‘rovlariga ulanib bo‘lmadi';BR.data=null}
 finally{BR.loading=false;if(state.view==='bot-requests'||(state.view==='platform'&&SA6.tab==='bot'))render()}
}
async function botRequestsAction(el){
 const a=el.dataset.a;
 if(a==='br-mode-users'){BR.view='users';return botUsersLoad()}
 if(a==='br-mode-requests'){BR.view='requests';return botRequestsLoad()}
 if(a==='br-users-refresh')return botUsersLoad();
 if(a==='br-users-prev'||a==='br-users-next'){BR.usersPage=Math.max(1,BR.usersPage+(a==='br-users-next'?1:-1));return botUsersLoad()}
 if(a==='br-refresh')return botRequestsLoad();
 if(a==='br-view'){BR.selected=(BR.data?.items||[]).find(x=>String(x.id)===el.dataset.v)||null;render();return}
 if(a==='br-close'){BR.selected=null;render();return}
 if(a==='br-prev'||a==='br-next'){BR.page=Math.max(1,BR.page+(a==='br-next'?1:-1));BR.selected=null;return botRequestsLoad()}
 if(a==='br-save'&&BR.selected){
  const status=document.getElementById('br-change-status')?.value;
  if(!BR_STATUSES[status]||status==='all')return;
  try{
   await request('/platform-admin/bot-requests/'+encodeURIComponent(BR.selected.id)+'/status',{method:'PATCH',body:{status},storeId:null});
   toast('Ariza holati saqlandi');await botRequestsLoad();
  }catch(e){toast(e.message||'Xatolik',true)}
 }
}
async function botRequestsSearch(form){
 BR.q=String(new FormData(form).get('q')||'').trim().slice(0,100);
 BR.page=1;BR.selected=null;await botRequestsLoad();
}
window.botRequestsPage=botRequestsPage;
window.botRequestsLoad=botRequestsLoad;
window.botRequestsAction=botRequestsAction;
window.botRequestsSearch=botRequestsSearch;
window.botUsersSearch=botUsersSearch;
window.botUsersLoad=botUsersLoad;
window.botRequestsFilter=async value=>{BR.status=BR_STATUSES[value]?value:'all';BR.page=1;BR.selected=null;await botRequestsLoad()};

