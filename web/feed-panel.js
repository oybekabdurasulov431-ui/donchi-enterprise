/* MEZON Feed Store: specialized UI. Uses app.js UI helpers and authenticated API. */
const feedState={catalog:[],loaded:false,error:''};
async function loadFeedCatalog(){
  if(!navigator.onLine){feedState.error='Optom narxlarini yangilash uchun internet kerak';return}
  try{const result=await request('/feed/catalog');feedState.catalog=result.items||[];feedState.loaded=true;feedState.error=''}
  catch(err){feedState.error=err.message||'Yem katalogi yuklanmadi'}
}
function feedPanel(){
 const products=feedState.catalog;
 const feed=state.data?.store_type==='feed';
 if(!feed)return head('Yem do‘koni','Bu bo‘lim faqat yem va ozuqa do‘konlari uchun')+empty('Do‘kon turi mos emas');
 const bills=state.data?.supplier_bills||[],lots=state.data?.lots||[],deliveries=state.data?.deliveries||[];
 const owed=bills.reduce((sum,b)=>sum+Math.max(0,num(b.amount)-num(b.paid)),0);
 return head('Yem do‘koni markazi','Optom/chakana narxlar, qop va kilogramm, partiyalar, nasiya hamda korxonalar',
     btn('refresh','Yangilash','feed-refresh','secondary'))+
 '<div class="stats-grid">'+
   stat('Mahsulotlar',state.data?.products?.length||0,'Yem va ozuqa katalogi','cube')+
   stat('Mijozlar qarzi',som(state.data?.stats?.debt||0),'Nasiya daftari','wallet')+
   stat('Ta’minotchilarga qarz',som(owed),'Korxonalar hisob-kitobi','truck')+
   stat('Partiyalar',lots.length,'Ombor va yaroqlilik','grid')+
 '</div>'+
 '<div class="panel mt"><div class="panel-head"><div><h3>Tezkor boshqaruv</h3><p>Yem do‘konining asosiy modullari</p></div></div><div class="panel-body"><div class="actions" style="display:flex;flex-wrap:wrap;gap:8px">'+
 [['pos','Optom/chakana POS'],['lots','Partiyalar'],['debts','Nasiya daftari'],['companies','Korxonalar'],['deliveries','Yetkazib berish'],['inventory','Ombor']].filter(x=>canMenu(menus.find(m=>m[0]===x[0]))).map(x=>'<button class="btn secondary" data-a="nav" data-v="'+x[0]+'">'+esc(x[1])+'</button>').join('')+
 '</div></div></div>'+
 '<div class="panel mt"><div class="panel-head"><div><h3>Optom va chakana narxlar</h3><p>Har bir yem mahsulotiga ikki xil narx va optomning eng kam miqdorini kiriting</p></div></div>'+
 (feedState.error?'<div class="alert">'+esc(feedState.error)+'</div>':'')+
 (!feedState.loaded?'<div class="panel-body">Narxlar yuklanmoqda. «Yangilash» tugmasini bosing.</div>':
 table(['MAHSULOT','BIRLIK','CHAKANA','OPTOM','MIN. OPTOM','AMAL'],products.map(p=>{
 const writable=can('owner','manager');const key=esc(p.id);
 return '<tr><td><b>'+esc(p.name)+'</b><small>'+esc(p.sku)+'</small></td><td>'+esc(p.unit)+'</td>'+
 '<td><input class="input" aria-label="Chakana narx" type="number" min="0" step="any" data-feed-retail="'+key+'" value="'+num(p.retail_price)+'" '+(writable?'':'disabled')+'></td>'+
 '<td><input class="input" aria-label="Optom narx" type="number" min="0" step="any" data-feed-wholesale="'+key+'" value="'+num(p.wholesale_price)+'" '+(writable?'':'disabled')+'></td>'+
 '<td><input class="input" aria-label="Minimal optom miqdor" type="number" min="0.001" step="any" data-feed-min="'+key+'" value="'+num(p.wholesale_min_qty)+'" '+(writable?'':'disabled')+'></td>'+
 '<td>'+(writable?'<button class="btn sm" data-a="feed-save" data-id="'+key+'">Saqlash</button>':'—')+'</td></tr>'
 })))+
 '</div><div class="alert mt">Narxlar POS’da taklif sifatida ishlatiladi. Yakuniy to‘lov kassir tasdiqlagan narx bilan hisoblanadi.</div>';
}
async function feedAction(el,a,mid){
 if(a==='feed-refresh'){await loadFeedCatalog();render();return true}
 if(a==='feed-save'){
   if(!can('owner','manager'))throw new Error('Narxlarni o‘zgartirish ruxsati yo‘q');
   const find=name=>Number(document.querySelector('[data-feed-'+name+'="'+CSS.escape(mid)+'"]')?.value);
   const retail=find('retail'),wholesale=find('wholesale'),min=find('min');
   if(![retail,wholesale,min].every(Number.isFinite)||retail<0||wholesale<0||min<=0)
      throw new Error('Narx va miqdor noto‘g‘ri');
   await request('/feed/products/'+encodeURIComponent(mid)+'/pricing',{method:'PUT',
     body:{retail_price:retail,wholesale_price:wholesale,wholesale_min_qty:min}});
   await loadFeedCatalog();render();toast('Optom/chakana narxlar saqlandi');return true
 }
 return false
}

/* Default quote in the existing POS; cashiers can still override manually. */
const feedManualPrices=new Set();
function applyFeedPrice(productId){
 if(state.data?.store_type!=='feed'||feedManualPrices.has(productId))return;
 const item=feedState.catalog.find(x=>x.id===productId);
 if(!item)return;
 const qty=num(state.cart[productId]),minimum=num(item.wholesale_min_qty)||10;
 const price=qty>=minimum?num(item.wholesale_price):num(item.retail_price);
 if(price>0)state.cartPrices[productId]=price;
}
