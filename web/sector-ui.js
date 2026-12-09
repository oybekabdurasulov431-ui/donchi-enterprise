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
function confectioneryWorkspace(){
 const cards=[['sector','cube','Ishlab chiqarish va buyurtmalar','Ish rejalari, tort buyurtmalari va ishlab chiqarish holati'],['inventory','truck','Xomashyo ombori','Un, shakar, tuxum, yog‘ kirimi'],['products','cube','Tayyor mahsulotlar','Mahsulot katalogi va qoldiq'],['lots','clock','Partiyalar va yaroqlilik','Partiyalar nazorati'],['customers','users','Do‘konlar / mijozlar','Mahsulot oluvchi do‘konlarni mijoz sifatida yuritish'],['debts','wallet','Qarz daftari','Nasiya va to‘lovlar'],['returns','receipt','Qaytarilgan pishiriqlar','Rasmiy savdolarni qaytarish'],['deliveries','truck','Yetkazib berish','Yetkazib berish amallari'],['pos','cart','POS kassa','Naqd va nasiya savdo'],['sales-history','receipt','Cheklar va savdo tarixi','Rasmiy sotuvlar tarixi'],['team','users','Xodimlar va oylik','Davomat va ish jadvali'],['finance','wallet','Moliya','Kirim, chiqim va hisob-kitob'],['telegram','megaphone','Telegram hisobotlari','Hisobot sozlamalari']];
 return '<div class="panel panelpad mb"><h3>QANDOLAT PRO — sex ish maydoni</h3><p class="subtitle">Mavjud MEZON bo‘limlariga tezkor o‘tish. Ishlab chiqarish buyurtmasi omborni avtomatik o‘zgartirmaydi; rasmiy kirim va savdoni tegishli bo‘limda bajaring.</p><div class="grid-half mt">'+cards.filter(([v])=>{const m=menus.find(x=>x[0]===v);return m&&canMenu(m)}).map(([v,i,n,d])=>'<button type="button" class="btn secondary" style="height:auto;min-height:56px;text-align:left;justify-content:flex-start;white-space:normal" data-a="nav" data-v="'+esc(v)+'">'+ico(i,20)+'<span><b>'+esc(n)+'</b><small style="display:block;color:var(--muted)">'+esc(d)+'</small></span></button>').join('')+'</div></div>';
}
function sectorPage(){
 const cfg=state.data?.sector||{};
 if(!cfg.supported)return head('Soha markazi','Bu do‘konga maxsus sektor profili tanlanmagan')+empty('Maxsus profil yo‘q');
 const enabled=cfg.features?.sector_orders;
 return head(cfg.label+' — boshqaruv','Do‘kon turiga mos buyurtmalar, ishlab chiqarish va xizmatlar',
 btn('refresh','Yangilash','sector-refresh','secondary'))+
 (cfg.store_type==='confectionery'?confectioneryWorkspace():'')+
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
 if(!sectorAvailable()||!sectorFeature().sector_orders){sectorState.orders=[];return}
 const r=await request('/v11/sector/orders');
 sectorState.orders=r.items||[];
}
async function sectorAction(el,a){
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
