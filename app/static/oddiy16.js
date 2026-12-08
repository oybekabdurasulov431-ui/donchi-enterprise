'use strict';
const $=x=>document.getElementById(x),esc=x=>String(x??'').replace(/[&<>"']/g,ch=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[ch]));
const sum=n=>new Intl.NumberFormat('uz-UZ',{maximumFractionDigits:0}).format(Number(n)||0)+' so‘m';
let user=null,current='production',data={},summary={};
async function api(path,body){const o={credentials:'same-origin',headers:{'Content-Type':'application/json'}};if(body!==undefined){o.method='POST';o.body=JSON.stringify(body)}const r=await fetch('/api'+path,o),v=await r.json().catch(()=>({}));if(!r.ok)throw Error(typeof v.detail==='string'?v.detail:'Amal bajarilmadi');return v}
function toast(message,fail=false){const el=document.createElement('div');el.className='notice'+(fail?' fail':'');el.textContent=message;document.body.append(el);setTimeout(()=>el.remove(),4500)}
function options(rows,caption='Tanlang'){return '<option value="">'+caption+'</option>'+rows.map(x=>'<option value="'+esc(x.id)+'">'+esc(x.name||x.full_name||x.lot_code)+'</option>').join('')}
const table=(heads,rows)=>'<div class="tablewrap"><table><thead><tr>'+heads.map(x=>'<th>'+esc(x)+'</th>').join('')+'</tr></thead><tbody>'+((rows.length?rows:[['Ma’lumot yo‘q']]).map(row=>'<tr>'+row.map(cell=>'<td>'+cell+'</td>').join('')+'</tr>').join(''))+'</tbody></table></div>';
const forms=(...x)=>'<div class="forms">'+x.join('')+'</div>';
const form=(title,body,action,button='Saqlash')=>'<form class="form" data-send="'+action+'"><h3>'+title+'</h3>'+body+'<button class="btn" type="submit">'+button+'</button></form>';
const field=(name,label,type='text',required=true,extra='')=>'<label>'+label+'</label><input name="'+name+'" type="'+type+'" '+(required?'required':'')+' '+extra+'>';
const select=(name,label,rows)=>'<label>'+label+'</label><select name="'+name+'" required>'+options(rows)+'</select>';
function is(...roles){return roles.includes(user?.role)}
function title(text,description){return '<h2>'+text+'</h2><p class="muted">'+description+'</p>'}
function line(order){return {id:order.id,...order};}
async function load(){const paths=['/v16/today','/products','/ingredients','/customers','/batches','/orders'];const out=await Promise.all(paths.map(p=>api(p)));[summary,data.products,data.ingredients,data.customers,data.batches,data.orders]=out;
 const priv=is('owner','manager','cashier','accountant');
 data.dispatches=priv?await api('/v13/dispatches'):[];
 data.shifts=priv?await api('/v13/shifts'):[];
 data.expenses=is('owner','manager','accountant')?await api('/expenses'):[];
 data.staff=is('owner','manager')?await api('/staff'):[];
 data.piecework=is('owner','manager','accountant')?await api('/v13/piecework'):{items:[]};
 $('who').textContent=user.full_name+' · '+summary.date+' · Oson va tushunarli boshqaruv';
 $('n-baked').textContent=summary.baked_qty;
 $('n-cash').textContent=sum(summary.money_received_orders);
 $('n-debt').textContent=sum(summary.pending_order_debt+summary.dispatch_debt);
 $('n-tomorrow').textContent=summary.tomorrow_orders;
 render();}
function render(){const p=data.products||[],ing=data.ingredients||[],cust=data.customers||[],b=data.batches||[],orders=data.orders||[],disp=data.dispatches||[],staff=data.staff||[];
 let html='';
 if(current==='production'){
 html=title('🥐 Bugun nima pishiramiz?','Mahsulot va miqdorni kiriting. Pishirish tugagach «Pishdi» tugmasini bosing. Retsept va xomashyo yetarli bo‘lishi shart.')+forms(
 form('Pishirishni rejalash',select('product_id','Mahsulot',p)+field('qty','Nechta pishiramiz?','number',true,'min="1" step="1"')+field('lot_code','Partiya raqami (masalan: P-001)'), 'plan-batch','Rejaga qo‘shish'),
 form('Tezkor mahsulot qo‘shish',field('name','Mahsulot nomi')+field('sku','Kod (masalan: KEKS01)')+field('price','Sotish narxi','number',true,'min="0"')+field('shelf_life_days','Yaroqlilik muddati (kun)','number',true,'min="1" max="365" value="3"'),'new-product','Qo‘shish'))+
 table(['Partiya','Mahsulot','Miqdor','Holati','Amal'],b.slice(0,30).map(x=>[esc(x.lot_code),esc(p.find(y=>y.id===x.product_id)?.name||'—'),esc(x.qty),esc(x.status),x.status==='planned'&&is('owner','manager','baker')?'<button class="btn secondary" data-complete="'+esc(x.id)+'">Pishdi ✓</button>':'—']));
 }else if(current==='dispatch'){
 const shops=cust.filter(x=>['shop','restaurant'].includes(x.customer_type));
 html=title('🚚 Do‘konlarga mahsulot berish','Berilgan, sotilgan, qaytgan mahsulot va pul bitta daftarda saqlanadi.')+
 forms(form('Do‘konga berish',select('customer_id','Do‘kon',shops)+select('product_id','Mahsulot',p)+field('qty','Miqdor','number',true,'min="1"')+field('unit_price','Bir dona narxi','number',true,'min="0"'),'dispatch','Mahsulot berish'),form('Yangi do‘kon',field('name','Do‘kon nomi')+field('phone','Telefon','tel',false)+field('address','Manzil','text',false)+'<input type="hidden" name="customer_type" value="shop">','new-customer','Do‘kon qo‘shish'))+
 table(['Do‘kon','Mahsulot','Berilgan','Sotilgan / qaytgan','Qarz','Amal'],disp.slice(0,80).map(x=>[esc(cust.find(c=>c.id===x.customer_id)?.name||'—'),esc(p.find(c=>c.id===x.product_id)?.name||'—'),esc(x.qty),esc(x.sold_qty)+' / '+esc(x.returned_qty),sum(x.debt),'<button class="btn secondary" data-event="'+esc(x.id)+'" data-kind="sold">Sotildi</button> <button class="btn secondary" data-event="'+esc(x.id)+'" data-kind="return">Qaytdi</button> <button class="btn secondary" data-event="'+esc(x.id)+'" data-kind="paid">Pul oldim</button>']));
 }else if(current==='debts'){
 html=title('📒 Oddiy qarz daftari','Buyurtmalar qarzi va do‘konlarga tarqatish qarzi alohida hisoblanadi. To‘lovni o‘z daftariga yozing.')+
 '<div class="chips"><span class="chip">Buyurtmalar qarzi: '+sum(summary.pending_order_debt)+'</span><span class="chip">Do‘konlar qarzi: '+sum(summary.dispatch_debt)+'</span></div>'+
 table(['Mijoz','Buyurtma','Qarz / to‘lov','Amal'],orders.filter(x=>x.status!=='cancelled').slice(0,75).map(x=>[esc(cust.find(y=>y.id===x.customer_id)?.name||'—'),esc(p.find(y=>y.id===x.product_id)?.name||'—'),'<span data-balance="'+esc(x.id)+'">Ko‘rish</span>','<button class="btn secondary" data-ledger="'+esc(x.id)+'">Qoldiq va to‘lov</button>']))+
 '<div class="banner">Do‘konlar bo‘yicha qarz: «Do‘konga berish» bo‘limidagi «Pul oldim» tugmasi orqali to‘lanadi.</div>';
 }else if(current==='cash'){
 html=title('💵 Bugungi kirim-chiqim','Pul va xarajatni yozing. Naqd kassa smenasi alohida ochib-yopiladi.')+
 '<div class="chips"><span class="chip">Buyurtmalardan bugungi to‘lov: '+sum(summary.money_received_orders)+'</span><span class="chip">Bugungi xarajat: '+sum(summary.expenses_recorded)+'</span></div>'+
 forms(form('Yangi xarajat','<label>Xarajat turi</label><select name="category"><option value="utilities">Gaz, svet, suv</option><option value="transport">Yo‘l haqi</option><option value="packaging">Qadoqlash</option><option value="rent">Ijara</option><option value="other">Boshqa</option></select>'+field('amount','Summa (so‘m)','number',true,'min="1"')+'<label>To‘lov usuli</label><select name="method"><option value="cash">Naqd</option><option value="card">Karta</option><option value="transfer">O‘tkazma</option></select>'+field('note','Izoh','text',false),'expense','Xarajat yozish'),form('Kassa smenasi',field('opening_cash','Boshlang‘ich naqd pul','number',true,'min="0" value="0"')+'<p class="muted">Smena ochilgan bo‘lsa yana ochib bo‘lmaydi.</p>','shift-open','Smenani ochish'))+
 table(['Smena','Boshlang‘ich pul','Yakun','Amal'],(data.shifts||[]).slice(0,20).map(x=>[esc(String(x.opened_at||'').slice(0,16)),sum(x.opening_cash),x.closed_at?'Yopilgan':'Ochiq',x.closed_at?'—':(x.cashier_id===user.id||user.role==='owner'?'<button class="btn secondary" data-close="'+esc(x.id)+'">Smenani yopish</button>':'—')]));
 }else if(current==='warehouse'){
 html=title('🌾 Xomashyo daftari','Un, yog‘, shakar va boshqa masalliqlar qancha qolganini ko‘ring.')+
 forms(form('Yangi xomashyo',field('name','Nomi')+'<label>O‘lchov birligi</label><select name="unit"><option value="kg">kg</option><option value="g">g</option><option value="l">litr</option><option value="dona">dona</option><option value="qop">qop</option><option value="paket">paket</option></select>'+field('min_stock','Kam qolganda ogohlantirish','number',true,'min="0" value="0"')+field('cost_per_unit','1 birlik tannarxi (so‘m)','number',true,'min="0" value="0"'),'ingredient','Qo‘shish'),form('Xomashyo kirimi',select('ingredient_id','Xomashyo',ing)+field('amount','Necha birlik keldi?','number',true,'min="0.0001" step="any"'),'restock','Omborga kirim'))+
 table(['Masalliq','Qoldiq','O‘lchov','Ogohlantirish'],ing.map(x=>[esc(x.name),esc(x.stock),esc(x.unit),x.stock<=x.min_stock?'⚠️ Kam':'Yetarli']));
 }else if(current==='report'){
 html=title('📊 Oddiy kunlik hisobot','Bugungi asosiy sonlar. Bu rasmiy buxgalteriya foydasi emas.')+
 '<div class="chips">'+[['Pishirildi',summary.baked_qty+' dona'],['Bugun buyurtma',summary.new_orders],['Ertaga',summary.tomorrow_orders+' dona'],['Qaytdi',summary.returned_order_qty+' dona'],['Ishbay hisoblandi',sum(summary.piecework_accrued_today)]].map(x=>'<span class="chip">'+x[0]+': <b>'+x[1]+'</b></span>').join('')+'</div>'+
 '<div class="banner">'+esc(summary.note)+'</div><p class="muted">Ertangi reja:</p><div id="tomorrow-plan">Reja yuklanmoqda…</div><div class="chips"><a class="chip" href="/api/v13/reports/export/dispatches?format=xlsx">Tarqatish Excel</a><a class="chip" href="/api/v13/reports/export/expenses?format=pdf">Xarajat PDF</a><a class="chip" href="/enterprise15">Keng hisobot va xodimlar</a></div>';
 }
 $('content').innerHTML=html;
 if(current==='report')api('/v13/production/plan').then(x=>{$('tomorrow-plan').innerHTML=table(['Mahsulot','Buyurtma','Tayyor','Pishirish kerak'],x.products.map(y=>[esc(y.name),esc(y.ordered),esc(y.ready_stock),esc(y.produce)]))}).catch(e=>{$('tomorrow-plan').textContent=e.message});
}
async function perform(kind,payload){if(kind==='plan-batch')return api('/batches',payload);
 if(kind==='new-product')return api('/products',payload);
 if(kind==='dispatch')return api('/v13/dispatches',payload);
 if(kind==='new-customer')return api('/customers',payload);
 if(kind==='expense')return api('/expenses',payload);
 if(kind==='piecework')return api('/v13/piecework',payload);
 if(kind==='shift-open')return api('/v13/shifts/open',payload);
 if(kind==='ingredient')return api('/ingredients',payload);
 if(kind==='restock'){const id=payload.ingredient_id;delete payload.ingredient_id;return api('/ingredients/'+encodeURIComponent(id)+'/restock',payload)}
 throw Error('Noma’lum amal');}
document.addEventListener('submit',async e=>{const f=e.target.closest('form[data-send]');if(!f)return;e.preventDefault();const button=f.querySelector('button[type=submit]'),v=Object.fromEntries(new FormData(f));for(const k of ['qty','unit_price','price','shelf_life_days','min_stock','cost_per_unit','amount','opening_cash','rate'])if(v[k]!==undefined)v[k]=Number(v[k]);button.disabled=true;try{await perform(f.dataset.send,v);toast('Muvaffaqiyatli saqlandi ✓');await load()}catch(err){toast(err.message,true)}finally{button.disabled=false}});
document.addEventListener('click',async e=>{const tab=e.target.closest('button[data-tab]');if(tab){current=tab.dataset.tab;document.querySelectorAll('.tile').forEach(t=>t.classList.toggle('active',t===tab));render();return}
 const complete=e.target.closest('[data-complete]'),event=e.target.closest('[data-event]'),ledger=e.target.closest('[data-ledger]'),close=e.target.closest('[data-close]');if(!(complete||event||ledger||close))return;
 try{if(ledger){const info=await api('/orders/'+encodeURIComponent(ledger.dataset.ledger)+'/ledger');const rem=info.summary.remaining;const amount=prompt('Qarz qoldig‘i: '+sum(rem)+'\nTo‘langan pul (so‘m):');if(amount===null||!amount.trim())return;const a=Number(amount);if(!Number.isInteger(a)||a<=0||a>rem)throw Error('Qoldiqdan katta yoki noto‘g‘ri summa');const method=prompt('To‘lov turi: cash, card yoki transfer','cash');if(method===null)return;if(!['cash','card','transfer'].includes(method))throw Error('To‘lov turini to‘g‘ri kiriting');await api('/orders/'+encodeURIComponent(ledger.dataset.ledger)+'/payments',{amount:a,method});}
 if(complete){if(!confirm('Rostdan ham mahsulot pishib tayyor bo‘ldimi? Masalliqlar ombordan kamayadi.'))return;await api('/batches/'+encodeURIComponent(complete.dataset.complete)+'/complete',{});}
 if(event){const kind=event.dataset.kind,amountMode=kind==='paid';const raw=prompt(amountMode?'Qancha pul olindi? (so‘m)':'Nechta mahsulot '+(kind==='sold'?'sotildi':'qaytdi')+'?');if(raw===null||!raw.trim())return;const n=Number(raw);if(!Number.isInteger(n)||n<=0)throw Error('Musbat butun son kerak');if(!confirm('Amalni tasdiqlaysizmi?'))return;await api('/v13/dispatches/'+encodeURIComponent(event.dataset.event)+'/events',amountMode?{kind,amount:n}:{kind,qty:n});}
 if(close){const raw=prompt('Kassadagi haqiqiy naqd pulni kiriting (so‘m)');if(raw===null||!raw.trim())return;const n=Number(raw);if(!Number.isInteger(n)||n<0)throw Error('Noto‘g‘ri summa');if(!confirm('Smenani yopasizmi?'))return;await api('/v13/shifts/'+encodeURIComponent(close.dataset.close)+'/close',{actual_cash:n});}
 toast('Amal saqlandi ✓');await load();}catch(err){toast(err.message,true)} });
(async()=>{try{user=await api('/auth/me');if(user.role==='superadmin')throw Error('Super Admin uchun asosiy paneldan foydalaning');await load()}catch(e){$('content').innerHTML='<h2>Tizimga kiring</h2><p class="muted">'+esc(e.message)+'</p><a class="btn" href="/">Login sahifasi</a>';toast(e.message,true)}})();
