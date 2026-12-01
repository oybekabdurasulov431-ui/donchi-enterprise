/* MEZON 5.0 Enterprise — kilyonka-only industry dashboard extensions. */
const m5={tab:'production',materials:[],batches:[],schedules:[],defects:[],alerts:[],notice:'',qr:null};
const M5_TABS=[
 ['production','Smart Ishlab chiqarish','factory'],
 ['materials','Xomashyo ombori','cube'],
 ['cost','Smart Tannarx Pro','calculator'],
 ['planning','Buyurtmalar rejasi','clock'],
 ['defects','Brak va chiqindi','shield'],
 ['qr','Rulon QR-kodi','scan'],
 ['alerts','Smart Alerts','bell'],
 ['backup','Backup & Restore','shield']
];
function m5Select(name,label,entries){return selField(name,label,entries,entries[0]?.[0]||'')}
function m5Materials(){return m5.materials.map(x=>[x.id,x.name+' ('+fmt(x.remaining)+' '+x.unit+')'])}
function m5Rolls(){return kilyonkaState.rolls.map(x=>[x.id,x.code+' — '+fmt(x.remaining_m)+' m'])}
function m5MaterialInput(){return '<form id="m5-material" class="pa-form">'+
 '<div class="grid-half">'+formField('sku','Kod / SKU','text','',{required:true})+
 formField('name','Xomashyo nomi','text','',{required:true})+
 selField('unit','Birlik',[['kg','kg'],['metr','metr'],['rulon','rulon'],['dona','dona'],['litr','litr'],['qop','qop']],'kg')+
 formField('qty','Kirim miqdori','number',1,{min:0,step:'any',required:true})+
 formField('unit_cost','Birlik tannarxi (so‘m)','number',0,{min:0,step:'any',required:true})+'</div>'+
 '<button class="btn" type="submit">Xomashyoni kirim qilish</button></form>'}
function m5ProductionForm(){
 if(!m5.materials.length)return '<p>Avval «Xomashyo ombori»ga material kiriting.</p>';
 return '<form id="m5-manufacture" class="pa-form">'+
 '<div class="grid-half">'+formField('roll_code','Yangi rulon kodi','text','',{required:true})+
 formField('batch','Partiya kodi','text','')+
 formField('length_m','Tayyor rulon uzunligi (m)','number',100,{min:0.001,step:'any',required:true})+
 formField('width_m','Eni (m)','number',1.5,{min:0.001,step:'any',required:true})+
 formField('thickness_mm','Qalinligi (mm)','number',0.3,{min:0.001,step:'any'})+
 formField('weight_kg','Vazni (kg)','number',0,{min:0,step:'any'})+
 formField('color','Rangi','text','')+'</div>'+
 '<h4>Materiallar sarfi</h4><div id="m5-material-rows">'+m5MaterialRow()+'</div>'+
 '<button type="button" class="btn sm secondary" data-a="m5-material-row">+ Yana material</button>'+
 '<h4 class="mt">Ishlab chiqarish xarajatlari</h4><div class="grid-half">'+
 formField('labor_cost','Ish haqi (so‘m)','number',0,{min:0,step:'any'})+
 formField('electricity_cost','Elektr (so‘m)','number',0,{min:0,step:'any'})+
 formField('packaging_cost','Qadoqlash (so‘m)','number',0,{min:0,step:'any'})+
 formField('other_cost','Boshqa xarajatlar (so‘m)','number',0,{min:0,step:'any'})+
 formField('waste_kg','Chiqindi (kg)','number',0,{min:0,step:'any'})+
 formField('waste_reason','Chiqindi sababi','text','')+'</div>'+
 '<button type="submit" class="btn">Ishlab chiqarishni yakunlash</button></form>'+
 '<div class="notice-strip mt">Amal bitta tranzaksiyada materialni kamaytiradi, tannarxni hisoblaydi va tayyor rulonni omborga kirim qiladi. Kassaga pul qo‘shmaydi.</div>';
}
function m5MaterialRow(){return '<div class="grid-half mt" data-m5-material-row>'+
 m5Select('material_id','Material',m5Materials())+
 formField('qty','Sarf miqdori','number',1,{min:0.001,step:'any',required:true})+'</div>'}
function m5CostTable(){
 return table(['PARTIYA / RULON','XOMASHYO','ISH HAQI','ELEKTR','QADOQLASH','JAMI','1 METR'],
 m5.batches.map(x=>'<tr><td>'+esc(x.roll_code)+'</td><td>'+som(x.raw_cost)+'</td><td>'+som(x.labor_cost)+
 '</td><td>'+som(x.electricity_cost)+'</td><td>'+som(x.packaging_cost)+'</td><td><b>'+som(x.total_cost)+
 '</b></td><td>'+som(x.total_cost/x.initial_m)+'</td></tr>'))}
function m5Schedule(){
 const orders=m5.schedules;
 return (can('owner','manager')&&orders.length?
 '<form id="m5-schedule" class="pa-form">'+
 m5Select('order_id','Buyurtma',orders.map(x=>[x.id,x.customer_name+' — '+x.kind]))+
 formField('due_on','Topshirish sanasi','date',new Date().toISOString().slice(0,10),{required:true})+
 formField('note','Izoh','text','')+
 '<button type="submit" class="btn">Ish rejasini saqlash</button></form>':'')+
 table(['BUYURTMA','MIJOZ','MUDDAT','HOLAT'],orders.map(x=>'<tr><td>'+esc(x.kind)+'</td><td>'+esc(x.customer_name)+
 '</td><td>'+esc(x.due_on||'Belgilanmagan')+'</td><td>'+esc(x.status)+'</td></tr>'))}
function m5DefectForm(){
 return (can('owner','manager','warehouse')&&kilyonkaState.rolls.length?'<form id="m5-defect" class="pa-form">'+
 m5Select('roll_id','Rulon',m5Rolls())+
 formField('qty_m','Brak uzunligi (m)','number','',{min:0.001,step:'any',required:true})+
 formField('reason','Brak sababi','text','',{required:true})+
 '<button type="submit" class="btn">Brakni qoldiqdan chiqarish</button></form>':'')+
 table(['RULON','BRАK METR','TAXMINIY ZARAR','SABAB'],m5.defects.map(x=>'<tr><td>'+esc(x.roll_code)+
 '</td><td>'+fmt(x.quantity_m)+'</td><td>'+som(x.estimated_loss)+'</td><td>'+esc(x.reason)+'</td></tr>'))}
function m5QR(){
 return '<div class="notice-strip mb">QR kod faqat rulon identifikatorini saqlaydi. Ma’lumotni ko‘rish uchun tizimga kirish talab qilinadi.</div>'+
 table(['RULON','QOLDIQ','QR yorliq'],kilyonkaState.rolls.map(r=>'<tr><td>'+esc(r.code)+'</td><td>'+
 fmt(r.remaining_m)+' m</td><td><button class="btn sm secondary" data-a="m5-qr" data-id="'+esc(r.id)+'">QR-ni ochish</button></td></tr>'))+
 (m5.qr?'<div class="mt"><h4>QR orqali topilgan rulon: '+esc(m5.qr.code)+'</h4><p>'+
 fmt(m5.qr.remaining_m)+' m · '+fmt(m5.qr.width_m)+' m eni · '+esc(m5.qr.batch||'')+'</p></div>':'');
}
function m5Backup(){
 return '<div class="notice-strip">JSON zaxira nusxasi faqat ushbu sexning ishlab chiqarish jadvallarini o‘z ichiga oladi. Asosiy PostgreSQL bazasining to‘liq backupi emas. Production’da qayta tiklash avtomatik bajarilmaydi.</div>'+
 '<div class="actions mt"><button class="btn" data-a="m5-export">JSON zaxirani yuklash</button></div>'+
 '<div class="mt form-group"><label>JSON zaxira faylini xavfsiz tekshirish</label><input id="m5-validate-file" type="file" accept=".json,application/json"/></div>'+
 '<button class="btn secondary" data-a="m5-validate">Tekshirish (bazaga yozmaydi)</button>';
}
function mezon5Dashboard(){
 if(!isKilyonka())return '';
 const flag=state.data?.sector?.features||{};
 const canTab=(name)=>{
  if(name==='production')return !!flag.sector_production&&!!flag.sector_materials;
  if(name==='materials')return !!flag.sector_materials;
  if(name==='cost')return !!flag.sector_production;
  if(name==='planning')return !!flag.sector_orders;
  if(name==='defects')return !!flag.sector_quality;
  return !!flag.sector_rolls;
 };
 const enabled=M5_TABS.filter(([name])=>canTab(name));
 const tab=canTab(m5.tab)?m5.tab:enabled[0]?.[0];
 const maps={
  production:()=>m5ProductionForm()+'<div class="mt">'+m5CostTable()+'</div>',
  materials:()=>m5MaterialInput()+'<div class="mt">'+table(['KOD','XOMASHYO','BIRLIK','QOLDIQ','TANNARX'],
   m5.materials.map(x=>'<tr><td>'+esc(x.sku)+'</td><td>'+esc(x.name)+'</td><td>'+esc(x.unit)+'</td><td>'+fmt(x.remaining)+'</td><td>'+som(x.unit_cost)+'</td></tr>'))+'</div>',
  cost:m5CostTable,planning:m5Schedule,defects:m5DefectForm,qr:m5QR,
  alerts:()=>table(['TUR','NOM','MIQDOR / SANA'],m5.alerts.map(x=>'<tr><td>'+
   esc(x.kind)+'</td><td>'+esc(x.label)+'</td><td>'+esc(String(x.value??x.date??''))+'</td></tr>')),
  backup:m5Backup
 };
 return '<section class="panel mt"><div class="panel-head"><div><h3>MEZON Enterprise 5.0</h3>'+
 '<p>Ishlab chiqarish, tannarx, rejalashtirish, QR, brak va nazorat</p></div></div>'+
 '<div class="panel-body"><div class="actions" style="display:flex;flex-wrap:wrap;gap:8px">'+
 enabled.map(([name,title])=>'<button class="btn sm '+(name===tab?'':'secondary')+
 '" data-a="m5-tab" data-v="'+esc(name)+'">'+esc(title)+'</button>').join('')+'</div>'+
 '<div class="mt">'+(maps[tab]?.()||empty('Modul o‘chirilgan'))+'</div>'+
 (m5.notice?'<div class="notice-strip mt">'+esc(m5.notice)+'</div>':'')+'</div></section>';
}
async function mezon5Load(){
 if(!isKilyonka()||!navigator.onLine)return;
 const f=state.data?.sector?.features||{};
 const tasks=[];
 if(f.sector_materials)tasks.push(request('/v13/kilyonka/materials').then(x=>m5.materials=x.items||[]));else m5.materials=[];
 if(f.sector_production)tasks.push(request('/v13/kilyonka/batches').then(x=>m5.batches=x.items||[]));else m5.batches=[];
 if(f.sector_orders)tasks.push(request('/v13/kilyonka/schedules').then(x=>m5.schedules=x.items||[]));else m5.schedules=[];
 if(f.sector_quality)tasks.push(request('/v13/kilyonka/defects').then(x=>m5.defects=x.items||[]));else m5.defects=[];
 if(f.sector_rolls)tasks.push(request('/v13/kilyonka/alerts').then(x=>m5.alerts=x.items||[]));else m5.alerts=[];
 const checks=await Promise.allSettled(tasks);
 if(checks.some(x=>x.status==='rejected'))m5.notice='Ayrim MEZON 5.0 ma’lumotlarini yuklab bo‘lmadi';
 const scanned=new URLSearchParams(location.search).get('kilyonka_roll');
 if(scanned&&f.sector_rolls)try{m5.qr=(await request('/v13/kilyonka/rolls/'+encodeURIComponent(scanned)+'/identify')).roll;m5.tab='qr'}
 catch(e){m5.notice='QR orqali topilgan rulon ushbu sexda mavjud emas'}
}
async function mezon5Action(el,a){
 if(!isKilyonka())return false;
 if(a==='m5-tab'){m5.tab=el.dataset.v;render();return true}
 if(a==='m5-material-row'){document.getElementById('m5-material-rows')?.insertAdjacentHTML('beforeend',m5MaterialRow());return true}
 if(a==='m5-qr'){
  const u='/api/v13/kilyonka/rolls/'+encodeURIComponent(el.dataset.id)+'/qr';
  window.open(u,'_blank','noopener');return true;
 }
 if(a==='m5-export'){
  const data=await request('/v13/kilyonka/backup/export');
  const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
  const link=document.createElement('a');link.href=url;link.download='MEZON-KILYONKA-5-'+new Date().toISOString().slice(0,10)+'.json';link.click();
  setTimeout(()=>URL.revokeObjectURL(url),10000);return true;
 }
 if(a==='m5-validate'){
  const file=document.getElementById('m5-validate-file')?.files?.[0];
  if(!file)throw Error('JSON faylni tanlang');
  if(file.size>15*1024*1024)throw Error('Fayl 15 MB dan oshmasin');
  const data=JSON.parse(await file.text());
  const result=await request('/v13/kilyonka/backup/validate',{method:'POST',body:data});
  toast('Zaxira tuzilmasi tekshirildi. Tiklash amalga oshirilmadi.');return true;
 }
 return false;
}
async function mezon5Submit(form){
 if(!isKilyonka()||!navigator.onLine)throw Error('Internet ulanishi kerak');
 const x=Object.fromEntries(new FormData(form).entries());
 const numbers=['qty','unit_cost','length_m','width_m','thickness_mm','weight_kg','labor_cost',
   'electricity_cost','packaging_cost','other_cost','waste_kg','qty_m'];
 for(const n of numbers)if(x[n]!==undefined)x[n]=Number(x[n]||0);
 if(form.id==='m5-material')await request('/v13/kilyonka/materials',{method:'POST',body:x});
 if(form.id==='m5-manufacture'){
  x.client_id=id();
  x.materials=[...form.querySelectorAll('[data-m5-material-row]')].map(r=>({
    material_id:r.querySelector('[name=material_id]').value,qty:Number(r.querySelector('[name=qty]').value)
  }));
  delete x.material_id;delete x.qty;
  await request('/v13/kilyonka/manufacture',{method:'POST',body:x});
 }
 if(form.id==='m5-schedule')await request('/v13/kilyonka/schedule',{method:'PUT',body:x});
 if(form.id==='m5-defect'){x.client_id=id();await request('/v13/kilyonka/defects',{method:'POST',body:x})}
 await refreshKilyonka();render();toast('MEZON 5.0: ma’lumot saqlandi');
}
