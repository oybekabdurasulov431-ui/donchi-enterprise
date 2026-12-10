/* MEZON Smart Sectors — specialized orders + Super Admin permissions. */
const SECTOR_PROFILES={
 veterinary:{label:'Veterinariya dorixonasi',units:['dona','quti','flakon','ml','litr','kg']},
 agroshop:{label:'Urug‘, o‘g‘it va agrodo‘kon',units:['kg','qop','tonna','litr','dona']},
 plumbing:{label:'Santexnika va elektrotexnika',units:['metr','dona','komplekt','rulon','litr']},
 furniture_workshop:{label:'Mebel sexi va buyurtma markazi',units:['dona','komplekt','metr','m²','list']},
 tyres:{label:'Shina va akkumulyator',units:['dona','juft','komplekt']},
 appliances:{label:'Maishiy texnika',units:['dona','komplekt','quti']},
 flowers:{label:'Gul do‘koni',units:['dona','bog‘','kompozitsiya','quti']},
 confectionery:{label:'Pishiriq sexi (QANDOLAT PRO)',units:['dona','kg','gramm','quti','porsiya','litr']},
 carpets:{label:'Gilam do‘koni',units:['dona','m²','metr','rulon']},
 kilyonka:{label:'Kilyonka sexi',units:['metr','rulon','m²','kg','dona','quti']}
};
const SECTOR_FEATURE_NAMES={
 sector_orders:'Buyurtmalar markazi',
 sector_batches:'Partiyalar nazorati',
 sector_expiry:'Yaroqlilik muddati',
 sector_delivery:'Yetkazib berish',
 sector_warranty:'Kafolat va servis',
 sector_service:'Montaj va xizmat',
 sector_production:'Ishlab chiqarish',
 sector_cutting:'Rulon va kesim'
};
const sectorState={orders:[],loading:false};
function sectorAvailable(){return !!state.data?.sector?.supported}
function sectorFeature(){return state.data?.sector?.features||{}}
function sectorNavTitle(){return state.data?.sector?.label||'Biznes buyurtmalari'}
function sectorForm(){
 const cfg=state.data?.sector||{};
 const kinds=cfg.kinds||[], units=cfg.units||[];
 const kilyonka=cfg.store_type==='kilyonka';
 return '<div class="panel mt"><div class="panel-head"><div><h3>Yangi buyurtma</h3><p>'+esc(cfg.label||'Soha')+' faoliyatiga mos ish varaqasi</p></div></div>'+
 '<div class="panel-body"><form id="sector-order-form" class="pa-form">'+
 selField('kind','Buyurtma turi',kinds.map(k=>[k,k]),kinds[0]||'')+
 formField('customer_name','Buyurtmachi','text','',{required:true})+
 formField('description','Tavsif','text','')+
 '<div class="grid-half">'+formField('quantity','Miqdor','number',1,{min:0.001,step:'any',required:true})+
 selField('unit','Birlik',units.map(u=>[u,u]),units[0]||'')+'</div>'+
 (kilyonka?'<div class="grid-half">'+formField('length_m','Uzunlik (metr)','number','',{min:0.001,step:'any'})+
 formField('width_m','Eni (metr)','number','',{min:0.001,step:'any'})+
 formField('thickness_mm','Qalinligi (mm)','number','',{min:0.001,step:'any'})+
 formField('roll_code','Rulon kodi','text','')+'</div>':'')+
 '<div class="grid-half">'+formField('total','Buyurtma summasi','number',0,{min:0,step:'any',required:true})+
 formField('advance','Avans','number',0,{min:0,step:'any'})+'</div>'+
 '<button type="submit" class="btn">Buyurtmani saqlash</button></form>'+
 '<div class="alert mt">Buyurtma va avans bu yerda qayd sifatida saqlanadi. POS tushumi, kassa va ombor balansini faqat rasmiy savdo/kirim amalga oshirilganda o‘zgartiradi.</div></div></div>';
}
function qpQuickActions(){
 const cfg=state.data?.sector;if(cfg?.store_type!=='confectionery')return '';
 const actions=[];
 if(cfg.features?.sector_orders&&can('owner','manager','seller'))actions.push(btn('plus','Buyurtma olish','qp-order'));
 if(can('owner','manager')&&state.data?.features?.finance!==false)actions.push(btn('wallet','Xarajat kiritish','new-expense','secondary'));
 if(can('owner','manager','seller','warehouse'))actions.push(btn('clock','Ishga keldim','wf-self-in','secondary'),btn('clock','Ishdan ketdim','wf-self-out','secondary'));
 if(can('owner'))actions.push('<button class="btn secondary" data-a="nav" data-v="team">Xodimlar / davomat / sabab</button>');
 return '<div class="panel panelpad mb"><h3>QANDOLAT PRO — Tezkor amallar</h3><div class="actions" style="display:flex;flex-wrap:wrap;gap:10px">'+actions.join('')+'</div></div>';
}
function confectioneryWorkspace(){
 const cards=[['sector','cube','Ishlab chiqarish va buyurtmalar','Ish rejalari, tort buyurtmalari va ishlab chiqarish holati'],['inventory','truck','Xomashyo ombori','Un, shakar, tuxum, yog‘ kirimi'],['products','cube','Tayyor mahsulotlar','Mahsulot katalogi va qoldiq'],['lots','clock','Partiyalar va yaroqlilik','Partiyalar nazorati'],['customers','users','Do‘konlar / mijozlar','Mahsulot oluvchi do‘konlarni mijoz sifatida yuritish'],['debts','wallet','Qarz daftari','Nasiya va to‘lovlar'],['returns','receipt','Qaytarilgan pishiriqlar','Rasmiy savdolarni qaytarish'],['deliveries','truck','Yetkazib berish','Yetkazib berish amallari'],['pos','cart','POS kassa','Naqd va nasiya savdo'],['sales-history','receipt','Cheklar va savdo tarixi','Rasmiy sotuvlar tarixi'],['team','users','Xodimlar va oylik','Davomat va ish jadvali'],['finance','wallet','Moliya','Kirim, chiqim va hisob-kitob'],['telegram','megaphone','Telegram hisobotlari','Hisobot sozlamalari']];
 return '<div class="panel panelpad mb"><h3>QANDOLAT PRO — sex ish maydoni</h3><p class="subtitle">Mavjud MEZON bo‘limlariga tezkor o‘tish. Ishlab chiqarish buyurtmasi omborni avtomatik o‘zgartirmaydi; rasmiy kirim va savdoni tegishli bo‘limda bajaring.</p><div class="grid-half mt">'+cards.filter(([v])=>{const m=menus.find(x=>x[0]===v);return m&&canMenu(m)}).map(([v,i,n,d])=>'<button type="button" class="btn secondary" style="height:auto;min-height:56px;text-align:left;justify-content:flex-start;white-space:normal" data-a="nav" data-v="'+esc(v)+'">'+ico(i,20)+'<span><b>'+esc(n)+'</b><small style="display:block;color:var(--muted)">'+esc(d)+'</small></span></button>').join('')+'</div></div>';
}

const qp3={data:null,key:null,day:null};
function qp3Key(){return [session?.user?.id,state.storeId,state.branchId].join(':')}
async function qp3Load(){
 qp3.data=null;qp3.key=null;
 if(state.data?.sector?.store_type!=='confectionery'||!sectorFeature().sector_production||!can('owner','manager'))return;
 const key=qp3Key(),day=qp3.day||new Date().toLocaleDateString('sv-SE',{timeZone:'Asia/Tashkent'});
 const data=await request('/v31/qandolat?day='+encodeURIComponent(day));
 if(qp3Key()===key){qp3.data=data;qp3.key=key;qp3.day=day}
}
function qp3Page(){
 if(!can('owner','manager')||!sectorFeature().sector_production)return '';
 const d=qp3.key===qp3Key()?qp3.data:null;
 if(!d)return '<div class="panel panelpad mt"><h3>QANDOLAT PRO 3.0</h3><button class="btn secondary" data-a="qp3-refresh">Ishlab chiqarishni ochish</button></div>';
 const products=d.products||[], choices=products.map(p=>[p.id,p.name+' ('+p.unit+') — '+fmt(p.stock)]), names=new Map(products.map(p=>[p.id,p.name]));
 const recipes=d.recipes||[], plans=d.plans||[];
 const validRecipes=recipes.filter(r=>r.valid);
 const form=(name,body,label)=>'<form id="'+name+'" class="panel panelpad mt">'+body+'<button class="btn mt" type="submit">'+label+'</button></form>';
 const ingredient='<div class="grid-half qp3-ingredient">'+selField('ingredient','Xomashyo',[['','Tanlang'],...choices],'')+formField('quantity','Retsept uchun miqdor','number','',{min:0.000001,step:'any',required:true})+'</div>';
 let html='<div class="panel panelpad mt"><h3>Bugun nima pishiramiz?</h3><div class="actions"><input class="input" style="max-width:190px" id="qp3-day" type="date" value="'+esc(d.day)+'"><button class="btn secondary" data-a="qp3-refresh">Ko‘rish</button></div></div>';
 html+=form('qp3-recipe','<h3>Smart retsept</h3>'+selField('output_id','Tayyor mahsulot',choices,'')+formField('yield_qty','Retseptdan chiqadigan mahsulot miqdori','number',1,{min:0.000001,step:'any',required:true})+'<div id="qp3-ingredients">'+ingredient+'</div><button type="button" class="btn secondary" data-a="qp3-add">+ Xomashyo qo‘shish</button><button type="button" class="btn secondary" data-a="qp3-remove">Oxirgi qatorni olib tashlash</button><p class="subtitle">Miqdorlar mahsulot katalogidagi o‘lchov birligida. Saqlash mavjud retseptni yangilaydi, eski rejalar retsepti o‘zgarmaydi.</p>','Retseptni saqlash');
 html+='<div class="panel mt"><div class="panel-head"><h3>Retseptlar va xomashyo tannarxi</h3></div>'+table(['MAHSULOT','CHIQISH','XOMASHYO','BIRLIK TANNARXI (TAXMINIY)'],recipes.map(r=>'<tr><td>'+esc(names.get(r.output_id)||'Faol emas')+'</td><td>'+fmt(r.yield_qty)+'</td><td>'+r.ingredients.map(x=>esc(names.get(x.product_id)||'Faol emas')+': '+fmt(x.quantity)).join('<br>')+'</td><td>'+(r.preview?som(r.preview.unit_cost):'Tekshiring')+'</td></tr>'))+'</div>';
 if(validRecipes.length)html+=form('qp3-plan','<h3>Ishlab chiqarish rejasi</h3>'+selField('output_id','Retsept',validRecipes.map(r=>[r.output_id,names.get(r.output_id)]),'')+formField('quantity','Reja miqdori','number',1,{min:0.000001,step:'any',required:true})+'<p class="subtitle">Reja sanasi: '+esc(d.day)+'. Ombor hozircha o‘zgarmaydi.</p>','Rejani saqlash');
 html+='<div class="panel mt"><div class="panel-head"><h3>Kunlik rejalar va bajarilgan ishlar</h3></div>'+table(['MAHSULOT','REJA','HOLAT','HAQIQIY MIQDOR','JAMI TANNARX','AMAL'],plans.map(p=>'<tr><td>'+esc(p.output_name)+'</td><td>'+fmt(p.planned_qty)+'</td><td>'+badge(p.status==='completed'?'Tayyor':'Rejada')+'</td><td>'+fmt(p.actual_qty||0)+'</td><td>'+(p.total_cost===null?'—':som(p.total_cost))+'</td><td>'+(p.status==='planned'?'<button class="btn sm" data-a="qp3-complete" data-id="'+esc(p.id)+'">Yakunlash</button>':'Birlik: '+som(p.unit_cost))+'</td></tr>'))+'</div>';
 return html;
}
async function qp3Action(el,a){
 if(!a.startsWith('qp3-'))return false;
 if(!can('owner','manager')||state.data?.sector?.store_type!=='confectionery'||!sectorFeature().sector_production)throw Error('Ruxsat yo‘q');
 if(a==='qp3-refresh'){qp3.day=document.getElementById('qp3-day')?.value||qp3.day;await qp3Load();render();return true}
 if(a==='qp3-add'){const box=document.getElementById('qp3-ingredients');if(box.children.length>=100)return true;const node=box.firstElementChild.cloneNode(true);node.querySelectorAll('input,select').forEach(i=>i.value='');box.append(node);return true}
 if(a==='qp3-remove'){const box=document.getElementById('qp3-ingredients');if(box.children.length>1)box.lastElementChild.remove();return true}
 if(a==='qp3-complete'){
  const p=qp3.data?.plans.find(x=>x.id===el.dataset.id);if(!p)throw Error('Reja topilmadi');
  const dialog=document.createElement('dialog');dialog.style.cssText='width:min(520px,94vw);max-height:85vh;overflow:auto;background:var(--surface);color:var(--text);border:1px solid var(--stroke);border-radius:12px;padding:20px';
  dialog.innerHTML='<form id="qp3-finish" data-id="'+esc(p.id)+'"><h3>Ishlab chiqarishni yakunlash</h3><p>'+esc(p.output_name)+' — xomashyo reja miqdoriga ko‘ra sarflanadi.</p>'+formField('actual_qty','Haqiqiy tayyor mahsulot','number',p.planned_qty,{min:0.000001,step:'any',required:true})+[['labor','Ish haqi'],['electricity','Elektr'],['gas','Gaz'],['packaging','Qadoqlash'],['other','Boshqa ishlab chiqarish xarajati']].map(([k,n])=>formField(k,n+' (so‘m)','number',0,{min:0,step:'any',required:true})).join('')+'<p class="subtitle">Xomashyo chiqimi va tayyor mahsulot kirimi birgalikda tasdiqlanadi.</p><button type="submit" class="btn">Tasdiqlash</button> <button type="button" class="btn secondary" id="qp3-close">Bekor qilish</button></form>';
  document.body.append(dialog);dialog.addEventListener('close',()=>dialog.remove());dialog.querySelector('#qp3-close').onclick=()=>dialog.close();dialog.showModal();return true
 }
 return false;
}
document.addEventListener('submit',async e=>{
 const f=e.target;if(!['qp3-recipe','qp3-plan','qp3-finish'].includes(f.id))return;
 e.preventDefault();const b=f.querySelector('[type=submit]');if(b.disabled)return;b.disabled=true;
 try{
  if(!navigator.onLine)throw Error('Ishlab chiqarish amali uchun internet kerak');
  const fd=new FormData(f),v=Object.fromEntries(fd.entries());
  if(f.id==='qp3-recipe')await request('/v31/qandolat/recipe',{method:'PUT',body:{output_id:v.output_id,yield_qty:Number(v.yield_qty),ingredients:fd.getAll('ingredient').map((product_id,i)=>({product_id,quantity:Number(fd.getAll('quantity')[i])}))}});
  if(f.id==='qp3-plan')await request('/v31/qandolat/plan',{method:'POST',body:{output_id:v.output_id,day:qp3.data.day,quantity:Number(v.quantity)}});
  if(f.id==='qp3-finish'){await request('/v31/qandolat/plan/'+encodeURIComponent(f.dataset.id)+'/complete',{method:'POST',body:Object.fromEntries(Object.entries(v).map(([k,val])=>[k,Number(val)]))});f.closest('dialog').close();await load()}
  await qp3Load();render();toast('QANDOLAT ma’lumotlari saqlandi')
 }catch(err){toast(err.message,true)}finally{b.disabled=false}
});

function sectorPage(){
 const cfg=state.data?.sector||{};
 if(!cfg.supported)return head('Soha markazi','Bu do‘konga maxsus sektor profili tanlanmagan')+empty('Maxsus profil yo‘q');
 const enabled=cfg.features?.sector_orders;
 return head(cfg.label+' — boshqaruv','Do‘kon turiga mos buyurtmalar, ishlab chiqarish va xizmatlar',
 btn('refresh','Yangilash','sector-refresh','secondary'))+
 (cfg.store_type==='confectionery'?qpQuickActions()+confectioneryWorkspace()+qp3Page():'')+
 '<div class="stats-grid">'+stat('Buyurtmalar',sectorState.orders.length,'Joriy ro‘yxat','receipt')+
 stat('Jarayonda',sectorState.orders.filter(x=>x.status==='in_progress').length,'Ishlab chiqarish / xizmat','clock')+
 stat('Qolgan to‘lov',som(sectorState.orders.reduce((s,x)=>s+Math.max(0,num(x.total)-num(x.advance)),0)),'Buyurtma bo‘yicha qayd','wallet')+
 stat('Tayyor',sectorState.orders.filter(x=>x.status==='ready').length,'Topshirish uchun','check')+'</div>'+
 '<div class="panel mt"><div class="panel-head"><div><h3>Ushbu do‘kon modullari</h3><p>Super Admin tomonidan belgilanadi</p></div></div><div class="panel-body" style="display:flex;flex-wrap:wrap;gap:8px">'+
 Object.entries(cfg.features||{}).filter(([key,v])=>v).map(([key])=>badge(esc(SECTOR_FEATURE_NAMES[key]||key),'blue')).join('')+'</div></div>'+
 (!enabled?'<div class="notice-strip mt">Buyurtmalar markazi Super Admin tomonidan o‘chirilgan.</div>':
 sectorForm()+'<div class="panel mt"><div class="panel-head"><div><h3>Buyurtmalar tarixi</h3><p>Do‘konning buyurtmalari boshqa do‘konlardan ajratilgan</p></div></div>'+
 table(['BUYURTMA','MIJOZ','MIQDOR','O‘LCHAM / RULON','SUMMA / AVANS','STATUS'],sectorState.orders.map(x=>
 '<tr><td><b>'+esc(x.kind)+'</b><small>'+dt(x.created_at)+'</small></td><td>'+esc(x.customer_name)+'</td>'+
 '<td>'+fmt(x.quantity)+' '+esc(x.unit)+'</td>'+
 '<td>'+[x.length_m?fmt(x.length_m)+' m':'',x.width_m?fmt(x.width_m)+' m':'',x.roll_code||''].filter(Boolean).map(esc).join(' × ')+'</td>'+
 '<td>'+som(x.total)+'<small>Avans: '+som(x.advance)+'</small></td>'+
 '<td>'+(can('owner','manager')?'<select class="storeselect" data-sector-status="'+esc(x.id)+'">'+opts([['new','Yangi'],['in_progress','Jarayonda'],['ready','Tayyor'],['completed','Topshirildi'],['cancelled','Bekor qilingan']],x.status)+'</select>':esc(x.status))+'</td></tr>'))+'</div>');
}
async function refreshSector(){
 if(state.data?.sector?.store_type==='confectionery'&&sectorFeature().sector_production&&can('owner','manager')){try{await qp3Load()}catch(e){console.warn('QANDOLAT:',e.message)}}
 if(!sectorAvailable()||!sectorFeature().sector_orders){sectorState.orders=[];return}
 const r=await request('/v11/sector/orders');
 sectorState.orders=r.items||[];
}
async function sectorAction(el,a){
 if(a==='qp-order'){
  if(state.data?.sector?.store_type!=='confectionery'||!sectorFeature().sector_orders||!can('owner','manager','seller'))throw Error('Ruxsat yo‘q');
  state.view='sector';state.mobileNav=false;await refreshSector();render();
  document.getElementById('sector-order-form')?.scrollIntoView({block:'center'});document.querySelector('#sector-order-form [name=customer_name]')?.focus();return true;
 }
 if(await qp3Action(el,a))return true;
 if(a==='sector-refresh'){await refreshSector();render();return true}
 return false;
}
async function sectorSubmit(form){
 const x=Object.fromEntries(new FormData(form).entries());
 const body={kind:x.kind,customer_name:x.customer_name,description:x.description||'',
   quantity:Number(x.quantity),unit:x.unit,total:Number(x.total),advance:Number(x.advance)};
 if(state.data?.sector?.store_type==='kilyonka'){
   for(const k of ['length_m','width_m','thickness_mm'])body[k]=x[k]?Number(x[k]):null;
   body.roll_code=x.roll_code||'';
 }
 if(!navigator.onLine)throw Error('Buyurtma uchun internet kerak');
 await request('/v11/sector/orders',{method:'POST',body});
 await refreshSector();render();toast('Buyurtma saqlandi');
}
function sectorAdminToggles(shop){
 const cfg=shop?.sector;
 if(!cfg?.supported)return '';
 return '<div class="mt"><h4>'+esc(cfg.label)+' — maxsus modullar</h4><p class="subtitle">Faqat shu biznesga mos funksiyalar</p>'+
 (cfg.available_features||[]).map(key=>'<label class="feature-toggle"><span><b>'+esc(SECTOR_FEATURE_NAMES[key]||key)+
 '</b></span><input type="checkbox" name="sec_'+esc(key)+'" '+(cfg.features?.[key]?'checked':'')+'></label>').join('')+
 '</div>';
}
async function sectorSaveAdmin(storeId,x){
 const shop=state.data?.platform?.find(s=>s.id===storeId),cfg=shop?.sector;
 if(!cfg?.supported)return;
 const features=Object.fromEntries(cfg.available_features.map(k=>[k,!!x['sec_'+k]]));
 await request('/v11/platform/stores/'+encodeURIComponent(storeId)+'/sectors',{method:'PUT',body:{features}});
}
