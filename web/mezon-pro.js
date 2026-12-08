/* MEZON Pro: Hisobot markazi va Kassa kirim-chiqimi. */
const PRO={views:['pro-reports','cash-ops'],report:null,period:'30',start:'',end:'',cash:null,loading:false,kind:'out'};
function proIsoDate(d){return d.getFullYear()+'-'+String(d.getMonth()+1).padStart(2,'0')+'-'+String(d.getDate()).padStart(2,'0')}
function proRange(p){const t=new Date(),e=new Date(t);let s=new Date(t);
  if(p==='today'){}else if(p==='7'){s.setDate(t.getDate()-6)}else if(p==='30'){s.setDate(t.getDate()-29)}else if(p==='90'){s.setDate(t.getDate()-89)}
  else if(p==='month'){s=new Date(t.getFullYear(),t.getMonth(),1)}
  else if(p==='prevmonth'){s=new Date(t.getFullYear(),t.getMonth()-1,1);e.setTime(new Date(t.getFullYear(),t.getMonth(),0).getTime())}
  return [proIsoDate(s),proIsoDate(e)]}
function proPct(v){if(v===null||v===undefined)return 'Oldingi davr: ma’lumot yo‘q';return `<b>${v>=0?'▲ +':'▼ −'}${Math.abs(v)}%</b> oldingi davrga nisbatan`}
function proDl(name,rows){const csv='﻿'+rows.map(r=>r.map(c=>{const s=String(c??'');return /[",;\n]/.test(s)?'"'+s.replace(/"/g,'""')+'"':s}).join(';')).join('\r\n');const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));a.download=name;document.body.appendChild(a);a.click();setTimeout(()=>{URL.revokeObjectURL(a.href);a.remove()},500)}
function proOffline(){return navigator.onLine?'':`<div class="alert mb">${ico('alert',16)} Bu bo‘lim internet orqali ishlaydi. Ulanish tiklangach «Yangilash»ni bosing.</div>`}

async function proLoad(view=state.view){
 if(!navigator.onLine)return;PRO.loading=true;
 try{
  if(view==='pro-reports'){if(!PRO.start)[PRO.start,PRO.end]=proRange(PRO.period);PRO.report=await request('/v17/reports/summary?start='+PRO.start+'&end='+PRO.end)}
  if(view==='cash-ops')PRO.cash=await request('/v17/shifts/cash');
 }finally{PRO.loading=false}
}
/* ---------- charts ---------- */
function proDailyChart(days){
  if(!days.length)return empty();
  const w=760,h=240,p=34,n=days.length,max=Math.max(1,...days.map(d=>Math.max(d.revenue,d.net_profit))),min=Math.min(0,...days.map(d=>d.net_profit));
  const span=max-min||1,y=v=>h-p-(v-min)/span*(h-2*p),bw=Math.max(2,(w-2*p)/n*.62),x=i=>p+(i+.5)*(w-2*p)/n;
  const bars=days.map((d,i)=>`<rect x="${(x(i)-bw/2).toFixed(1)}" y="${Math.min(y(d.revenue),y(0)).toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.abs(y(0)-y(d.revenue)).toFixed(1)}" rx="2" fill="var(--accent)" opacity=".85"><title>${esc(d.date)}: ${esc(som(d.revenue))} · ${d.count} chek</title></rect>`).join('');
  const line=days.map((d,i)=>(i?'L':'M')+x(i).toFixed(1)+' '+y(d.net_profit).toFixed(1)).join(' ');
  const step=Math.ceil(n/8),labels=days.map((d,i)=>i%step===0||i===n-1?`<text x="${x(i).toFixed(1)}" y="${h-10}" text-anchor="middle" font-size="10" fill="var(--muted)">${esc(d.date.slice(5).split('-').reverse().join('.'))}</text>`:'').join('');
  return `<svg class="chart" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" role="img" aria-label="Kunlik tushum va sof foyda"><line x1="${p}" x2="${w-p}" y1="${y(0)}" y2="${y(0)}" stroke="var(--stroke)"/>${bars}<path d="${line}" fill="none" stroke="var(--amber)" stroke-width="2.2"/>${labels}</svg>
  <div class="legend"><span class="dot"></span> Sof tushum <span class="dot" style="background:var(--amber);margin-left:12px"></span> Sof foyda</div>`}
function proMiniBars(list,label,val){const max=Math.max(1,...list.map(val));return `<div class="bars" style="height:170px;gap:4px">${list.map(x=>`<div class="baritem" title="${esc(label(x))}: ${esc(som(val(x)))}"><div class="bar" style="height:${Math.max(2,val(x)/max*120)}px;width:70%"></div><span style="font-size:9px">${esc(label(x))}</span></div>`).join('')}</div>`}

/* ---------- 1. Hisobot markazi ---------- */
function proReportsPage(){
  const r=PRO.report,t=r?.totals||{},c=r?.compare||{};
  const presets=[['today','Bugun'],['7','7 kun'],['30','30 kun'],['month','Bu oy'],['prevmonth','O‘tgan oy'],['90','90 kun']];
  const bar=`<div class="panel panelpad mb"><div style="display:flex;gap:8px;flex-wrap:wrap;align-items:end">${presets.map(([k,l])=>`<button class="btn sm ${PRO.period===k?'':'secondary'}" data-a="pro-period" data-id="${k}">${l}</button>`).join('')}
    <span style="flex:1"></span><label style="font-size:11px;color:var(--muted)">Dan<input class="input" type="date" id="pro-start" value="${esc(PRO.start)}" style="min-height:34px;padding:5px 8px"></label>
    <label style="font-size:11px;color:var(--muted)">Gacha<input class="input" type="date" id="pro-end" value="${esc(PRO.end)}" style="min-height:34px;padding:5px 8px"></label>
    <button class="btn sm" data-a="pro-custom">${ico('search',14)} Ko‘rsatish</button></div></div>`;
  if(!r)return head('Hisobot markazi','Davr bo‘yicha foyda-zarar, ABC tahlil va xodimlar samaradorligi')+proOffline()+bar+empty(PRO.loading?'Yuklanmoqda…':'Hisobot hali yuklanmadi','«Ko‘rsatish» tugmasini bosing');
  const pl=[['Yalpi savdo',t.gross_sales,''],['− Qaytarishlar',-t.returns,''],['= Sof tushum',t.net_revenue,'b'],['− Sotilgan tovar tannarxi',-t.cogs,''],['= Yalpi foyda',t.gross_profit,'b'],['− Xarajatlar',-t.expenses,''],['= Sof foyda',t.net_profit,'b']];
  const abc=r.abc||{};
  return head('Hisobot markazi',`${esc(r.period.start)} — ${esc(r.period.end)} · ${r.period.days} kun · bekor qilingan cheklar hisobga olinmaydi`,
    btn('download','CSV','pro-report-csv','secondary')+btn('receipt','Chop etish','pro-print','secondary')+btn('refresh','Yangilash','pro-refresh','secondary'))+proOffline()+bar+
  `<div class="stats-grid">${stat('Sof tushum',som(t.net_revenue),proPct(c.net_revenue_change_pct),'chart')}${stat('Yalpi foyda',som(t.gross_profit),t.gross_margin_pct===null?'Marja: —':'Marja: '+t.gross_margin_pct+'%','trend','blue')}${stat('Sof foyda',som(t.net_profit),proPct(c.net_profit_change_pct),'wallet',t.net_profit<0?'red':'')}${stat('Cheklar',fmt(t.sale_count),'O‘rtacha chek: '+som(t.avg_check),'receipt','orange')}</div>`+
  `<div class="stats-grid">${stat('Naqd tushum',som(t.cash_in_sales),'Qaytarilgan naqd: '+som(t.refund_cash),'wallet')}${stat('Karta',som(t.card_in_sales),'Qaytarilgan karta: '+som(t.refund_card),'wallet','blue')}${stat('Yangi nasiya',som(t.new_debt),'Davr ichida berilgan','users','red')}${stat('Undirilgan qarz',som(t.debt_collected),'Mijozlardan qaytgan','check')}</div>`+
  `<div class="grid-2"><div class="panel"><div class="panel-head"><div><h3>Kunlik dinamika</h3><p>Eng yaxshi kun: ${r.best_day?esc(r.best_day.date)+' · '+som(r.best_day.revenue):'—'}</p></div></div><div class="panel-body">${proDailyChart(r.daily)}</div></div>
   <div class="panel"><div class="panel-head"><div><h3>Foyda-zarar hisoboti</h3><p>P&L · ${esc(r.period.start)} — ${esc(r.period.end)}</p></div></div><div class="panel-body">${pl.map(([l,v,b])=>`<div class="sumline" style="${b?'border-top:1px dashed var(--stroke);font-weight:850;color:var(--text)':''}"><span>${l}</span><b style="color:${v<0&&b?'var(--red)':'var(--text)'}">${som(v)}</b></div>`).join('')}
   <div class="hint mt">Oldingi davr (${esc(c.start||'')} — ${esc(c.end||'')}): tushum ${som(c.net_revenue||0)}, sof foyda ${som(c.net_profit||0)}</div></div></div></div>`+
  `<div class="panel mt"><div class="panel-head"><div><h3>Mahsulotlar va ABC tahlil</h3><p>A — tushumning 80%ini beradigan asosiy tovarlar, B — keyingi 15%, C — qolgan 5%</p></div><div class="actions">${badge('A: '+(abc.A?.count||0)+' ta · '+som(abc.A?.revenue||0))}${badge('B: '+(abc.B?.count||0)+' ta','blue')}${badge('C: '+(abc.C?.count||0)+' ta','warning')}</div></div>`+
   table(['#','MAHSULOT','ABC','MIQDOR','TUSHUM','ULUSH','FOYDA','MARJA'],(r.products||[]).slice(0,50).map((p,i)=>`<tr><td>${i+1}</td><td><b>${esc(p.name)}</b></td><td>${badge(p.abc,p.abc==='A'?'':p.abc==='B'?'blue':'warning')}</td><td>${fmt(p.qty)} ${esc(p.unit||'')}</td><td><b>${som(p.revenue)}</b></td><td>${p.share_pct}%</td><td style="color:${p.profit<0?'var(--red)':'inherit'}">${som(p.profit)}</td><td>${p.margin_pct===null?'—':p.margin_pct+'%'}</td></tr>`))+`</div>`+
  `<div class="grid-half mt"><div class="panel"><div class="panel-head"><div><h3>Kassirlar samaradorligi</h3><p>Har bir xodim bo‘yicha savdo</p></div></div>${table(['XODIM','CHEK','TUSHUM','O‘RT. CHEK','NASIYA'],(r.cashiers||[]).map(x=>`<tr><td><b>${esc(x.name)}</b></td><td>${x.count}</td><td>${som(x.revenue)}</td><td>${som(x.avg_check)}</td><td>${som(x.debt)}</td></tr>`))}</div>
   <div class="panel"><div class="panel-head"><div><h3>Xarajatlar tarkibi</h3><p>Kategoriya bo‘yicha</p></div></div>${table(['KATEGORIYA','SUMMA','ULUSH'],(r.expenses_by_category||[]).map(x=>`<tr><td>${esc(x.category)}</td><td><b>${som(x.amount)}</b></td><td>${t.expenses?Math.round(x.amount/t.expenses*100):0}%</td></tr>`))}</div></div>`+
  `<div class="grid-half mt"><div class="panel"><div class="panel-head"><div><h3>Soatlar bo‘yicha savdo</h3><p>Qaysi soatda xaridor ko‘p — smenani shunga moslang</p></div></div><div class="panel-body">${proMiniBars((r.hours||[]).filter(h=>h.hour>=6&&h.hour<=23),h=>String(h.hour),h=>h.revenue)}</div></div>
   <div class="panel"><div class="panel-head"><div><h3>Hafta kunlari</h3><p>Eng faol kunlar</p></div></div><div class="panel-body">${proMiniBars(r.weekdays||[],w=>['Du','Se','Ch','Pa','Ju','Sh','Ya'][w.weekday],w=>w.revenue)}</div></div></div>`}

/* ---------- 4. Kassa kirim-chiqim ---------- */
function proCashPage(){
  const c=PRO.cash,sh=c?.shift;
  if(!c)return head('Kassa kirim-chiqim','Inkassatsiya, naqd chiqim va kirimlar')+proOffline()+empty(PRO.loading?'Yuklanmoqda…':'Ma’lumot yo‘q');
  const lines=sh?[['Ochilishdagi naqd',sh.opening_cash],['+ Naqd savdolar',sh.sale_cash],['+ Naqd qarz to‘lovlari',sh.debt_cash],['− Naqd qaytarishlar',-sh.refund_cash_total],['+ Kassaga kirim',sh.cash_in],['− Kassadan chiqim',-sh.cash_out]]:[];
  return head('Kassa kirim-chiqim','Inkassatsiya, egasiga topshirilgan pul, mayda pul va boshqa naqd harakatlar smena hisobiga yoziladi',btn('refresh','Yangilash','pro-refresh','secondary'))+proOffline()+
  (sh?`<div class="grid-half"><div class="panel"><div class="panel-head"><div><h3>Joriy smena</h3><p>Ochilgan: ${dt(sh.opened_at)}</p></div>${badge('Ochiq')}</div><div class="panel-body">${lines.map(([l,v])=>`<div class="sumline"><span>${l}</span><b>${som(v)}</b></div>`).join('')}<div class="sumline total"><span>Kassada bo‘lishi kerak</span><strong>${som(sh.expected_live)}</strong></div></div></div>
   <div class="panel"><div class="panel-head"><div><h3>Yangi harakat</h3><p>Har bir harakat audit jurnaliga yoziladi</p></div></div><div class="panel-body">
   <div class="paymodes" style="grid-template-columns:1fr 1fr;margin-bottom:12px"><button class="${PRO.kind!=='in'?'selected':''}" data-a="pro-kind" data-id="out">Chiqim (inkassatsiya)</button><button class="${PRO.kind==='in'?'selected':''}" data-a="pro-kind" data-id="in">Kirim (mayda pul)</button></div>
   <div class="form-group"><label>Summa (so‘m)</label><input class="input" id="pro-cash-amount" type="number" min="1" step="100" placeholder="0"></div>
   <div class="form-group"><label>Sabab</label><input class="input" id="pro-cash-reason" maxlength="200" placeholder="${PRO.kind==='in'?'Masalan: mayda pul uchun':'Masalan: egasiga topshirildi / bankka inkassatsiya'}"></div>
   <button class="btn block" data-a="pro-cash-save">${ico('save',16)} Saqlash</button></div></div></div>`
  :`<div class="notice-strip mb">${ico('alert',17)} Kassa smenangiz yopiq. Kirim-chiqim kiritish uchun avval smenani oching. <button class="btn sm secondary" data-a="nav" data-v="shifts">Smenani ochish</button></div>`)+
  `<div class="panel mt"><div class="panel-head"><div><h3>So‘nggi kirim-chiqimlar</h3><p>${can('owner','manager')?'Do‘kon bo‘yicha oxirgi 100 ta':'Joriy smenangiz'}</p></div></div>${table(['SANA','TURI','SUMMA','SABAB','XODIM'],(c.movements||[]).map(m=>`<tr><td>${dt(m.created_at)}</td><td>${badge(m.kind==='in'?'Kirim':'Chiqim',m.kind==='in'?'':'warning')}</td><td><b>${m.kind==='in'?'+':'−'}${som(m.amount)}</b></td><td>${esc(m.reason)}</td><td>${esc(m.user_name||'—')}</td></tr>`))}</div>`}


function proPages(){return {'pro-reports':proReportsPage,'cash-ops':proCashPage}}
async function proAction(el,a,id){
  if(!a||!a.startsWith('pro-'))return false;
  if(a==='pro-refresh'){await proLoad();render();return true}
  if(a==='pro-period'){PRO.period=id;[PRO.start,PRO.end]=proRange(id);await proLoad('pro-reports');render();return true}
  if(a==='pro-custom'){const s=document.getElementById('pro-start')?.value,e=document.getElementById('pro-end')?.value;if(!s||!e)throw new Error('Ikkala sanani tanlang');PRO.period='custom';PRO.start=s;PRO.end=e;await proLoad('pro-reports');render();return true}
  if(a==='pro-print'){window.print();return true}
  if(a==='pro-report-csv'){const r=PRO.report;if(!r)return true;const t=r.totals;
    proDl(`mezon-hisobot-${r.period.start}_${r.period.end}.csv`,[['MEZON hisobot',r.store_name||'',r.period.start+' — '+r.period.end],[],['Ko‘rsatkich','Summa'],['Yalpi savdo',t.gross_sales],['Qaytarishlar',t.returns],['Sof tushum',t.net_revenue],['Tannarx',t.cogs],['Yalpi foyda',t.gross_profit],['Xarajatlar',t.expenses],['Sof foyda',t.net_profit],['Cheklar',t.sale_count],['O‘rtacha chek',t.avg_check],['Naqd',t.cash_in_sales],['Karta',t.card_in_sales],['Yangi nasiya',t.new_debt],['Undirilgan qarz',t.debt_collected],[],['Sana','Tushum','Yalpi foyda','Xarajat','Sof foyda','Cheklar'],...r.daily.map(d=>[d.date,d.revenue,d.gross_profit,d.expenses,d.net_profit,d.count]),[],['Mahsulot','ABC','Miqdor','Birlik','Tushum','Foyda','Marja %'],...r.products.map(p=>[p.name,p.abc,p.qty,p.unit,p.revenue,p.profit,p.margin_pct??''])]);return true}
  if(a==='pro-kind'){PRO.kind=id;render();return true}
  if(a==='pro-cash-save'){const amount=Number(document.getElementById('pro-cash-amount')?.value),reason=(document.getElementById('pro-cash-reason')?.value||'').trim(),kind=PRO.kind==='in'?'in':'out';
    if(!(amount>0))throw new Error('Summani kiriting');if(reason.length<3)throw new Error('Sababni yozing (kamida 3 belgi)');
    if(!confirm(`${kind==='in'?'Kassaga kirim':'Kassadan chiqim'}: ${som(amount)}\nSabab: ${reason}\nTasdiqlaysizmi?`))return true;
    const res=await request('/v17/shifts/cash',{method:'POST',body:{client_id:'cash-'+(crypto.randomUUID?crypto.randomUUID():Date.now()+'-'+Math.random()),kind,amount,reason}});
    await proLoad('cash-ops');try{await load()}catch(e){console.warn(e)}render();toast('Saqlandi. Kassada bo‘lishi kerak: '+som(res.expected_cash));return true}
  return false}
