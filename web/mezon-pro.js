/* MEZON Pro — Hisobot markazi, Qarz nazorati, Aqlli buyurtma, Kassa kirim-chiqim.
   Uses app.js helpers (head, stat, table, badge, btn, ico, som, fmt, esc, dt, request, render, toast, can). */
const PRO={views:['pro-reports','debt-aging','reorder','cash-ops','ai-calls','settings'],voice:null,voiceCalls:null,report:null,period:'30',start:'',end:'',aging:null,agingFilter:'all',agingQuery:'',reorder:null,days:30,cover:14,reorderFilter:'buy',cash:null,loading:false,tg:null};
async function proLoadSms(){try{PRO.sms=await request('/v20/sms/settings')}catch(e){PRO.sms=null;console.warn(e)}}
async function proLoadTg(){try{PRO.tg=await request('/v19/tg/status')}catch(e){PRO.tg=null;console.warn(e)}}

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
  if(!navigator.onLine)return;
  PRO.loading=true;
  try{
    if(view==='pro-reports'){if(!PRO.start){[PRO.start,PRO.end]=proRange(PRO.period)}PRO.report=await request('/v17/reports/summary?start='+PRO.start+'&end='+PRO.end)}
    if(view==='debt-aging'){PRO.aging=await request('/v17/debts/aging');if(can('owner','manager'))await Promise.all([proLoadTg(),proLoadSms()])}
    if(view==='reorder')PRO.reorder=await request('/v17/inventory/reorder?days='+PRO.days+'&cover='+PRO.cover);
    if(view==='cash-ops')PRO.cash=await request('/v17/shifts/cash');
    if(view==='settings'&&can('owner')&&state.data?.features?.debts!==false){PRO.voice=await request('/v18/voice/settings');await Promise.all([proLoadTg(),proLoadSms()])}
    if(view==='ai-calls'){const [a,b]=await Promise.all([request('/v18/voice/settings'),request('/v18/voice/calls')]);PRO.voice=a;PRO.voiceCalls=b}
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

/* ---------- 2. Qarz nazorati ---------- */
function proAgingPage(){
  const a=PRO.aging;
  if(!a)return head('Qarz nazorati','Qarzlar yoshi, va’da qilingan to‘lovlar va xavfli mijozlar')+proOffline()+empty(PRO.loading?'Yuklanmoqda…':'Ma’lumot yuklanmadi','Yangilash tugmasini bosing');
  const q=PRO.agingQuery.toLowerCase();
  const rows=a.rows.filter(r=>(!q||(r.name+' '+r.phone).toLowerCase().includes(q))&&(PRO.agingFilter==='all'||(PRO.agingFilter==='overdue'?r.promise?.overdue:PRO.agingFilter==='old'?r.oldest_days>60:PRO.agingFilter==='high'?r.risk==='yuqori':PRO.agingFilter==='nopromise'?!r.promise:true)));
  const b=a.buckets,tot=a.total||1;
  const seg=[['0_30','0–30 kun','var(--accent)'],['31_60','31–60 kun','var(--blue)'],['61_90','61–90 kun','var(--amber)'],['90_plus','90+ kun','var(--red)']];
  const tg=PRO.tg,linked=new Set((tg?.linked||[]).map(x=>x.customer_id));
  return head('Qarz nazorati',esc(a.method),(PRO.sms?.settings?.enabled?btn('users','✉️ Hammaga SMS eslatma','pro-sms-bulk'):'')+(tg?.connected&&linked.size?btn('users','📨 Telegram','pro-tg-bulk','secondary'):'')+btn('download','CSV','pro-aging-csv','secondary')+btn('refresh','Yangilash','pro-refresh','secondary'))+proOffline()+
  (can('owner','manager')&&PRO.sms&&!PRO.sms.settings.enabled?`<div class="notice-strip mb">${ico('alert',17)} SMS eslatma hali yoqilmagan: mijozga SMS boradi, havolani ochib to‘lov kunini o‘zi tanlaydi. <button class="btn sm secondary" data-a="nav" data-v="settings">Sozlash</button></div>`:'')+
  `<div class="stats-grid">${stat('Jami qarz',som(a.total),a.customers+' ta qarzdor','wallet','red')}${stat('90 kundan eski',som(b['90_plus']),'Undirish qiyinlashadi','alert','red')}${stat('Va’da muddati o‘tgan',a.overdue_promises,'Bugun to‘lashi kerak: '+a.due_today,'clock','orange')}${stat('Yuqori xavf',a.high_risk,'90+ kun yoki va’da buzilgan','shield','orange')}</div>`+
  `<div class="panel panelpad mb"><b style="font-size:13px">Qarz yoshi taqsimoti</b><div style="display:flex;height:14px;border-radius:8px;overflow:hidden;margin:12px 0;background:var(--surface3)">${seg.map(([k,,c])=>`<div style="width:${(b[k]||0)/tot*100}%;background:${c}" title="${esc(som(b[k]||0))}"></div>`).join('')}</div><div style="display:flex;gap:18px;flex-wrap:wrap;font-size:12px">${seg.map(([k,l,c])=>`<span><span class="dot" style="display:inline-block;background:${c};margin-right:6px"></span>${l}: <b>${som(b[k]||0)}</b></span>`).join('')}</div></div>`+
  `<div class="panel"><div class="table-tools"><div class="search">${ico('search',17)}<input id="pro-aging-search" value="${esc(PRO.agingQuery)}" placeholder="Mijoz ismi yoki telefoni..."/></div><select class="filter" id="pro-aging-filter">${opts([['all','Barchasi'],['high','Yuqori xavf'],['overdue','Va’dasi o‘tgan'],['old','60 kundan eski'],['nopromise','Va’da olinmagan']],PRO.agingFilter)}</select>${badge(rows.length+' ta','blue')}</div>`+
  table(['MIJOZ','QARZ','QARZ YOSHI','VA’DA','XAVF',''],rows.map(r=>`<tr><td><b>${esc(r.name)}</b><small>${r.phone?`<a href="tel:${esc(r.phone)}" style="color:inherit">${esc(r.phone)}</a>`:'Telefon yo‘q'}${r.over_limit?' · <span style="color:var(--red)">limitdan oshgan</span>':''}</small><span style="display:flex;gap:10px;flex-wrap:wrap;margin-top:4px">${tg?.connected?(linked.has(r.customer_id)?'<small style="color:var(--accent-strong,var(--accent))">✓ Telegram ulangan</small>':`<button class="link" style="padding:0" data-a="pro-tg-link" data-id="${esc(r.customer_id)}" title="Mijozga yuboriladigan Telegram ulanish havolasi">Telegram havola</button>`):''}<button class="link" style="padding:0" data-a="pro-remind" data-id="${esc(r.customer_id)}" title="SMS uchun eslatma matnini nusxalash">SMS matn</button></span></td><td><b style="color:var(--red)">${som(r.balance)}</b><small>${r.open_receipts} ta chek</small></td><td><b>${r.oldest_days} kun</b><div style="display:flex;height:6px;width:110px;margin-top:5px;border-radius:5px;overflow:hidden;background:var(--surface3)">${seg.map(([k,l,c])=>`<div style="width:${(r.buckets[k]||0)/r.balance*100}%;background:${c}" title="${esc(l)}: ${esc(som(r.buckets[k]||0))}"></div>`).join('')}</div></td><td>${r.promise?`${badge(r.promise.date.split('-').reverse().join('.'),r.promise.overdue?'danger':r.promise.days_left===0?'warning':'blue')}<small>${r.promise.overdue?Math.abs(r.promise.days_left)+' kun o‘tdi':r.promise.days_left===0?'Bugun':r.promise.days_left+' kun qoldi'}${r.promise.amount?' · '+som(r.promise.amount):''}</small>${r.promise.note?`<small>${esc(r.promise.note)}</small>`:''}<button class="link" data-a="pro-promise" data-id="${esc(r.customer_id)}">O‘zgartirish</button>`:`<button class="link" data-a="pro-promise" data-id="${esc(r.customer_id)}">+ Va’da yozish</button>`}</td><td>${badge(r.risk,r.risk==='yuqori'?'danger':r.risk==='o‘rta'?'warning':'')}</td><td><div style="display:flex;gap:5px;justify-content:flex-end"><button class="btn sm soft" data-a="pay-client" data-id="${esc(r.customer_id)}" title="To‘lov olish">${ico('wallet',14)} To‘lov</button>${PRO.sms?.settings?.enabled&&r.phone?`<button class="btn sm secondary" data-a="pro-sms-send" data-id="${esc(r.customer_id)}" title="SMS eslatma: mijoz havolani ochib to‘lov kunini tanlaydi">✉️</button>`:''}${tg?.connected&&linked.has(r.customer_id)?`<button class="btn sm secondary" data-a="pro-tg-remind" data-id="${esc(r.customer_id)}" title="Telegram orqali eslatma: mijoz tugma bosib to‘lov sanasini tanlaydi">📨</button>`:''}${can('owner','manager')&&r.phone?`<button class="btn sm secondary" data-a="pro-call" data-id="${esc(r.customer_id)}" title="AI agent mijozga qo‘ng‘iroq qilib qarzni eslatadi">${ico('phone',14)}</button>`:''}</div></td></tr>`))+`</div>`+proSmsJournal()+proTgJournal()}
const PRO_TG_STATUS={sent:['Yuborildi','blue'],answered:['Javob berdi',''],failed:['Yuborilmadi','danger']};
const PRO_SMS_STATUS={queued:['Navbatda','blue'],sent:['Yuborildi','blue'],answered:['Javob berdi',''],failed:['Yuborilmadi','danger']};
function proSmsJournal(){const m=PRO.sms;if(!m||!(m.reminders||[]).length)return '';const rs=m.reminders,ok=rs.filter(r=>r.status!=='failed'),ans=rs.filter(r=>r.answer).length,op=rs.filter(r=>r.opened_at).length;
  return `<div class="panel mt"><div class="panel-head"><div><h3>✉️ SMS eslatmalar</h3><p>${ok.length} ta yuborildi · ${op} ta havola ochildi · ${ans} ta javob (${ok.length?Math.round(ans/ok.length*100):0}%)</p></div></div>${table(['SANA','MIJOZ','QARZ','HOLAT','JAVOB'],rs.map(r=>`<tr><td>${dt(r.created_at)}<small>${r.is_test?'Sinov':r.trigger==='auto'?'Avtomatik':r.trigger==='bulk'?'Ommaviy':'Qo‘lda'}</small></td><td><b>${esc(r.customer_name)}</b><small>${esc(r.phone)}</small></td><td>${som(r.debt_amount)}</td><td>${badge(...(PRO_SMS_STATUS[r.status]||[r.status,'dark']))}${r.opened_at&&!r.answer?'<small>Havola ochildi</small>':''}${r.error?`<small style="color:var(--red-strong);white-space:normal">${esc(r.error).slice(0,120)}</small>`:''}</td><td>${r.answer?`<b>${esc(r.answer_label)}</b>${r.promise_date?`<small>${esc(r.promise_date.split('-').reverse().join('.'))}</small>`:''}`:'—'}</td></tr>`))}</div>`}
function proTgJournal(){const t=PRO.tg;if(!t?.connected)return '';const rs=t.reminders||[],ans=rs.filter(r=>r.answer).length;
  return `<div class="panel mt"><div class="panel-head"><div><h3>📨 Telegram eslatmalar</h3><p>${t.linked.length} ta mijoz ulangan · ${rs.length} ta eslatma · ${ans} ta javob (${rs.length?Math.round(ans/rs.length*100):0}%)</p></div></div>${table(['SANA','MIJOZ','QARZ','HOLAT','JAVOB'],rs.map(r=>`<tr><td>${dt(r.created_at)}<small>${r.trigger==='auto'?'Avtomatik':r.trigger==='bulk'?'Ommaviy':'Qo‘lda'}</small></td><td><b>${esc(r.customer_name)}</b></td><td>${som(r.debt_amount)}</td><td>${badge(...(PRO_TG_STATUS[r.status]||[r.status,'dark']))}${r.error?`<small style="color:var(--red-strong)">${esc(r.error).slice(0,70)}</small>`:''}</td><td>${r.answer?`<b>${esc(r.answer_label)}</b>${r.promise_date?`<small>${esc(r.promise_date.split('-').reverse().join('.'))}</small>`:''}`:'—'}</td></tr>`))}</div>`}

/* ---------- 3. Aqlli buyurtma ---------- */
const PRO_STATUS={tugagan:['Tugagan','danger'],shoshilinch:['Shoshilinch','danger'],rejalashtiring:['Rejalashtiring','warning'],yetarli:['Yetarli',''],harakatsiz:['Harakatsiz','dark']};
function proReorderPage(){
  const r=PRO.reorder;
  const ctrl=`<div class="panel panelpad mb" style="display:flex;gap:12px;flex-wrap:wrap;align-items:end"><label style="font-size:11px;color:var(--muted)">Tahlil davri<select class="filter" id="pro-days" style="display:block">${opts([[14,'14 kun'],[30,'30 kun'],[60,'60 kun'],[90,'90 kun']],PRO.days)}</select></label><label style="font-size:11px;color:var(--muted)">Necha kunlik zaxira<select class="filter" id="pro-cover" style="display:block">${opts([[7,'7 kun'],[14,'14 kun'],[21,'21 kun'],[30,'30 kun'],[45,'45 kun']],PRO.cover)}</select></label><button class="btn sm" data-a="pro-reorder-run">${ico('refresh',14)} Hisoblash</button><span style="flex:1"></span><select class="filter" id="pro-reorder-filter">${opts([['buy','Faqat buyurtma kerak'],['all','Barcha mahsulotlar'],['dead','Harakatsiz tovarlar']],PRO.reorderFilter)}</select></div>`;
  if(!r)return head('Aqlli buyurtma','Sotuv tezligiga qarab nima va qancha olish kerakligini hisoblaydi')+proOffline()+ctrl+empty(PRO.loading?'Yuklanmoqda…':'Hisoblanmagan','«Hisoblash» tugmasini bosing');
  const s=r.summary;
  const rows=r.rows.filter(x=>PRO.reorderFilter==='all'||(PRO.reorderFilter==='dead'?x.status==='harakatsiz':x.suggest_qty>0));
  return head('Aqlli buyurtma',esc(r.method),btn('download','Xarid ro‘yxati (CSV)','pro-reorder-csv','secondary')+btn('receipt','Chop etish','pro-reorder-print','secondary'))+proOffline()+ctrl+
  `<div class="stats-grid">${stat('Buyurtma kerak',s.to_buy+' ta',som(s.to_buy_cost)+' taxminiy xarid','truck','orange')}${stat('Tugagan',s.out_of_stock,'Sotuv bor, qoldiq yo‘q','alert','red')}${stat('Shoshilinch',s.urgent,'7 kundan kam yetadi','clock','red')}${stat('Harakatsiz tovar',som(s.dead_value),s.dead_count+' ta mahsulot · pul muzlab yotibdi','cube','blue')}</div>`+
  `<div class="panel">${table(['MAHSULOT','HOLAT','QOLDIQ','SOTILDI','KUNIGA','YETADI','BUYURTMA','TAXMINIY XARID'],rows.map(x=>`<tr><td><b>${esc(x.name)}</b><small>${esc(x.sku)}${x.category?' · '+esc(x.category):''}</small></td><td>${badge(...PRO_STATUS[x.status])}</td><td>${fmt(x.stock)} ${esc(x.unit)}<small>min: ${fmt(x.min_stock)}</small></td><td>${fmt(x.sold)}</td><td>${fmt(x.per_day)}</td><td>${x.days_left===null?'—':fmt(x.days_left)+' kun'}</td><td>${x.suggest_qty?`<b>${fmt(x.suggest_qty)} ${esc(x.unit)}</b>`:'—'}</td><td>${x.suggest_cost?som(x.suggest_cost):x.status==='harakatsiz'?'<small>Muzlagan: '+som(x.stock_value)+'</small>':'—'}</td></tr>`))}</div>
  <div class="alert mt">${ico('alert',16)} Hisob taxminiy: mavsumiy o‘zgarish, aksiya va yetkazib berish muddatini o‘zingiz hisobga oling. Tannarx — mahsulot kartasidagi oxirgi xarid narxi.</div>`}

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


/* ---------- 5. AI qo'ng'iroq agenti ---------- */
const PRO_CALL_STATUS={queued:['Navbatda','blue'],calling:['Gaplashmoqda','warning'],completed:['Tugadi',''],failed:['O‘tmadi','danger']};
function proVoicePage(){
  const v=PRO.voice,c=PRO.voiceCalls;
  if(!v)return head('AI qo‘ng‘iroq agenti','Qarzdorlarga avtomatik qo‘ng‘iroq, natija Telegram guruhga')+proOffline()+empty(PRO.loading?'Yuklanmoqda…':'Ma’lumot yuklanmadi');
  const s=v.settings,cfg=v.config,calls=c?.calls||[],owner=can('owner');
  const checks=[['api_key','ElevenLabs API kaliti'],['agent_id','Ovozli agent (Agent ID)'],['phone_number_id','Telefon raqami (Phone number ID)'],['webhook_secret','Webhook imzosi'],['telegram_bot','Telegram bot']];
  const ready=['api_key','agent_id','phone_number_id','webhook_secret','telegram_bot'].every(k=>cfg[k]);
  const done=calls.filter(x=>x.status==='completed'),prom=done.filter(x=>x.promise_date).length,avg=done.length?Math.round(done.reduce((a,x)=>a+(x.duration_secs||0),0)/done.length):0;
  const hook=location.origin+v.webhook_path;
  const dur=x=>x==null?'—':Math.floor(x/60)+':'+String(x%60).padStart(2,'0');
  return head('AI qo‘ng‘iroq agenti','Agent qarzdorga qo‘ng‘iroq qiladi, qarzini aytadi, to‘lov sanasini so‘raydi. Yozuv va xulosa Telegram guruhga keladi; va’da «Qarz nazorati»ga yoziladi.',btn('refresh','Yangilash','pro-refresh','secondary')+btn('clock','Qarzdorlar ro‘yxati','pro-go-aging'))+proOffline()+
  (ready?(s.enabled?`<div class="success-strip mb">${ico('check',17)} Agent tayyor va yoqilgan · qo‘ng‘iroqlar ${String(s.hour_start).padStart(2,'0')}:00–${String(s.hour_end).padStart(2,'0')}:00 · bir mijozga haftasiga ${s.weekly_limit} martagacha${s.auto_enabled?' · avtomatik rejim yoqilgan':''}</div>`:`<div class="notice-strip mb">${ico('alert',17)} Agent sozlangan, lekin o‘chirilgan. Pastdagi sozlamalarda yoqing.</div>`)
   :`<div class="notice-strip mb">${ico('alert',17)} Agent hali to‘liq ulanmagan — qizil bandlarni <b>Sozlamalar → AI qo‘ng‘iroq</b> bo‘limida kiriting. <button class="btn sm secondary" data-a="nav" data-v="settings">Sozlamalar</button></div>`)+
  `<div class="stats-grid">${stat('Qo‘ng‘iroqlar',calls.length,'Oxirgi 200 ta','users')}${stat('Va’da olindi',prom,done.length?Math.round(prom/done.length*100)+'% gaplashilganlardan':'—','check')}${stat('O‘rtacha suhbat',dur(avg),'Daqiqa:soniya','clock','blue')}${stat('O‘tmagan',calls.filter(x=>x.status==='failed').length,'Javob bermadi yoki band','alert','orange')}</div>`+
  `<div class="grid-half"><div class="panel"><div class="panel-head"><div><h3>Ulanish holati</h3><p>Maxfiy kalitlar faqat serverda saqlanadi</p></div>${badge(cfg.telephony==='sip'?'SIP trunk':'Twilio','blue')}</div><div class="panel-body">${checks.map(([k,l])=>`<div class="listrow"><span class="list-icon" style="${cfg[k]?'':'background:var(--red-bg);color:var(--red-strong)'}">${ico(cfg[k]?'check':'alert',16)}</span><div class="rowgrow"><b>${l}</b><small>${cfg[k]?esc(cfg.hints?.[k]||'')+(cfg.source?.[k]==='env'?' · server':' · sozlamalardan'):'Sozlamalarda kiriting'}</small></div>${badge(cfg[k]?'Tayyor':'Yo‘q',cfg[k]?'':'danger')}</div>`).join('')}
   <div class="form-group mt"><label>Webhook manzili (ElevenLabs → Agents → Settings → Post-call webhook)</label><div style="display:flex;gap:6px"><input class="input" readonly value="${esc(hook)}" id="pro-hook"><button class="btn secondary" data-a="pro-copy-hook">${ico('download',15)} Nusxa</button></div><small>Transcription va Audio webhook’larini yoqing.</small></div></div></div>
   <div class="panel"><div class="panel-head"><div><h3>Ish tartibi</h3><p>O‘zgartirish: Sozlamalar → AI qo‘ng‘iroq</p></div>${badge(s.enabled?'Yoqilgan':'O‘chirilgan',s.enabled?'':'warning')}</div><div class="panel-body">
   ${[['Telegram guruh',s.telegram_chat_id||'Kiritilmagan'],['Qo‘ng‘iroq vaqti',String(s.hour_start).padStart(2,'0')+':00 – '+String(s.hour_end).padStart(2,'0')+':00'],['Bir mijozga',`haftasiga ${s.weekly_limit} martagacha, kuniga 1 marta`],['Avtomatik rejim',s.auto_enabled?`Yoqilgan · ${s.auto_min_days} kundan eski qarzlar`:'O‘chirilgan']].map(([l,v])=>`<div class="sumline"><span>${l}</span><b>${esc(v)}</b></div>`).join('')}
   <div class="actions mt">${owner?`<button class="btn" data-a="nav" data-v="settings">${ico('gear',15)} Sozlamalarni ochish</button><button class="btn secondary" data-a="pro-test-call">${ico('phone',15)} O‘zimga sinov qo‘ng‘iroq</button>`:''}</div>
   <div class="alert mt">${ico('shield',16)} Agent o‘zini AI deb tanishtiradi va suhbat yozilishini aytadi; qarzni faqat mijozning o‘ziga aytadi; qo‘rqitmaydi; «qo‘ng‘iroq qilmang» desa — ro‘yxatga qo‘shiladi.</div></div></div></div></div>`+
  `<div class="panel mt"><div class="panel-head"><div><h3>Qo‘ng‘iroqlar jurnali</h3><p>Har bir suhbat xulosasi; audio yozuv Telegram guruhda</p></div></div>${table(['SANA','MIJOZ','HOLAT','DAVOMIYLIK','NATIJA','VA’DA','XULOSA'],calls.map(x=>`<tr><td>${dt(x.created_at)}<small>${x.trigger==='auto'?'Avtomatik':esc(x.requested_by_name||'')}</small></td><td><b>${esc(x.customer_name)}</b><small>${esc(x.phone)} · ${som(x.debt_amount)}</small></td><td>${badge(...(PRO_CALL_STATUS[x.status]||[x.status,'dark']))}${x.telegram_sent?'<small>✓ Telegram’ga yuborildi</small>':''}</td><td>${dur(x.duration_secs)}</td><td>${esc(x.outcome_label||'—')}${x.error?`<small style="color:var(--red-strong)">${esc(x.error).slice(0,80)}</small>`:''}</td><td>${x.promise_date?`${badge(x.promise_date.split('-').reverse().join('.'),'blue')}${x.promise_amount?`<small>${som(x.promise_amount)}</small>`:''}`:'—'}</td><td style="white-space:normal;min-width:170px;max-width:240px"><small style="color:var(--text2)">${esc(x.summary||'')}</small></td></tr>`))}</div>`+
  ((c?.do_not_call||[]).length?`<div class="panel mt"><div class="panel-head"><div><h3>Qo‘ng‘iroq qilinmaydiganlar</h3><p>Mijoz o‘zi so‘ragan</p></div></div>${table(['MIJOZ','SABAB','SANA',''],c.do_not_call.map(d=>`<tr><td><b>${esc(d.name)}</b></td><td>${esc(d.reason)}</td><td>${dt(d.created_at)}</td><td>${owner?`<button class="btn sm secondary" data-a="pro-dnc-remove" data-id="${esc(d.customer_id)}">Ro‘yxatdan chiqarish</button>`:''}</td></tr>`))}</div>`:'')}


/* ---------- Sozlamalar → AI qo'ng'iroq ---------- */
function proSecretField(id,label,hint,placeholder,help){return `<div class="form-group"><label>${label}</label><div style="display:flex;gap:6px"><input class="input" type="password" autocomplete="new-password" id="${id}" placeholder="${esc(hint?'Saqlangan: '+hint+' — o‘zgartirish uchun yangisini yozing':placeholder)}">${hint?`<button type="button" class="btn secondary" data-a="pro-voice-clear" data-id="${id}" title="O‘chirish">${ico('trash',14)}</button>`:''}</div>${help?`<small>${help}</small>`:''}</div>`}
function proVoiceSettingsPanel(){
  const v=PRO.voice;if(!v&&!PRO.loading&&navigator.onLine&&!PRO.voiceTried){PRO.voiceTried=true;setTimeout(()=>proLoad('settings').then(()=>{if(state.view==='settings')render()}).catch(e=>console.warn(e)),0)}
  if(!v)return `<div class="panel panelpad mb">${PRO.loading?'AI qo‘ng‘iroq sozlamalari yuklanmoqda…':'AI qo‘ng‘iroq sozlamalari yuklanmadi (internetni tekshiring).'}</div>`;
  const s=v.settings,c=v.config,h=c.hints||{},hook=location.origin+v.webhook_path;
  const ready=['api_key','agent_id','phone_number_id','webhook_secret','telegram_bot'].every(k=>c[k])&&s.telegram_chat_id;
  return `<section class="panel mb" id="ai-call-settings"><div class="panel-head"><div><h3>${ico('phone',18)} AI qo‘ng‘iroq — telefon ulash</h3><p>ElevenLabs ovozli agenti qarzdorlarga qo‘ng‘iroq qiladi, natija va yozuv Telegram guruhga keladi. Kalitlar shifrlangan holda saqlanadi va qayta ko‘rsatilmaydi.</p></div>${badge(ready?(s.enabled?'Ishlamoqda':'Tayyor, o‘chirilgan'):'Ulanmagan',ready?(s.enabled?'':'warning'):'danger')}</div>
  <div class="panel-body"><div class="grid-half">
   <div>
    <h4 style="margin:0 0 10px;font-size:13px">1. ElevenLabs</h4>
    ${proSecretField('pv-key','API kaliti',h.api_key,'sk_...','ElevenLabs → Settings → API keys')}
    <div class="form-group"><label>Agent ID</label><div style="display:flex;gap:6px"><input class="input" id="pv-agent" value="${esc(h.agent_id||'')}" placeholder="agent_... (yoki tugmani bosing)"><button type="button" class="btn soft" data-a="pro-setup-agent" title="O‘zbekcha qarz eslatma agentini ElevenLabs’da avtomatik yaratadi">🤖 Avtomatik yaratish</button></div><small>API kalitni saqlagach «Avtomatik yaratish»ni bosing — prompt, til, ovoz modeli va ma’lumot yig‘ish o‘zi sozlanadi. Ovozni o‘zgartirish: <input id="pv-voice" placeholder="Voice ID (ixtiyoriy)" style="width:190px;min-height:24px;padding:2px 6px;font-size:11.5px"></small></div>
    <div class="form-group"><label>Telefon raqami ID</label><div style="display:flex;gap:6px"><input class="input" id="pv-phone" value="${esc(h.phone_number_id||'')}" placeholder="phnum_..."><button type="button" class="btn secondary" data-a="pro-load-numbers">${ico('phone',14)} Raqamlarni yuklash</button></div><small>Avval ElevenLabs → Phone Numbers’da raqam import qiling, keyin «Raqamlarni yuklash».</small>
    ${(PRO.voiceNumbers||[]).length?`<div style="display:flex;flex-wrap:wrap;gap:6px;margin-top:8px">${PRO.voiceNumbers.map(n=>`<button type="button" class="btn sm ${n.phone_number_id===(h.phone_number_id||'')?'':'secondary'}" data-a="pro-pick-number" data-id="${esc(n.phone_number_id)}" data-tel="${esc(n.telephony)}">${esc(n.phone_number||n.phone_number_id)} · ${n.telephony==='sip'?'SIP':'Twilio'}</button>`).join('')}</div>`:''}</div>
    <div class="form-group"><label>Telefon ulanishi</label><select class="input" id="pv-tel">${opts([['twilio','Twilio raqami'],['sip','SIP trunk (mahalliy operator, +998 raqam)']],c.telephony)}</select></div>
    ${proSecretField('pv-whsec','Webhook secret',h.webhook_secret,'wsec_...','Agents → Settings → Post-call webhook (Transcription va Audio yoqilgan)')}
    <div class="form-group"><label>Webhook manzili — ElevenLabs’ga shuni kiriting</label><div style="display:flex;gap:6px"><input class="input" readonly value="${esc(hook)}" id="pro-hook"><button type="button" class="btn secondary" data-a="pro-copy-hook">Nusxa</button></div></div>
   </div>
   <div>
    <h4 style="margin:0 0 10px;font-size:13px">2. Telegram guruh</h4>
    ${proSecretField('pv-bot','Telegram bot tokeni',h.telegram_bot,'123456789:AA...','@BotFather → bot tokeni. Botni guruhga qo‘shib, admin qiling.')}
    <div class="form-group"><label>Telegram guruh ID</label><input class="input" id="pv-chat" value="${esc(s.telegram_chat_id)}" placeholder="-1001234567890"><small>Guruhga @RawDataBot qo‘shsangiz ID ni yozib beradi (-100 bilan boshlanadi).</small></div>
    <h4 style="margin:16px 0 10px;font-size:13px">3. Ish tartibi</h4>
    <div class="form-grid"><div class="form-group"><label>Qo‘ng‘iroq vaqti (dan)</label><input class="input" type="number" id="pv-h1" min="6" max="21" value="${s.hour_start}"></div><div class="form-group"><label>(gacha)</label><input class="input" type="number" id="pv-h2" min="7" max="22" value="${s.hour_end}"></div></div>
    <div class="form-group mt"><label>Bir mijozga haftasiga ko‘pi bilan</label><select class="input" id="pv-limit">${opts([[1,'1 marta'],[2,'2 marta'],[3,'3 marta']],s.weekly_limit)}</select></div>
    <label class="listrow" style="cursor:pointer"><input type="checkbox" id="pv-auto" ${s.auto_enabled?'checked':''}><div class="rowgrow"><b>Avtomatik rejim</b><small>Har kuni: va’dasi o‘tganlar va qarzi <input type="number" id="pv-days" min="7" max="365" value="${s.auto_min_days}" style="width:58px;min-height:26px;padding:2px 6px"> kundan eski mijozlar</small></div></label>
    <label class="listrow" style="cursor:pointer"><input type="checkbox" id="pv-enabled" ${s.enabled?'checked':''}><div class="rowgrow"><b>AI qo‘ng‘iroqlarni yoqish</b><small>Yoqilgach «Qarz nazorati»dagi 📞 tugmasi ishlaydi</small></div></label>
   </div>
  </div>
  <div class="actions mt" style="border-top:1px solid var(--stroke);padding-top:14px"><button class="btn" data-a="pro-voice-save">${ico('save',15)} Saqlash</button><button class="btn secondary" data-a="pro-voice-test">Telegram’ga sinov xabari</button><button class="btn secondary" data-a="pro-test-call">${ico('phone',15)} O‘zimga sinov qo‘ng‘iroq</button><button class="btn secondary" data-a="nav" data-v="ai-calls">Qo‘ng‘iroqlar jurnali</button></div>
  </div></section>`}
function proSmsSettingsPanel(){const m=PRO.sms;if(!m)return '';const s=m.settings;
  return `<section class="panel mb" id="sms-remind-settings"><div class="panel-head"><div><h3>✉️ SMS qarz eslatmasi (Eskiz.uz)</h3><p>Mijozga SMS boradi, ichida havola bo‘ladi. Mijoz havolani ochib «Bugun / Ertaga / 3 kun / 1 hafta / Boshqa kun / Qo‘ng‘iroq qiling»dan birini bosadi — hech narsa o‘rnatish kerak emas. Javob «Qarz nazorati»ga va Telegram guruhga tushadi.</p></div>${badge(s.enabled&&s.has_password?'Yoqilgan':'O‘chirilgan',s.enabled&&s.has_password?'':'warning')}</div><div class="panel-body"><div class="grid-half"><div>
   <h4 style="margin:0 0 10px;font-size:13px">1. Eskiz.uz kabineti</h4>
   <div class="form-group"><label>Eskiz email</label><input class="input" id="sms-email" type="email" value="${esc(s.eskiz_email)}" placeholder="siz@pochta.uz" autocomplete="off"></div>
   ${proSecretField('sms-pass','Eskiz paroli','',s.has_password?'Saqlangan ✓ — o‘zgartirish uchun yangisini yozing':'Eskiz kabinet paroli','Parol shifrlangan holda saqlanadi va qayta ko‘rsatilmaydi.')}
   <div class="form-group"><label>Jo‘natuvchi nomi</label><input class="input" id="sms-sender" value="${esc(s.sender)}" placeholder="4546"><small>Eskiz’da tasdiqlangan nom bo‘lmasa 4546 qoldiring.</small></div>
   <label class="listrow" style="cursor:pointer"><input type="checkbox" id="sms-auto" ${s.auto_enabled?'checked':''}><div class="rowgrow"><b>Avtomatik SMS</b><small>Va’dasi o‘tganlar va qarzi <input type="number" id="sms-days" min="0" max="365" value="${s.auto_min_days}" style="width:58px;min-height:26px;padding:2px 6px"> kundan eski mijozlarga, har <input type="number" id="sms-every" min="1" max="30" value="${s.auto_every_days}" style="width:52px;min-height:26px;padding:2px 6px"> kunda bir marta</small></div></label>
   <label class="listrow" style="cursor:pointer"><input type="checkbox" id="sms-enabled" ${s.enabled?'checked':''}><div class="rowgrow"><b>SMS eslatmani yoqish</b><small>«Qarz nazorati»da ✉️ va «Hammaga SMS» tugmalari chiqadi</small></div></label>
  </div><div>
   <h4 style="margin:0 0 10px;font-size:13px">2. SMS matni (Eskiz’da shablon qilib tasdiqlating)</h4>
   <div class="form-group"><textarea class="input" id="sms-tpl" rows="4" maxlength="400" style="resize:vertical">${esc(s.template)}</textarea><small>{ism} — mijoz ismi, {dokon} — do‘kon nomi, {summa} — qarz, {havola} — javob sahifasi. Lotin harflarda va oddiy ' belgisi bilan yozsangiz SMS arzonroq (1 ta SMS = 160 belgi).</small></div>
   <div class="form-group"><label>Mijozga shunday boradi</label><div class="hint" style="white-space:pre-wrap;font-size:13px;padding:10px;border:1px dashed var(--stroke);border-radius:10px">${esc(m.sample)}</div><small>${m.sample.length} belgi · ${m.sample_parts} ta SMS</small></div>
  </div></div>
  <div class="actions mt" style="border-top:1px solid var(--stroke);padding-top:14px"><button class="btn" data-a="pro-sms-save">${ico('save',15)} Saqlash</button><button class="btn secondary" data-a="pro-sms-test">O‘zimga sinov SMS</button><button class="btn secondary" data-a="pro-go-aging">Qarzdorlar ro‘yxati</button></div>
  </div></section>`}
function proTgSettingsPanel(){const t=PRO.tg;if(!t)return '';
  return `<section class="panel mb" id="tg-remind-settings"><div class="panel-head"><div><h3>📨 Telegram qarz eslatmasi — bepul</h3><p>Mijoz botga telefon raqamini yuborib ulanadi. Eslatmada «Bugun / Ertaga / 3 kun / 1 hafta / Qo‘ng‘iroq qiling» tugmalari bo‘ladi — javob «Qarz nazorati»ga va Telegram guruhga tushadi.</p></div>${badge(t.connected?'Ulangan':'Ulanmagan',t.connected?'':'danger')}</div><div class="panel-body">
  ${t.connected?`<div class="success-strip mb">${ico('check',17)} Bot: <b>@${esc(t.bot_username)}</b> · ${t.linked.length} ta mijoz ulangan · eslatmalar ${String(t.hours[0]).padStart(2,'0')}:00–${String(t.hours[1]).padStart(2,'0')}:00</div>
  <div class="form-group"><label>Mijozlar uchun havola — chekka, do‘kon eshigiga (QR qilib) yoki SMS’ga qo‘ying</label><div style="display:flex;gap:6px"><input class="input" readonly id="tg-store-link" value="${esc(t.store_link)}"><button type="button" class="btn secondary" data-a="pro-tg-copy">Nusxa</button></div><small>Mijoz havolani ochib «📱 Telefon raqamimni yuborish»ni bossa, raqami bazangizdagi mijozga mos kelsa o‘zi ulanadi.</small></div>
  <label class="listrow" style="cursor:pointer"><input type="checkbox" id="tg-auto" ${t.auto_enabled?'checked':''}><div class="rowgrow"><b>Avtomatik eslatma</b><small>Va’dasi o‘tganlar va qarzi <input type="number" id="tg-days" min="0" max="365" value="${t.auto_min_days}" style="width:58px;min-height:26px;padding:2px 6px"> kundan eski mijozlarga, har <input type="number" id="tg-every" min="1" max="30" value="${t.auto_every_days}" style="width:52px;min-height:26px;padding:2px 6px"> kunda bir marta</small></div></label>
  <div class="actions mt"><button class="btn" data-a="pro-tg-save">${ico('save',15)} Saqlash</button><button class="btn secondary" data-a="pro-tg-connect">Botni qayta ulash</button><button class="btn secondary" data-a="pro-go-aging">Qarzdorlar ro‘yxati</button></div>`
  :`<ol style="margin:0 0 12px 18px;padding:0;font-size:13px;line-height:1.7"><li>Yuqoridagi bo‘limda <b>Telegram bot tokeni</b>ni kiriting va Saqlang${t.has_token?' ✓':''}.</li><li>Guruh ID ni kiriting — javoblar o‘sha guruhga keladi${t.group_set?' ✓':''}.</li><li>«Botni ulash»ni bosing.</li></ol>
  <button class="btn" data-a="pro-tg-connect" ${t.has_token?'':'disabled'}>📨 Botni ulash</button>`}
  </div></section>`}
function proSettingsPage(){
  const html=settings();
  if(!can('owner')||state.data?.features?.debts===false)return html;
  const t=document.createElement('template');t.innerHTML=html;
  const h=t.content.querySelector('.page-head');
  if(h)h.insertAdjacentHTML('afterend',proSmsSettingsPanel()+proTgSettingsPanel()+proVoiceSettingsPanel());
  return t.innerHTML;
}

function proPages(){return {'pro-reports':proReportsPage,'debt-aging':proAgingPage,'reorder':proReorderPage,'cash-ops':proCashPage,'ai-calls':proVoicePage,settings:proSettingsPage}}

/* ---------- actions ---------- */
function proPrintHtml(title,body){const w=window.open('','_blank');if(!w)throw new Error('Brauzer yangi oynani blokladi');w.document.write(`<!doctype html><html><head><meta charset="utf-8"><title>${esc(title)}</title><style>body{font-family:Arial,sans-serif;font-size:12px;margin:24px;color:#111}h2{margin:0 0 4px}p{margin:0 0 14px;color:#555}table{border-collapse:collapse;width:100%}td,th{border:1px solid #ccc;padding:6px 8px;text-align:left}th{background:#f2f2f2}.r{text-align:right}</style></head><body>${body}<script>setTimeout(()=>print(),300)<\/script></body></html>`);w.document.close()}
async function proAction(el,a,id){
  if(!a||!a.startsWith('pro-'))return false;
  if(a==='pro-refresh'){await proLoad();render();return true}
  if(a==='pro-period'){PRO.period=id;[PRO.start,PRO.end]=proRange(id);await proLoad('pro-reports');render();return true}
  if(a==='pro-custom'){const s=document.getElementById('pro-start')?.value,e=document.getElementById('pro-end')?.value;if(!s||!e)throw new Error('Ikkala sanani tanlang');PRO.period='custom';PRO.start=s;PRO.end=e;await proLoad('pro-reports');render();return true}
  if(a==='pro-print'){window.print();return true}
  if(a==='pro-report-csv'){const r=PRO.report;if(!r)return true;const t=r.totals;
    proDl(`mezon-hisobot-${r.period.start}_${r.period.end}.csv`,[['MEZON hisobot',r.store_name||'',r.period.start+' — '+r.period.end],[],['Ko‘rsatkich','Summa'],['Yalpi savdo',t.gross_sales],['Qaytarishlar',t.returns],['Sof tushum',t.net_revenue],['Tannarx',t.cogs],['Yalpi foyda',t.gross_profit],['Xarajatlar',t.expenses],['Sof foyda',t.net_profit],['Cheklar',t.sale_count],['O‘rtacha chek',t.avg_check],['Naqd',t.cash_in_sales],['Karta',t.card_in_sales],['Yangi nasiya',t.new_debt],['Undirilgan qarz',t.debt_collected],[],['Sana','Tushum','Yalpi foyda','Xarajat','Sof foyda','Cheklar'],...r.daily.map(d=>[d.date,d.revenue,d.gross_profit,d.expenses,d.net_profit,d.count]),[],['Mahsulot','ABC','Miqdor','Birlik','Tushum','Foyda','Marja %'],...r.products.map(p=>[p.name,p.abc,p.qty,p.unit,p.revenue,p.profit,p.margin_pct??''])]);return true}
  if(a==='pro-aging-csv'){const g=PRO.aging;if(!g)return true;proDl(`mezon-qarzlar-${g.as_of}.csv`,[['Mijoz','Telefon','Qarz','Eng eski (kun)','0-30','31-60','61-90','90+','Va’da sanasi','Va’da summasi','Xavf'],...g.rows.map(r=>[r.name,r.phone,r.balance,r.oldest_days,r.buckets['0_30'],r.buckets['31_60'],r.buckets['61_90'],r.buckets['90_plus'],r.promise?.date||'',r.promise?.amount||'',r.risk])]);return true}
  if(a==='pro-promise'){
    const row=PRO.aging?.rows.find(r=>r.customer_id===id);const t=new Date();t.setDate(t.getDate()+7);
    const d=prompt(`${row?.name||'Mijoz'} qachon to‘lashga va’da berdi? (YYYY-MM-DD)\nBo‘sh qoldirsangiz va’da o‘chiriladi.`,row?.promise?.date||proIsoDate(t));
    if(d===null)return true;
    if(!d.trim()){await request('/v17/debts/'+encodeURIComponent(id)+'/promise',{method:'DELETE'});await proLoad('debt-aging');render();toast('Va’da o‘chirildi');return true}
    if(!/^\d{4}-\d{2}-\d{2}$/.test(d.trim()))throw new Error('Sana formati: YYYY-MM-DD');
    const amt=prompt('Qancha to‘lashga va’da berdi? (so‘m, ixtiyoriy)',String(row?.promise?.amount||row?.balance||''));if(amt===null)return true;
    const note=prompt('Izoh (ixtiyoriy):',row?.promise?.note||'')??'';
    await request('/v17/debts/'+encodeURIComponent(id)+'/promise',{method:'PUT',body:{promise_date:d.trim(),amount:Number(amt)||0,note:note.slice(0,300)}});
    await proLoad('debt-aging');render();toast('Va’da saqlandi');return true}
  if(a==='pro-remind'){const r=PRO.aging?.rows.find(x=>x.customer_id===id);if(!r)return true;const shop=state.data?.store||{};
    const text=`Assalomu alaykum, ${r.name}! ${shop.name||'Do‘konimiz'}dan ${fmt(r.balance)} so‘m qarzingiz bor${r.promise?`. Va’da sanasi: ${r.promise.date.split('-').reverse().join('.')}`:''}. Iltimos, to‘lovni amalga oshiring.${shop.phone?' Tel: '+shop.phone:''} Rahmat!`;
    try{await navigator.clipboard.writeText(text);toast('Eslatma matni nusxalandi — SMS yoki Telegram’ga joylang')}catch{prompt('Matnni nusxalang:',text)}return true}
  if(a==='pro-reorder-run'){PRO.days=Number(document.getElementById('pro-days')?.value||30);PRO.cover=Number(document.getElementById('pro-cover')?.value||14);await proLoad('reorder');render();return true}
  if(a==='pro-reorder-csv'||a==='pro-reorder-print'){const r=PRO.reorder;if(!r)return true;const list=r.rows.filter(x=>x.suggest_qty>0);
    if(a==='pro-reorder-csv'){proDl(`mezon-xarid-royxati-${proIsoDate(new Date())}.csv`,[['Mahsulot','SKU','Kategoriya','Qoldiq','Kuniga sotuv','Buyurtma','Birlik','Narx','Summa','Holat'],...list.map(x=>[x.name,x.sku,x.category,x.stock,x.per_day,x.suggest_qty,x.unit,x.unit_cost,x.suggest_cost,PRO_STATUS[x.status][0]])]);return true}
    proPrintHtml('Xarid ro‘yxati',`<h2>Xarid ro‘yxati — ${esc(state.data?.store?.name||'MEZON')}</h2><p>${esc(proIsoDate(new Date()))} · ${esc(r.method)}</p><table><tr><th>#</th><th>Mahsulot</th><th>Qoldiq</th><th>Buyurtma</th><th class="r">Narx</th><th class="r">Summa</th><th>✓</th></tr>${list.map((x,i)=>`<tr><td>${i+1}</td><td>${esc(x.name)}</td><td>${fmt(x.stock)} ${esc(x.unit)}</td><td><b>${fmt(x.suggest_qty)} ${esc(x.unit)}</b></td><td class="r">${fmt(x.unit_cost)}</td><td class="r">${fmt(x.suggest_cost)}</td><td></td></tr>`).join('')}<tr><th colspan="5" class="r">Jami</th><th class="r">${fmt(r.summary.to_buy_cost)}</th><th></th></tr></table>`);return true}
  if(a==='pro-call'){const r=PRO.aging?.rows.find(x=>x.customer_id===id);
    if(!confirm(`AI agent ${r?.name||'mijoz'}ga (${r?.phone||''}) qo‘ng‘iroq qilib, ${som(r?.balance||0)} qarzni eslatadi va to‘lov sanasini so‘raydi.\nSuhbat yozib olinadi va Telegram guruhga yuboriladi. Boshlaymizmi?`))return true;
    await request('/v18/voice/calls',{method:'POST',body:{customer_id:id}});toast('Qo‘ng‘iroq boshlandi. Natija va yozuv Telegram guruhga keladi.');return true}
  if(a==='pro-go-aging'){state.view='debt-aging';await proLoad('debt-aging');render();return true}
  if(a==='pro-copy-hook'){const v=document.getElementById('pro-hook')?.value||'';try{await navigator.clipboard.writeText(v);toast('Nusxalandi')}catch{prompt('Nusxalang:',v)}return true}
  if(a==='pro-voice-save'){const g=i=>document.getElementById(i),val=i=>(g(i)?.value||'').trim();
    const body={enabled:g('pv-enabled').checked,telegram_chat_id:val('pv-chat'),hour_start:Number(val('pv-h1')),hour_end:Number(val('pv-h2')),weekly_limit:Number(val('pv-limit')),auto_enabled:g('pv-auto').checked,auto_min_days:Number(val('pv-days')),
      el_api_key:val('pv-key')||null,el_agent_id:val('pv-agent')||null,el_phone_number_id:val('pv-phone')||null,el_telephony:val('pv-tel')||null,el_webhook_secret:val('pv-whsec')||null,tg_bot_token:val('pv-bot')||null,clear:PRO.voiceClear||[]};
    await request('/v18/voice/settings',{method:'PUT',body});PRO.voiceClear=[];
    PRO.voice=await request('/v18/voice/settings');render();toast('AI qo‘ng‘iroq sozlamalari saqlandi');return true}
  if(a==='pro-setup-agent'){const voice=(document.getElementById('pv-voice')?.value||'').trim(),typedKey=(document.getElementById('pv-key')?.value||'').trim();
    if(typedKey){const s=PRO.voice?.settings||{};await request('/v18/voice/settings',{method:'PUT',body:{enabled:!!s.enabled,telegram_chat_id:s.telegram_chat_id||'',hour_start:s.hour_start||9,hour_end:s.hour_end||20,weekly_limit:s.weekly_limit||2,auto_enabled:!!s.auto_enabled,auto_min_days:s.auto_min_days||30,el_api_key:typedKey}})}
    const r=await request('/v18/voice/setup-agent',{method:'POST',body:{voice_id:voice}});PRO.voice=await request('/v18/voice/settings');render();
    toast(r.created?'Agent yaratildi: '+r.agent_id:'Agent yangilandi: '+r.agent_id);return true}
  if(a==='pro-load-numbers'){const r=await request('/v18/voice/phone-numbers');PRO.voiceNumbers=r.numbers||[];render();
    toast(PRO.voiceNumbers.length?'Raqamni tanlang':'ElevenLabs’da hali raqam yo‘q — Phone Numbers’da import qiling',!PRO.voiceNumbers.length);return true}
  if(a==='pro-pick-number'){const p=document.getElementById('pv-phone'),t=document.getElementById('pv-tel');if(p)p.value=id;if(t)t.value=el.dataset.tel||'twilio';toast('Tanlandi — «Saqlash»ni bosing');return true}
  if(a==='pro-voice-clear'){const map={'pv-key':'el_api_key','pv-whsec':'el_webhook_secret','pv-bot':'tg_bot_token'};if(!confirm('Saqlangan kalit o‘chirilsinmi? (Saqlash tugmasini bosganda o‘chadi)'))return true;PRO.voiceClear=[...new Set([...(PRO.voiceClear||[]),map[id]])];const inp=document.getElementById(id);if(inp){inp.placeholder='O‘chiriladi — Saqlash ni bosing';inp.value=''}toast('Saqlash tugmasini bosing');return true}
  if(a==='pro-test-call'){const ph=prompt('Qaysi raqamga sinov qo‘ng‘irog‘i qilinsin? (o‘zingizning raqamingiz)\nAgent sizga 100 000 so‘m sinov qarzi haqida gapiradi.','+998');if(!ph||ph.trim().length<7)return true;
    await request('/v18/voice/test-call',{method:'POST',body:{phone:ph.trim()}});toast('Sinov qo‘ng‘irog‘i boshlandi — telefoningiz hozir jiringlaydi. Yozuv Telegram guruhga keladi.');return true}
  if(a==='pro-voice-test'){await request('/v18/voice/telegram-test',{method:'POST',body:{}});toast('Telegram guruhga sinov xabari yuborildi');return true}
  if(a==='pro-dnc-remove'){if(!confirm('Mijoz o‘zi qo‘ng‘iroq qilmaslikni so‘ragan edi. Ro‘yxatdan chiqarilsinmi?'))return true;await request('/v18/voice/dnc/'+encodeURIComponent(id),{method:'DELETE'});await proLoad('ai-calls');render();return true}
  if(a==='pro-sms-save'){const g=i=>document.getElementById(i),v=i=>(g(i)?.value||'').trim();
    await request('/v20/sms/settings',{method:'PUT',body:{enabled:g('sms-enabled').checked,eskiz_email:v('sms-email'),eskiz_password:v('sms-pass')||null,sender:v('sms-sender')||'4546',template:v('sms-tpl'),auto_enabled:g('sms-auto').checked,auto_min_days:Number(v('sms-days')),auto_every_days:Number(v('sms-every'))}});
    await proLoadSms();render();toast('SMS sozlamalari saqlandi');return true}
  if(a==='pro-sms-test'){const ph=prompt('Sinov SMS qaysi raqamga yuborilsin? (o‘zingizning raqamingiz)','+998');if(!ph||ph.trim().length<7)return true;
    const r=await request('/v20/sms/test',{method:'POST',body:{phone:ph.trim()}});await proLoadSms();render();toast('Sinov SMS yuborildi. Havolani ochib tugma bosing — Telegram guruhga xabar keladi.');return true}
  if(a==='pro-sms-send'){const r=PRO.aging?.rows.find(x=>x.customer_id===id);if(!confirm(`${r?.name||'Mijoz'}ga (${r?.phone||''}) ${som(r?.balance||0)} qarz haqida SMS yuborilsinmi?\nMijoz havolani ochib to‘lov kunini tanlaydi.`))return true;
    await request('/v20/sms/send',{method:'POST',body:{customer_id:id}});await proLoadSms();render();toast('SMS yuborildi');return true}
  if(a==='pro-sms-bulk'){const d=prompt('Qarzi necha kundan eski mijozlarga SMS yuborilsin?\n(0 — hammaga. Va’dasi hali kelmaganlarga, telefoni yo‘qlarga va bugun SMS olganlarga yuborilmaydi.)','15');if(d===null)return true;
    const n=Number(d);if(!(n>=0&&n<=365))throw new Error('0–365 oralig‘ida son kiriting');
    const r=await request('/v20/sms/send-bulk',{method:'POST',body:{min_days:n}});toast(r.queued?`${r.queued} ta mijozga SMS yuborilmoqda…`:'Mos keladigan qarzdor yo‘q',!r.queued);
    setTimeout(()=>proLoadSms().then(()=>{if(state.view==='debt-aging')render()}),5000);return true}
  if(a==='pro-tg-connect'){const r=await request('/v19/tg/connect',{method:'POST',body:{}});await proLoadTg();render();toast('Bot ulandi: @'+r.bot_username);return true}
  if(a==='pro-tg-copy'){const v=document.getElementById('tg-store-link')?.value||'';try{await navigator.clipboard.writeText(v);toast('Havola nusxalandi')}catch{prompt('Nusxalang:',v)}return true}
  if(a==='pro-tg-save'){const g=i=>document.getElementById(i);await request('/v19/tg/settings',{method:'PUT',body:{auto_enabled:g('tg-auto').checked,auto_min_days:Number(g('tg-days').value),auto_every_days:Number(g('tg-every').value)}});await proLoadTg();render();toast('Telegram eslatma sozlamalari saqlandi');return true}
  if(a==='pro-tg-link'){const r=await request('/v19/tg/link/'+encodeURIComponent(id));const shop=state.data?.store||{};
    const text=`Assalomu alaykum, ${r.name}! ${shop.name||'Do‘konimiz'} qarz eslatmalari va to‘lov sanasini Telegram’da belgilash uchun shu havolani bosing: ${r.url}`;
    try{await navigator.clipboard.writeText(text);toast('Ulanish havolasi nusxalandi — mijozga SMS yoki Telegram’da yuboring')}catch{prompt('Nusxalang:',text)}return true}
  if(a==='pro-tg-remind'){const r=PRO.aging?.rows.find(x=>x.customer_id===id);if(!confirm(`${r?.name||'Mijoz'}ga Telegram orqali ${som(r?.balance||0)} qarz eslatmasi yuborilsinmi?`))return true;
    await request('/v19/tg/remind',{method:'POST',body:{customer_id:id}});await proLoadTg();render();toast('Eslatma yuborildi. Mijoz javob bersa — guruhga xabar keladi.');return true}
  if(a==='pro-tg-bulk'){const d=prompt('Qarzi necha kundan eski bo‘lgan mijozlarga eslatma yuborilsin?\n(0 — barcha qarzdorlarga. Va’dasi hali kelmaganlarga va bugun eslatma olganlarga yuborilmaydi.)','15');if(d===null)return true;
    const n=Number(d);if(!(n>=0&&n<=365))throw new Error('0–365 oralig‘ida son kiriting');
    const r=await request('/v19/tg/remind-bulk',{method:'POST',body:{min_days:n}});toast(r.queued?`${r.queued} ta mijozga eslatma yuborilmoqda…`:'Mos keladigan ulangan qarzdor yo‘q',!r.queued);
    setTimeout(()=>proLoadTg().then(()=>{if(state.view==='debt-aging')render()}),4000);return true}
  if(a==='pro-kind'){PRO.kind=id;render();return true}
  if(a==='pro-cash-save'){const amount=Number(document.getElementById('pro-cash-amount')?.value),reason=(document.getElementById('pro-cash-reason')?.value||'').trim(),kind=PRO.kind==='in'?'in':'out';
    if(!(amount>0))throw new Error('Summani kiriting');if(reason.length<3)throw new Error('Sababni yozing (kamida 3 belgi)');
    if(!confirm(`${kind==='in'?'Kassaga kirim':'Kassadan chiqim'}: ${som(amount)}\nSabab: ${reason}\nTasdiqlaysizmi?`))return true;
    const res=await request('/v17/shifts/cash',{method:'POST',body:{client_id:'cash-'+(crypto.randomUUID?crypto.randomUUID():Date.now()+'-'+Math.random()),kind,amount,reason}});
    await proLoad('cash-ops');try{await load()}catch(e){console.warn(e)}render();toast('Saqlandi. Kassada bo‘lishi kerak: '+som(res.expected_cash));return true}
  return false}

/* Filters that react to typing/select without a button. */
document.addEventListener('input',e=>{if(e.target?.id==='pro-aging-search'){PRO.agingQuery=e.target.value;const pos=e.target.selectionStart;render();const n=document.getElementById('pro-aging-search');if(n){n.focus();try{n.setSelectionRange(pos,pos)}catch{}}}});
document.addEventListener('change',e=>{const id=e.target?.id;if(id==='pro-aging-filter'){PRO.agingFilter=e.target.value;render()}if(id==='pro-reorder-filter'){PRO.reorderFilter=e.target.value;render()}});
