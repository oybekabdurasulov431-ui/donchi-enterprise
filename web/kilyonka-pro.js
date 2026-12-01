/* MEZON Kilyonka Sex Pro. All functions are gated by store_type and permissions. */
const kilyonkaState={rolls:[],cuts:[],quality:[],loaded:false,error:'',tab:'rolls'};
const KILYONKA_MODULES=[
 ['Rulonlar markazi','sector_rolls','rolls','Rulon kodi, eni, qalinligi, metr qoldig‘i','cube'],
 ['Smart kesim','sector_cutting','cut','Metr / m² hisoblash, qoldiq kamaytirish','grid'],
 ['Ishlab chiqarish','sector_production','production','Tayyor rulonni ro‘yxatga olish','truck'],
 ['Xomashyo ombori',null,'inventory','Kirim, qoldiq va mavjud mahsulotlar','cube'],
 ['Optom/chakana POS',null,'pos','Savdo va chek chiqarish','cart'],
 ['Buyurtmalar markazi','sector_orders','sector','Avans va tayyorlash holati','receipt'],
 ['Smart tannarx','sector_rolls','cost','Rulon/kesimning qayd qilingan tannarxi','chart'],
 ['Mijozlar 360°',null,'customers','Mijoz va qarzlar','users'],
 ['Korxonalar 360°',null,'companies','Yetkazib beruvchilar va qarzlar','truck'],
 ['Sifat nazorati','sector_quality','quality','Brak / tekshiruv jurnali','shield'],
 ['Xodimlar',null,'team','Davomat va rollar','users'],
 ['Yetkazib berish','sector_delivery','deliveries','Yetkazish holati','truck'],
 ['Kassa va moliya',null,'finance','Kassa, to‘lovlar va xarajatlar','wallet'],
 ['Smart hisobotlar',null,'analytics','Savdo va ombor tahlili','chart'],
 ['Audit va backup',null,'mezon4','O‘zgarishlar va eksport nazorati','shield']
];
function isKilyonka(){return state.data?.store_type==='kilyonka'}
function kilyonkaAvailable(feature){return !feature||state.data?.sector?.features?.[feature]===true}
function kilyonkaNavigation(key){
 return ['rolls','cut','production','quality','cost'].includes(key);
}
function kilyonkaSelect(label,id){
 const optsArr=kilyonkaState.rolls.map(r=>[r.id,r.code+' · '+fmt(r.remaining_m)+' m']);
 return selField(id,label,optsArr,optsArr[0]?.[0]||'');
}
function kilyonkaRollForm(production){
 return '<form id="kilyonka-roll-form" class="pa-form" data-production="'+(production?'1':'0')+'">'+
  '<div class="grid-half">'+
  formField('code','Rulon kodi','text','',{required:true})+
  formField('batch','Partiya kodi','text','')+
  formField('length_m','Rulon uzunligi (m)','number','',{min:0.001,step:'any',required:true})+
  formField('width_m','Rulon eni (m)','number','',{min:0.001,step:'any',required:true})+
  formField('thickness_mm','Qalinlik (mm)','number','',{min:0.001,step:'any',required:true})+
  formField('weight_kg','Vazni (kg)','number',0,{min:0,step:'any'})+
  formField('color','Rangi','text','')+
  formField('cost_total','Jami tannarx (so‘m)','number',0,{min:0,step:'any'})+'</div>'+
  '<button type="submit" class="btn">'+(production?'Ishlab chiqarilgan rulonni kirim qilish':'Rulonni ro‘yxatga olish')+'</button></form>';
}
function kilyonkaCutForm(){
 const roll=kilyonkaState.rolls[0];
 return !roll?empty('Avval rulon kiriting','Smart Kesim uchun rulon mavjud bo‘lishi kerak'):
 '<form id="kilyonka-cut-form" class="pa-form">'+
 kilyonkaSelect('Kesiladigan rulon','roll_id')+
 formField('length_m','Kesim uzunligi (m)','number','',{min:0.001,step:'any',required:true})+
 formField('note','Kesim izohi','text','')+
 '<button type="submit" class="btn">Kesimni tasdiqlash va qoldiqdan ayirish</button></form>';
}
function kilyonkaQualityForm(){
 return !kilyonkaState.rolls.length?empty('Sifat nazorati uchun rulon kerak'):
 '<form id="kilyonka-quality-form" class="pa-form">'+
 kilyonkaSelect('Rulon','roll_id')+
 selField('result','Sifat natijasi',[['pass','Sifatli'],['hold','Tekshiruvda'],['reject','Brak']],'pass')+
 formField('note','Izoh','text','')+
 '<button type="submit" class="btn">Sifat natijasini saqlash</button></form>';
}
function kilyonkaPanelContent(){
 const tab=kilyonkaState.tab;
 const rolls=kilyonkaState.rolls;
 const canEdit=can('owner','manager','warehouse');
 if(tab==='rolls')return (canEdit?kilyonkaRollForm(false):'')+
 table(['RULON','PARTIYA','O‘LCHAM','QOLDIQ','RANG','TANNARX'],
 rolls.map(r=>'<tr><td><b>'+esc(r.code)+'</b></td><td>'+esc(r.batch||'—')+'</td><td>'+fmt(r.width_m)+' m · '+fmt(r.thickness_mm)+' mm</td>'+
 '<td><b>'+fmt(r.remaining_m)+' m</b><small>'+fmt(r.remaining_m*r.width_m)+' m²</small></td>'+
 '<td>'+esc(r.color||'—')+'</td><td>'+som(r.cost_total)+'</td></tr>'));
 if(tab==='production')return '<div class="notice-strip mb">Ishlab chiqarilgan tayyor rulon kiritiladi. Xomashyo avtomatik hisobdan chiqarilmaydi; sarfni Ombor orqali alohida rasmiylashtiring.</div>'+
 (canEdit?kilyonkaRollForm(true):'Sizda kirim ruxsati yo‘q');
 if(tab==='cut')return '<div class="notice-strip mb">Kesim bitta transaction ichida saqlanadi, kesilgan metr rulon qoldig‘idan ayriladi. POS savdosi avtomatik yaratilmaydi.</div>'+
 (canEdit?kilyonkaCutForm():'')+
 table(['RULON','KESIM','MAYDON','TAXMINIY TANNARX','SANA'],kilyonkaState.cuts.map(x=>
 '<tr><td>'+esc(x.roll_code)+'</td><td>'+fmt(x.length_m)+' m</td><td>'+fmt(x.area_m2)+' m²</td>'+
 '<td>'+som(x.estimated_cost)+'</td><td>'+dt(x.created_at)+'</td></tr>'));
 if(tab==='quality')return (canEdit?kilyonkaQualityForm():'')+
 table(['RULON','NATIJA','IZOH','SANA'],kilyonkaState.quality.map(x=>
 '<tr><td>'+esc(x.roll_code)+'</td><td>'+esc(x.result==='pass'?'Sifatli':x.result==='reject'?'Brak':'Tekshiruvda')+'</td><td>'+esc(x.note)+'</td><td>'+dt(x.created_at)+'</td></tr>'));
 if(tab==='cost')return table(['RULON','JAMI TANNARX','METR TANNARXI','QOLGAN QIYMAT'],
 rolls.map(r=>'<tr><td>'+esc(r.code)+'</td><td>'+som(r.cost_total)+'</td><td>'+som(r.cost_total/r.initial_m)+'</td>'+
 '<td>'+som(r.remaining_m/r.initial_m*r.cost_total)+'</td></tr>'))+
 '<div class="alert mt">Bu rulonga kiritilgan tannarx bo‘yicha hisob. Ish haqi, elektr, brak va boshqa xarajatlar avtomatik qo‘shilmagan.</div>';
 return empty('Bo‘lim topilmadi');
}
function kilyonkaPage(){
 if(!isKilyonka())return dashboard();
 const cfg=state.data?.sector||{},d=state.data||{},stats=d.stats||{};
 const rolls=kilyonkaState.rolls, cutMeters=kilyonkaState.cuts.reduce((s,x)=>s+num(x.length_m),0);
 const cards=KILYONKA_MODULES.filter(([name,feature,target])=>{
    if(!kilyonkaAvailable(feature))return false;
    if(kilyonkaNavigation(target))return true;
    const menu=menus.find(m=>m[0]===target);
    return menu?canMenu(menu):target==='sector'&&cfg.features?.sector_orders;
 });
 return head('Kilyonka Sex Pro','Rulon, kesim, ishlab chiqarish, buyurtmalar va moliya boshqaruvi',
 btn('refresh','Yangilash','kilyonka-refresh','secondary'))+
 '<div class="dash-welcome"><div class="dash-welcome-copy"><span class="dash-welcome-kicker">MEZON · KILYONKA SEX PRO</span><h2>Sex boshqaruvi bir joyda</h2><p>Faqat Kilyonka faoliyatidagi do‘kon uchun maxsus panel.</p></div><div class="dash-welcome-mark">'+ico('cube',34)+'</div></div>'+
 '<div class="stats-grid">'+stat('Rulonlar',rolls.length,'Ro‘yxatga olingan','cube')+
 stat('Metr qoldiq',fmt(rolls.reduce((s,x)=>s+num(x.remaining_m),0)),'Rulon ombori','cube')+
 stat('Kesilgan metr',fmt(cutMeters),'So‘nggi 300 kesim','grid')+
 stat('Savdo',som(stats.today||0),'Bugungi POS','wallet')+
 stat('Nasiya',som(stats.debt||0),'Mijozlar qarzi','wallet')+'</div>'+
 '<div class="panel mt"><div class="panel-head"><div><h3>15 ta biznes moduli</h3><p>Super Admin faollashtirgan va foydalanuvchiga ruxsat etilgan bo‘limlar</p></div></div>'+
 '<div class="panel-body"><div class="grid-half">'+cards.map(([name,feature,target,desc,icon])=>
 '<button class="btn secondary" style="min-height:72px;text-align:left;white-space:normal" data-a="kilyonka-open" data-v="'+esc(target)+'">'+
 ico(icon,19)+' <b>'+esc(name)+'</b><small style="display:block;margin-top:5px">'+esc(desc)+'</small></button>').join('')+'</div></div></div>'+
 (kilyonkaState.error?'<div class="alert mt">'+esc(kilyonkaState.error)+'</div>':'')+
 (kilyonkaNavigation(kilyonkaState.tab)&&kilyonkaAvailable(kilyonkaState.tab==='quality'?'sector_quality':kilyonkaState.tab==='production'?'sector_production':kilyonkaState.tab==='cut'?'sector_cutting':'sector_rolls')?
 '<div class="panel mt"><div class="panel-head"><div><h3>'+esc(KILYONKA_MODULES.find(x=>x[2]===kilyonkaState.tab)?.[0]||'Kilyonka')+'</h3></div></div>'+
 '<div class="panel-body">'+kilyonkaPanelContent()+'</div></div>':'')+mezon5Dashboard();
}
async function refreshKilyonka(){
 if(!isKilyonka()||!navigator.onLine)return;
 const cfg=state.data.sector?.features||{};
 const jobs=[];
 kilyonkaState.error='';
 if(cfg.sector_rolls)jobs.push(request('/v12/kilyonka/rolls').then(x=>kilyonkaState.rolls=x.items||[]));
 else kilyonkaState.rolls=[];
 if(cfg.sector_cutting)jobs.push(request('/v12/kilyonka/cuts').then(x=>kilyonkaState.cuts=x.items||[]));
 else kilyonkaState.cuts=[];
 if(cfg.sector_quality)jobs.push(request('/v12/kilyonka/quality').then(x=>kilyonkaState.quality=x.items||[]));
 else kilyonkaState.quality=[];
 const results=await Promise.allSettled(jobs);
 if(results.some(x=>x.status==='rejected'))kilyonkaState.error='Ayrim Kilyonka ma’lumotlari yuklanmadi';
 kilyonkaState.loaded=true;
 await mezon5Load();
}
async function kilyonkaAction(el,a){
 if(!isKilyonka())return false;
 if(a==='kilyonka-refresh'){await refreshKilyonka();render();return true}
 if(a==='kilyonka-open'){
   const target=el.dataset.v;
   if(kilyonkaNavigation(target)){kilyonkaState.tab=target;render();return true}
   const menu=menus.find(m=>m[0]===target);
   if(menu&&canMenu(menu)){state.view=target;if(target==='sector')await refreshSector();render()}
   return true;
 }
 return false;
}
async function kilyonkaSubmit(form){
 if(!isKilyonka()||!navigator.onLine)throw Error('Ushbu amal uchun internet kerak');
 const x=Object.fromEntries(new FormData(form).entries());
 if(form.id==='kilyonka-roll-form'){
   const payload={code:x.code,batch:x.batch,length_m:Number(x.length_m),width_m:Number(x.width_m),
    thickness_mm:Number(x.thickness_mm),weight_kg:Number(x.weight_kg||0),color:x.color,
    cost_total:Number(x.cost_total||0),source:form.dataset.production==='1'?'production':'received'};
   await request('/v12/kilyonka/rolls',{method:'POST',body:payload});
 }else if(form.id==='kilyonka-cut-form'){
   await request('/v12/kilyonka/cuts',{method:'POST',
    body:{roll_id:x.roll_id,length_m:Number(x.length_m),note:x.note,client_id:id()}});
 }else if(form.id==='kilyonka-quality-form'){
   await request('/v12/kilyonka/quality',{method:'POST',body:{roll_id:x.roll_id,result:x.result,note:x.note}});
 }
 await refreshKilyonka();render();toast('Kilyonka sexi ma’lumotlari saqlandi');
}
