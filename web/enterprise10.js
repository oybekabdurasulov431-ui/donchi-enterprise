/* MEZON Enterprise 10.0 Super Admin CRM — staging only. No secret in browser. */
'use strict';
const E10={data:null,selected:null,error:'',loading:false,status:'all',query:'',page:1,timeline:[],health:null,duplicates:null,followups:null,marketing:null};
const E10_LABEL={all:'Barchasi',new:'Yangi',contacted:'Bog‘lanildi',demo:'Demo belgilandi',won:'Mijoz bo‘ldi',closed:'Yopilgan'};
const E10_SOURCES={telegram:'Telegram',instagram:'Instagram',landing:'Landing',referral:'Tavsiya',other:'Boshqa'};
const e10Esc=v=>esc(v??'');
const e10Date=v=>v?dt(v):'Belgilanmagan';
const e10Contact=p=>String(p||'').replace(/[^+\d]/g,'');
function enterprise10Page(){
 const d=E10.data||{items:[],stats:{},alerts:{new:0,followup_overdue:0},operators:[],funnel:{},total:0};
 const stats=d.funnel||{},alert=d.alerts||{};
 const metrics=[['Jami arizalar',d.total||0],['Yangi',stats.new||0],['Bog‘lanildi',stats.contacted||0],['Demo',stats.demo||0],['Mijoz bo‘lgan',stats.won||0],['Follow-up muddati o‘tgan',alert.followup_overdue||0]];
 let html='<section class="e10-top"><div><h3>MEZON Enterprise 10.0 · Smart Lead Center</h3><p>Telegram bot → operator → demo → yangi mijoz. Mijoz ma’lumotlari faqat Super Admin’ga ko‘rinadi.</p></div><div class="e10-actions"><button class="btn secondary" data-a="e10-refresh">Yangilash</button><button class="btn secondary" data-a="e10-health">System Health</button><button class="btn secondary" data-a="e10-followups">Follow-up</button><button class="btn secondary" data-a="e10-marketing">Marketing</button><button class="btn secondary" data-a="e10-export">CSV eksport</button><button class="btn secondary" data-a="e10-print">PDF / Chop etish</button></div></section>';
 html+='<div class="e10-stats">'+metrics.map(([name,count])=>'<div class="e10-kpi"><small>'+e10Esc(name)+'</small><strong>'+e10Esc(count)+'</strong></div>').join('')+'</div>';
 html+='<div class="e10-toolbar"><form id="e10-search"><input class="input" name="q" placeholder="Ism, do‘kon yoki telefon..." value="'+e10Esc(E10.query)+'"><button class="btn">Qidirish</button></form><select class="input" id="e10-filter">'+Object.entries(E10_LABEL).map(([k,v])=>'<option value="'+k+'" '+(k===E10.status?'selected':'')+'>'+v+'</option>').join('')+'</select></div>';
 if(E10.error)html+='<div class="alert">'+e10Esc(E10.error)+'</div>';
 if(E10.followups)html+='<div class="e10-message">Follow-up rejalari: '+e10Esc(E10.followups.items?.length||0)+' ta. Yaqin sanalar: '+(E10.followups.items||[]).slice(0,4).map(x=>'#'+e10Esc(x.lead_id)+' · '+e10Esc(x.followup_at)).join(' • ')+'</div>';
 if(E10.marketing)html+='<div class="e10-message">Marketing manbalari (faqat teglar): '+(E10.marketing.tagged_sources||[]).map(x=>e10Esc(E10_SOURCES[x.source]||x.source)+' '+e10Esc(x.count)).join(' · ')+'</div>';
 if(E10.health)html+='<div class="e10-message">PostgreSQL: '+e10Esc(E10.health.database||'noma’lum')+' · Telegram bot: '+(E10.health.bot?.connected?'Ulangan':'Tekshirish kerak')+' · Muhit: staging</div>';
 html+='<div class="e10-layout"><section class="e10-list"><h4>Bot so‘rovlar</h4>'+
 (E10.loading?'<p>Ma’lumot yuklanmoqda...</p>':(d.items||[]).map(x=>{
  const crm=x.crm||{};
  return '<button class="e10-lead '+(E10.selected?.id===x.id?'is-selected':'')+'" data-a="e10-view" data-v="'+e10Esc(x.id)+'"><span><b>'+e10Esc(x.full_name)+'</b><small>'+e10Esc(x.shop_name)+' · '+e10Esc(e10Date(x.created_at))+'</small><small>'+e10Esc(x.phone)+' · '+e10Esc(crm.operator_name||'Operator belgilanmagan')+'</small></span><span class="e10-tag">'+e10Esc(E10_LABEL[x.status]||x.status)+'</span></button>';
 }).join('')||'<div class="e10-empty">Hozircha arizalar yo‘q.</div>')+
 '<div class="e10-pages"><button class="btn sm secondary" data-a="e10-prev" '+(E10.page<=1?'disabled':'')+'>Oldingi</button><span>'+E10.page+'-sahifa</span><button class="btn sm secondary" data-a="e10-next" '+((d.items||[]).length<20?'disabled':'')+'>Keyingi</button></div></section>';
 if(E10.selected){
  const x=E10.selected,crm=x.crm||{};
  html+='<section class="e10-detail"><h4>Ariza #'+e10Esc(x.id)+' · '+e10Esc(x.full_name)+'</h4>'+
   '<p>🏬 '+e10Esc(x.shop_name)+' · '+e10Esc(x.shop_type)+'</p><p>📍 '+e10Esc(x.location||'Manzil kiritilmagan')+'</p>'+
   '<p>📱 <a href="tel:'+e10Esc(e10Contact(x.phone))+'">'+e10Esc(x.phone)+'</a></p>'+
   '<div class="e10-row"><label>Holat<select id="e10-status" class="input">'+Object.entries(E10_LABEL).filter(([k])=>k!=='all').map(([k,v])=>'<option value="'+k+'" '+(x.status===k?'selected':'')+'>'+v+'</option>').join('')+'</select></label><button class="btn" data-a="e10-status-save">Holatni saqlash</button></div>'+
   '<form id="e10-meta"><label>Mas’ul operator<select class="input" name="operator_id"><option value="">Biriktirilmagan</option>'+
   (d.operators||[]).filter(o=>o.active).map(o=>'<option value="'+e10Esc(o.id)+'" '+(crm.assigned_operator===o.id?'selected':'')+'>'+e10Esc(o.name)+'</option>').join('')+'</select></label>'+
   '<label>Keyingi aloqa vaqti<input class="input" type="datetime-local" name="followup" value="'+(crm.followup_at?e10Esc(crm.followup_at.slice(0,16)):'')+'"></label>'+
   '<label>Marketing manbasi<select class="input" name="source">'+Object.entries(E10_SOURCES).map(([k,v])=>'<option value="'+k+'" '+(crm.source===k?'selected':'')+'>'+v+'</option>').join('')+'</select></label>'+
   '<label>Operator izohi<textarea name="note" class="input" maxlength="1200" rows="3">'+e10Esc(crm.note||'')+'</textarea></label>'+
   '<button class="btn" type="submit">CRM ma’lumotlarini saqlash</button></form>'+
   '<form id="e10-note"><label>Telegram Conversation Center — ichki operator qaydi (mijozga yuborilmaydi)<textarea class="input" name="text" rows="2" maxlength="1500" placeholder="Muloqot natijasini yozing..."></textarea></label><button class="btn secondary" type="submit">Qaydni saqlash</button></form>'+
   '<div class="e10-actions"><button class="btn secondary" data-a="e10-duplicates">Takroriy mijozni tekshirish</button><button class="btn secondary" data-a="e10-prefill">Do‘kon yaratish formasini to‘ldirish</button><button class="btn secondary" data-a="e10-timeline">Audit tarixi</button></div>'+
   (E10.duplicates?'<p>Bir xil telefon bilan topilgan so‘rovlar: '+e10Esc(E10.duplicates.count||0)+(E10.duplicates.has_more?' (yana bo‘lishi mumkin)':'')+'</p>':'')+
   (E10.timeline.length?'<div class="e10-events">'+E10.timeline.map(e=>'<p><b>'+e10Esc(e.event_type)+'</b> · '+e10Esc(e.user_name)+' · '+e10Esc(dt(e.created_at))+'</p>').join('')+'</div>':'')+'</section>';
 }else html+='<section class="e10-detail e10-empty">Arizani tanlang: operator biriktirish, follow-up va tarixni boshqarish mumkin.</section>';
 html+='</div><div class="e10-operator"><h4>Operatorlar</h4><form id="e10-operator"><input name="name" class="input" minlength="2" maxlength="90" required placeholder="Operator ism-familiyasi"><button class="btn secondary" type="submit">Operator qo‘shish</button></form></div>';
 return html;
}
async function enterprise10Load(){
 if(menuRole()!=='superadmin')return;
 E10.loading=true;E10.error='';
 if(state.view==='platform'&&SA6.tab==='enterprise10')render();
 try{
  const qs=new URLSearchParams({status:E10.status,q:E10.query,page:String(E10.page)});
  E10.data=await request('/enterprise10/overview?'+qs,{storeId:null});
  if(E10.selected)E10.selected=(E10.data.items||[]).find(x=>String(x.id)===String(E10.selected.id))||null;
 }catch(err){E10.error=err.message||'CRM serveriga ulanib bo‘lmadi';E10.data=null}
 finally{E10.loading=false;if(state.view==='platform'&&SA6.tab==='enterprise10')render()}
}
async function enterprise10Action(el){
 const a=el.dataset.a;
 if(a==='e10-refresh')return enterprise10Load();
 if(a==='e10-view'){E10.selected=(E10.data?.items||[]).find(x=>String(x.id)===el.dataset.v)||null;E10.timeline=[];E10.duplicates=null;render();return}
 if(a==='e10-prev'||a==='e10-next'){E10.page=Math.max(1,E10.page+(a==='e10-next'?1:-1));E10.selected=null;return enterprise10Load()}
 if(a==='e10-followups'){E10.followups=await request('/enterprise10/followups',{storeId:null});render();return}
 if(a==='e10-marketing'){E10.marketing=await request('/enterprise10/marketing',{storeId:null});render();return}
 if(a==='e10-health'){try{E10.health=await request('/enterprise10/health',{storeId:null});render()}catch(e){toast(e.message,true)}return}
 if(a==='e10-status-save'&&E10.selected){const status=document.querySelector('#e10-status')?.value;if(!E10_LABEL[status]||status==='all')return;await request('/enterprise10/leads/'+E10.selected.id+'/status',{method:'POST',body:{status},storeId:null});toast('Holat saqlandi');return enterprise10Load()}
 if(a==='e10-timeline'&&E10.selected){const d=await request('/enterprise10/leads/'+E10.selected.id+'/timeline',{storeId:null});E10.timeline=d.items||[];render();return}
 if(a==='e10-duplicates'&&E10.selected){E10.duplicates=await request('/enterprise10/duplicates?'+new URLSearchParams({phone:E10.selected.phone}),{storeId:null});render();return}
 if(a==='e10-prefill'&&E10.selected){
   if(!confirm('Yangi do‘kon formasini arizadagi ma’lumotlar bilan to‘ldirasizmi? Hisob faqat yakuniy tasdiqdan keyin yaratiladi.'))return;
   const lead=E10.selected;
   openModal('new-store');
   const form=document.getElementById('modal-form');
   if(form){
     if(form.elements.name)form.elements.name.value=lead.shop_name||'';
     if(form.elements.owner_name)form.elements.owner_name.value=lead.full_name||'';
     toast('Do‘kon ma’lumotlari to‘ldirildi. Login, parol va tarifni tekshiring.');
   }
   return;
 }
 if(a==='e10-print'){window.print();return}
 if(a==='e10-export'){
  const resp=await fetch('/api/enterprise10/export.csv',{credentials:'same-origin',headers:session?.token?{'Authorization':'Bearer '+session.token}:{}});
  if(!resp.ok)throw new Error('Hisobotni olishda xatolik');
  const url=URL.createObjectURL(await resp.blob()),link=document.createElement('a');
  link.href=url;link.download='MEZON-Bot-Sorovlar.csv';link.click();setTimeout(()=>URL.revokeObjectURL(url),5000);return;
 }
}
async function enterprise10Submit(form){
 if(form.id==='e10-search'){E10.query=String(new FormData(form).get('q')||'').slice(0,100);E10.page=1;E10.selected=null;return enterprise10Load()}
 if(form.id==='e10-operator'){
  const name=String(new FormData(form).get('name')||'').trim();
  if(name.length<2)return;
  await request('/enterprise10/operators',{method:'POST',body:{name},storeId:null});toast('Operator qo‘shildi');return enterprise10Load();
 }
 if(form.id==='e10-note'&&E10.selected){
  const text=String(new FormData(form).get('text')||'').trim();if(!text)return;
  await request('/enterprise10/leads/'+E10.selected.id+'/notes',{method:'POST',body:{text},storeId:null});
  const d=await request('/enterprise10/leads/'+E10.selected.id+'/timeline',{storeId:null});E10.timeline=d.items||[];toast('Ichki qayd saqlandi');render();return;
 }
 if(form.id==='e10-meta'&&E10.selected){
  const data=new FormData(form),local=data.get('followup');
  let due=null;
  if(local){const date=new Date(String(local));if(!Number.isFinite(date.getTime()))throw Error('Sana noto‘g‘ri');due=date.toISOString()}
  const body={operator_id:String(data.get('operator_id')||'')||null,followup_at:due,note:String(data.get('note')||''),source:String(data.get('source')||'telegram')};
  await request('/enterprise10/leads/'+E10.selected.id+'/meta',{method:'PUT',body,storeId:null});
  toast('CRM ma’lumotlari saqlandi');return enterprise10Load();
 }
}
window.enterprise10Page=enterprise10Page;
window.enterprise10Load=enterprise10Load;
window.enterprise10Action=enterprise10Action;
window.enterprise10Submit=enterprise10Submit;
window.enterprise10Filter=async x=>{E10.status=E10_LABEL[x]?x:'all';E10.page=1;E10.selected=null;await enterprise10Load()};
