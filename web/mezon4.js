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
  '<div class="panel mt"><div class="panel-head"><div><h3>Xodimlar davomati</h3><p>Kelish-ketish, sana va xodim holati</p></div></div><div class="panel-body"><div class="actions"><button class="btn sm secondary" data-a="mezon4-checkin">Ishga keldim</button><button class="btn sm secondary" data-a="mezon4-checkout">Ishdan ketdim</button></div></div>'+table(['XODIM','LAVOZIM','KELDI','KETDI','HOLAT'],(mezon4.attendance?.items||[]).map(x=>'<tr><td>'+esc(x.full_name)+'</td><td>'+esc(x.role)+'</td><td>'+(x.started_at?dt(x.started_at):'—')+'</td><td>'+(x.ended_at?dt(x.ended_at):'—')+'</td><td>'+esc(x.status==='working'?'Ishda':x.status==='completed'?'Ketgan':'Kelmagan')+'</td></tr>'))+'</div>'+ 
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
  if(a==='mezon4-checkin'||a==='mezon4-checkout'){await request('/v10/attendance/'+(a==='mezon4-checkin'?'check-in':'check-out'),{method:'POST',body:{}});await loadMezon4();render();toast('Davomat yangilandi');return true}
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
