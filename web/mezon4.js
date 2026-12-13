/* MEZON 4.0 — extension UI, no external dependencies. */
const mezon4={audit:[],auditTotal:0,ai:null,backup:null,product:null,attendance:null};
async function loadMezon4(){
  if(!navigator.onLine){mezon4.ai=null;return}
  const jobs=[request('/v10/ai/summary').then(v=>mezon4.ai=v)];
  if(can('owner','manager')){jobs.push(request('/v10/audit?limit=80').then(v=>{mezon4.audit=v.items||[];mezon4.auditTotal=v.total||0}));jobs.push(request('/v10/attendance').then(v=>mezon4.attendance=v));}
  if(can('owner'))jobs.push(request('/v10/backup/health').then(v=>mezon4.backup=v));
  await Promise.all(jobs);
}
function mezon4Page(){
  const a=mezon4.ai?.answers||{},b=mezon4.backup;
  const low=a.stock_alerts||{},big=a.largest_debt||{};
  return head('MEZON 4.0 — Nazorat markazi','Savdo, mijozlar, audit va bazadagi ma’lumotlar asosida real ko‘rsatkichlar',
    btn('refresh','Yangilash','mezon4-refresh','secondary'))+
  '<div class="stats-grid">'+
    stat('Bugungi savdo',som(a.today?.amount||0),'Amaldagi sotuvlar','chart')+
    stat('Jami nasiya',som(a.customer_debt?.amount||0),'Mijozlar qarzi','wallet')+
    stat('Kam qolgan mahsulotlar',low.count||0,(low.examples||[]).slice(0,2).join(', ')||'Ombor nazorati','cube')+
    stat('Eng katta qarz',som(big.amount||0),esc(big.name||'Qarz yo‘q'),'users')+
  '</div>'+
  '<div class="panel mt"><div class="panel-head"><div><h3>Mahsulot 360°</h3><p>Mahsulotni tanlab filial qoldiqlari va savdolarini ko‘ring</p></div></div>'+
  '<div class="panel-body"><select class="input" id="mezon4-product">'+opts((state.data?.products||[]).map(p=>[p.id,p.name]),mezon4.product?.product?.id||'')+'</select>'+
  '<button class="btn secondary" style="margin-top:8px" data-a="mezon4-product">Mahsulot kartasini ochish</button>'+
  (mezon4.product?'<div class="mt"><h4>'+esc(mezon4.product.product.name)+'</h4><p>Ombor: '+fmt(mezon4.product.product.stock)+' '+esc(mezon4.product.product.unit)+'</p>'+
    table(['FILIAL','QOLDIQ'],mezon4.product.branches.map(x=>'<tr><td>'+esc(x.name)+'</td><td>'+fmt(x.qty)+'</td></tr>'))+
    '<p>So‘nggi savdo yozuvlari: '+mezon4.product.sales.length+'</p></div>':'')+
  '</div></div>'+
  '<div class="panel mt"><div class="panel-head"><div><h3>Xodimlar davomati</h3><p>Kelish-ketish, sana va xodim holati</p></div></div><div class="panel-body"><p class="subtitle">Davomatni faqat boshliq Xodimlar bo‘limida belgilaydi.</p></div>'+table(['XODIM','LAVOZIM','KELDI','KETDI','HOLAT'],(mezon4.attendance?.items||[]).map(x=>'<tr><td>'+esc(x.full_name)+'</td><td>'+esc(x.role)+'</td><td>'+(x.started_at?dt(x.started_at):'—')+'</td><td>'+(x.ended_at?dt(x.ended_at):'—')+'</td><td>'+esc(x.status==='working'?'Ishda':x.status==='completed'?'Ketgan':'Kelmagan')+'</td></tr>'))+'</div>'+ 
  '<div class="panel mt"><div class="panel-head"><div><h3>Audit Center</h3><p>Har bir moliyaviy o‘zgarish iz bilan qayd etiladi</p></div>'+
  '<span>'+mezon4.auditTotal+' ta yozuv</span></div>'+
  table(['SANA','XODIM','AMAL','TAFSILOT'],mezon4.audit.map(x=>'<tr><td>'+dt(x.created_at)+'</td><td>'+esc(x.username||'Tizim')+'</td><td>'+esc(x.action)+'</td><td><small>'+esc(x.details||'')+'</small></td></tr>'))+'</div>'+
  (can('owner')?'<div class="panel mt"><div class="panel-head"><div><h3>Backup Center</h3><p>Ma’lumotlar bazasi holatini tekshirish</p></div></div><div class="panel-body">'+
   '<p>Baza turi: <b>'+esc(b?.database_engine||'Noma’lum')+'</b></p>'+
   '<p>Cheklar: '+(b?.record_counts?.sales??'—')+' · Mahsulotlar: '+(b?.record_counts?.products??'—')+' · Bekor qilingan: '+(b?.record_counts?.mezon_sale_voids??'—')+'</p>'+
   '<div class="alert">Avtomatik backup hali tasdiqlanmagan. Ishonchli backup uchun Railway PostgreSQL backup jadvali va tiklash sinovini alohida sozlash zarur.</div></div></div>':'');
}
async function mezon4Action(el,a,id){
  if(a==='mezon4-refresh'){await loadMezon4();render();return true}
  if(a==='mezon4-product'){
    const pid=document.getElementById('mezon4-product')?.value;
    if(pid)mezon4.product=await request('/v10/products/'+encodeURIComponent(pid)+'/overview');
    render();return true
  }
  if(a==='mezon4-void'){
    if(!can('owner','manager'))throw new Error('Bu amal uchun ruxsat yo‘q');
    if(visibleOutbox().length)throw new Error('Avval offline navbatni sinxronlang');
    if(!navigator.onLine)throw new Error('Chekni bekor qilish internet orqali amalga oshiriladi');
    const reason=prompt('Chekni bekor qilish sababi (kamida 5 belgi):');
    if(reason===null)return true;
    if(reason.trim().length<5)throw new Error('Kamida 5 belgili sabab kiriting');
    if(!confirm('Chek to‘liq bekor qilinadi; qoldiq, nasiya va kassa qayta hisoblanadi. Davom etilsinmi?'))return true;
    const result=await request('/v10/sales/'+encodeURIComponent(id)+'/void',{method:'POST',body:{reason:reason.trim()}});
    if(result.card_refund_requires_bank_action)toast('Karta orqali qaytarishni bankda alohida tasdiqlang',true);
    await load();await refreshSalesHistory(true);render();toast('Chek bekor qilindi va hisoblar yangilandi');
    return true;
  }
  return false
}


/* Workforce Pro – role-gated management of schedules and payroll previews. */
const workforce={tab:'people',archive:false,day:null,ledger:null,items:[],selected:null,self:null,month:new Date().toLocaleDateString('sv-SE',{timeZone:'Asia/Tashkent'}).slice(0,7),payroll:null};
const workforceDays=[['1','Du'],['2','Se'],['3','Ch'],['4','Pa'],['5','Ju'],['6','Sh'],['7','Ya']];
async function workforceLoad(){
 if(!can('owner','manager')){workforce.self=await request('/v21/workforce/me');workforce.selected=workforce.self.id;await workforceLoadPayroll();return;}
 const r=await request('/v21/workforce');workforce.items=r.items||[];workforce.today=await request('/v10/attendance'+(workforce.day?'?day='+encodeURIComponent(workforce.day):''));
 if(workforce.selected&&!workforce.items.some(x=>x.id===workforce.selected))workforce.selected=null;
 if(workforce.selected)await workforceLoadPayroll();
}
async function workforceLoadPayroll(){
 workforce.payroll=null;workforce.ledger=null;if(!workforce.selected)return;
 if(can('owner')||workforce.selected===session.user.id)workforce.ledger=await request('/v21/workforce/'+encodeURIComponent(workforce.selected)+'/ledger');
 try{workforce.payroll=await request('/v21/workforce/'+encodeURIComponent(workforce.selected)+'/payroll?month='+encodeURIComponent(workforce.month))}
 catch(e){if(e.status!==404)throw e}
}
function workforcePage(){
 const rows=workforce.items,person=rows.find(x=>x.id===workforce.selected);
 if(!can('owner','manager')){
  const me=workforce.self,p=workforce.payroll;
  if(!me)return head('Mening kabinetim','Shaxsiy ma’lumotlar yuklanmadi',btn('refresh','Yangilash','workforce-refresh'));
  return head('Mening kabinetim','Oylik, davomat va kechikishlar tarixi',btn('refresh','Yangilash','workforce-refresh'))+
   '<div class="stats-grid">'+stat('Oylik',som(me.salary_monthly),'Belgilangan oylik','wallet')+
   stat('Ish vaqti',esc(me.start_time)+'–'+esc(me.end_time),'Haftada '+me.days.length+' kun','clock')+
   stat('Hisobiy to‘lov',som(p?.gross_preview||0),'Rasmiy to‘lov emas','check')+
   stat('Kechikish',som(p?.late_suggested_total||0),'Faqat hisobiy summa','alert')+'</div>'+
   '<div class="panel panelpad mt"><h3>'+esc(me.full_name)+'</h3><p>'+esc(me.duties||'Lavozim belgilanmagan')+' · '+esc(me.role)+'</p><p>Telefon: '+esc(me.phone||'—')+' · Manzil: '+esc(me.address||'—')+'</p></div>'+
   '<div class="panel panelpad mt"><h3>Oyliklar tarixi</h3><label>Oy <input class="input" id="workforce-month" type="month" value="'+esc(workforce.month)+'"></label> '+
   '<button class="btn secondary" data-a="workforce-month">Ko‘rish</button>'+
   (p?'<div class="stats-grid mt">'+stat('Ish kunlari',p.working_days,p.recorded_days+' kuni qayd etilgan','clock')+
    stat('Kunlik oylik',som(p.daily_rate),'Bir ish kuni','wallet')+
    stat('To‘lanmaydigan kunlar',som(p.unpaid_total_amount),'Sababsiz va to‘lanmaydigan','alert')+
    stat('Taxminiy qoldiq',som(p.net_after_suggested_penalty),'Jarima tasdiqlansa','check')+'</div>'+
    '<p class="subtitle">'+esc(p.note)+'</p>'+
    table(['SANA','HOLAT','KELDI','KETDI','KECHIKISH'],p.days.map(d=>'<tr><td>'+esc(d.day)+'</td><td>'+esc(d.status)+'</td><td>'+esc(d.check_in?dt(d.check_in):'—')+'</td><td>'+esc(d.check_out?dt(d.check_out):'—')+'</td><td>'+d.late_minutes+' daq.</td></tr>')):'<p>Ish jadvali hali kiritilmagan.</p>')+'</div>'+wfLedgerPanel();
 }
 const list=table(['XODIM','VAZIFASI','OYLIK','ISH VAQTI','KUNLAR','AMAL'],rows.filter(x=>workforce.archive?!x.active:!!x.active).map(x=>
  '<tr><td><b>'+esc(x.full_name)+'</b><small>'+esc(x.role)+' · '+esc(x.phone||'telefon kiritilmagan')+'</small></td><td>'+esc(x.duties||'Kiritilmagan')+'</td><td>'+som(x.salary_monthly)+'</td><td>'+esc(x.start_time)+'–'+esc(x.end_time)+'</td><td>'+esc((x.days||[]).map(d=>workforceDays.find(y=>+y[0]===d)?.[1]||'').join(', '))+'</td><td><button class="btn sm secondary" data-a="workforce-select" data-id="'+esc(x.id)+'">Boshqarish</button></td></tr>'));
 const profile=person&&can('owner')?'<div class="panel panelpad mt"><h3>'+esc(person.full_name)+' — ish rejasi</h3><form id="workforce-profile-form"><div class="grid-half">'+
 '<div class="form-group"><label>Vazifasi / nima ish qiladi</label><textarea class="input" name="duties" maxlength="2000" rows="3">'+esc(person.duties||'')+'</textarea></div>'+
 '<div class="form-group"><label>Oylik (so‘m)</label><input class="input" type="number" name="salary_monthly" required min="0" value="'+esc(person.salary_monthly)+'"></div>'+
 '<div class="form-group"><label>Nechidan</label><input class="input" type="time" name="start_time" required value="'+esc(person.start_time)+'"></div>'+
 '<div class="form-group"><label>Nechigacha</label><input class="input" type="time" name="end_time" required value="'+esc(person.end_time)+'"></div>'+
 '<div class="form-group"><label>Har to‘liq 1 soat kechikish uchun belgilangan summa</label><input class="input" type="number" name="late_rate_per_hour" min="0" required value="'+esc(person.late_rate_per_hour)+'"></div></div>'+
 '<div class="form-group"><label>Ish kunlari</label><div style="display:flex;flex-wrap:wrap;gap:14px;margin:10px 0">'+workforceDays.map(([d,name])=>'<label><input type="checkbox" name="day" value="'+d+'" '+(person.days.includes(+d)?'checked':'')+'> '+name+'</label>').join('')+'</div></div>'+
 '<div class="grid-half"><div class="form-group"><label>Telefon raqami</label><input class="input" name="phone" maxlength="40" value="'+esc(person.phone||'')+'"></div>'+
 '<div class="form-group"><label>Manzil</label><input class="input" name="address" maxlength="300" value="'+esc(person.address||'')+'"></div></div>'+
 '<button class="btn" type="submit">Ish rejasini saqlash</button></form>'+
 '<div class="actions mt" style="display:flex;gap:8px;flex-wrap:wrap">'+
 '<button class="btn sm secondary" data-a="workforce-edit" data-employee="'+esc(person.id)+'">Ism / lavozimni tahrirlash</button>'+
 '<button class="btn sm secondary" data-a="workforce-password" data-employee="'+esc(person.id)+'">Parolni almashtirish</button>'+
 '<button class="btn sm secondary" data-a="workforce-status" data-employee="'+esc(person.id)+'" data-active="'+(person.active?'1':'0')+'">'+(person.active?'Xodimni arxivlash':'Qayta faollashtirish')+'</button></div></div>':'';
 const p=workforce.payroll;
 const report=person?'<div class="panel panelpad mt"><h3>Oylik va davomat hisoboti</h3><div class="actions" style="display:flex;gap:8px;flex-wrap:wrap;align-items:end"><label>Hisobot oyi <input class="input" id="workforce-month" type="month" value="'+esc(workforce.month)+'"></label><button class="btn secondary" data-a="workforce-month">Hisoblash</button></div>'+
 (p?'<div class="stats-grid mt">'+stat('Oylik',som(p.salary_monthly),p.working_days+' ish kuni','wallet')+
 stat('To‘lanmaydigan kunlar',p.unpaid_total_days??p.unpaid_excused_days,som(p.unpaid_total_amount??p.unpaid_excused_amount),'clock')+
 stat('Hisoblangan summa',som(p.gross_preview),'Taxminiy, jarimasiz','check')+
 stat('Kechikish summasi',som(p.late_suggested_total),'Faqat ko‘rsatiladi','alert')+
 stat('Kunlik stavka',som(p.daily_rate??0),'Ish jadvali asosida','wallet')+stat('Ishlagan vaqt',wfDuration(p.worked_minutes),'Yakunlangan kunlar','clock')+
 stat('Qaydi yo‘q kunlar',p.unrecorded_days??0,'Rahbar tekshirishi kerak','clock')+
 stat('Taxminiy qoldiq',som(p.net_after_suggested_penalty??p.net_preview),'Jarima tasdiqlansa; avtomatik to‘lov emas','check')+'</div>'+
 '<p class="subtitle">'+esc(p.note)+'</p><div class="wf-actions"><button class="btn secondary" data-a="wf-export">Excel (CSV)</button><button class="btn secondary" data-a="wf-print">Chop etish</button></div>'+table(['SANA','HOLAT','KELDI','KETDI','KECHIKISH','ISHLADI','HISOB SUMMASI','TUZATISH'],p.days.map(day=>'<tr><td>'+esc(day.day)+'</td><td>'+esc(({present:'Kelgan',pending:'Hali kelmagan',rest:'Dam olish',unrecorded:'Qayd yo‘q',unpaid_excused:'Sababli, to‘lanmaydi',paid_leave:'Pullik ta’til',unexcused:'Sababsiz'})[day.status]||day.status)+'</td><td>'+esc(day.check_in?dt(day.check_in):'—')+'</td><td>'+esc(day.check_out?dt(day.check_out):'—')+'</td><td>'+day.late_minutes+' daq.</td><td>'+wfDuration(day.worked_minutes)+'</td><td>'+som(day.suggested_penalty)+'</td><td><button class="btn sm secondary" data-a="workforce-day" data-day="'+esc(day.day)+'">Sabab belgilash</button></td></tr>')):'<p class="subtitle">Avval xodim uchun ish jadvalini saqlang.</p>')+'</div>':'';
 const today=new Date().toLocaleDateString('sv-SE',{timeZone:'Asia/Tashkent'}),d=workforce.today||{date:today,items:[],late_total:0};
 const tab=workforce.tab==='attendance',isToday=d.date===today;
 const tabs='<div class="wf-tabs"><button class="btn '+(!tab?'':'secondary')+'" data-a="wf-people">Xodimlar</button><button class="btn '+(tab?'':'secondary')+'" data-a="wf-attendance">Davomat</button></div>';
 const missed=d.items.filter(x=>x.scheduled&&!x.started_at&&!x.exception_kind&&(!isToday||new Date().toLocaleTimeString('en-GB',{timeZone:'Asia/Tashkent',hour:'2-digit',minute:'2-digit'})>x.start_time)).length;
 const attendance='<div class="stats-grid">'+stat('Keldi',d.items.filter(x=>x.started_at).length,'Tanlangan sana','users')+stat('Kechikkan',d.items.filter(x=>x.late_minutes>0).length,'Xodimlar','clock')+stat('Kelishi qayd etilmagan',missed,'Tekshirish kerak','alert')+stat('Kechikish hisobi',som(d.late_total||0),'Qarz emas','wallet')+'</div><div class="panel panelpad"><div class="wf-actions"><h3>Davomat</h3><label>Sana <input class="input" id="wf-date" type="date" max="'+today+'" value="'+esc(d.date)+'"></label><button class="btn secondary" data-a="wf-date">Ko‘rish</button></div><p class="subtitle">Kechikish summasi hisobiy, avtomatik ushlanmaydi.</p>'+table(['XODIM','ISH BOSHI','KELDI','KETDI','KECHIKISH','ISHLADI','HISOB SUMMASI','HOLAT','AMAL'],d.items.map(x=>'<tr><td><b>'+esc(x.full_name)+'</b></td><td>'+esc(x.scheduled?x.start_time:'Dam / jadval yo‘q')+'</td><td>'+esc(x.started_at?dt(x.started_at):'—')+'</td><td>'+esc(x.ended_at?dt(x.ended_at):'—')+'</td><td>'+wfDuration(x.late_minutes)+'</td><td>'+wfDuration(x.worked_minutes)+'</td><td>'+som(x.suggested_penalty||0)+'</td><td>'+esc(wfStatus(x.exception_kind||x.status))+'</td><td><div class="wf-actions">'+(isToday&&can('owner')&&!x.started_at?'<button class="btn sm" data-a="wf-manager-in" data-employee="'+esc(x.user_id)+'">Keldi</button>':'')+(isToday&&can('owner')&&x.started_at&&!x.ended_at?'<button class="btn sm secondary" data-a="wf-manager-out" data-employee="'+esc(x.user_id)+'">Ketdi</button>':'')+'<button class="btn sm secondary" data-a="workforce-day" data-employee="'+esc(x.user_id)+'" data-day="'+esc(d.date)+'">Sabab</button><button class="btn sm secondary" data-a="workforce-select" data-id="'+esc(x.user_id)+'">Hisob</button></div></td></tr>'))+'</div>';
 return head('Xodimlar 360°','Jamoa va davomat — yagona bo‘lim',(can('owner')?btn('plus','Xodim qo‘shish','new-user'):'')+btn('refresh','Yangilash','workforce-refresh','secondary'))+tabs+(tab?attendance:'<div class="panel"><div class="panel-head"><h3>Xodimlar ro‘yxati</h3><button class="btn sm secondary" data-a="wf-archive">'+(workforce.archive?'Faol xodimlar':'Arxiv')+'</button></div>'+list+'</div>'+profile)+report+(person?wfLedgerPanel():'');
}
function wfDuration(v){v=Math.max(0,Number(v)||0);return Math.floor(v/60)+' soat '+v%60+' daq.'}
function wfStatus(v){return ({present:'Kelgan',pending:'Kutilmoqda',rest:'Dam olish',unrecorded:'Qayd yo‘q',unpaid_excused:'Sababli, to‘lanmaydi',paid_leave:'Pullik ta’til',unexcused:'Sababsiz',working:'Ishda',completed:'Ketgan',absent:'Qayd yo‘q'})[v]||v||'—'}
const wfLedgerLabels={advance:'Avans berildi',loan:'Qarz berildi',advance_repayment:'Avans qaytarildi',loan_repayment:'Qarz qaytarildi',salary_payment:'Oylik to‘landi'};
function wfLedgerPanel(){const l=workforce.ledger;if(!l)return '';const t=l.totals;return '<div class="panel panelpad mt"><h3>Hisob-kitob daftari</h3><p class="subtitle">Haqiqiy pul qaydlari. Kassa avtomatik o‘zgarmaydi. Kechikish qarzga qo‘shilmaydi.</p><div class="stats-grid">'+stat('Avans qoldig‘i',som(t.advance_balance),'Jami davr','wallet')+stat('Qarz qoldig‘i',som(t.loan_balance),'Jami davr','wallet')+stat('Oylik to‘lovlari',som(t.salary_payment),'Jami davr','check')+'</div>'+(can('owner')?'<form id="wf-ledger-form"><div class="grid-half"><label>Amal<select class="input" name="kind">'+Object.entries(wfLedgerLabels).map(([k,v])=>'<option value="'+k+'">'+v+'</option>').join('')+'</select></label><label>Summa<input class="input" type="number" name="amount" min="1" step="1" max="1000000000" required></label><label>Sana<input class="input" type="date" name="day" required value="'+new Date().toLocaleDateString('sv-SE',{timeZone:'Asia/Tashkent'})+'"></label><label>Izoh<input class="input" name="note" maxlength="500" required></label></div><button class="btn" type="submit">Qaydni saqlash</button></form>':'')+table(['SANA','AMAL','SUMMA','IZOH'],l.items.map(x=>'<tr><td>'+esc(x.work_date)+'</td><td>'+esc(wfLedgerLabels[x.kind])+'</td><td>'+som(x.amount)+'</td><td>'+esc(x.note)+'</td></tr>'))+'</div>'}
function wfExport(print){const p=workforce.payroll;if(!p)return;const rows=[['Sana','Holat','Keldi','Ketdi','Kechikish (daq)','Ishlagan (daq)','Hisobiy summa'],...p.days.map(d=>[d.day,wfStatus(d.status),d.check_in||'',d.check_out||'',d.late_minutes,d.worked_minutes,d.suggested_penalty])];if(print){const win=window.open('','_blank');if(!win){toast('Chop oynasiga ruxsat bering',true);return}win.opener=null;win.document.write('<!doctype html><html lang="uz"><meta charset="utf-8"><title>MEZON — Oylik hisoboti</title><style>body{font:13px system-ui;padding:20px;color:#222}table{border-collapse:collapse;width:100%}td{border:1px solid #ddd;padding:6px}</style><h1>MEZON — '+esc(p.employee)+'</h1><p>'+esc(p.month)+' · Hisobiy oylik: '+esc(som(p.gross_preview))+'</p><table>'+rows.map(r=>'<tr>'+r.map(x=>'<td>'+esc(x)+'</td>').join('')+'</tr>').join('')+'</table></html>');win.document.close();win.focus();win.print();return}const cell=x=>'"'+String(x??'').replace(/^[=+@-]/,"'async function workforceAction(el,a){").replaceAll('"','""')+'"';const blob=new Blob(['\uFEFF'+rows.map(r=>r.map(cell).join(';')).join('\r\n')],{type:'text/csv;charset=utf-8'}),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='MEZON-davomat-'+p.month+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(url),1000)}
document.addEventListener('submit',async ev=>{if(ev.target?.id!=='wf-ledger-form')return;ev.preventDefault();const form=ev.target,button=form.querySelector('[type=submit]');if(button.disabled)return;button.disabled=true;try{const fd=Object.fromEntries(new FormData(form));fd.amount=Number(fd.amount);fd.client_id=form.dataset.clientId||(form.dataset.clientId=crypto.randomUUID());await request('/v21/workforce/'+encodeURIComponent(workforce.selected)+'/ledger',{method:'POST',body:fd});await workforceLoad();render();toast('Hisob-kitob saqlandi')}catch(e){toast(e.message,true)}finally{button.disabled=false}});
async function workforceAction(el,a){
 if(a==='wf-people'||a==='wf-attendance'){workforce.tab=a==='wf-attendance'?'attendance':'people';workforce.selected=null;workforce.payroll=null;workforce.ledger=null;await workforceLoad();render();return true}
 if(a==='wf-archive'){workforce.archive=!workforce.archive;workforce.selected=null;workforce.payroll=null;workforce.ledger=null;render();return true}
 if(a==='wf-date'){workforce.day=document.getElementById('wf-date')?.value||null;await workforceLoad();render();return true}
 if(a==='wf-export'||a==='wf-print'){wfExport(a==='wf-print');return true}
 if(a==='wf-manager-in'||a==='wf-manager-out'){if(!can('owner'))throw new Error('Keldi/Ketdi faqat boshliq tomonidan belgilanadi');const user_id=el.dataset.employee;if(!user_id)throw new Error('Xodimni tanlang');await request('/v10/attendance/'+(a==='wf-manager-in'?'check-in':'check-out'),{method:'POST',body:{user_id}});await workforceLoad();render();toast('Davomat saqlandi');return true}
 if(a==='workforce-edit'){
  if(!can('owner'))throw new Error('Faqat boshliq tahrirlay oladi');
  const row=workforce.items.find(x=>x.id===el.dataset.employee);if(!row)return true;
  const name=prompt('Xodim ism-familiyasi',row.full_name);if(name===null)return true;
  const role=prompt('Lavozim (seller, warehouse, manager)',row.role);if(role===null)return true;
  const duties=prompt('Bajaradigan ishi',row.duties||'');if(duties===null)return true;
  await request('/v21/workforce/'+encodeURIComponent(row.id)+'/details',{method:'PUT',body:{full_name:name,role,duties}});
  await workforceLoad();render();toast('Xodim ma’lumotlari yangilandi');return true
 }
 if(a==='workforce-password'){
  if(!can('owner'))throw new Error('Faqat boshliq parolni o‘zgartira oladi');
  const password=prompt('Yangi parol (kamida 10 belgi)');if(password===null)return true;
  await request('/v21/workforce/'+encodeURIComponent(el.dataset.employee)+'/password',{method:'PUT',body:{password}});
  toast('Xodim paroli yangilandi');return true
 }
 if(a==='workforce-status'){
  if(!can('owner'))throw new Error('Faqat boshliq o‘zgartira oladi');
  const active=el.dataset.active!=='1';if(!confirm(active?'Xodimni faollashtirasizmi?':'Xodimni arxivlaysizmi? Eski oylik va davomat saqlanadi.'))return true;
  await request('/users/'+encodeURIComponent(el.dataset.employee)+'/status',{method:'POST',body:{active}});
  await workforceLoad();render();toast('Xodim holati yangilandi');return true
 }
 if(a==='workforce-refresh'){await workforceLoad();render();return true}
 if(a==='workforce-select'){workforce.selected=el.dataset.id;await workforceLoadPayroll();render();return true}
 if(a==='workforce-month'){workforce.month=document.getElementById('workforce-month')?.value||workforce.month;await workforceLoadPayroll();render();return true}
 if(a==='workforce-day'){
  if(!can('owner','manager'))throw new Error('Ruxsat berilmagan');
  if(el.dataset.employee)workforce.selected=el.dataset.employee;
  const choice=prompt('1 — Sababli, to‘lanmaydi\n2 — Pullik ta’til\n3 — Sababsiz\n4 — Sababni bekor qilish','1');
  const kind=choice===null?null:({'1':'unpaid_excused','2':'paid_leave','3':'unexcused','4':'clear'})[choice];
  if(kind===null)return true;
  if(!['unpaid_excused','paid_leave','unexcused','clear'].includes(kind))throw new Error('Noto‘g‘ri holat');
  const note=kind==='clear'?'':prompt('Sabab/izoh','');
  if(note===null)return true;
  await request('/v21/workforce/'+encodeURIComponent(workforce.selected)+'/day',{method:'PUT',body:{kind,day:el.dataset.day,note}});
  await workforceLoad();render();toast('Davomat holati saqlandi');return true;
 }
 return false;
}
document.addEventListener('submit',async ev=>{
 if(ev.target?.id!=='workforce-profile-form')return;
 ev.preventDefault();
 const form=ev.target,submit=form.querySelector('[type="submit"]');
 if(submit?.disabled)return;
 if(submit)submit.disabled=true;
 try{
  const fd=new FormData(form);
  await request('/v21/workforce/'+encodeURIComponent(workforce.selected)+'/profile',{method:'PUT',body:{
    duties:String(fd.get('duties')||''),salary_monthly:Number(fd.get('salary_monthly')),
    start_time:String(fd.get('start_time')),end_time:String(fd.get('end_time')),
    days:fd.getAll('day').map(Number),late_rate_per_hour:Number(fd.get('late_rate_per_hour')),
    phone:String(fd.get('phone')||''),address:String(fd.get('address')||'')
  }});
  await workforceLoad();render();toast('Ish rejasi saqlandi');
 }catch(e){toast(e.message||'Xatolik',true)}
 finally{if(submit)submit.disabled=false}
});
