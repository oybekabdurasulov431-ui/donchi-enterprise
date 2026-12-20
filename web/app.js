/* MEZON 1.0 Enterprise — no CDN dependencies; offline-first POS with IndexedDB outbox */
'use strict';
const $=sel=>document.querySelector(sel);
const fmt=n=>{const v=Number(n)||0,a=Math.round(Math.abs(v)*100)/100;let [i,d]=a.toFixed(2).split('.');i=i.replace(/\B(?=(\d{3})+(?!\d))/g,'\u202f');d=d.replace(/0+$/,'');return (v<0&&a?'-':'')+i+(d?','+d:'')};
const som=n=>fmt(n)+' so‘m';
const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const UZ_MON=['yan','fev','mar','apr','may','iyn','iyl','avg','sen','okt','noy','dek'];
const dt=x=>{if(!x)return '—';const d=new Date(x);if(isNaN(d))return '—';const n=new Date(),t=String(d.getHours()).padStart(2,'0')+':'+String(d.getMinutes()).padStart(2,'0'),day=new Date(d.getFullYear(),d.getMonth(),d.getDate()),today=new Date(n.getFullYear(),n.getMonth(),n.getDate()),diff=Math.round((today-day)/864e5);
  if(diff===0)return 'Bugun, '+t;if(diff===1)return 'Kecha, '+t;return d.getDate()+'-'+UZ_MON[d.getMonth()]+(d.getFullYear()!==n.getFullYear()?' '+d.getFullYear():'')+', '+t};
const num=x=>Number(x)||0;
const id=()=>crypto.randomUUID();
const portal=location.pathname.startsWith('/platform')?'platform':'store';
const roleHome=()=>menuRole()==='superadmin'?'/platform/':'/app/';
function routePortal(){if(!session)return false;const right=roleHome();if(location.pathname!==right){location.replace(right);return true}return false}
function ownShift(){return (state.data?.shifts||[]).find(x=>x.status==='open'&&x.cashier_id===session?.user?.id)}
const icons={phone:'<path d="M22 16.9v3a2 2 0 0 1-2.2 2 19.8 19.8 0 0 1-8.6-3.1 19.5 19.5 0 0 1-6-6A19.8 19.8 0 0 1 2.1 4.2 2 2 0 0 1 4.1 2h3a2 2 0 0 1 2 1.7c.1 1 .4 1.9.7 2.8a2 2 0 0 1-.5 2.1L8 9.9a16 16 0 0 0 6 6l1.3-1.3a2 2 0 0 1 2.1-.4c.9.3 1.8.6 2.8.7a2 2 0 0 1 1.7 2z"/>',grid:'<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
  users:'<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>',
  cart:'<circle cx="9" cy="21" r="1"/><circle cx="20" cy="21" r="1"/><path d="M1 1h4l2.68 13.39a2 2 0 0 0 2 1.61h9.72a2 2 0 0 0 2-1.61L23 6H6"/>',
  cube:'<path d="m12 2 9 5-9 5-9-5 9-5Zm-9 5v10l9 5V12M21 7v10l-9 5"/>',
  truck:'<rect x="1" y="3" width="15" height="13" rx="2"/><path d="M16 8h4l3 4v4h-7M5 20h.01M19 20h.01"/><circle cx="5" cy="18" r="2"/><circle cx="19" cy="18" r="2"/>',
  wallet:'<rect x="2" y="5" width="20" height="15" rx="2"/><path d="M2 9h20M17 15h2"/>',
  trend:'<path d="M3 17l6-6 4 4 8-8M15 7h6v6"/>',
  chart:'<path d="M4 19V5M4 19h16M8 16v-5M13 16V7M18 16V9"/>',
  gear:'<path d="M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6Z"/><path d="m19.4 15 .1 2-2.2 2.1-2-.7-1.5.6-.9 2h-3l-.9-2-1.6-.6-2 .7-2-2.1.6-2-1-1.7-1.9-.8v-3l1.9-.8 1-1.7-.6-2 2-2.1 2 .7 1.6-.6.9-2h3l.9 2 1.5.6 2-.7 2.2 2.1-.6 2 .8 1.7 2 .8v3l-2 .8Z"/>',
  moon:'<path d="M20.9 13.1A9 9 0 0 1 10.9 3.1 9 9 0 1 0 20.9 13.1Z"/>', sun:'<circle cx="12" cy="12" r="4"/><path d="M12 2v2m0 16v2M4.9 4.9l1.4 1.4m11.4 11.4 1.4 1.4M2 12h2m16 0h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
  plus:'<path d="M12 5v14M5 12h14"/>', search:'<circle cx="11" cy="11" r="8"/><path d="m21 21-4.35-4.35"/>',
  alert:'<path d="m10.3 3.3-8 14A2 2 0 0 0 4 20h16a2 2 0 0 0 1.7-2.7l-8-14a2 2 0 0 0-3.4 0ZM12 9v4M12 17h.01"/>',
  check:'<path d="m5 12 5 5L20 7"/>', receipt:'<path d="M4 2h16v20l-4-2-4 2-4-2-4 2V2Z"/><path d="M8 8h8M8 12h8M8 16h5"/>',
  download:'<path d="M12 3v13m-5-5 5 5 5-5M5 19h14"/>', refresh:'<path d="M3 11a9 9 0 0 1 15-6l2 2M20 3v4h-4M21 13a9 9 0 0 1-15 6l-2-2M4 21v-4h4"/>',
  logout:'<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4M16 17l5-5-5-5M21 12H9"/>', menu:'<path d="M4 6h16M4 12h16M4 18h16"/>',
  arrow:'<path d="m9 18 6-6-6-6"/>', close:'<path d="M18 6 6 18M6 6l12 12"/>',
  shield:'<path d="m12 2 9 4v6c0 5-4 9-9 10-5-1-9-5-9-10V6l9-4Z"/><path d="m8 12 3 3 5-5"/>',
  clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v5l4 2"/>',
  save:'<path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h12l4 4v12a2 2 0 0 1-2 2Z"/><path d="M7 3v6h10V3M7 21v-8h10v8"/>',
  trash:'<path d="M3 6h18M8 6V4h8v2m3 0-1 15H6L5 6M10 10v7M14 10v7"/>',
  edit:'<path d="M12 20h9M16.5 3.5a2.1 2.1 0 0 1 3 3L9 17l-5 1 1-5Z"/>',
  store:'<path d="M3 10V5h18v5l-2 3-4-3-3 3-3-3-4 3-2-3Zm2 3v8h14v-8M9 21v-6h6v6"/>',
  globe:'<circle cx="12" cy="12" r="10"/><path d="M2 12h20M12 2a15 15 0 0 1 0 20M12 2a15 15 0 0 0 0 20"/>'};
function ico(name,size=18){return `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round" aria-hidden="true">${icons[name]||icons.grid}</svg>`}

let dbPromise=null;
function dbOpen(){if(!dbPromise){dbPromise=new Promise((resolve,reject)=>{let r;try{r=indexedDB.open('donchi-offline-clean-1.1',1)}catch(e){reject(e);return}const timer=setTimeout(()=>reject(new Error('Offline database open timeout')),5000);r.onupgradeneeded=()=>{if(!r.result.objectStoreNames.contains('snapshots'))r.result.createObjectStore('snapshots');if(!r.result.objectStoreNames.contains('outbox'))r.result.createObjectStore('outbox',{keyPath:'id'})};r.onsuccess=()=>{clearTimeout(timer);resolve(r.result)};r.onerror=()=>{clearTimeout(timer);reject(r.error)};r.onblocked=()=>{clearTimeout(timer);reject(new Error('Offline database blocked'))}}).catch(e=>{dbPromise=null;throw e})}return dbPromise}
async function idb(store,mode,fn){const d=await dbOpen();return new Promise((resolve,reject)=>{const t=d.transaction(store,mode),s=t.objectStore(store);let result;try{result=fn(s)}catch(e){reject(e);return}t.oncomplete=()=>resolve(result?.result);t.onerror=()=>reject(t.error)})}
const cacheGet=k=>idb('snapshots','readonly',s=>s.get(k));
const cacheSet=(k,x)=>idb('snapshots','readwrite',s=>s.put(x,k));
const queueAll=async()=>{const rows=await idb('outbox','readonly',s=>s.getAll());return (rows||[]).sort((a,b)=>a.created_at.localeCompare(b.created_at))};
const queuePut=x=>idb('outbox','readwrite',s=>s.put(x));
const queueDelete=k=>idb('outbox','readwrite',s=>s.delete(k));

let session=null;
let previousSession=null;
try{previousSession=null}catch{}
localStorage.removeItem('donchi-clean-session'); // migrate old bearer credential only once
function rememberUser(user){try{localStorage.setItem('donchi-clean-last-user',JSON.stringify(user))}catch(e){console.warn('Remembering user unavailable',e)}}
function previousUser(){try{return JSON.parse(localStorage.getItem('donchi-clean-last-user')||'null')}catch{return null}}
const state={branchId:localStorage.getItem('donchi-clean-branch')||null,data:null,stores:[],role:null,view:'dashboard',storeId:localStorage.getItem('donchi-clean-shop'),online:navigator.onLine,usingCache:false,cart:{},cartPrices:{},companies:[],categories:[],customerSearch:'',debtSearch:'',ledger:null,dayOverview:null,notifications:[],notificationUnread:0,salesHistory:[],salesHistoryTotal:0,salesHistoryOffset:0,payMode:'cash',posCustomer:'',query:'',theme:localStorage.getItem('donchi-clean-theme')||'light',modal:null,modalData:null,logoDraft:'',mobileNav:false,pending:[],syncing:false,lastReceipt:null};
document.documentElement.dataset.theme=state.theme;
// The selected shop/branch is browser-local, but the authenticated account is
// authoritative. Never carry another account's selection into the next login.
function adoptAccountStore(user,{newLogin=false}={}){
  const nextStore=user?.store_id||null;
  if(newLogin||(state.storeId||null)!==nextStore){
    state.branchId=null;
    try{localStorage.removeItem('donchi-clean-branch')}catch(e){console.warn('Branch preference unavailable',e)}
  }
  state.storeId=nextStore;
  try{localStorage.setItem('donchi-clean-shop',nextStore||'')}catch(e){console.warn('Shop preference unavailable',e)}
}

function snapshotKey(){return `v5:${session?.user?.id||'anon'}:${state.storeId||session?.user?.store_id||''}:${state.branchId||'default'}`}
function menuRole(){return session?.user?.role||''}
function can(...roles){return roles.includes(menuRole())}
function hasData(){return !!state.data?.store}
function badge(text,cls=''){return `<span class="pill ${cls}">${esc(text)}</span>`}
function toast(msg,err=false){const d=document.createElement('div');d.className='toast'+(err?' error':'');d.textContent=msg;$('#toasts').appendChild(d);setTimeout(()=>d.remove(),5000)}
let suspendedNotice=false;
const isStoreSuspended=e=>e?.status===403&&['Do‘kon vaqtincha to‘xtatilgan','Do‘kon faol emas'].includes(e.message);
function showSuspendedNotice(){suspendedNotice=true;logout();const alert=$('#store-suspended-notice');alert?.focus();}
function looksNetwork(e){return e instanceof TypeError||e.name==='AbortError'||e.network}
async function request(path,{method='GET',body,storeId=state.storeId,branchId=state.branchId}={}){
  const controller=new AbortController();const timer=setTimeout(()=>controller.abort(),12000);window.ui10Busy?.(1);
  try{
    const resp=await fetch('/api'+path,{method,headers:{'Content-Type':'application/json',...(session?.token?{'Authorization':'Bearer '+session.token}:{}),...(storeId?{'X-Store-ID':storeId}:{}),...(branchId?{'X-Branch-ID':branchId}:{})},body:body===undefined?undefined:JSON.stringify(body),credentials:'same-origin',signal:controller.signal});
    let json;try{json=await resp.json()}catch{json={detail:`Server xatosi: HTTP ${resp.status}`}}
    if(!resp.ok){
      const message=typeof json.detail==='string'?json.detail:'Ma’lumotlar noto‘g‘ri';
      const trace=resp.status>=500?resp.headers.get('X-Request-ID'):null;
      const error=new Error(message+(trace?' (so‘rov: '+trace+')':''));
      error.status=resp.status;throw error
    }
    state.online=true;return json;
  }finally{clearTimeout(timer);window.ui10Busy?.(-1)}
}
async function load(){
  if(!session)return render();
  try{
    let result;
    // An old browser tab may carry a branch from another account or an
    // ephemeral demo database that was recreated after Render woke up.
    try{
      result=await request('/bootstrap',{storeId:session.user.store_id||null});
    }catch(error){
      if(isStoreSuspended(error)||error.status!==403||!state.branchId||!session.user.store_id)throw error;
      // Only retry the read-only bootstrap; never relax mutation permissions.
      result=await request('/bootstrap',{storeId:session.user.store_id,branchId:null});
      state.branchId=null;
      try{localStorage.removeItem('donchi-clean-branch')}catch(e){console.warn('Branch preference unavailable',e)}
    }
    state.data=result.data;state.stores=result.stores||[];
    if(menuRole()==='superadmin'&&navigator.onLine){try{await sa6Load()}catch(e){console.warn('SuperAdmin 6 summary unavailable',e)}}
    if(can('owner','manager','warehouse')){try{await refreshCategories()}catch(e){console.warn('Categories unavailable',e)}}
    if(state.data?.store_type==='feed'&&navigator.onLine){await loadFeedCatalog()}
    if(state.data?.store_type==='kilyonka'&&navigator.onLine){try{await refreshKilyonka()}catch(e){console.warn('Kilyonka data unavailable',e)}}
    if(can('owner','manager')){try{state.dayOverview=await request('/v6/today')}catch(e){console.warn('Daily overview unavailable',e)}}
    if(can('owner','manager')){try{await refreshNotifications()}catch(e){console.warn('Notifications unavailable',e)}}
    state.branchId=result.data?.branch_id||null;
    if(state.branchId){try{localStorage.setItem('donchi-clean-branch',state.branchId)}catch(e){console.warn('Branch preference unavailable',e)}}
    state.storeId=menuRole()==='superadmin'?null:(session.user.store_id||state.data?.store?.id||null);
    state.usingCache=false;
    // Browser storage can be unavailable (private mode, quota, blocked IndexedDB).
    // Do not mark a successful server response as a failed API request.
    try{await cacheSet(snapshotKey(),{data:state.data,stores:state.stores,at:Date.now()})}
    catch(cacheError){console.warn('Offline snapshot could not be saved:',cacheError)}
    try{localStorage.setItem('donchi-clean-shop',state.storeId||'')}catch(cacheError){console.warn('Shop preference not saved:',cacheError)}
  }catch(e){
    if(isStoreSuspended(e)){try{await request('/logout',{method:'POST',storeId:null,branchId:null})}catch(err){console.warn('Session logout:',err)}showSuspendedNotice();return}
    if(e.status===401){logout('Sessiya muddati tugadi. Qayta kiring.');return}
    if(!looksNetwork(e)){toast(e.message,true);render();return}
    state.online=false;
    let cached=null;try{cached=await cacheGet(snapshotKey())}catch(cacheError){console.warn('Offline snapshot unavailable',cacheError)}
    if(cached){state.data=cached.data;state.stores=cached.stores;state.usingCache=true}
    else {toast('Internet yo‘q. Bu do‘kon bir marta online ochilgan bo‘lishi kerak.',true)}
  }
  try{state.pending=await queueAll()}catch(cacheError){
    state.pending=[];
    console.warn('Offline queue unavailable:',cacheError);
  }
  if(state.view==='team'&&state.online){try{await workforceLoad()}catch(e){console.warn('Workforce view:',e)}}
  render();
}
function saveCache(){if(state.data)cacheSet(snapshotKey(),{data:state.data,stores:state.stores,at:Date.now()}).catch(console.error)}
function logout(msg){m9StopCamera();state.lastReceipt=null;M9.scope='';session=null;state.data=null;state.pending=[];localStorage.removeItem('donchi-clean-session');localStorage.removeItem('donchi-clean-last-user');localStorage.removeItem('donchi-clean-shop');localStorage.removeItem('donchi-clean-branch');state.storeId=null;state.branchId=null;state.cart={};state.posCustomer='';render();if(msg)toast(msg,true)}
async function signOut(){
  if(visibleOutbox().length && !confirm('Sinxronlanmagan savdolar mavjud. Hisobdan chiqsangiz, ularni keyin shu hisob bilan qayta kirib tekshirishingiz kerak. Chiqasizmi?'))return;
  if(!navigator.onLine){toast('To‘liq chiqish uchun serverga ulaning',true);return}
  try{await request('/logout',{method:'POST',storeId:null})}
  catch(e){if(looksNetwork(e)){toast('Serverga ulanishni tekshiring',true);return}}
  logout();
}
async function login(username,password){try{suspendedNotice=false;const r=await request('/login',{method:'POST',body:{username,password,totp:document.querySelector('#login-form [name=totp]')?.value||null},storeId:null});session={user:r.user};rememberUser(r.user);adoptAccountStore(r.user,{newLogin:true});state.view=menuRole()==='superadmin'?'platform':menuRole()==='seller'||menuRole()==='warehouse'?'team':'dashboard';state.cart={};if(routePortal())return;await load();if(session)toast('Xush kelibsiz, '+r.user.full_name)}catch(e){if(isStoreSuspended(e)){showSuspendedNotice();return}const old=$('#store-suspended-notice');if(old)old.remove();toast(e.message||'Ulanish xatosi',true)}}
async function switchShop(shop){if(!shop||shop===state.storeId)return;state.storeId=shop;state.branchId=null;try{localStorage.removeItem('donchi-clean-branch')}catch(e){console.warn(e)}state.cart={};state.posCustomer='';state.query='';state.view=menuRole()==='superadmin'?'platform':'dashboard';await load()}
async function mutate(path,body,{method='POST',offlineType=null}={}){
  if(!state.online && !offlineType)throw new Error('Bu amal uchun internet kerak');
  try{const r=await request(path,{method,body});await load();return {offline:false,result:r}}
  catch(e){
    if(e.status===401){
      logout('Sessiya tugagan. Qayta kiring.');
      throw new Error('Sessiya tugagan. Qayta kiring.');
    }
    if(e.status||!offlineType||!looksNetwork(e))throw e;
    state.online=false;
    const op={id:id(),store_id:state.storeId,branch_id:state.branchId,user_id:session.user.id,path,method,body,type:offlineType,status:'pending',error:'',created_at:new Date().toISOString()};
    await queuePut(op);state.pending=await queueAll();applyOptimistic(op);saveCache();render();toast('Internet yo‘q — amal offline navbatga yozildi');return {offline:true,result:{ok:true}}
  }
}
function applyOptimistic(op){const d=state.data;if(!d)return;
  if(op.type==='customer')d.customers.unshift({...op.body,created_at:new Date().toISOString()});
  if(op.type==='sale'){
    const lines=op.body.lines.map(x=>{const p=d.products.find(z=>z.id===x.product_id);if(p){p.stock=Math.max(0,p.stock-x.qty);if(d.branch_stock&&d.branch_stock[p.id]!==undefined)d.branch_stock[p.id]=Math.max(0,d.branch_stock[p.id]-x.qty)}return {...x,name:p?.name||'Mahsulot',price:x.unit_price||0,cost:p?.cost||0,unit:p?.unit||''}});
    const total=lines.reduce((s,x)=>s+x.qty*x.price,0),debt=Math.max(0,total-num(op.body.cash_paid)-num(op.body.card_paid));
    d.sales.unshift({id:op.id,customer_id:op.body.customer_id,customer_name:d.customers.find(c=>c.id===op.body.customer_id)?.name||'',subtotal:total,cash_paid:op.body.cash_paid,card_paid:op.body.card_paid,debt,created_at:new Date().toISOString(),lines,offline:true});
    const b=d.balances.find(x=>x.id===op.body.customer_id);if(b)b.balance+=debt;
    d.stats.revenue+=total;d.stats.today+=total;d.stats.debt+=debt;d.stats.sale_count++;
  }
  if(op.type==='payment'){
    const b=d.balances.find(x=>x.id===op.body.customer_id);if(b)b.balance-=op.body.amount;
    d.stats.debt-=op.body.amount;
    d.payments.unshift({...op.body,id:op.id,created_at:new Date().toISOString(),offline:true,customer_name:d.customers.find(x=>x.id===op.body.customer_id)?.name});
  }
}
async function syncQueue(){if(state.syncing||!session||!navigator.onLine)return;
  state.syncing=true;render();let count=0;
  try{
    const pending=await queueAll();
    for(const op of pending){
      if(op.user_id!==session.user.id||op.store_id!==state.storeId)continue;
      if(op.status==='error'){
        toast('Offline navbatda qo‘lda tekshirilishi kerak bo‘lgan amal bor. Sinxronlash oynasini oching.',true);
        break;
      }
      try{
        await request(op.path,{method:op.method,body:op.body,branchId:op.branch_id});await queueDelete(op.id);count++;
      }catch(e){
        if(looksNetwork(e)){state.online=false;break}
        if(e.status===401){toast('Sessiya tugagan. Qayta kiring.',true);break}
        op.status='error';op.error=e.message;await queuePut(op);toast('Sinxronlash to‘xtadi: '+e.message,true);break;
      }
    }
    state.pending=await queueAll();
    if(count)toast(`${count} ta offline amal serverga yuborildi`);
    if(state.online){try{const r=await request('/bootstrap');state.data=r.data;state.stores=r.stores;state.usingCache=false;await saveCache()}catch(e){console.warn(e)}}
  }finally{state.syncing=false;render()}
}
function visibleOutbox(){return state.pending.filter(op=>op.user_id===session?.user?.id&&op.store_id===state.storeId)}
async function retryOfflineOp(opId){
  const op=visibleOutbox().find(x=>x.id===opId&&x.status==='error');
  if(!op)return;
  if(!confirm('Avval serverdagi natijani va ombor qoldig‘ini tekshiring. Amalni qayta yuborishni tasdiqlaysizmi?'))return;
  op.status='pending';op.error='';await queuePut(op);
  state.pending=await queueAll();
  await syncQueue();
}
async function discardOp(opId){const op=visibleOutbox().find(x=>x.id===opId);if(!op)return;if(!confirm('Offline amalni bekor qilasizmi? Bu savdo serverga YUBORILMAYDI.'))return;await queueDelete(opId);state.pending=await queueAll();if(state.online)await load();else toast('Amal navbatdan olib tashlandi. Offline ko‘rinish qayta online bo‘lganda yangilanadi.');render()}
const menus=[
 ['platform','Super Admin','shield',['superadmin'],'PLATFORMA'],
 ['releases-admin','Yangiliklarni boshqarish','megaphone',['superadmin'],'PLATFORMA'],
 ['inquiries','Demo so‘rovlari','users',['superadmin'],'PLATFORMA'],
 ['bot-requests','Bot so‘rovlar','message',['superadmin'],'PLATFORMA'],
 ['sa-alerts','Xabarnomalar','bell',['superadmin'],'PLATFORMA'],
 ['platform-settings','Sozlamalar','gear',['superadmin'],'PLATFORMA'],
 ['dashboard','Boshqaruv paneli','grid',['owner','manager'],'SAVDO'],
 ['pos','Sotuvchi / POS','cart',['seller','manager','owner'],'SAVDO'],
 ['shifts','Kassa smenasi','clock',['seller','manager','owner'],'SAVDO'],
 ['cash-ops','Kassa kirim-chiqim','wallet',['seller','manager','owner'],'SAVDO'],
 ['returns','Qaytarishlar','receipt',['manager','owner'],'SAVDO'],
 ['sales-history','Sotuvlar tarixi','receipt',['seller','manager','owner'],'SAVDO'],
 ['sector','Sohaga mos buyurtmalar','cube',['owner','manager','seller','warehouse'],'SAVDO'],
 ['smart9','Smart Business 9.0','grid',['owner','manager','seller','warehouse'],'SAVDO'],
 ['products','Mahsulotlar','cube',['warehouse','manager','owner'],'OMBOR'],
 ['categories','Kategoriyalar','grid',['warehouse','manager','owner'],'OMBOR'],
 ['inventory','Ombor & Kirim','truck',['warehouse','manager','owner'],'OMBOR'],
 ['lots','Partiyalar va muddati','cube',['warehouse','manager','owner'],'OMBOR'],
 ['branches','Filiallar va transfer','store',['warehouse','manager','owner'],'OMBOR'],
 ['deliveries','Yetkazib berish','truck',['seller','manager','owner'],'OMBOR'],
 ['customers','Mijozlar','users',['seller','manager','owner'],'MIJOZLAR VA QARZ'],
 ['debts','Nasiya daftari','wallet',['seller','manager','owner'],'MIJOZLAR VA QARZ'],
 ['crm','CRM va mijoz kartasi','users',['manager','owner'],'MIJOZLAR VA QARZ'],
 ['pro-reports','Hisobot markazi','trend',['manager','owner'],'MOLIYA VA HISOBOT'],
 ['analytics','Hisobotlar','chart',['manager','owner'],'MOLIYA VA HISOBOT'],
 ['finance','Moliya va ta’minotchilar','wallet',['manager','owner'],'MOLIYA VA HISOBOT'],
 ['companies','Korxonalar va optom xarid','truck',['manager','owner'],'MOLIYA VA HISOBOT'],
 ['insights','Aqlli tahlilchi','chart',['manager','owner'],'MOLIYA VA HISOBOT'],
 ['telegram','Telegram hisobotlari','megaphone',['owner'],'MOLIYA VA HISOBOT'],
 ['notifications','Xabarnomalar','bell',['manager','owner'],'TIZIM'],
 ['team','Xodimlar','users',['owner','manager','seller','warehouse'],'TIZIM'],
 ['security','Audit va xavfsizlik','shield',['owner'],'TIZIM'],
 ['settings','Sozlamalar','gear',['owner'],'TIZIM'],
 ['sync','Sinxronlash','refresh',['warehouse','seller','manager','owner'],'TIZIM'],
 ['updates','MEZON yangiliklari','receipt',['seller','warehouse','manager','owner'],'TIZIM']
];
function canMenu(m){const sec=state.data?.sector;if(sec?.supported){if(m[0]==='sector'&&!sec.features?.sector_orders)return false;if(m[0]==='lots'&&!sec.features?.sector_batches)return false;if(m[0]==='deliveries'&&!sec.features?.sector_delivery)return false;}const key={'pro-reports':'analytics',debts:'debts',returns:'returns',analytics:'analytics',deliveries:'delivery',finance:'finance',companies:'finance',crm:'crm',branches:'branches',telegram:'telegram',insights:'insights'}[m[0]];return can(...m[3])&&(m[0]!=='feed-panel'||state.data?.store_type==='feed')&&(m[0]!=='sector'||sectorAvailable())&&(!key||state.data?.features?.[key]!==false)}
function navItems(){const groups=[];menus.filter(canMenu).forEach(m=>{let g=groups[groups.length-1];if(!g||g.name!==m[4]){g={name:m[4],items:[]};groups.push(g)}g.items.push(m)});const closed=typeof ui10Collapsed==='function'?ui10Collapsed():[];return groups.map(g=>{const shut=closed.includes(g.name)&&!g.items.some(m=>m[0]===state.view);return `<div class="nav-group ${shut?'collapsed':''}"><button type="button" class="nav-group-head" data-a="nav-group" data-g="${esc(g.name)}" aria-expanded="${!shut}">${esc(g.name)}${shut?`<span class="count">· ${g.items.length}</span>`:''}<span class="chev"><svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="m6 9 6 6 6-6"/></svg></span></button><div class="nav-items">${g.items.map(m=>`<button class="navlink ${state.view===m[0]?'active':''}" data-a="nav" data-v="${m[0]}">${ico(m[2])}<span>${state.data?.store_type==='confectionery'&&m[0]==='sector'?'QANDOLAT PRO / Buyurtmalar':isKilyonka()&&m[0]==='sector'?'Kilyonka buyurtmalari':m[1]}</span>${m[0]==='sa-alerts'&&SA6.unread?badge(SA6.unread>99?'99+':SA6.unread,'warning'):m[0]==='notifications'&&(state.notificationUnread+controlAlertCount())?badge(state.notificationUnread+controlAlertCount(),'warning'):m[0]==='sync'&&visibleOutbox().length?badge(visibleOutbox().length,'warning'):''}</button>`).join('')}</div></div>`}).join('')+(state.data?.store_type==='confectionery'?qpSidebarActions():'')}
function qpSidebarActions(){
 const cfg=state.data?.sector?.features||{},items=[];
 if(cfg.sector_orders&&can('owner','manager','seller'))items.push(['qp-order','plus','Buyurtma olish']);
 if(can('owner','manager')&&state.data?.features?.finance!==false)items.push(['new-expense','wallet','Xarajat kiritish']);
 if(can('owner','manager','seller','warehouse'))items.push(['wf-self-in','clock','Ishga keldim'],['wf-self-out','clock','Ishdan ketdim']);
 if(!items.length)return '';
 return '<div class="nav-group"><div class="nav-group-head">QANDOLAT PRO</div><div class="nav-items">'+items.map(([a,i,n])=>'<button class="navlink" data-a="'+a+'">'+ico(i)+'<span>'+n+'</span></button>').join('')+'</div></div>';
}
function head(title,subtitle,actions=''){return `<div class="page-head"><div><p class="eyebrow">MEZON • BUSINESS SUITE</p><h1>${title}</h1><p class="subtitle">${subtitle}</p></div><div class="actions">${actions}</div></div>`}
function btn(icon,text,a,cls=''){return `<button class="btn ${cls}" data-a="${a}">${ico(icon,16)} ${text}</button>`}
function stat(label,value,sub,icon='chart',color=''){return `<div class="stat"><div class="stat-top"><span class="slabel">${label}</span><span class="stat-icon ${color}">${ico(icon)}</span></div><div class="svalue"${typeof ui10Value==='function'?ui10Value(value).title:''}>${typeof ui10Value==='function'?ui10Value(value).html:value}</div><small>${sub}</small></div>`}
function empty(label='Ma’lumot hozircha yo‘q',sub='Yangi ma’lumot qo‘shilganda shu yerda paydo bo‘ladi'){return `<div class="empty"><div class="empty-ico">${ico('cube',26)}</div><h4>${label}</h4><p>${sub}</p></div>`}
function table(headers,rows){return `<div class="tablewrap"><table class="table"><thead><tr>${headers.map(x=>`<th>${x}</th>`).join('')}</tr></thead><tbody>${rows.join('')||`<tr><td colspan="${headers.length}">${empty()}</td></tr>`}</tbody></table></div>`}
function formField(name,label,type='text',value='',options={}){const attrs=`name="${name}" ${options.required?'required':''} ${options.min!==undefined?`min="${options.min}"`:''} ${options.step?`step="${options.step}"`:''}`;return `<div class="form-group"><label>${label}</label><input class="input" type="${type}" ${attrs} value="${esc(value)}" placeholder="${esc(options.placeholder||'')}"/></div>`}
function opts(arr,sel){return arr.map(([val,label])=>`<option value="${esc(val)}" ${String(val)===String(sel)?'selected':''}>${esc(label)}</option>`).join('')}
function selField(name,label,arr,selected){return `<div class="form-group"><label>${label}</label><select class="input" name="${name}">${opts(arr,selected)}</select></div>`}
const DONCHI_STORE_PROFILES = {"feed":{"label":"Yem va ozuqa","units":["qop","kg","tonna","dona","litr"]},"metal":{"label":"Metall va temir","units":["metr","kg","tonna","dona","m²","list"]},"construction":{"label":"Qurilish mollari","units":["dona","qop","kg","metr","m²","m³","litr"]},"grocery":{"label":"Oziq-ovqat","units":["dona","kg","gramm","litr","ml","quti"]},"auto":{"label":"Avtozapchast","units":["dona","juft","komplekt","to‘plam","litr"]},"furniture":{"label":"Mebel","units":["dona","komplekt","metr","m²"]},"clothing":{"label":"Kiyim-kechak","units":["dona","juft","komplekt"]},"phone":{"label":"Telefon va aksessuar","units":["dona","komplekt","quti"]},"electrical":{"label":"Elektr jihozlari","units":["dona","metr","rulon","komplekt"]},"agriculture":{"label":"Qishloq xo‘jaligi","units":["dona","kg","tonna","qop","litr"]},"chemicals":{"label":"Maishiy kimyo","units":["dona","quti","litr","ml","kg"]},"household":{"label":"Uy-ro‘zg‘or","units":["dona","juft","komplekt","quti"]}};
Object.assign(DONCHI_STORE_PROFILES,SECTOR_PROFILES);
function storeTypeField(){return `<div class="form-group"><label for="donchi-store-type">Do‘kon faoliyat turi</label><select class="input" id="donchi-store-type" name="store_type">${Object.entries(DONCHI_STORE_PROFILES).map(([key,item])=>`<option value="${esc(key)}">${esc(item.label)}</option>`).join('')}</select><small style="display:block;margin-top:8px;color:var(--muted)">Do‘kon turi bo‘yicha soha modullari, mahsulot birliklari va menyu avtomatik moslashadi.</small></div><div class="form-group" aria-live="polite"><label>Ushbu do‘kon uchun o‘lchov birliklari</label><div id="donchi-store-units" class="donchi-store-units" style="display:flex;flex-wrap:wrap;gap:7px;margin-top:7px"></div></div>`}
document.addEventListener('change',event=>{if(event.target?.id==='donchi-store-type')refreshStoreUnitPreview();
 if(event.target?.dataset?.sectorStatus){const el=event.target;const orderId=el.dataset.sectorStatus;request('/v11/sector/orders/'+encodeURIComponent(orderId)+'/status',{method:'PUT',body:{status:el.value}}).then(refreshSector).then(render).catch(err=>{toast(err.message,true);refreshSector().then(render)})}});
function refreshStoreUnitPreview(){const type=document.getElementById('donchi-store-type');const box=document.getElementById('donchi-store-units');if(!type||!box)return;box.replaceChildren();for(const unit of (DONCHI_STORE_PROFILES[type.value]?.units||[])){const chip=document.createElement('span');chip.textContent=unit;chip.style.cssText='border:1px solid var(--stroke);border-radius:9px;background:var(--surface2);padding:6px 11px;font-weight:650';box.append(chip)}}

function renderLogin(){return `<div class="login-wrap"><div class="login-left"><div class="login-brand"><span class="brand-mark brand-icon"><img src="/icon.svg" alt="" /></span><div>ME<span style="color:#E4B768">ZON</span><div class="brand-sub">BIZNES BOSHQARUV PLATFORMASI</div></div></div><div><span class="login-tag">${ico('shield',15)} ONLINE + OFFLINE PWA</span><h1>Savdo, ombor va nasiyani bir joydan boshqaring.</h1><p>Barcha turdagi do‘konlar uchun tezkor POS, ombor, kassa va hisob-kitobni yagona platformadan boshqaring.</p></div><div style="color:#aec4cd;font-size:12px">© MEZON 2026 · Professional boshqaruv platformasi</div></div><div class="login-form-area"><div class="brand-mark brand-icon" style="margin-bottom:30px"><img src="/icon.svg" alt="MEZON"/></div><h2>Xush kelibsiz!</h2><p class="sub">Hisobingizga bir marta kiring. Ushbu qurilmada sessiya saqlanadi.</p>${suspendedNotice?`<section id="store-suspended-notice" class="mz-suspended-notice" role="alert" tabindex="-1"><div class="mz-suspended-icon" aria-hidden="true">${ico('alert',26)}</div><div><span class="mz-suspended-status">KIRISH VAQTINCHA CHEKLANGAN</span><h3>Do‘kon vaqtincha to‘xtatilgan</h3><p>Login va parolingiz to‘g‘ri. Do‘kon faoliyatini qayta tiklash uchun platforma administratoriga murojaat qiling.</p><small>Do‘kon qayta faollashtirilgach, shu login va parolingiz bilan kirishingiz mumkin.</small></div></section>`:''}<form id="login-form">${formField('username','Login','text','','').replace('type="text"','type="text" autocomplete="username" autocapitalize="none"')}${formField('password','Parol','password','','').replace('type="password"','type="password" autocomplete="current-password"')}${formField('totp','2FA kodi (yoqilgan bo‘lsa)','text','','')}<button type="submit" class="btn block" style="margin-top:13px">${ico('arrow',17)} Tizimga kirish</button></form><div class="login-install">${window.DONCHI_PWA?.button()||''}<small>Android, Windows va mos brauzerlarda ilova sifatida o‘rnating.</small></div><p class="subtitle" style="margin-top:25px">${ico('shield',16)} Har bir do‘kon ma’lumotlari alohida himoyalangan. Sessiya ushbu qurilmada 30 kun saqlanadi va foydalanilganda yangilanadi. Chiqish tugmasi sessiyani bekor qiladi.</p></div></div>`}
/* MEZON Control tools; no new menu sections. */
const controlState={owner:null,audit:null,backups:null,alerts:null,q:'',offset:0};
function controlCurrent(){
 const key=session?.user?.id+':'+state.storeId;
 if(controlState.owner!==key)Object.assign(controlState,{owner:key,audit:null,backups:null,alerts:null,q:'',offset:0});
 return controlState;
}
async function controlLoad(view){
 const c=controlCurrent(),key=c.owner;
 if(!state.online)return;
 try{
  if(view==='security'&&can('owner')){const r=await request('/control/audit?limit=50&offset='+c.offset+'&q='+encodeURIComponent(c.q));if(controlCurrent().owner===key)c.audit=r}
  if(view==='settings'&&can('owner')){const r=await request('/control/backups');if(controlCurrent().owner===key)c.backups=r}
 }catch(e){toast(e.message,true)}
}
async function controlAlerts(){
 const c=controlCurrent(),key=c.owner;
 try{const r=await request('/control/alerts');if(controlCurrent().owner===key)c.alerts=r}catch(e){console.warn('Control alerts unavailable',e)}
}
function controlAlertCount(){const r=controlCurrent().alerts;return r?['stock','supplier','aged','cash'].reduce((n,k)=>n+(r[k]||[]).length,0):0}
function controlAlertPanel(){
 const r=controlCurrent().alerts;
 if(!r)return '<div class="panel panelpad mt">Joriy ogohlantirishlarni ko‘rish uchun internet orqali yangilang.</div>';
 const groups=[
  ['Kamaygan mahsulotlar','inventory',r.stock,x=>esc(x.name),x=>fmt(x.stock)+' '+esc(x.unit)+' / min. '+fmt(x.min_stock)],
  ['Muddati o‘tgan korxona qarzi','companies',r.supplier,x=>esc(x.supplier),x=>esc(x.due_on)+' · '+som(x.balance)],
  ['30 kundan oshgan mijoz qarzi','debts',r.aged,x=>esc(x.name),x=>som(x.balance)],
  ['Kassada farq (oxirgi 7 kun)','shifts',r.cash,x=>esc(x.full_name),x=>dt(x.closed_at)+' · '+som(x.variance)]
 ];
 return '<div class="panel panelpad mt"><h3>Aqlli xabarnomalar</h3><p class="subtitle">Joriy holat · '+dt(r.as_of)+'</p><div class="control-grid">'+groups.map(([title,view,items,name,detail])=>'<section class="control-alert-card"><div class="control-row"><b>'+title+'</b>'+badge(items.length,items.length?'warning':'blue')+'</div>'+(items.length?items.map(x=>'<div class="control-row control-line"><span>'+name(x)+'</span><strong>'+detail(x)+'</strong></div>').join(''):'<p class="subtitle">Muammo aniqlanmadi</p>')+(canMenu(menus.find(m=>m[0]===view))?'<button class="btn sm secondary" data-a="nav" data-v="'+view+'">Bo‘limga o‘tish</button>':'')+'</section>').join('')+'</div></div>';
}
function controlAuditPage(){
 const c=controlCurrent(),r=c.audit,items=r?.items||[];
 return head('Amallar nazorati','Xodim, amal va aniq sana bo‘yicha audit tarixi',btn('refresh','Yangilash','control-audit-refresh','secondary'))+
 '<div class="panel panelpad"><div class="control-row"><input id="control-audit-query" class="input" placeholder="Xodim, amal kodi yoki tafsilot" value="'+esc(c.q)+'" maxlength="100"><button class="btn" data-a="control-audit-search">Qidirish</button></div><p class="subtitle">'+(r?'Jami '+r.total+' yozuv':'Tarixni yuklang')+'</p>'+
 table(['SANA VA SOAT','XODIM','AMAL','TAFSILOT'],items.map(x=>'<tr><td>'+esc(new Date(x.created_at).toLocaleString('uz-UZ',{timeZone:'Asia/Tashkent'}))+'</td><td>'+esc(x.full_name||x.username||'Tizim')+'<small>'+esc(x.username||'')+'</small></td><td>'+esc(auditActionNames[x.action]||x.action)+'</td><td><div style="white-space:normal;overflow-wrap:anywhere">'+esc(auditDetails(x.details))+'</div></td></tr>'))+
 '<div class="control-row"><button class="btn sm secondary" data-a="control-audit-prev" '+(!c.offset?'disabled':'')+'>Oldingi</button><span>'+(r&&r.total?(c.offset+1)+'–'+Math.min(c.offset+50,r.total):'0')+'</span><button class="btn sm secondary" data-a="control-audit-next" '+(!r||c.offset+50>=r.total?'disabled':'')+'>Keyingi</button></div></div>';
}
function controlBackupPanel(){
 const c=controlCurrent(),r=c.backups;
 return '<div class="panel panelpad mt"><h3>Backup Pro</h3><p class="subtitle">Server ishlaganda kunlik avtomatik nusxa olinadi. Oxirgi 7 kunlik nusxa, 5 ta qo‘lda olingan nusxa va 5 ta tiklash oldi nusxasi saqlanadi. Tashqi himoya uchun faylni alohida qurilmaga yuklang.</p><div class="control-row"><button class="btn" data-a="control-backup-create">Zaxira olish</button><button class="btn secondary" data-a="control-backup-refresh">Tarixni yangilash</button></div><p class="subtitle">'+(!r?'Tarixni yuklang':r.items.length+' ta nusxa')+'</p>'+
 (r?.items||[]).map(x=>'<div class="control-line"><div class="control-row"><b>'+dt(x.created_at)+'</b>'+badge(({daily:'Avtomatik',manual:'Qo‘lda',before_restore:'Tiklash oldidan'})[x.kind]||x.kind)+'</div><small>'+fmt(x.size_bytes/1024)+' KB</small><div class="control-row"><button class="btn sm secondary" data-a="control-backup-download" data-id="'+esc(x.id)+'">JSON yuklash</button><button class="btn sm secondary" data-a="control-backup-preview" data-id="'+esc(x.id)+'">Tiklashni tekshirish</button></div></div>').join('')+
 '<p class="subtitle">Tiklash faqat mavjud mahsulot nomi, kategoriya, minimal qoldiq hamda mijoz nomi va kontaktlarini qaytaradi. Savdo, qarz, pul, narx va zaxira miqdori o‘zgarmaydi. Nusxalar shu bazada saqlanadi; to‘liq avariya tiklovi uchun tashqi baza zaxirasi kerak.</p></div>';
}
function controlMobileNav(){
 if(!can('owner','manager','seller','warehouse')||!state.data)return '';
 const links=[['dashboard','grid','Asosiy'],['pos','cart','Savdo'],['inventory','cube','Ombor'],['notifications','bell','Xabar'],['settings','gear','Sozlama']].filter(([v])=>canMenu(menus.find(m=>m[0]===v)));
 return '<nav class="control-mobile-nav" aria-label="Tezkor menyu">'+links.map(([v,icon,label])=>'<button class="'+(state.view===v?'active':'')+'" data-a="nav" data-v="'+v+'"'+(state.view===v?' aria-current="page"':'')+'>'+ico(icon,19)+'<span>'+label+(v==='notifications'&&controlAlertCount()?'<i>'+controlAlertCount()+'</i>':'')+'</span></button>').join('')+'<button data-a="mobile-toggle">'+ico('menu',19)+'<span>Menyu</span></button></nav>';
}
async function controlAction(a,mid){
 if(!a.startsWith('control-'))return false;
 const c=controlCurrent();
 if(a.startsWith('control-audit-')){
  if(a==='control-audit-search'){c.q=$('#control-audit-query').value.trim();c.offset=0}
  if(a==='control-audit-prev')c.offset=Math.max(0,c.offset-50);
  if(a==='control-audit-next')c.offset+=50;
  await controlLoad('security');render();return true;
 }
 if(a==='control-backup-create'){await request('/control/backups',{method:'POST',body:{}});await controlLoad('settings');render();toast('Zaxira yaratildi');return true}
 if(a==='control-backup-refresh'){await controlLoad('settings');render();return true}
 if(a==='control-backup-download'){
  const data=await request('/control/backups/'+encodeURIComponent(mid)+'/download');
  const url=URL.createObjectURL(new Blob([JSON.stringify(data,null,2)],{type:'application/json'}));
  const link=document.createElement('a');link.href=url;link.download='MEZON-backup-'+mid+'.json';link.click();setTimeout(()=>URL.revokeObjectURL(url),2000);return true;
 }
 if(a==='control-backup-preview'){
  const path='/control/backups/'+encodeURIComponent(mid),p=await request(path+'/preview');
  if(!p.products&&!p.customers){toast('Tiklanadigan farq yo‘q');return true}
  if(!confirm(p.products+' ta mahsulot va '+p.customers+' ta mijoz katalog maʼlumotlari tiklanadi. Savdo va moliya o‘zgarmaydi. Davom etasizmi?'))return true;
  const r=await request(path+'/restore',{method:'POST',body:{confirm:'TIKLASH',version:p.version}});
  await load();await controlLoad('settings');render();toast(r.updated+' ta yozuv tiklandi');return true;
 }
 return true;
}

function shell(page){const u=session.user,s=(menuRole()==='superadmin'&&window.platformAdmin?.data?.brand?{name:'MEZON platformasi',logo:''}:state.data?.store)||{},pending=visibleOutbox();return `<div class="mobile-shade ${state.mobileNav?'open':''}" data-a="mobile-close"></div><div class="layout" data-view="${esc(state.view)}"><aside class="sidebar ${state.mobileNav?'open':''}"><div class="sidebar-logo"><span class="brand-mark brand-icon"><img src="/icon.svg" alt="" /></span><div><div class="brand-text">ME<span>ZON</span> <span style="font-size:10px;background:#1c655e;padding:3px 5px;border-radius:5px;color:#d9f8ed">10.0</span></div><div class="brand-sub">BIZNES BOSHQARUVI</div></div></div><nav class="sidebar-nav">${navItems()}</nav><div class="sidebar-foot"><div class="side-help"><strong>${ico('refresh',15)} Sinxronlash nazorati</strong>${pending.length?`${pending.length} ta amalga navbat bor`:state.online?'Ma’lumotlar server bilan ulangan':'Offline savdolar navbatda saqlanadi'}</div>MEZON • ${state.usingCache?'Offline snapshot':'Online server'}</div></aside><div class="main"><header class="topbar"><button class="icon-btn mobile-toggle" data-a="mobile-toggle" aria-label="Menyu">${ico('menu')}</button><div class="breadcrumbs">MEZON <span style="margin:0 8px;color:var(--stroke)">›</span> <strong>${menus.find(m=>m[0]===state.view)?.[1]||'Boshqaruv'}</strong></div><div class="rightbar">${UI8.allowed()?`<button class="icon-btn ui8-global-search" data-a="ui8-search" title="Umumiy qidiruv (Ctrl+K)" aria-label="Umumiy qidiruv">${ico('search',19)}</button>`:'' }${menuRole()==='superadmin'?`<button class="icon-btn sa6-top-bell mezon-bell" data-a="sa6-alerts-open" title="Super Admin xabarnomalari" aria-label="${SA6.unread} ta o‘qilmagan Super Admin xabarnomasi">${ico('bell',20)}${SA6.unread?`<span class="notification-count">${SA6.unread>99?'99+':SA6.unread}</span>`:''}</button>`:''}${menuRole()==='superadmin'?'<a class="donchi-settings-link" href="/platform/settings.html" aria-label="Super Admin sozlamalari">'+ico('gear',17)+' <span>Sozlamalar</span></a>':''}${can('owner','manager')?`<button class="icon-btn notification-top mezon-bell" data-a="nav" data-v="notifications" title="Xabarnomalar" aria-label="${state.notificationUnread} o‘qilmagan hisobot, ${controlAlertCount()} faol ogohlantirish">${ico('bell',20)}${state.notificationUnread+controlAlertCount()?`<span class="notification-count">${state.notificationUnread+controlAlertCount()>99?'99+':state.notificationUnread+controlAlertCount()}</span>`:''}</button>`:''}${window.DONCHI_PWA?.button(true)||''}${menuRole()!=='superadmin'&&state.stores.length>1?`<select class="storeselect" id="store-select" aria-label="Do‘konni tanlang">${opts(state.stores.filter(x=>x.status==='active').map(x=>[x.id,x.name]),state.storeId)}</select>`:''}${menuRole()!=='superadmin'&&(state.data?.branches||[]).length>1?`<select class="storeselect" id="branch-select" aria-label="Filialni tanlang">${opts(state.data.branches.map(b=>[b.id,b.name]),state.branchId)}</select>`:''}<span class="online ${state.online?'':'offline'}"><span class="dot"></span>${state.online?'Online':'Offline'}${pending.length?` · ${pending.length}`:''}</span><button class="icon-btn" data-a="theme" aria-label="Tungi yoki kunduzgi rejim">${ico(document.documentElement.dataset.theme==='dark'?'sun':'moon',18)}</button><button class="icon-btn" data-a="sync-now" title="Sinxronlash">${ico('refresh',18)}</button>${typeof ui10UserChip==='function'?ui10UserChip():''}<button class="icon-btn" data-a="logout" title="Chiqish">${ico('logout',17)}</button></div></header><main class="content">${menuRole()==='superadmin'?UI8.adminStrip():''}${state.usingCache?`<div class="alert mb">${ico('alert',16)} Offline nusxa ko‘rsatilmoqda. Savdolar qurilmada navbatga yoziladi; serverga yuborish uchun internet va ushbu hisob kerak.</div>`:''}${page}</main>${controlMobileNav()}</div></div>`}
function render(){const app=$('#app');try{document.documentElement.dataset.mzView=session?(state.view||''):'login'}catch(e){}if(!session){delete document.documentElement.dataset.ui8;app.innerHTML=renderLogin();$('#modal-root').innerHTML='';return}
  if(!hasData()&&menuRole()!=='superadmin'){app.innerHTML=shell(`<div class="panel panelpad">${empty('Do‘kon ma’lumotlari yuklanmadi','Internet ulanishini tekshiring yoki oldin online ishlatilgan do‘konni tanlang')}<div style="text-align:center;margin-top:14px">${btn('refresh','Qayta urinish','load','secondary')}</div></div>`);return}
  const pages={smart9:m9Page,'sa-alerts':sa6NotificationPage,sector:sectorPage,mezon4:mezon4Page,'feed-panel':feedPanel,platform,inquiries,'platform-settings':window.platformSettingsPage,'bot-requests':window.botRequestsPage,dashboard,pos,shifts,returns:returnsPage,products,categories:categoriesPage,inventory,debts,customers,companies:companyPage,'sales-history':salesHistoryPage,notifications:notificationsPage,analytics,team,settings,sync,...v5Pages(),security:controlAuditPage,...(typeof proPages==='function'?proPages():{}),...(typeof ui10Pages==='function'?ui10Pages():{})};const view=pages[state.view]&&canMenu(menus.find(m=>m[0]===state.view))?state.view:(menuRole()==='superadmin'?'platform':menuRole()==='seller'||menuRole()==='warehouse'?'team':'dashboard');app.innerHTML=shell(pages[view]());UI8.afterRender();renderModal();
}
function dailyPoints(){const s=state.data.sales||[];return Array.from({length:7},(_,i)=>{const d=new Date();d.setDate(d.getDate()-(6-i));const key=d.toDateString();return {label:String(d.getDate()).padStart(2,'0')+'.'+String(d.getMonth()+1).padStart(2,'0'),value:s.filter(x=>new Date(x.created_at).toDateString()===key).reduce((a,b)=>a+b.subtotal,0)}})}
function lineChart(points){const w=740,h=230,p=28,max=Math.max(1,...points.map(x=>x.value)),coords=points.map((x,i)=>[p+i*(w-2*p)/(points.length-1),h-p-x.value/max*(h-2*p)]),path=coords.map((p,i)=>(i?'L':'M')+p[0].toFixed(1)+' '+p[1].toFixed(1)).join(' '),area=path+` L${w-p} ${h-p} L${p} ${h-p}Z`;
  return `<svg class="chart" viewBox="0 0 ${w} ${h+35}" role="img" aria-label="Oxirgi 7 kun savdolari"><defs><linearGradient id="shaded" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#1cc39c" stop-opacity=".22"/><stop offset="1" stop-color="#1cc39c" stop-opacity="0"/></linearGradient></defs>${[0,.25,.5,.75,1].map(x=>`<line x1="${p}" x2="${w-p}" y1="${p+x*(h-2*p)}" y2="${p+x*(h-2*p)}" stroke="var(--stroke)" stroke-dasharray="4 5"/>`).join('')}<path d="${area}" fill="url(#shaded)"/><path d="${path}" fill="none" stroke="#12b795" stroke-width="3.5" stroke-linecap="round" stroke-linejoin="round"/>${coords.map((c,i)=>`<circle cx="${c[0]}" cy="${c[1]}" r="5" fill="var(--surface)" stroke="#12b795" stroke-width="3"/><text x="${c[0]}" y="${h+10}" text-anchor="middle" font-size="12" fill="var(--muted)">${esc(points[i].label)}</text>`).join('')}</svg>`}
function salesTable(items,limit=8){return table(['SAVDO','MIJOZ','SUMMA','TO‘LOV','HOLAT'],items.slice(0,limit).map(s=>`<tr><td><b>#${esc(s.id.slice(0,8).toUpperCase())}</b><small>${dt(s.created_at)}</small></td><td>${esc(s.customer_name||'Oddiy mijoz')}</td><td><b>${som(s.subtotal)}</b></td><td>${esc(salePaymentLabel(s))}<small>Naqd: ${som(s.cash_paid)} · Karta: ${som(s.card_paid)} · Qarz: ${som(s.debt)}</small></td><td>${s.offline?badge('Offline navbat','warning'):s.debt>0?badge('Nasiya','warning'):badge('To‘langan')}</td></tr>`))}
function dashboard(){if(isKilyonka())return kilyonkaPage();const d=state.data,stats=d.stats||{},low=d.products.filter(x=>x.stock<=x.min_stock).sort((a,b)=>a.stock-b.stock),pays=d.balances.filter(x=>x.balance>0),sales=d.sales||[];
  return head('Boshqaruv paneli',`${esc(d.store.name)} — savdo, ombor va nasiyadagi asosiy ko‘rsatkichlar`)+qpQuickActions()+
  `<div class="stats-grid">${stat('Bugungi savdo',som(stats.today||0),'Bugungi tushum emas, jami sotuv', 'wallet')}${stat('Bugungi foyda',som(stats.today_profit||0),'Xarajat va qaytarishlardan keyin', 'trend','blue')}${stat('Umumiy savdo',som(stats.revenue||0),`${stats.sale_count||0} ta savdo yozuvi`,'trend','blue')}${stat('Ombor tannarxi',som(stats.stock_value||0),`${d.products.length} turdagi mahsulot`,'cube','orange')}${stat('Qolgan nasiya',som(stats.debt||0),`${pays.length} ta qarzdor mijoz`,'wallet','red')}</div>`+
  `<div class="panel mt"><div class="panel-head"><div><h3>${ico('alert',18)} Bugungi xabarnomalar</h3></div><button class="link" data-a="nav" data-v="notifications">Barcha xabarlar (${state.notificationUnread}) →</button></div><div class="panel-body"><div class="listrow"><b>Bugungi foyda</b><span class="rowgrow"></span><strong>${som(stats.today_profit||0)}</strong></div><div class="listrow"><b>Korxonalar oldidagi qarz</b><span class="rowgrow"></span><strong>${som(state.dayOverview?.supplier_debt||0)}</strong></div><button class="btn sm secondary" data-a="go-companies">Korxonalarni ko‘rish</button></div></div>`+
  `<div class="grid-2"><div class="panel"><div class="panel-head"><div><h3>Daromad dinamikasi</h3><p>Oxirgi 7 kunlik savdolar grafigi</p></div>${badge('7 kunlik')}</div><div class="panel-body">${lineChart(dailyPoints())}<div class="legend"><span class="dot"></span> Savdo hajmi (so‘m)</div></div></div><div class="panel"><div class="panel-head"><div><h3>Ombor ogohlantirishlari</h3><p>Kam qolgan mahsulotlar</p></div><button class="link" data-a="nav" data-v="inventory">Hammasi →</button></div><div class="panel-body">${low.length?low.slice(0,6).map(p=>`<div class="listrow"><div class="list-icon">${ico('cube')}</div><div class="rowgrow"><b>${esc(p.name)}</b><small>Minimal: ${fmt(p.min_stock)} ${esc(p.unit)}</small></div>${badge(fmt(p.stock)+' '+p.unit,'warning')}</div>`).join(''):empty('Ombor me’yorda','Kam qolgan mahsulot yo‘q')}</div></div></div>`+
  `<div class="grid-2 mt"><div class="panel"><div class="panel-head"><div><h3>So‘nggi savdolar</h3><p>Oxirgi operatsiyalar</p></div><button class="link" data-a="nav" data-v="analytics">Hisobot →</button></div>${salesTable(sales,5)}</div><div class="panel"><div class="panel-head"><div><h3>Tezkor amallar</h3><p>Ishni bir bosishda boshlang</p></div></div><div class="panel-body">${[['cart','Yangi savdo','POS orqali savdo qilish','pos'],['truck','Omborga kirim','Yangi tovar qabul qilish','inventory'],['wallet','Qarzdorlar','Nasiya daftarini ochish','debts'],['chart','Hisobotlar','Tushum va foydani ko‘rish','analytics']].filter(x=>can(...menus.find(m=>m[0]===x[3])[3])).map(x=>`<button class="listrow" style="width:100%;text-align:left;background:none;border-left:0;border-right:0;border-top:0;color:var(--text)" data-a="nav" data-v="${x[3]}"><span class="list-icon">${ico(x[0])}</span><span class="rowgrow"><b>${x[1]}</b><small>${x[2]}</small></span>${ico('arrow',16)}</button>`).join('')}</div></div></div>`}
function inquiries(){const rows=state.data?.inquiries||[];
 return head('Demo so‘rovlari','MEZON tanishtiruv sahifasidan yuborilgan mijozlar',`<a class="btn secondary" href="/site/" target="_blank" rel="noopener">${ico('globe',16)} Tanishtiruv saytini ochish</a>`)+
 `<div class="stats-grid">${stat('Jami so‘rovlar',rows.length,'Qabul qilingan murojaatlar','users')}${stat('Yangi',rows.filter(x=>x.status==='new').length,'Aloqa kutilmoqda','alert')}${stat('Bog‘lanilgan',rows.filter(x=>x.status==='contacted').length,'Mijozga javob berilgan','check')}${stat('Yakunlangan',rows.filter(x=>x.status==='closed').length,'Yopilgan so‘rovlar','chart')}</div>`+
 `<div class="panel"><div class="panel-head"><div><h3>Mijozlar murojaatlari</h3><p>Telefon raqamlari faqat Super Admin uchun ko‘rinadi.</p></div></div>${table(['MIJOZ','BIZNES','HUDUD','TELEFON','SANA','HOLAT'],rows.map(x=>`<tr><td><b>${esc(x.name)}</b></td><td>${esc(x.business)}</td><td>${esc(x.city||'—')}</td><td><a href="tel:${esc(x.phone)}">${esc(x.phone)}</a></td><td>${dt(x.created_at)}</td><td><select class="storeselect" data-lead-id="${esc(x.id)}" aria-label="Murojaat holatini o‘zgartirish">${opts([['new','Yangi'],['contacted','Bog‘lanildi'],['closed','Yakunlandi']],x.status)}</select></td></tr>`))}</div>`+
 `<div class="notice-strip mt">${ico('shield',16)} Bu demo murojaatlari lokal bazada saqlanadi. Ommaviy internetga chiqarishdan oldin maxfiylik siyosati va himoya vositalarini joriy eting.</div>`;
}
function platform(){return superadmin6Page();}
function legacyPlatform(){const d=state.data||{},stores=d.platform||[];const total=stores.reduce((n,x)=>n+x.revenue,0);return head('Super Admin panel', 'Barcha do‘konlar, obunalar, savdo va holatlarni boshqaring',btn('plus','Yangi do‘kon ochish','new-store'))+
  `<div class="stats-grid">${stat('Barcha do‘konlar',stores.length,'Platformadagi filiallar','store')}${stat('Faol do‘konlar',stores.filter(x=>x.status==='active').length,'Sistemadan foydalanmoqda','check')}${stat('Jami foydalanuvchilar',stores.reduce((a,b)=>a+b.users,0),'Do‘kon xodimlari','users','blue')}${stat('Jami savdolar',som(total),'Platformadagi sotuvlar','chart','orange')}</div>`+
  `<div class="panel"><div class="panel-head"><div><h3>Do‘konlar ro‘yxati</h3><p>Ma’lumotlar do‘kon bo‘yicha alohida saqlanadi</p></div></div>${table(['DO‘KON','TARIF','STATUS','XODIMLAR','SAVDOLAR','AMALLAR'],stores.map(s=>`<tr><td><b>${esc(s.name)}</b><small>ID: ${esc(s.id.slice(0,8))}</small></td><td>${badge(s.plan,'blue')}</td><td>${badge(s.status==='active'?'Faol':'To‘xtatilgan',s.status==='active'?'':'danger')}</td><td>${s.users}</td><td><b>${som(s.revenue)}</b><small>${s.sales} ta savdo</small></td><td><select class="storeselect" data-plan-id="${s.id}" aria-label="Do‘kon tarifini belgilash">${opts([['Start','Start'],['Business','Business'],['Premium','Premium'],['Enterprise','Enterprise']],s.plan)}</select> <button class="btn sm secondary" data-a="store-modules" data-id="${s.id}">${ico('gear',14)} Modullar</button> <button class="btn sm ${s.status==='active'?'secondary':'soft'}" data-a="toggle-store" data-id="${s.id}" data-status="${s.status}">${s.status==='active'?'To‘xtatish':'Faollashtirish'}</button></td></tr>`))}</div>`+
  `<div class="donchi-insight-grid" aria-label="Platforma xavfsizligi"><article class="donchi-insight-card warning"><div class="donchi-insight-icon">${ico('alert',19)}</div><div><strong>Ma’lumotlarni himoyalash</strong><p>SQLite uchun doimiy disk va tashqi backup hali tasdiqlanmagan. Server qayta yaratilsa ma’lumotlar yo‘qolishi mumkin.</p><span class="donchi-insight-detail">Demo uchun • Production bazasini sozlash talab etiladi</span></div></article><article class="donchi-insight-card"><div class="donchi-insight-icon">${ico('shield',19)}</div><div><strong>Platforma boshqaruvi</strong><p>Super Admin do‘konlar, tariflar va xavfsizlikni boshqaradi. Savdolar do‘kon xodimlari panelida amalga oshiriladi.</p><span class="donchi-insight-detail">To‘lov integratsiyasi hozircha demo rejimida</span></div></article></div>`}
function pos(){const d=state.data,prods=d.products.filter(p=>(d.branch_stock?.[p.id]??p.stock)>0),filtered=prods.filter(p=>[p.name,p.sku,p.barcode,p.category].map(x=>String(x??'')).join(' ').toLowerCase().includes(state.query.trim().toLowerCase())),cart=Object.entries(state.cart).map(([key,qty])=>({p:d.products.find(x=>x.id===key),qty})).filter(x=>x.p),total=cart.reduce((s,x)=>s+num(state.cartPrices[x.p.id])*x.qty,0),balance=d.balances.find(x=>x.id===state.posCustomer)?.balance||0;
  return head('Sotuvchi / POS', `Tanlangan filial: ${d.branches?.find(b=>b.id===state.branchId)?.name||'Asosiy'} · Naqd, karta va nasiya`,btn('users','Yangi mijoz','new-customer','secondary')+btn('wallet','Qarzlar','go-debts','secondary'))+
  `${ownShift()?`<div class="success-strip mb">${ico('check',17)} Kassa smenasi ochiq · savdo qilish mumkin</div>`:`<div class="notice-strip mb">${ico('alert',17)} Savdodan oldin kassa smenasini oching. <button class="btn sm secondary" data-a="nav" data-v="shifts">Smenani ochish</button></div>`}<div class="pos-grid"><section class="panel"><div class="panel-head"><div><h3>Mahsulot tanlash</h3><p>Mahsulotni bir marta bosish — savatchaga qo‘shadi</p></div>${badge(`${prods.length} mahsulot`)}</div><div class="table-tools"><div class="search">${ico('search',17)}<input id="pos-search" type="text" autocomplete="off" spellcheck="false" placeholder="Mahsulot nomi, kod yoki shtrix-kod..." value="${esc(state.query)}" /></div></div>${m9PosTools()}<div class="pos-items">${filtered.length?filtered.map(p=>`<button class="product-card" data-a="cart-add" data-id="${p.id}"><div class="pico">${ico('cube',22)}</div><div class="pname">${esc(p.name)}</div><small>${esc(p.category)} · ${fmt(d.branch_stock?.[p.id]??p.stock)} ${esc(p.unit)} qoldiq</small><div class="pbottom"><b>POS’da narx belgilanadi</b><span class="pill">${ico('plus',12)}</span></div></button>`).join(''):empty('Mahsulot topilmadi','Qidiruvni o‘zgartiring')}</div></section><section class="panel cart-panel"><div class="panel-head"><div><h3>${ico('cart',20)} Savatcha</h3><p>Buyurtma va to‘lov ma’lumotlari</p></div><button class="link" data-a="cart-clear">Tozalash</button></div><div class="panel-body"><div class="cart-items">${cart.length?cart.map(x=>`<div class="cart-item"><div class="rowgrow"><b>${esc(x.p.name)}</b><small>${can('owner','manager')?'Xarid narxi: '+som(x.p.cost)+' · ':''}${esc(x.p.unit)}</small><label style="display:block;margin-top:6px;font-size:12px">Sotuv narxi (so‘m)<input class="input" type="number" min="1" step="any" data-price-id="${x.p.id}" value="${esc(state.cartPrices[x.p.id]??'')}" placeholder="Narxni kiriting" style="max-width:150px"/></label></div><div class="qtyctrl"><button data-a="cart-minus" data-id="${x.p.id}">−</button><input type="number" step="0.01" min="0.01" max="${d.branch_stock?.[x.p.id]??x.p.stock}" class="qty-num" data-qty-id="${x.p.id}" value="${x.qty}" aria-label="Miqdor"/><button data-a="cart-add" data-id="${x.p.id}">+</button></div><button class="btn plain" data-a="cart-remove" data-id="${x.p.id}">${ico('trash',15)}</button></div>`).join(''):empty('Savatcha bo‘sh','Chap tomondan mahsulot qo‘shing')}</div><div class="summation"><div class="sumline"><span>Mahsulot soni</span><b>${fmt(cart.reduce((s,x)=>s+x.qty,0))}</b></div><div class="sumline total"><span>Jami</span><strong>${som(total)}</strong></div></div><div class="form-group"><label>Mijoz (nasiya uchun majburiy)</label><div class="search customer-pos-search">${ico('search',16)}<input id="pos-customer-search" placeholder="Mijoz yoki do‘kon ismini yozing..." value="${esc(state.customerSearch)}" autocomplete="off" /></div><select class="input" id="pos-customer">${opts([['','Oddiy xaridor'],...d.customers.filter(c=>!state.customerSearch||(c.name+' '+c.phone+' '+c.customer_type).toLowerCase().includes(state.customerSearch.toLowerCase())||c.id===state.posCustomer).map(c=>[c.id,c.name+(c.customer_type==='shop'?' (do‘kon)':'')+' • '+c.phone])],state.posCustomer)}</select>${state.posCustomer?`<small>Oldingi qarzi: ${som(balance)}</small>`:''}</div><div class="form-group"><label>To‘lov usuli</label><div class="paymodes">${[['cash','Naqd'],['card','Karta'],...(d.features?.debts!==false?[['debt','Nasiya'],['mixed','Aralash']]:[])].map(x=>`<button class="${state.payMode===x[0]?'selected':''}" data-a="pay-mode" data-mode="${x[0]}">${x[1]}</button>`).join('')}</div></div>${state.payMode==='mixed'?`<div class="form-grid"><div class="form-group"><label>Naqd (so‘m)</label><input class="input" id="cash-paid" type="number" min="0" step="100" value="0"></div><div class="form-group"><label>Karta (so‘m)</label><input class="input" id="card-paid" type="number" min="0" step="100" value="0"></div></div><p class="subtitle" style="margin-bottom:15px">Qolgan summa mijozga nasiya yoziladi.</p>`:''}${state.payMode==='debt'?`<div class="alert mb">${ico('wallet',16)} To‘liq summa tanlangan mijozning qarziga qo‘shiladi.</div>`:''}${ownShift()?'':`<div class="donchi-checkout-warning" role="status">${ico('alert',17)} <span><b>Kassa smenasi yopiq.</b> Savdoni yakunlash uchun avval smenani oching.</span><button type="button" class="btn sm secondary" data-a="open-shift">Smenani ochish</button></div>`}<button class="btn block" data-a="make-sale" ${cart.length&&ownShift()?'':'disabled'} title="${!ownShift()?'Avval kassa smenasini oching':!cart.length?'Savatcha bo‘sh':'Savdoni yakunlash'}">${ico('receipt',18)} Savdoni yakunlash · ${som(total)}</button><div style="margin-top:12px;color:var(--muted);font-size:11px;line-height:1.6">${ico('refresh',14)} Offline rejimda savdo qurilmada saqlanadi va ulanish qaytganda serverga yuboriladi.</div></div></section></div>`}
function purchaseLineHtml(){
  const d=state.data;
  return '<div class="panel panelpad mb" data-purchase-line>'+
    selField('product_id','Mahsulot',d.products.map(p=>[p.id,p.name]),d.products[0]?.id)+
    formField('qty','Miqdor','number',1,{min:0.01,step:'any',required:true})+
    formField('unit_cost','Olingan narx (so‘m)','number',0,{min:0.01,step:'any',required:true})+
    '<button type="button" class="btn sm secondary" data-a="purchase-line-remove">Qatorni o‘chirish</button></div>';
}
async function refreshCategories(){if(!navigator.onLine)return;const r=await request('/v8/categories');state.categories=r.items||[]}
async function refreshCompanies(){
  if(!navigator.onLine)return;
  try{const r=await request('/v6/companies');state.companies=r.companies||[]}catch(e){toast(e.message||'Korxonalar yuklanmadi',true)}
}
async function showCustomerLedger(id){
  const r=await request('/v6/customers/'+encodeURIComponent(id)+'/ledger');
  state.ledger=r;openModal('customer-ledger',id);
}

async function refreshNotifications(){
 const r=await request('/v7/notifications');state.notifications=r.items||[];state.notificationUnread=r.unread||0;await controlAlerts();
}
async function refreshSalesHistory(reset=false){
 if(reset){state.salesHistoryOffset=0;state.salesHistory=[]}
 const r=await request('/v7/sales?limit=100&offset='+state.salesHistoryOffset);
 state.salesHistory=[...state.salesHistory,...(r.items||[])];
 state.salesHistoryOffset=state.salesHistory.length;
 state.salesHistoryTotal=r.total||0;
}
function notificationsPage(){
 const list=state.notifications||[];
 return head('Xabarnomalar va 21:00 hisobotlar','Toshkent vaqti bilan 21:00 da saqlanadi. O‘qildi bosilmasa o‘qilmagan holda qoladi.',btn('refresh','Yangilash','notifications-refresh','secondary'))+
 '<div class="stats-grid">'+stat('O‘qilmagan',state.notificationUnread,'O‘qildi bosilmagan hisobotlar','bell','orange')+
 stat('Tarix',list.length,'Saqlangan xabarnomalar','receipt')+'</div>'+controlAlertPanel()+
 list.map(n=>{const x=n.report||{};return '<div class="panel mt"><div class="panel-head"><div><h3>'+esc(n.title)+'</h3><p>'+dt(n.created_at)+'</p></div>'+
 (n.read_at?badge('O‘qilgan','blue'):'<button class="btn sm" data-a="notification-read" data-id="'+esc(n.id)+'">O‘qildi</button>')+'</div>'+
 '<div class="panel-body"><div class="stats-grid">'+
 stat('Savdo ('+(x.sales_count||0)+')',som(x.sales_total||0),'Kunlik savdo','chart')+
 stat('Foyda',som(x.profit||0),'Sotuv tannarxi va xarajatdan keyin','trend','blue')+
 stat('Naqd',som(x.cash||0),'POS to‘lovlari','wallet')+
 stat('Karta',som(x.card||0),'POS to‘lovlari','wallet','blue')+
 stat('Yangi nasiya',som(x.new_credit||0),'Qarzga sotildi','wallet','orange')+
 stat('Mijoz to‘lovi',som(x.customer_repayments||0),'Naqd: '+som(x.customer_cash||0)+' · Karta: '+som(x.customer_card||0),'check')+
 stat('Korxonadan olindi',som(x.supplier_purchases||0),'Optom mahsulot','truck')+
 stat('Korxonaga to‘landi',som(x.supplier_payments||0),'Naqd: '+som(x.supplier_cash||0)+' · Karta: '+som(x.supplier_card||0)+' · Pul o‘tkazmasi: '+som(x.supplier_bank||0)+(num(x.supplier_unknown)>0?' · Noma’lum: '+som(x.supplier_unknown):''),'check')+
 stat('Korxonalar qarzi',som(x.supplier_debt||0),'Jami qolgan qarz','wallet','red')+
 stat('Mijozlar qarzi',som(x.customer_debt||0),'Jami olinadigan','users','orange')+
 stat('Xarajat',som(x.expenses||0),'Bugungi xarajat','wallet')+
 stat('Qaytarilgan',som(x.returns||0),'Savdo qaytishi','refresh')+
 '</div></div></div>'}).join('')+(list.length?'':empty('21:00 hisoboti hali yo‘q','Hisobot 21:00 dan keyin paydo bo‘ladi va tarixda saqlanadi'));
}
function paymentParts(p,total=p.amount??p.paid){
 const cash=p.cash_paid!=null?num(p.cash_paid):p.method==='cash'?num(total):0;
 const card=p.card_paid!=null?num(p.card_paid):p.method==='card'?num(total):0;
 const bank=num(p.bank_paid);
 return {cash,card,bank,unknown:Math.max(0,Math.round((num(total)-cash-card-bank)*100)/100)};
}
function paymentLabel(p,total=p.amount??p.paid){
 const x=paymentParts(p,total);
 return x.unknown>0?(x.cash||x.card||x.bank?'Qisman ma’lum':'Usuli noma’lum'):[x.cash,x.card,x.bank].filter(v=>v>0).length>1?'Aralash':x.cash>0?'Naqd':x.card>0?'Karta':x.bank>0?'Pul o‘tkazmasi':'—';
}
function paymentText(p,total=p.amount??p.paid){
 const x=paymentParts(p,total);
 return 'Naqd: '+som(x.cash)+' · Karta: '+som(x.card)+(x.bank>0?' · Pul o‘tkazmasi: '+som(x.bank):'')+(x.unknown>0?' · Usuli noma’lum: '+som(x.unknown):'');
}
function paymentCells(p,total=p.amount??p.paid){
 const x=paymentParts(p,total);
 return '<td>'+esc(paymentLabel(p,total))+'</td><td>'+som(x.cash)+'</td><td>'+som(x.card)+'</td><td>'+som(x.bank)+'</td><td>'+ (x.unknown>0?som(x.unknown):'—')+'</td>';
}
function paymentFields(){
 return '<div class="grid-half">'+formField('cash_paid','Naqd (so‘m)','number',0,{min:0,step:'0.01',required:true})+formField('card_paid','Karta (so‘m)','number',0,{min:0,step:'0.01',required:true})+'</div><p class="hint">Ikkala summa kiritilsa aralash to‘lov bo‘ladi. Jami avtomatik hisoblanadi.</p>';
}
function supplierPaymentFields(){
 return '<div class="grid-half">'+formField('cash_paid','Naqd (so‘m)','number',0,{min:0,step:'0.01',required:true})+formField('card_paid','Karta (so‘m)','number',0,{min:0,step:'0.01',required:true})+formField('bank_paid','Pul o‘tkazmasi (so‘m)','number',0,{min:0,step:'0.01',required:true})+'</div><p class="hint">Bir nechta summa kiritilsa aralash to‘lov bo‘ladi. Jami avtomatik hisoblanadi. Bu amalga oshirilgan to‘lovni qayd qiladi.</p>';
}
function paymentPayload(x){
 const cash=Number(x.cash_paid),card=Number(x.card_paid);
 if(!Number.isFinite(cash)||!Number.isFinite(card)||cash<0||card<0)throw new Error('To‘lov summasi noto‘g‘ri');
 const hasBank=Object.prototype.hasOwnProperty.call(x,'bank_paid');
 const bank=hasBank?Number(x.bank_paid):0;
 if(!Number.isFinite(bank)||bank<0)throw new Error('Pul o‘tkazmasi summasi noto‘g‘ri');
 const amount=Math.round((cash+card+bank)*100)/100;
 return {amount,cash_paid:cash,card_paid:card,...(hasBank?{bank_paid:bank}:{}),method:[cash,card,bank].filter(v=>v>0).length>1?'mixed':cash>0?'cash':card>0?'card':bank>0?'bank':'card'};
}
function salePaymentLabel(s){
 const methods=[['Naqd',num(s.cash_paid)],['Karta',num(s.card_paid)],['Qarz (nasiya)',num(s.debt)]].filter(([,amount])=>amount>0);
 return methods.length>1?'Aralash':methods[0]?.[0]||'—';
}
function salePaymentBreakdown(s){return '<div class="panel-body" style="display:grid;grid-template-columns:repeat(auto-fit,minmax(105px,1fr));gap:12px">'+[['Naqd',s.cash_paid],['Karta',s.card_paid],['Qarz (nasiya)',s.debt]].map(([label,amount])=>'<div style="padding:12px;border:1px solid var(--border,#ddd);border-radius:10px"><small>'+label+'</small><div><strong>'+som(amount)+'</strong></div></div>').join('')+'</div>';}
function salesHistoryPage(){
 const list=state.salesHistory||[];
 return head('Barcha sotuvlar tarixi','Naqd, karta, nasiya, aralash to‘lov va har bir mahsulot ro‘yxati',btn('refresh','Yangilash','sales-history-refresh','secondary'))+
 '<div class="stats-grid">'+stat('Ko‘rsatilgan',list.length,'Jami: '+state.salesHistoryTotal,'receipt')+
 stat('Naqd',som(list.reduce((a,s)=>a+num(s.cash_paid),0)),'Ko‘rsatilgan savdolar','wallet')+
 stat('Karta',som(list.reduce((a,s)=>a+num(s.card_paid),0)),'Ko‘rsatilgan savdolar','wallet','blue')+
 stat('Nasiya',som(list.reduce((a,s)=>a+num(s.debt),0)),'Ko‘rsatilgan savdolar','wallet','orange')+'</div>'+
 list.map(s=>'<div class="panel mt"><div class="panel-head"><div><h3>#'+esc(s.id.slice(0,8).toUpperCase())+' — '+som(s.subtotal)+'</h3><p>'+dt(s.created_at)+' · '+esc(s.customer_name||'Oddiy mijoz')+' · Kassir: '+esc(s.cashier_name||'—')+'</p></div><div class="actions">'+badge(salePaymentLabel(s),'blue')+' <button class="btn sm secondary" data-a="sales-history-print" data-id="'+esc(s.id)+'">'+ico('receipt',15)+' Chekni qayta chiqarish</button>'+(can('owner','manager')?'<button class="btn sm secondary" data-a="mezon4-void" data-id="'+esc(s.id)+'">Chekni bekor qilish</button>':'')+'</div></div>'+
 salePaymentBreakdown(s)+table(['MAHSULOT','MIQDOR','DONASI','JAMI'],(s.lines||[]).map(l=>'<tr><td>'+esc(l.name)+'</td><td>'+fmt(l.qty)+' '+esc(l.unit)+'</td><td>'+som(l.price)+'</td><td>'+som(num(l.qty)*num(l.price))+'</td></tr>'))+
 '</div>').join('')+
 (list.length<state.salesHistoryTotal?'<div class="mt"><button class="btn secondary" data-a="sales-history-more">Yana 100 ta yuklash</button></div>':'');
}
function companyTransferButton(c){
 return '<button type="button" class="btn sm secondary" style="margin-top:8px;white-space:normal" data-a="company-transfers" data-id="'+esc(c.id)+'">'+ico('wallet',16)+' Pul o‘tkazmalari</button>';
}
function companyPage(){
  const cs=state.companies||[];
  return head('Korxonalar va optom xarid','Ta’minotchilar, mahsulot kirimi, qarz va to‘lovlar',
    btn('plus','Korxona qo‘shish','new-company')+btn('truck','Mahsulot xarid qilish','new-company-purchase','secondary')+btn('refresh','Yangilash','company-refresh','secondary'))+
    '<div class="stats-grid">'+
      stat('Korxonalar',cs.length,'Ro‘yxatdan o‘tganlar','truck')+
      stat('Korxonalardan xarid',som(cs.reduce((a,c)=>a+num(c.total),0)),'Jami hisoblangan','cube')+
      stat('To‘langan',som(cs.reduce((a,c)=>a+num(c.paid),0)),'Jami to‘lov','check','blue')+stat('Naqd to‘langan',som(cs.reduce((a,c)=>a+num(c.cash_paid),0)),'Korxonalarga','wallet')+stat('Karta to‘langan',som(cs.reduce((a,c)=>a+num(c.card_paid),0)),'Korxonalarga','wallet','blue')+stat('Pul o‘tkazmasi',som(cs.reduce((a,c)=>a+num(c.bank_paid),0)),'Korxonalarga','wallet','blue')+stat('Usuli noma’lum',som(cs.reduce((a,c)=>a+paymentParts(c,c.paid).unknown,0)),'Eski yozuvlar','receipt')+
      stat('Qolgan qarz',som(cs.reduce((a,c)=>a+num(c.debt),0)),'Korxonalarga to‘lanadi','wallet','red')+
    '</div><div class="panel mt">'+
    table(['KORXONA','JAMI OLINGAN','TO‘LANGAN','QARZ','AMALLAR'],cs.map(c=>
      '<tr><td><b>'+esc(c.name)+'</b><small>'+esc(c.phone||'')+'</small></td>'+
      '<td>'+som(c.total)+'</td><td>'+som(c.paid)+'<div>'+companyTransferButton(c)+'</div></td><td><b>'+som(c.debt)+'</b></td>'+
      '<td><button class="btn sm secondary" data-a="company-pay" data-id="'+esc(c.id)+'" '+(num(c.debt)<=0?'disabled':'')+'>Qarz to‘lash</button> <button class="btn sm secondary" data-a="company-detail" data-id="'+esc(c.id)+'">To‘liq tarix</button> <button class="btn sm secondary" data-a="company-edit" data-id="'+esc(c.id)+'">Tahrirlash</button> <button class="btn sm plain" data-a="company-delete" data-id="'+esc(c.id)+'">Arxivlash</button></td></tr>'
    ))+'</div>'+
    cs.map(c=>'<div class="panel mt"><div class="panel-head"><div><h3>'+esc(c.name)+'</h3><p>Qarz: '+som(c.debt)+' · To‘langan: '+som(c.paid)+'</p></div></div>'+
    table(['SANA','MAHSULOT','MIQDOR','OLINGAN NARX','JAMI','NAKLADNOY','QARZ HOLATI','QAYTARISH'],(c.purchases||[]).slice(0,40).map(p=>'<tr><td>'+dt(p.created_at)+'</td><td>'+esc(p.product_name)+'</td><td>'+fmt(p.quantity)+' '+esc(state.data?.products?.find(x=>x.id===p.product_id)?.unit||'')+'</td><td>'+som(p.unit_cost)+'</td><td>'+som(p.total)+'</td><td>'+esc(p.reference||'—')+'</td><td>'+(num(p.bill_debt)>0?badge('Qarz: '+som(p.bill_debt),'warning'):badge('To‘langan'))+'</td><td>'+(num(p.quantity)-num(p.returned_qty)>0?'<button class="btn sm secondary" data-a="supplier-return" data-id="'+esc(p.id)+'">Qaytarish</button>':'To‘liq qaytarilgan')+'</td></tr>'))+
    '<div class="panel-head"><h3>Korxonaga qaytarilgan mahsulotlar</h3></div>'+table(['SANA','MAHSULOT','MIQDOR','SUMMA'],(c.returns||[]).map(r=>'<tr><td>'+dt(r.created_at)+'</td><td>'+esc(r.product_name)+'</td><td>'+fmt(r.quantity)+'</td><td>'+som(r.amount)+'</td></tr>'))+'<div class="panel-head"><h3>To‘lovlar tarixi</h3></div>'+
    table(['SANA','TO‘LANGAN SUMMA','USUL','NAQD','KARTA','PUL O‘TKAZMASI','NOMAʼLUM'],(c.payment_events||c.payments||[]).slice(0,30).map(p=>'<tr><td>'+dt(p.created_at)+'</td><td>'+som(p.amount)+'</td>'+paymentCells(p)+'</tr>'))+'</div>').join('');
}
function categoriesPage(){
 const rows=state.categories||[];
 return head('Mahsulot kategoriyalari','Kategoriyalar mahsulotlarni tartibli boshqarish uchun',can('owner','manager')?btn('plus','Kategoriya qo‘shish','new-category'):'')+
 '<div class="panel">'+table(['KATEGORIYA','MAHSULOTLAR','AMALLAR'],rows.map(c=>'<tr><td><b>'+esc(c.name)+'</b></td><td>'+state.data.products.filter(p=>p.category===c.name).length+'</td><td>'+(can('owner','manager')?(c.id?'<button class="btn sm secondary" data-a="category-edit" data-id="'+esc(c.id)+'" data-name="'+esc(c.name)+'">Tahrirlash</button> <button class="btn sm plain" data-a="category-delete" data-id="'+esc(c.id)+'">Arxivlash</button>':'<button class="btn sm secondary" data-a="category-register" data-name="'+esc(c.name)+'">Ro‘yxatga qo‘shish</button>'):'Faqat ko‘rish')+'</td></tr>'))+'</div>';
}

/* MEZON barcode center: existing SKU is the unique per-store code. Code 128 B/C. */
const MZ128=["212222","222122","222221","121223","121322","131222","122213","122312","132212","221213","221312","231212","112232","122132","122231","113222","123122","123221","223211","221132","221231","213212","223112","312131","311222","321122","321221","312212","322112","322211","212123","212321","232121","111323","131123","131321","112313","132113","132311","211313","231113","231311","112133","112331","132131","113123","113321","133121","313121","211331","231131","213113","213311","213131","311123","311321","331121","312113","312311","332111","314111","221411","431111","111224","111422","121124","121421","141122","141221","112214","112412","122114","122411","142112","142211","241211","221114","413111","241112","134111","111242","121142","121241","114212","124112","124211","411212","421112","421211","212141","214121","412121","111143","111341","131141","114113","114311","411113","411311","113141","114131","311141","411131","211412","211214","211232","2331112"];
function mzBarcodeSymbols(value){
 const code=String(value??'').trim();if(!/^[\x20-\x7e]{1,40}$/.test(code))return null;
 const numeric=/^\d{2,40}$/.test(code)&&code.length%2===0;
 const words=numeric?[105,...code.match(/../g).map(Number)]:[104,...Array.from(code,ch=>ch.charCodeAt(0)-32)];
 const check=words.reduce((n,w,i)=>n+w*(i||1),0)%103;return [...words,check,106];
}
function mzBarcodeGeometry(value){
 const symbols=mzBarcodeSymbols(value);if(!symbols)return null;let x=10,bars=[];
 for(const symbol of symbols){let bar=true;for(const w of MZ128[symbol]){const width=Number(w);if(bar)bars.push({x,width});x+=width;bar=!bar}}
 return {width:x+10,bars};
}
function mzBarcodeSVG(value){const g=mzBarcodeGeometry(value);if(!g)return '';return '<svg xmlns="http://www.w3.org/2000/svg" role="img" aria-label="Code 128 shtrix-kod" viewBox="0 0 '+g.width+' 64" preserveAspectRatio="none" style="display:block;width:100%;height:100%;background:white;shape-rendering:crispEdges"><rect width="'+g.width+'" height="64" fill="#fff"/>'+g.bars.map(b=>'<rect x="'+b.x+'" y="2" width="'+b.width+'" height="60" fill="#000"/>').join('')+'</svg>'}
function mzNewProductCode(){
 const used=new Set((state.data?.products||[]).map(p=>String(p.sku)));
 for(let i=0;i<20;i++){const r=crypto.getRandomValues(new Uint32Array(2));const code='29'+String(r[0]%100000).padStart(5,'0')+String(r[1]%100000).padStart(5,'0');if(!used.has(code))return code}
 throw Error('Yangi kod yaratilmadi. Qayta urinib ko‘ring.');
}
function mzBarcodeFormPreview(value){const svg=mzBarcodeSVG(value);return svg?'<div class="mz-barcode-preview">'+svg+'<div class="mz-code-text">'+esc(String(value).trim())+'</div></div>':'<p class="subtitle">Shtrix-kod uchun 1–40 ta lotin harfi, raqam yoki ASCII belgilaridan foydalaning.</p>'}
function mzBarcodeField(p){return '<div class="mz-code-field"><label for="mz-product-code">Mahsulot kodi / shtrix-kod (SKU)</label><div class="mz-code-actions"><input class="input" id="mz-product-code" name="sku" type="text" maxlength="40" required autocomplete="off" value="'+esc(p?.sku||mzNewProductCode())+'"/><button type="button" class="btn secondary" data-a="mz-code-generate">Yangi kod</button></div><small class="subtitle">Mavjud ishlab chiqaruvchi kodini ham kiritish mumkin. Kod do‘kon ichida yagona.</small><div id="mz-code-preview">'+(p?mzBarcodeFormPreview(p.sku):'')+'</div></div>'}
function mzLabelMarkup(p){
 const svg=mzBarcodeSVG(p.sku);if(!svg)return '<p class="subtitle">Ushbu eski SKU Code 128 formatida chiqarilmaydi. Mahsulot kodini tahrirlash orqali mos kod belgilang.</p>';
 return '<div class="mz-label-paper"><div class="mz-label-store">'+esc(state.data?.store?.name||'MEZON')+'</div><div class="mz-label-name">'+esc(p.name)+'</div><div class="mz-label-bars">'+svg+'</div><div class="mz-code-text">'+esc(p.sku)+'</div></div>';
}
function mzLabelPrint(p){
 const sizes={'50x30':[50,30],'58x40':[58,40],'70x40':[70,40],'100x50':[100,50]},size=sizes[document.getElementById('mz-label-size')?.value]||sizes['58x40'];
 const qty=Number(document.getElementById('mz-label-qty')?.value||1),g=mzBarcodeGeometry(p.sku);if(!g)throw Error('Shtrix-kod formati mos emas');
 if(!Number.isInteger(qty)||qty<1||qty>100)throw Error('Etiketka soni 1–100 bo‘lishi kerak');
 if((size[0]-4)/g.width<0.19)throw Error('Kod bu etiketka uchun uzun. Kattaroq o‘lchamni tanlang.');
 const pop=window.open('','_blank','width=760,height=650');if(!pop)throw Error('Chop etish oynasiga brauzerda ruxsat bering');
 const [w,h]=size,markup=mzLabelMarkup(p);
 const style='@page{size:'+w+'mm '+h+'mm;margin:0}*{box-sizing:border-box}body{margin:0;background:white;color:#000;font-family:Arial,sans-serif}.mz-label-paper{width:'+w+'mm;height:'+h+'mm;padding:2mm;display:flex;flex-direction:column;align-items:center;justify-content:center;overflow:hidden;break-inside:avoid;break-after:page;page-break-after:always}.mz-label-paper:last-child{break-after:auto;page-break-after:auto}.mz-label-store{font-size:8pt;font-weight:700;line-height:1.1;max-width:100%;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}.mz-label-name{font-size:9pt;font-weight:700;line-height:1.15;max-height:2.3em;overflow:hidden;max-width:100%;text-align:center;overflow-wrap:anywhere}.mz-label-bars{width:100%;height:'+Math.max(12,h-19)+'mm;flex-shrink:0}.mz-code-text{font:8pt monospace;letter-spacing:.15mm;text-align:center;overflow-wrap:anywhere}';
 pop.document.open();pop.document.write('<!doctype html><html><head><meta charset="utf-8"><title>MEZON — etiketka</title><style>'+style+'</style></head><body>'+markup.repeat(qty)+'</body></html>');pop.document.close();pop.focus();pop.print();
}
function mzScanProduct(value){const code=String(value||'').trim();if(!code)return;const p=(state.data?.products||[]).find(x=>[x.sku,x.barcode].some(v=>v!=null&&String(v).trim()===code));if(!p){toast('Bu kod bo‘yicha mahsulot topilmadi',true);return}const max=state.data.branch_stock?.[p.id]??p.stock;if(num(state.cart[p.id])+1>max){toast('Mahsulot qoldig‘i yetarli emas',true);return}state.cart[p.id]=num(state.cart[p.id])+1;applyFeedPrice(p.id);state.query='';render();document.getElementById('pos-search')?.focus();toast(p.name+' savatchaga qo‘shildi')}

function products(){const d=state.data,rows=d.products.filter(p=>(p.name+' '+p.sku+' '+p.category).toLowerCase().includes(state.query.toLowerCase()));return head('Mahsulotlar katalogi',`${d.products.length} turdagi tovar · narxlar va qoldiqlar`,can('owner','manager')?btn('plus','Yangi mahsulot','new-product')+btn('grid','Kategoriyalar','go-categories','secondary'):'')+
 `<div class="panel"><div class="table-tools"><div class="search">${ico('search',17)}<input id="product-search" placeholder="Mahsulot yoki shtrix-kod..." value="${esc(state.query)}" /></div>${badge(`${rows.length} mahsulot`,'blue')}</div>${table(['MAHSULOT','SKU / KATEGORIYA','TANNARX','QOLDIQ','HOLAT','AMALLAR'],rows.map(p=>`<tr><td><b>${esc(p.name)}</b></td><td><b class="mz-sku">${esc(p.sku)}</b><small>${esc(p.category||'—')}</small></td><td>${som(p.cost)}</td><td>${fmt(p.stock)} ${esc(p.unit)}</td><td>${p.stock<=p.min_stock?badge('Kam qolgan','warning'):badge('Yetarli')}</td><td><button class="btn sm secondary mz-label-btn" data-a="mz-label" data-id="${esc(p.id)}" title="Shtrix-kodni ko‘rish va chop etish">${ico('receipt',14)} Shtrix-kod</button> ${can('owner','manager')?`<button class="btn sm secondary" data-a="edit-product" data-id="${p.id}">${ico('edit',14)}</button> <button class="btn sm plain" style="color:var(--red)" data-a="delete-product" data-id="${p.id}">${ico('trash',14)}</button>`:'Faqat ko‘rish'}</td></tr>`))}</div>`}
function inventory(){const d=state.data,moves=d.movements;return head('Aqlli ombor', 'Kirim-chiqim, qoldiq nazorati va inventarizatsiya',can('warehouse','manager','owner')?btn('plus','Kirim / Chiqim','new-movement'):'')+
 `<div class="stats-grid">${stat('Mahsulot turlari',d.products.length,'Faol katalog','cube')}${stat('Tannarx bo‘yicha zaxira',som(d.stats.stock_value||0),'Taxminiy ombor qiymati','wallet','blue')}${stat('Kam qolganlar',d.stats.low_stock||0,'Buyurtma uchun signal','alert','orange')}${stat('Ombor operatsiyalari',moves.length,'Oxirgi operatsiyalar','truck')}</div><div class="grid-half"><div class="panel"><div class="panel-head"><div><h3>Qoldiq ogohlantirishlari</h3><p>Minimal qoldiqdan past mahsulotlar</p></div></div><div class="panel-body">${d.products.filter(p=>p.stock<=p.min_stock).map(p=>`<div class="listrow"><span class="list-icon">${ico('alert')}</span><div class="rowgrow"><b>${esc(p.name)}</b><small>Minimal: ${fmt(p.min_stock)} ${esc(p.unit)}</small></div>${badge(fmt(p.stock)+' '+p.unit,'warning')}</div>`).join('')||empty('Hammasi yetarli','Omborda xavfli qoldiq yo‘q')}</div></div><div class="panel"><div class="panel-head"><div><h3>Kirim-chiqim jurnali</h3><p>Oxirgi harakatlar</p></div></div>${table(['MAHSULOT','MIQDOR','SABAB','SANA'],moves.slice(0,15).map(m=>`<tr><td>${esc(m.product_name)}</td><td><b style="color:${m.delta>0?'var(--accent)':'var(--red)'}">${m.delta>0?'+':''}${fmt(m.delta)}</b></td><td>${esc(m.reason)}</td><td>${dt(m.created_at)}</td></tr>`))}</div></div>`}
function debts(){const d=state.data,bal=d.balances.filter(b=>b.balance>0.001&&(b.name+' '+b.phone+' '+(d.customers.find(c=>c.id===b.id)?.customer_type||'')).toLowerCase().includes(state.debtSearch.toLowerCase())).sort((a,b)=>b.balance-a.balance),pays=d.payments;return head('Nasiya daftari', 'Qarzdorlar, qisman to‘lovlar va to‘lov tarixi',btn('plus','Qarz to‘lovini olish','new-payment')+btn('users','Mijoz qo‘shish','new-customer','secondary')+`<a class="btn sm secondary" href="/customer360/" style="text-decoration:none">Mijozlar va qarzlar 360° ↗</a>`)+
 `<div class="stats-grid">${stat('Qolgan qarz',som(d.stats.debt||0),'To‘lanishi kutilmoqda','wallet','red')}${stat('Qarzdor mijozlar',bal.length,'Ochiq qarzlar','users','orange')}${stat('Qarz qaytarishlar',som(pays.reduce((s,p)=>s+p.amount,0)),'Hisobga olingan to‘lovlar','check','blue')}${stat('Jami mijozlar',d.customers.length,'Mijozlar bazasi','users')}</div><div class="panel"><div class="table-tools"><div class="search">${ico('search',17)}<input id="debt-search" value="${esc(state.debtSearch)}" placeholder="Ism, do‘kon yoki telefon bo‘yicha qidirish..." /></div></div><div class="panel-head"><div><h3>Qarzdorlar ro‘yxati</h3><p>Mijoz tanlab, qisman yoki to‘liq to‘lovni kiritish mumkin</p></div></div>${table(['MIJOZ','TELEFON','QOLGAN QARZ','AMAL'],bal.map(b=>`<tr><td><b>${esc(b.name)}</b></td><td>${esc(b.phone||'—')}</td><td><b style="color:var(--red)">${som(b.balance)}</b></td><td><button class="btn sm soft" data-a="pay-client" data-id="${b.id}">${ico('wallet',14)} To‘lov olish</button> <button class="btn sm secondary" data-a="customer-ledger" data-id="${b.id}">Tarix</button> <button class="btn sm secondary" data-a="debt-statement-print" data-id="${b.id}">${ico('receipt',14)} Qarz cheki</button></td></tr>`))}</div><div class="panel mt"><div class="panel-head"><div><h3>Qarz to‘lovlari tarixi</h3><p>Mijozlar qaytargan mablag‘lar</p></div></div>${table(['MIJOZ','SUMMA','USUL','SANA','STATUS','CHEK'],pays.slice(0,30).map(p=>`<tr><td>${esc(p.customer_name||'Mijoz')}</td><td><b>${som(p.amount)}</b></td><td>${esc(paymentLabel(p))}<small>${esc(paymentText(p))}</small></td><td>${dt(p.created_at)}</td><td>${p.offline?badge('Offline','warning'):badge('Qabul qilingan')}</td><td>${p.offline?'Sinxron kutilmoqda':`<button class="btn sm secondary" data-a="debt-payment-print" data-id="${esc(p.id)}">${ico('receipt',14)} Chek</button>`}</td></tr>`))}</div>`}
function customers(){const d=state.data,rows=d.customers.filter(c=>(c.name+' '+c.phone+' '+c.address+' '+c.customer_type).toLowerCase().includes(state.customerSearch.toLowerCase()));return head('Mijozlar bazasi','Telefon raqamlari, nasiya va xaridlar tarixi',btn('plus','Yangi mijoz','new-customer')+`<a class="btn sm secondary" href="/customer360/" style="text-decoration:none">Mijozlar va qarzlar 360° ↗</a>`)+
 `<div class="panel"><div class="table-tools"><div class="search">${ico('search',17)}<input id="customer-search" placeholder="Ism, do‘kon, telefon qidirish..." value="${esc(state.customerSearch)}" /></div></div><div class="panel-head"><div><h3>Doimiy mijozlar</h3><p>Qarzdorlik barcha nasiya savdolari va to‘lovlar asosida hisoblanadi</p></div></div>${table(['MIJOZ','TELEFON','MANZIL','QARZ','SANA','AMALLAR'],rows.map(c=>`<tr><td><b>${esc(c.name)}</b>${c.customer_type==='shop'?'<small>Do‘kon</small>':''}</td><td>${esc(c.phone||'—')}</td><td>${esc(c.address||'—')}</td><td>${som(d.balances.find(b=>b.id===c.id)?.balance||0)}</td><td>${dt(c.created_at)}</td><td><button class="btn sm secondary" data-a="customer-ledger" data-id="${c.id}">Tarix</button> ${can('owner','manager')?`<button class="btn sm secondary" data-a="customer-edit" data-id="${c.id}">Tahrirlash</button> <button class="btn sm plain" data-a="customer-delete" data-id="${c.id}">Arxivlash</button>`:''}</td></tr>`))}</div>`}
function analytics(){const d=state.data,stats=d.stats||{},ex=d.expenses||[],sales=d.sales||[],top=new Map();sales.forEach(s=>(s.lines||[]).forEach(l=>top.set(l.name,(top.get(l.name)||0)+l.qty)));const best=[...top].sort((a,b)=>b[1]-a[1]).slice(0,6),cost=ex.reduce((s,x)=>s+x.amount,0),max=Math.max(1,...best.map(x=>x[1]));return head('Biznes analitika','Real savdo ma’lumotlari, foyda, xarajatlar va hisobotlar',btn('download','CSV eksport','export-csv','secondary')+btn('plus','Xarajat kiritish','new-expense'))+
 `<div class="stats-grid">${stat('Jami savdo',som(stats.revenue||0),'Sotuv hajmi','chart')}${stat('Taxminiy sof natija',som(stats.profit||0),'Yalpi foyda − xarajat','trend','blue')}${stat('Xarajatlar',som(cost),'Ro‘yxatdagi xarajatlar','wallet','orange')}${stat('Nasiya qoldig‘i',som(stats.debt||0),'To‘lanmagan qarzlar','wallet','red')}</div><div class="grid-2"><div class="panel"><div class="panel-head"><div><h3>7 kunlik savdo</h3><p>Kunlar kesimida sotuv summalari</p></div></div><div class="panel-body">${lineChart(dailyPoints())}</div></div><div class="panel"><div class="panel-head"><div><h3>Eng ko‘p sotilganlar</h3><p>Miqdor bo‘yicha</p></div></div><div class="panel-body">${best.length?best.map(([name,q])=>`<div style="margin:14px 0"><div style="display:flex;justify-content:space-between;margin-bottom:7px;font-size:12px"><b>${esc(name)}</b><span>${fmt(q)}</span></div><div style="height:9px;background:var(--surface3);border-radius:9px;overflow:hidden"><div style="height:100%;width:${Math.max(5,q/max*100)}%;border-radius:9px;background:linear-gradient(90deg,#14b897,#47dfbc)"></div></div></div>`).join(''):empty('Hali savdo yo‘q')}</div></div></div><div class="panel mt"><div class="panel-head"><div><h3>Xarajatlar daftari</h3><p>Xarajatlar foydadan chegiriladi</p></div></div>${table(['KATEGORIYA','IZOH','SUMMA','SANA'],ex.map(e=>`<tr><td><b>${esc(e.category)}</b></td><td>${esc(e.note)}</td><td>${som(e.amount)}</td><td>${dt(e.created_at)}</td></tr>`))}</div><div class="alert mt">${ico('alert',16)} Hisobotda sotuvlar jadvalining oxirgi 250 yozuvi hisoblanadi. Bu MVP versiyada rasmiy buxgalteriya hisobi yoki soliq hisoboti emas. Barcha davrlar hisobotini alohida server so‘rovi bilan kengaytirish kerak.</div>`}
function team(){return workforcePage();}
function legacyTeam(){const users=state.data.users||[];return head('Xodimlar va ruxsatlar', 'Har bir rolga alohida boshqaruv huquqlari',btn('plus','Xodim qo‘shish','new-user'))+
 `<div class="panel"><div class="panel-head"><div><h3>Jamoa</h3><p>Super Admin, egasi, menejer, sotuvchi va omborchi</p></div></div>${table(['XODIM','LOGIN','ROL','STATUS','SANA','AMAL'],users.map(u=>`<tr><td><b>${esc(u.full_name)}</b></td><td>${esc(u.username)}</td><td>${badge(u.role,'blue')}</td><td>${badge(u.active?'Faol':'Nofaol',u.active?'':'danger')}</td><td>${dt(u.created_at)}</td><td>${u.id===session.user.id?'—':`<button class="btn sm secondary" data-a="user-status" data-id="${u.id}" data-status="${u.active}">${u.active?'Bloklash':'Faollashtirish'}</button>`}</td></tr>`))}</div><div class="alert mt">${ico('shield',16)} Yangi xodimlar kuchli parol bilan yaratiladi. Har bir amal serverda rol asosida tekshiriladi.</div>`}
function receiptPrinterKey(){return 'donchi-receipt-printer-'+(state.storeId||'default')}
function receiptPrinterSettings(){try{const v=JSON.parse(localStorage.getItem(receiptPrinterKey())||'{}');return {paper:v.paper==='80'?'80':'58',footer:typeof v.footer==='string'?v.footer.slice(0,100):'Xaridingiz uchun rahmat!'}}catch{return {paper:'58',footer:'Xaridingiz uchun rahmat!'}}}
function settings(){const s=state.data.store,printer=receiptPrinterSettings();return head('Do‘kon sozlamalari','Brend, logotip, printer, parol va interfeys',btn('save','Saqlash','save-settings'))+
 `<div class="panel panelpad mb" style="display:flex;align-items:center;justify-content:space-between;gap:14px;flex-wrap:wrap"><div><h3 style="margin:0 0 5px">${ico('receipt',19)} Chek printerini ulash</h3><p class="subtitle" style="margin:0">XP-58TS USB printerini Windows’da sozlash, 58 mm qog‘oz va sinov cheki.</p></div><button class="btn" data-a="printer-connect">${ico('plus',16)} Printerni ulash / sozlash</button></div>`+
 `<div class="grid-half"><div class="panel panelpad"><h3 style="margin-top:0">Brend ma’lumotlari</h3><form id="settings-form"><div class="form-group"><label>Do‘kon logotipi</label><div class="uploadbox"><img class="logo-preview" id="logo-preview" src="${esc(state.logoDraft||s.logo||'/icon.svg')}" alt="Logotip"/><input id="logo-input" type="file" accept="image/png,image/jpeg,image/webp"/><small>PNG, JPG yoki WEBP · avtomatik kichraytiriladi</small></div></div>${formField('name','Do‘kon nomi','text',s.name,{required:true})}${formField('phone','Telefon','tel',s.phone)}${formField('address','Manzil','text',s.address)}<button type="submit" class="btn">${ico('save',16)} Sozlamalarni saqlash</button></form></div><div><div class="panel panelpad"><h3 style="margin-top:0">Chek printeri (XP-58TS)</h3><p class="subtitle">USB printerni Windows’da o‘rnating, chop etish oynasida XP-58TS va 58 mm rulonni tanlang. Brauzer xavfsizligi sabab printerga to‘g‘ridan-to‘g‘ri ulanib, dialogsiz chop etish mumkin emas.</p><div class="form-group"><label>Chek qog‘ozi kengligi</label><select class="input" id="receipt-paper"><option value="58" ${printer.paper==='58'?'selected':''}>58 mm (XP-58TS)</option><option value="80" ${printer.paper==='80'?'selected':''}>80 mm</option></select></div><div class="form-group"><label>Chek oxiridagi yozuv</label><input class="input" id="receipt-footer" maxlength="100" value="${esc(printer.footer)}" placeholder="Xaridingiz uchun rahmat!"></div><p class="subtitle">Chek uzunligi mahsulotlar soniga mos; ortiqcha bo‘sh qog‘oz chiqsa Windows drayveridagi Paper Size va Feed sozlamalarini tekshiring.</p><div style="display:flex;gap:8px;flex-wrap:wrap;margin-top:12px"><button class="btn sm" data-a="save-receipt-printer">${ico('save',15)} Printer sozlamalarini saqlash</button><button class="btn sm secondary" data-a="test-receipt">${ico('receipt',15)} Sinov cheki</button></div></div><div class="panel panelpad mt"><h3 style="margin-top:0">Interfeys</h3><div class="listrow"><span class="list-icon">${ico(state.theme==='light'?'moon':'sun')}</span><div class="rowgrow"><b>Tungi / kunduzgi rejim</b><small>Tanlov qurilmada saqlanadi</small></div><button class="btn sm secondary" data-a="theme">Almashtirish</button></div><div class="listrow"><span class="list-icon">${ico('globe')}</span><div class="rowgrow"><b>Ishlash rejimi</b><small>${state.online?'Internetga ulangan':'Offline rejim'}</small></div>${badge(state.online?'Online':'Offline',state.online?'':'warning')}</div><div class="listrow"><span class="list-icon">${ico('refresh')}</span><div class="rowgrow"><b>Sinxronlash navbati</b><small>${visibleOutbox().length} ta operatsiya</small></div><button class="btn sm secondary" data-a="nav" data-v="sync">Ochish</button></div></div><div class="panel panelpad mt"><h3 style="margin-top:0">Zaxira nusxa</h3>${/qum\s*qishloq/i.test(s.name)?`<p class="subtitle">Excel hisobotlari — faqat online, do‘kon egasi uchun.</p><select class="input" id="excel-section"><option value="all">Barcha ma’lumotlar</option><option value="products">Mahsulotlar</option><option value="sales">Savdolar</option><option value="sale_items">Savdo tarkibi</option><option value="customers">Mijozlar</option><option value="debt_payments">Qarz to‘lovlari</option><option value="branch_stock">Ombor qoldiqlari</option><option value="supplier_companies">Ta’minotchilar</option><option value="supplier_bills">Korxona qarzlari</option><option value="supplier_payments">Korxona to‘lovlari</option><option value="company_purchase_lines">Korxonadan xaridlar</option><option value="expenses">Xarajatlar</option><option value="cash_shifts">Kassa smenalari</option><option value="mezon4_attendance">Davomat</option><option value="workforce_ledger_entries">Oylik va avans</option></select><button class="btn secondary" data-a="download-excel">${ico('download',16)} Excel yuklash</button><p class="subtitle">Excel hisobot fayli tiklash uchun mo‘ljallanmagan. Ichki zaxira alohida saqlanadi.</p>`:`<p class="subtitle" style="margin:12px 0">Do‘kon ma’lumotlarini JSON formatida to‘liq eksport qiling (faqat online).</p><button class="btn secondary" data-a="download-backup">${ico('download',16)} JSON backup</button>`}</div><div class="panel panelpad mt"><h3 style="margin-top:0">Xavfsizlik</h3><p class="subtitle" style="margin:12px 0">Xavfsizlik uchun parolingizni muntazam yangilang.</p><button class="btn secondary" data-a="change-password">${ico('shield',16)} Parolni o‘zgartirish</button></div></div></div>`+(can('owner')?controlBackupPanel():'')}
function sync(){const q=visibleOutbox();return head('Online / Offline sinxronlash','Offline savdolarni xavfsiz saqlash va serverga yuborish',btn('refresh','Hozir sinxronlash','sync-now'))+
 `<div class="sync-status"><div class="panel"><small>Joriy holat</small><b>${state.online?'Online':'Offline'}</b>${badge(state.online?'Server bilan ulangan':'Aloqa yo‘q',state.online?'':'warning')}</div><div class="panel"><small>Navbatda</small><b>${q.length}</b>${badge('Qurilmada saqlanmoqda','blue')}</div><div class="panel"><small>Muammoli</small><b>${q.filter(x=>x.status==='error').length}</b>${badge('Qo‘lda ko‘rib chiqish','warning')}</div></div><div class="panel"><div class="panel-head"><div><h3>Sinxronlash navbati</h3><p>Operatsiyalar yaratilgan tartibda yuboriladi. Ombor qoldig‘i yetmasa sinxronlash to‘xtaydi.</p></div></div>${q.length?q.map(op=>`<div class="outbox-item"><span class="list-icon">${ico(op.type==='sale'?'cart':op.type==='payment'?'wallet':'users')}</span><div class="rowgrow"><b>${esc(op.type==='sale'?'Offline POS savdo':op.type==='payment'?'Qarz to‘lovi':'Mijoz qo‘shish')}</b><small>${dt(op.created_at)} · ${esc(op.id.slice(0,8))}</small>${op.error?`<p>${esc(op.error)}</p>`:''}</div>${badge(op.status==='error'?'Xato':'Navbatda',op.status==='error'?'danger':'warning')}${op.status==='error'?'<button class="btn sm secondary" data-a="retry-op" data-id="'+esc(op.id)+'">Tekshirib qayta yuborish</button>':''}<button class="btn sm secondary" data-a="discard" data-id="${op.id}">${ico('trash',14)} Bekor qilish</button></div>`).join(''):empty('Navbat bo‘sh','Offline amalga oshirilgan savdolar bu yerda chiqadi')}</div><div class="alert mt">${ico('shield',17)} Offline ishlashi uchun ilova avval internet orqali ochilib, login bajarilgan bo‘lishi kerak. Savdo mijozning shu qurilmasida vaqtincha saqlanadi. Muammo bo‘lsa operatsiyani serverga bir necha marta qo‘shmaydi — identifikatorlar nazorati ishlaydi.</div>`}
function shifts(){const d=state.data,records=d.shifts||[],current=ownShift();const history=records.slice(0,30);
 return head('Kassa smenalari','Har bir kassirning smenasi, ochilish puli va naqd farqlarni kuzatish',current?btn('clock','Smenani yopish','close-shift'):btn('plus','Smenani ochish','open-shift'))+
 `<div class="stats-grid">${stat('Smena holati',current?'Ochiq':'Yopiq',current?dt(current.opened_at):'Yangi smena oching','clock')}${stat('Kutilayotgan naqd',som(current?.expected_live||0),'Boshlang‘ich pul + naqd tushum − qaytim','wallet','blue')}${stat('Joriy savdolar',String(current?.sale_count||0),'Smena ichidagi savdolar','cart')}${stat('Jami smenalar',records.length,'Tarixda ko‘rsatilgan yozuvlar','chart','orange')}</div>`+
 `<div class="panel"><div class="panel-head"><div><h3>Kassa smenalari tarixi</h3><p>Yopilganda kutilgan va sanalgan summalar solishtiriladi</p></div></div>${table(['XODIM','OCHILDI','STATUS','KUTILGAN','SANALGAN','FARQ'],history.map(sh=>`<tr><td><b>${esc(sh.cashier_name)}</b></td><td>${dt(sh.opened_at)}</td><td>${badge(sh.status==='open'?'Ochiq':'Yopilgan',sh.status==='open'?'':'blue')}</td><td>${som(sh.status==='open'?sh.expected_live:sh.expected_cash)}</td><td>${sh.status==='open'?'—':som(sh.closing_cash)}</td><td>${sh.status==='open'?'—':badge(som(sh.variance),Math.abs(sh.variance)<.01?'':'warning')}</td></tr>`))}</div><div class="alert mt">${ico('shield',16)} Smenalar xodim bo‘yicha hisoblanadi. Serverga uzatilmagan offline operatsiyalar kutilayotgan summaga kirmaydi; yopishdan avval navbatni sinxronlang.</div>`}
function returnsPage(){const d=state.data,recs=d.returns||[],sales=(d.sales||[]).slice(0,50),open=ownShift();return head('Savdolarni qaytarish','Qaytarilgan mahsulot omborga qaytadi, to‘lov va nasiya hisoblari yangilanadi',btn('refresh','Yangilash','load','secondary'))+
 `${open?'':`<div class="notice-strip mb">${ico('alert',17)} Qaytarishni rasmiylashtirishdan oldin o‘z kassa smenangizni oching. <button class="btn sm secondary" data-a="nav" data-v="shifts">Smena</button></div>`}<div class="stats-grid">${stat('Qaytarilgan summa',som(d.stats.returned_total||0),'Barcha qaytarishlar','wallet','orange')}${stat('Qaytarish amallari',recs.length,'Oxirgi qaytarishlar','receipt')}${stat('Savdolar',d.stats.sale_count||0,'Umumiy savdo yozuvlari','cart')}</div><div class="panel"><div class="panel-head"><div><h3>Qaytarish uchun savdo tanlang</h3><p>Avval savdoni toping, keyin qaysi mahsulot va miqdorni qaytarishni ko‘rsating</p></div></div>${table(['SANA','MIJOZ','SUMMA','TO‘LOV','AMAL'],sales.map(x=>`<tr><td>${dt(x.created_at)}</td><td>${esc(x.customer_name||'Oddiy xaridor')}</td><td><b>${som(x.subtotal)}</b></td><td>${badge(x.method==='debt'?'Nasiya':x.method==='mixed'?'Aralash':x.method==='card'?'Karta':'Naqd','blue')}</td><td><button class="btn sm secondary" ${open?'':'disabled'} data-a="return-sale" data-id="${x.id}">${ico('refresh',14)} Qaytarish</button></td></tr>`))}</div><div class="panel mt"><div class="panel-head"><div><h3>Qaytarish tarixi</h3><p>Naqd qaytim, karta qaytimi va nasiya kamayishi</p></div></div>${table(['SANA','MIJOZ','QAYTARILDI','NASIYA KAMAYDI','NAQD / KARTA'],recs.map(r=>`<tr><td>${dt(r.created_at)}</td><td>${esc(r.customer_name||'Oddiy xaridor')}</td><td><b>${som(r.total)}</b></td><td>${som(r.credit_reduction)}</td><td>${som(r.refund_cash)} / ${som(r.refund_card)}</td></tr>`))}</div><div class="alert mt">${ico('alert',16)} Bu MVP’da nasiya qaytarishlari mijozning umumiy qarz qoldig‘i bo‘yicha hisoblanadi. Pulni qaytarishdan oldin haqiqiy kassani tekshiring.</div>`}
function openModal(type,data=null){state.modal=type;state.modalData=data;state.logoDraft='';renderModal()}
function closeModal(){m9StopCamera();state.modal=null;state.modalData=null;$('#modal-root').innerHTML=''}
function modalShell(title,body,wide=false){return `<div class="modal-overlay" data-a="modal-overlay"><div class="modal ${wide?'wide':''}" role="dialog" aria-modal="true" aria-label="${esc(title)}"><div class="modal-head"><h3>${title}</h3><button class="x" data-a="close-modal" aria-label="Yopish">×</button></div><div class="modal-content">${body}</div></div></div>`}
function modalForm(inner,submit='Saqlash'){return `<form id="modal-form">${inner}<div class="modal-foot"><button type="button" class="btn secondary" data-a="close-modal">Bekor qilish</button><button type="submit" class="btn">${ico('save',16)} ${submit}</button></div></form>`}
function renderModal(){if(['m9-camera','m9-favorites'].includes(state.modal)){$('#modal-root').innerHTML=m9Modal(state.modal);return}if(!state.modal){$('#modal-root').innerHTML='';return} if(v5ModalTypes.includes(state.modal)){renderV5Modal();return}
 let title='',body='',wide=false;const d=state.data,record=state.modalData;
 switch(state.modal){
 case 'new-category':title='Yangi kategoriya';body=modalForm(formField('name','Kategoriya nomi','text','',{required:true}),'Saqlash');break;
 case 'edit-category':title='Kategoriyani tahrirlash';body=modalForm(formField('name','Kategoriya nomi','text',record.name,{required:true}),'Yangilash');break;
 case 'edit-customer':{const c=d.customers.find(z=>z.id===record);if(!c)return;title='Mijoz / do‘konni tahrirlash';body=modalForm(selField('customer_type','Turi',[['person','Mijoz'],['shop','Do‘kon']],c.customer_type||'person')+formField('name','Ism yoki do‘kon nomi','text',c.name,{required:true})+formField('phone','Telefon','tel',c.phone||'')+formField('address','Manzil','text',c.address||''),'Yangilash');break}
 case 'edit-company':{const c=state.companies.find(z=>z.id===record);if(!c)return;title='Korxonani tahrirlash';body=modalForm(formField('name','Korxona nomi','text',c.name,{required:true})+formField('phone','Telefon','tel',c.phone||'')+formField('address','Manzil','text',c.address||''),'Yangilash');break}
 case 'supplier-return':{const p=state.companies.flatMap(c=>c.purchases||[]).find(z=>z.id===record);if(!p)return;title='Korxonaga mahsulot qaytarish';body=modalForm('<p><b>'+esc(p.product_name)+'</b> · Olingan: '+fmt(p.quantity)+' · Oldin qaytarilgan: '+fmt(p.returned_qty||0)+'</p><p>To‘lanmagan nakladnoy qarzi: '+som(p.bill_debt)+'</p>'+formField('qty','Qaytariladigan miqdor','number',Math.max(0,num(p.quantity)-num(p.returned_qty)),{min:0.01,max:Math.max(0,num(p.quantity)-num(p.returned_qty)),step:'any',required:true})+'<p class="hint">Qaytarishda ombor qoldig‘i va korxonaga bo‘lgan qarz kamayadi. To‘langan summadan ortiq qismi avtomatik qaytarilmaydi.</p>','Qaytarishni tasdiqlash');break}
 case 'mz-label':{const p=d.products.find(x=>x.id===record);if(!p)return;title='Shtrix-kod va etiketka';body='<div class="mz-label-center">'+mzLabelMarkup(p)+'<div class="form-grid">'+selField('label-size','Etiketka o‘lchami',[['50x30','50 × 30 mm'],['58x40','58 × 40 mm'],['70x40','70 × 40 mm'],['100x50','100 × 50 mm']],'58x40').replace('<select ','<select id="mz-label-size" ')+formField('label-qty','Nusxalar soni','number',1,{min:1,step:1}).replace('<input ','<input id="mz-label-qty" max="100" ')+'</div><p class="subtitle">Code 128 · 100% masshtab · printerda mos qog‘oz o‘lchamini tanlang. Ichki kod GS1/EAN ro‘yxatdan o‘tgan kod emas.</p><div class="modal-foot"><button class="btn secondary" data-a="close-modal">Yopish</button><button class="btn" data-a="mz-label-print" data-id="'+esc(p.id)+'" '+(mzBarcodeGeometry(p.sku)?'':'disabled')+'>Etiketkani chop etish</button></div></div>';wide=true;break}
 case 'new-product': case 'edit-product':{
   const p=state.modal==='edit-product'?d.products.find(x=>x.id===record):null;
   title=p?'Mahsulotni tahrirlash':'Yangi mahsulot qo‘shish';
   body=modalForm(`<div class="form-grid">${formField('name','Mahsulot nomi','text',p?.name||'',{required:true})}${mzBarcodeField(p)}${selField('category','Kategoriya',[['','Tanlanmagan'],...state.categories.map(c=>[c.name,c.name]),...(p?.category&&!state.categories.some(c=>c.name===p.category)?[[p.category,p.category]]:[])],p?.category||'')}${selField('unit','O‘lchov birligi',(d.allowed_units||DONCHI_STORE_PROFILES[d.store_type]?.units||['qop','kg','tonna','dona']).map(u=>[u,u]),p?.unit||'qop')}${formField('cost','Xarid narxi (so‘m)','number',p?.cost||0,{min:0,step:'any',required:true})}${!p?formField('stock','Boshlang‘ich qoldiq','number',0,{min:0,step:'any'}):''}${formField('min_stock','Minimal qoldiq','number',p?.min_stock||0,{min:0,step:'any'})}</div>${p?'<p class="subtitle" style="margin-top:15px">Qoldiqni o‘zgartirish uchun Ombor → Kirim/Chiqim bo‘limidan foydalaning.</p>':''}`,p?'Yangilash':'Mahsulot qo‘shish');wide=true;break}
 case 'new-company':title='Yangi korxona / ta’minotchi';body=modalForm(formField('name','Korxona nomi','text','',{required:true})+formField('phone','Telefon','tel')+formField('address','Manzil','text'),'Korxonani saqlash');break;
 case 'new-company-purchase':title='Korxonadan optom mahsulot olish';body=modalForm(
   selField('company_id','Korxonani tanlang',state.companies.map(c=>[c.id,c.name]),state.companies[0]?.id)+
   '<div id="purchase-lines">'+purchaseLineHtml()+'</div><button type="button" class="btn sm secondary" data-a="purchase-line-add">+ Mahsulot qatori</button>'+
   supplierPaymentFields()+'<p class="hint">Hammasi 0 bo‘lsa — to‘liq qarz.</p>'+
   formField('reference','Nakladnoy / hujjat raqami','text','')+
   formField('due_on','To‘lash muddati (YYYY-MM-DD)','date',''),'Xaridni saqlash');break;
 case 'pay-company':{const c=state.companies.find(x=>x.id===record);if(!c)return;
   title=c.name+' — qarz to‘lovi';body=modalForm('<p>Qolgan qarz: <b>'+som(c.debt)+'</b></p>'+
   supplierPaymentFields(),'To‘lovni saqlash');break}
 case 'company-transfers':{const c=state.companies.find(x=>x.id===record);if(!c)return;
   title=c.name+' — Pul o‘tkazmalari';
   const p=paymentParts(c,c.paid),events=c.payment_events||c.payments||[];
   body='<p>Jami to‘langan: <b>'+som(c.paid)+'</b> · Qolgan qarz: <b>'+som(c.debt)+'</b></p>'+
   '<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(125px,1fr));gap:10px;margin:16px 0">'+[['Naqd',p.cash],['Karta',p.card],['Pul o‘tkazmasi',p.bank],...(p.unknown>0?[['Usuli noma’lum',p.unknown]]:[])].map(([label,amount])=>'<div style="padding:12px;border:1px solid var(--border,#ddd);border-radius:10px"><small>'+label+'</small><div><b>'+som(amount)+'</b></div></div>').join('')+'</div>'+
   '<div class="actions"><button class="btn" data-a="company-pay" data-id="'+esc(c.id)+'" '+(num(c.debt)<=0?'disabled':'')+'>'+ico('plus',16)+' Qarz to‘lash</button></div>'+
   '<h3 style="margin-top:18px">O‘tkazmalar tarixi</h3>'+table(['SANA','SUMMA','USUL','NAQD','KARTA','PUL O‘TKAZMASI','NOMAʼLUM','HUJJAT'],events.map(p=>'<tr><td>'+dt(p.created_at)+'</td><td>'+som(p.amount)+'</td>'+paymentCells(p)+'<td>'+esc((p.references||[]).join(', ')||(c.bills||[]).find(b=>b.id===p.bill_id)?.reference||'—')+'</td></tr>'));
   wide=true;break}
 case 'company-detail':{const c=state.companies.find(x=>x.id===record);if(!c)return;title=c.name+' — xarid va to‘lov tarixi';
   body='<p>Jami: <b>'+som(c.total)+'</b> · To‘langan: <b>'+som(c.paid)+'</b> · Qarz: <b>'+som(c.debt)+'</b></p>'+
   '<h3>Nakladnoylar va to‘lov holati</h3>'+
   table(['SANA','HUJJAT','JAMI','TO‘LANGAN','QARZ','MUDDAT'],(c.bills||[]).map(b=>'<tr><td>'+dt(b.created_at)+'</td><td>'+esc(b.reference||'—')+'</td><td>'+som(b.amount)+'</td><td>'+som(b.paid)+'<small>'+esc(paymentText(b,b.paid))+'</small></td><td>'+(num(b.amount)-num(b.paid)>0?badge(som(num(b.amount)-num(b.paid)),'warning'):badge('To‘langan'))+'</td><td>'+esc(b.due_on||'—')+'</td></tr>'))+
   '<h3>Qaysi mahsulotlar olingan</h3>'+
   table(['SANA','MAHSULOT','MIQDOR','DONASI','JAMI'],(c.purchases||[]).map(p=>'<tr><td>'+dt(p.created_at)+'</td><td>'+esc(p.product_name)+'</td><td>'+fmt(p.quantity)+' '+esc(state.data?.products?.find(x=>x.id===p.product_id)?.unit||'')+'</td><td>'+som(p.unit_cost)+'</td><td>'+som(p.total)+'</td></tr>'))+
   '<h3>Barcha to‘lovlar</h3>'+table(['SANA','SUMMA','USUL','NAQD','KARTA','PUL O‘TKAZMASI','NOMAʼLUM','HUJJAT'],(c.payment_events||c.payments||[]).map(p=>'<tr><td>'+dt(p.created_at)+'</td><td>'+som(p.amount)+'</td>'+paymentCells(p)+'<td>'+esc((p.references||[]).join(', ')||(c.bills||[]).find(b=>b.id===p.bill_id)?.reference||'—')+'</td></tr>'));wide=true;break}
 case 'customer-ledger':{const l=state.ledger;if(!l)return;title=l.customer.name+' — qarz daftari';
   body='<p>Qolgan qarz: <b>'+som(l.balance)+'</b></p>'+
   table(['SANA','AMALIYOT','SUMMA','KEYINGI QARZ'],l.entries.map(e=>
   '<tr><td>'+dt(e.created_at)+'</td><td>'+esc(e.kind==='debt'?'Qarzga olindi':e.kind==='payment'?'To‘lov qilindi':'Qaytarish')+(e.items?.length?'<small>'+e.items.map(i=>esc(i.name)+' × '+fmt(i.qty)+' = '+som(i.qty*i.price)).join(', ')+'</small>':'')+(e.kind==='payment'?'<small>'+esc(paymentText(e))+'</small>':e.kind==='debt'?'<small>Naqd: '+som(e.cash_paid)+' · Karta: '+som(e.card_paid)+' · Qarz: '+som(e.amount)+'</small>':'')+'</td><td>'+som(e.amount)+'</td><td>'+som(e.balance_after)+'</td></tr>'));
   wide=true;break}
 case 'new-customer':title='Yangi mijoz yoki do‘kon';body=modalForm(`${selField('customer_type','Mijoz turi',[['person','Jismoniy shaxs'],['shop','Do‘kon']],'person')}${formField('name','Ism-familiya','text','',{required:true})}${formField('phone','Telefon raqami','tel','','')}${formField('address','Manzil','text','','')}`,'Mijoz qo‘shish');break;
 case 'new-payment':{
   title='Qarz to‘lovini qabul qilish';const bal=d.balances.filter(x=>x.balance>0.001),selected=record||bal[0]?.id;
   body=modalForm(`${selField('customer_id','Qarzdor mijoz',bal.map(b=>[b.id,b.name+' — '+som(b.balance)]),selected)}${paymentFields()}<div class="hint">Qarz qoldig‘idan katta to‘lov kiritilmaydi. To‘lov nasiya balansidan ayriladi.</div>`,'To‘lovni qabul qilish');break}
 case 'new-movement':title='Omborga kirim / chiqim';body=modalForm(`${selField('product_id','Mahsulotni tanlang',d.products.map(p=>[p.id,p.name+' (qoldiq: '+fmt(p.stock)+' '+p.unit+')']),d.products[0]?.id)}${formField('delta','Miqdor (+ kirim, − chiqim)','number',1,{step:'any',required:true})}${selField('reason','Operatsiya sababi',[['kirim','Ta’minotchidan kirim'],['inventar','Inventarizatsiya'],['yoqotish','Yo‘qotish / Brak'],['tuzatish','Qo‘lda tuzatish']],'kirim')}${formField('note','Izoh','text','','')}`,'Omborni yangilash');break;
 case 'new-expense':title='Yangi xarajat';body=modalForm(`${formField('category','Kategoriya','text','Transport',{required:true})}${formField('amount','Summa','number',0,{min:1,step:'any',required:true})}${formField('note','Izoh','text','','')}`,'Xarajat qo‘shish');break;
 case 'new-user':title='Yangi xodim';wide=true;body=modalForm(`
<div class="grid-half">
${formField('full_name','Ism-familiya','text','',{required:true})}
${formField('username','Login (lotincha)','text','',{required:true})}
${selField('role','Lavozim / ruxsat',[['seller','Sotuvchi'],['warehouse','Omborchi'],['manager','Menejer']],'seller')}
${formField('password','Parol (kamida 10 belgi)','password','',{required:true})}
${formField('phone','Telefon raqami','tel','')}
${formField('address','Manzil','text','')}
${formField('duties','Bajaradigan ishi','text','')}
${formField('salary_monthly','Oylik (so‘m)','number',0,{min:0,required:true})}
${formField('start_time','Ish boshlanishi','time','08:00',{required:true})}
${formField('end_time','Ish tugashi','time','19:00',{required:true})}
${formField('late_rate_per_hour','1 soat kechikish hisobiy summasi (so‘m)','number',10000,{min:0,required:true})}
</div>
<div class="form-group"><label>Haftalik ish kunlari</label><div class="workforce-days">
${[['1','Du'],['2','Se'],['3','Ch'],['4','Pa'],['5','Ju'],['6','Sh'],['7','Ya']].map(([day,label])=>'<label><input type="checkbox" name="workday" value="'+day+'" '+(+day<=6?'checked':'')+'> '+label+'</label>').join('')}
</div></div>
<div class="notice-strip">Davomatni faqat boshliq belgilaydi. Jarima oylikdan avtomatik ushlanmaydi.</div>`,'Xodim yaratish');break;
 case 'new-store':title='Platformaga yangi do‘kon';body=modalForm(`${formField('name','Do‘kon nomi','text','',{required:true})}${storeTypeField()}${formField('owner_name','Egasi','text','',{required:true})}${formField('username','Egasi uchun login','text','',{required:true})}${formField('password','Parol (kamida 10 belgi)','password','',{required:true})}${selField('plan','Tarif',[['Start','Start'],['Business','Business'],['Premium','Premium']],'Business')}`,'Do‘kon yaratish');break;
 case 'store-modules':{
   const shop=d.platform?.find(x=>x.id===record);if(!shop)return;
   title='Modullar — '+shop.name;
   body=modalForm(`<p class="subtitle" style="margin-bottom:20px">Oldindan ishlab chiqilib, serverga joylangan modullarni shu do‘konda yoqish yoki o‘chirish mumkin. Yangi modul kodini bu yerda avtomatik yaratib bo‘lmaydi.</p>${[['debts','Nasiya daftari','POS va qarzlar'],['returns','Qaytarishlar','Omborga qaytish'],['analytics','Biznes analitika','Savdo hisobotlari'],['delivery','Yetkazish','Buyurtma yetkazish'],['finance','Moliya','Ta’minotchi qarzlari'],['crm','CRM','Mijoz limitlari'],['branches','Filiallar','Ombor transferlari'],['telegram','Telegram','Hisobot yuborish'],['insights','Aqlli tahlil','Mahalliy tavsiyalar']].map(([key,title,desc])=>`<label class="feature-toggle"><span><b>${title}</b><small>${desc}</small></span><input type="checkbox" name="${key}" ${shop.features?.[key]!==false?'checked':''}/></label>`).join('')+sectorAdminToggles(shop)}`,'Modullarni saqlash');break}
 case 'open-shift':title='Kassa smenasini ochish';body=modalForm(`${formField('opening_cash','Boshlang‘ich kassa puli','number',0,{min:0,step:'any',required:true})}<div class="hint">Smena davomida naqd savdolar va naqd qarz to‘lovlari kassa hisobiga qo‘shiladi.</div>`,'Smenani ochish');break;
 case 'close-shift':{const sh=ownShift();title='Kassa smenasini yopish';body=modalForm(`<div class="notice-strip mb">Kutilayotgan naqd summa: <b>${som(sh?.expected_live||0)}</b></div>${formField('counted_cash','Kassada sanalgan naqd pul','number',sh?.expected_live||0,{min:0,step:'any',required:true})}${formField('note','Izoh','text','','')}`,'Smenani yopish');break}
 case 'return-sale':{
   const sale=d.sales.find(z=>z.id===record);if(!sale)return;
   title='Savdodan mahsulot qaytarish';
   const rows=(sale.lines||[]).map(l=>{const returned=(d.returns||[]).flatMap(r=>r.items||[]).filter(i=>i.sale_item_id===l.id).reduce((n,i)=>n+i.qty,0);const remaining=Math.max(0,l.qty-returned);return `<div class="return-line"><div><b>${esc(l.name)}</b><small>Sotilgan ${fmt(l.qty)} ${esc(l.unit)} · Qaytarish mumkin ${fmt(remaining)}</small></div><label>Qaytariladigan miqdor<input type="number" class="input" name="qty_${esc(l.id)}" min="0" max="${remaining}" step="any" value="0" /></label></div>`}).join('');
   body=modalForm(`<div class="notice-strip mb">Savdo: ${som(sale.subtotal)} · ${dt(sale.created_at)}</div>${rows}${selField('refund_method','Qaytim usuli',[['cash','Naqd'],['card','Karta']],'cash')}<div class="hint">Qarzdorlik bo‘lsa, dastur mavjud qarzning mumkin bo‘lgan qismini kamaytiradi; ortiqcha summa tanlangan usulda qaytariladi. Faqat admin yoki menejer.</div>`,'Qaytarishni tasdiqlash');wide=true;break}
 case 'change-password':title='Parolni o‘zgartirish';body=modalForm(`${formField('old_password','Eski parol','password','',{required:true})}${formField('new_password','Yangi parol (kamida 10 belgi)','password','',{required:true})}`,'Parolni yangilash');break;
 case 'printer-setup':
   title='XP-58TS printerni ulash';body=`<div class="panelpad"><p><b>1.</b> XP-58TS’ni USB orqali shu Windows kompyuteriga ulang va drayverni o‘rnating.</p><p><b>2.</b> Windows → Sozlamalar → Bluetooth va qurilmalar → Printerlar va skanerlar bo‘limida <b>XP-58TS</b> borligini tekshiring.</p><p><b>3.</b> Uni standart printer sifatida tanlang. Qog‘ozni <b>58 mm</b>, masshtabni <b>100%</b>, chetlarni <b>0</b> qilib sozlang.</p><p><b>4.</b> Quyidagi sinov tugmasini bosing va Chrome chop etish oynasida <b>XP-58TS</b> ni tanlab chekni chop eting.</p><div class="notice-strip">${ico('alert',16)} Brauzer USB printerni avtomatik bog‘lamaydi va muvaffaqiyatli bosilganini aniqlay olmaydi. Chop etish dialogisiz ishlash uchun alohida mahalliy printer xizmati yoki kassaga maxsus Chrome rejimi kerak.</div><div class="modal-foot"><button class="btn secondary" data-a="close-modal">Yopish</button><button class="btn" data-a="printer-setup-test">${ico('receipt',16)} Sinov chekini chiqarish</button></div></div>`;break;
 case 'receipt':{
   const sale=record;title=sale.kind==='debt-payment'?'Qarz to‘lovi qabul qilindi':'Savdo yakunlandi';body=`<div style="text-align:center;padding:15px 0 25px"><div class="brand-mark" style="margin:auto">${ico('check',27)}</div><h2 style="margin:12px 0 6px">${sale.kind==='debt-payment'?'Qarz to‘lovi saqlandi':sale.offline?'Offline savdo saqlandi':'Savdo muvaffaqiyatli!'}</h2><p class="subtitle">${sale.kind==='debt-payment'?'To‘lov qabul qilindi. Qarz qoldig‘i yangilandi.':sale.offline?'Internet qaytganda serverga yuboriladi':'Ma’lumotlar va ombor qoldig‘i yangilandi'}</p><h1 style="font-size:32px">${som(sale.total)}</h1>${sale.kind==='debt-payment'?badge('Qarzdan to‘landi','success'):sale.debt>0?badge('Nasiya: '+som(sale.debt),'warning'):badge('To‘langan')}${sale.statement?`<div style="margin-top:12px;text-align:left;border-top:1px dashed var(--stroke);padding-top:12px"><p>Jami olingan qarz: <b>${som(sale.statement.total_debt)}</b></p><p>Jami to‘langan: <b>${som(sale.statement.total_paid)}</b></p><p>Qarz qaytarish/chegirma: <b>${som(sale.statement.returns_reduction)}</b></p><p>Qolgan qarz: <b>${som(sale.statement.remaining)}</b></p></div>`:''}</div><div class="modal-foot"><button class="btn secondary" data-a="close-modal">Yopish</button><button class="btn" data-a="print-receipt">${ico('receipt',17)} Chekni chiqarish</button></div>`;break}
 default:return;
 }
 $('#modal-root').innerHTML=modalShell(title,body,wide);
 if(state.modal==='new-store')refreshStoreUnitPreview();
 if(['new-product','edit-product'].includes(state.modal)){const field=$('#mz-product-code'),preview=$('#mz-code-preview');if(field&&preview)preview.innerHTML=mzBarcodeFormPreview(field.value)}
}
async function onModalSubmit(form){const x=Object.fromEntries(new FormData(form).entries());try{
  if(v5ModalTypes.includes(state.modal)){await submitV5Modal(x);closeModal();return}
  switch(state.modal){
    case 'new-category':await request('/v8/categories',{method:'POST',body:{name:x.name}});await refreshCategories();render();toast('Kategoriya qo‘shildi');break;
    case 'edit-category':await request('/v8/categories/'+encodeURIComponent(state.modalData.id),{method:'PUT',body:{name:x.name}});await refreshCategories();await load();toast('Kategoriya yangilandi');break;
    case 'edit-customer':await request('/v8/customers/'+encodeURIComponent(state.modalData),{method:'PUT',body:x});await load();toast('Mijoz yangilandi');break;
    case 'edit-company':await request('/v8/companies/'+encodeURIComponent(state.modalData),{method:'PUT',body:x});await refreshCompanies();render();toast('Korxona yangilandi');break;
    case 'supplier-return':await request('/v8/company-purchases/'+encodeURIComponent(state.modalData)+'/return',{method:'POST',body:{qty:num(x.qty)}});await refreshCompanies();await load();toast('Mahsulot qaytarildi, qarz va qoldiq yangilandi');break;
    case 'new-company':await request('/v6/companies',{method:'POST',body:x});await refreshCompanies();render();toast('Korxona qo‘shildi');break;
    case 'new-company-purchase':{
      const split=paymentPayload(x);
      const payload={company_id:x.company_id,reference:x.reference||'',due_on:x.due_on||null,
        ...split,paid:split.amount,lines:[...document.querySelectorAll('[data-purchase-line]')].map(row=>({product_id:row.querySelector('[name=product_id]').value,qty:num(row.querySelector('[name=qty]').value),unit_cost:num(row.querySelector('[name=unit_cost]').value)}))};
      await request('/v6/purchases',{method:'POST',body:payload});
      await refreshCompanies();await load();toast('Mahsulot kirim qilindi va qarz hisoblandi');break}
    case 'pay-company':await request('/v6/companies/'+state.modalData+'/pay',{method:'POST',body:paymentPayload(x)});await refreshCompanies();await load();toast('Qarz to‘lovi saqlandi');break;
    case 'new-product':case 'edit-product':{
      x.sku=String(x.sku||'').trim();if(!x.sku||x.sku.length>40)throw Error('Mahsulot kodi 1–40 belgi bo‘lishi kerak');x.price=0;for(const key of ['price','cost','stock','min_stock'])x[key]=num(x[key]);
      const updating=state.modal==='edit-product';await mutate(updating?'/products/'+state.modalData:'/products',x,{method:updating?'PUT':'POST'});toast(updating?'Mahsulot yangilandi':'Mahsulot qo‘shildi');break}
    case 'new-customer':{
      x.id=id();await mutate('/customers',x,{offlineType:'customer'});toast('Mijoz saqlandi');break}
    case 'new-payment':{
      Object.assign(x,paymentPayload(x));if(x.amount<=0)throw new Error('Musbat summa kiriting');
      const bal=state.data.balances.find(b=>b.id===x.customer_id);if(!bal||x.amount>bal.balance+0.01)throw new Error('Mijoz qarzi yetarli emas');
      x.client_id=id();const storeName=state.data.store?.name||'MEZON';
      const customer=state.data.customers.find(c=>c.id===x.customer_id);
      const previousBalance=Number(bal.balance)||0;
      const response=await mutate('/debts/pay',x,{offlineType:'payment'});
      if(response.offline){
        toast('To‘lov offline navbatga yozildi. Tasdiqlangan chek sinxronlangandan keyin chiqariladi.');
        break;
      }
      let statement=null;
      try{statement=await request('/debts/receipt-summary/'+encodeURIComponent(x.customer_id))}
      catch(err){console.warn('Qarz to‘lovidan keyingi balans olinmadi',err)}
      state.lastReceipt={kind:'debt-payment',id:response.result?.id||x.client_id,
        storeName,at:new Date().toISOString(),customerId:x.customer_id,
        customerName:customer?.name||'',total:x.amount,cash:x.cash_paid,
        card:x.card_paid,debt:0,paymentMethod:x.method,
        previousBalance,statement,offline:false};
      openModal('receipt',state.lastReceipt);toast('Qarz to‘lovi saqlandi');break}
    case 'new-movement':x.delta=Number(x.delta);await mutate('/inventory/adjust',x);toast('Ombor yangilandi');break;
    case 'new-expense':x.amount=num(x.amount);await mutate('/expenses',x);toast('Xarajat qo‘shildi');break;
    case 'new-user':x.days=Array.from(document.querySelectorAll('#modal-form input[name=workday]:checked')).map(v=>Number(v.value));x.salary_monthly=Number(x.salary_monthly||0);x.late_rate_per_hour=Number(x.late_rate_per_hour||10000);await mutate('/users',x);await workforceLoad();toast('Xodim qo‘shildi');break;
    case 'new-store':if(!DONCHI_STORE_PROFILES[x.store_type])throw new Error('Do‘kon turini tanlang');await mutate('/stores',x);toast('Yangi do‘kon yaratildi');break;
    case 'store-modules':{
       const modules=Object.fromEntries(['debts','returns','analytics','delivery','finance','crm','branches','telegram','insights'].map(module=>[module,!!x[module]]));
       await request('/stores/'+state.modalData+'/modules',{method:'PUT',body:{modules}});
       await sectorSaveAdmin(state.modalData,x);
       await load();toast('Barcha modul ruxsatlari birgalikda saqlandi');break}

    case 'open-shift':await mutate('/shifts/open',{opening_cash:num(x.opening_cash)});toast('Kassa smenasi ochildi');break;
    case 'close-shift':{const r=await mutate('/shifts/close',{counted_cash:num(x.counted_cash),note:x.note||''});toast('Smena yopildi. Farq: '+som(r.result.variance));break}
    case 'return-sale':{
      const sale=state.data.sales.find(z=>z.id===state.modalData);
      const lines=(sale?.lines||[]).map(l=>({sale_item_id:l.id,qty:Number(x['qty_'+l.id]||0)})).filter(l=>l.qty>0);
      if(!lines.length)throw new Error('Qaytariladigan miqdorni kiriting');
      const r=await mutate('/sales/'+state.modalData+'/return',{client_id:id(),items:lines,refund_method:x.refund_method||'cash'});
      toast('Qaytarish amalga oshdi: '+som(r.result.total));break}

    case 'change-password':await mutate('/account/password',x);logout('Parol o‘zgardi. Xavfsizlik uchun qayta kiring.');break;
  }
  if(state.modal!=='receipt')closeModal();
 }catch(e){toast(e.message||'Xatolik',true)}
}
async function makeSale(){if(!ownShift())return toast('Avval kassa smenasini oching',true);const cart=Object.entries(state.cart).filter(([p,q])=>q>0);if(!cart.length)return toast('Savatcha bo‘sh',true);
  const total=cart.reduce((s,[pid,qty])=>s+num(state.cartPrices[pid])*qty,0);
  if(cart.some(([pid])=>!Number.isFinite(Number(state.cartPrices[pid]))||num(state.cartPrices[pid])<=0))return toast('Har bir mahsulot uchun POS sotuv narxini kiriting',true);
  let cash=state.payMode==='cash'?total:0,card=state.payMode==='card'?total:0;
  if(state.payMode==='mixed'){cash=num($('#cash-paid')?.value);card=num($('#card-paid')?.value)}
  if(cash<0||card<0||cash+card>total+.01)return toast('To‘lov summasi noto‘g‘ri',true);
  const debt=Math.max(0,total-cash-card);if(debt>.01&&state.data.features?.debts===false)return toast('Nasiya moduli ushbu do‘konda o‘chirilgan',true);if(debt>.01&&!state.posCustomer)return toast('Nasiya uchun mijozni tanlang',true);
  const saleItems=cart.map(([product_id,qty])=>{
    const item=state.data.products.find(p=>p.id===product_id);
    return {product_id,qty,unit_price:num(state.cartPrices[product_id]),name:item.name};
  });
  const payload={client_id:id(),lines:saleItems.map(({product_id,qty,unit_price})=>({product_id,qty,unit_price})),cash_paid:cash,card_paid:card,customer_id:state.posCustomer||null};
  try{const r=await mutate('/sales',payload,{offlineType:'sale'});const customer=state.data.customers.find(c=>c.id===payload.customer_id);const currentDebt=state.data.balances?.find(b=>b.id===payload.customer_id)?.balance;
    let statement=null;
    if(payload.customer_id&&!r.offline){
      try{statement=await request('/debts/receipt-summary/'+encodeURIComponent(payload.customer_id))}
      catch(err){console.warn('Qarz savdosi uchun balans olinmadi',err)}
    }
    state.lastReceipt={id:r.result?.id||payload.client_id,total,debt,payload,items:saleItems,offline:r.offline,at:new Date().toISOString(),storeName:state.data.store.name,customerName:customer?.name||'',customerId:payload.customer_id,cash,card,currentDebt:debt>0&&Number.isFinite(Number(currentDebt))?Number(currentDebt):null,statement};state.cart={};state.cartPrices={};feedManualPrices.clear();state.payMode='cash';state.posCustomer='';openModal('receipt',state.lastReceipt)}catch(e){toast(e.message||'Savdo amalga oshmadi',true)}
}
function historyReceipt(s){
 const balance=state.data?.balances?.find(b=>b.id===s.customer_id)?.balance;
 return {id:s.id,storeName:state.data?.store?.name||'MEZON',at:s.created_at,customerId:s.customer_id,customerName:s.customer_name||'',items:(s.lines||[]).map(l=>({product_id:l.product_id,name:l.name,qty:l.qty,unit_price:l.price})),total:Number(s.subtotal)||0,cash:Number(s.cash_paid)||0,card:Number(s.card_paid)||0,debt:Number(s.debt)||0,currentDebt:Number.isFinite(Number(balance))&&balance!=null?Number(balance):null};
}
function printReceipt(receipt=state.lastReceipt,{test=false}={}){
 if(!receipt)return toast('Chop etiladigan chek topilmadi',true);
 const printer=receiptPrinterSettings(),paper=printer.paper==='80'?80:58;
 const lines=receipt.items||receipt.payload?.lines||[];
 const items=lines.map(i=>{const p=state.data?.products?.find(x=>x.id===i.product_id),price=Number(i.unit_price??p?.price??0),qty=Number(i.qty||0);return `<div class="item"><div class="item-name">${esc(i.name||p?.name||'Mahsulot')}</div><div class="item-numbers"><span>${esc(fmt(qty))} × ${esc(som(price))}</span><b>${esc(som(qty*price))}</b></div></div>`}).join('');
 const isDebt=Number(receipt.debt)>0.009;
 const isDebtPayment=receipt.kind==='debt-payment';
 const isStatement=receipt.kind==='debt-statement';
 const st=receipt.statement;
 const html=`<!doctype html><html lang="uz"><head><meta charset="utf-8"><title>Chek — ${esc(receipt.storeName||'MEZON')}</title><style>
 /* The exact roll height is injected after content measurement. */
 *{box-sizing:border-box}html,body{margin:0;padding:0;width:${paper}mm;min-height:0;height:auto;overflow:visible;background:#fff;color:#000}
 body{font-family:Arial,'DejaVu Sans',sans-serif;font-size:${paper===58?'10':'12'}px;line-height:1.34;-webkit-print-color-adjust:exact;print-color-adjust:exact}
 .receipt{width:${paper}mm;padding:2mm 2.5mm 1mm;margin:0;overflow-wrap:anywhere}
 .shop{text-align:center;font-size:${paper===58?'16':'20'}px;font-weight:900;line-height:1.13;margin:0 0 2mm}
 .center{text-align:center}.muted{font-size:10px}.separator{border:0;border-top:1px dashed #000;margin:2mm 0}
 .status{border:1.5px solid #000;font-weight:900;font-size:13px;text-align:center;padding:1.5mm;margin:2mm 0}
 .item{padding:1mm 0;break-inside:avoid;page-break-inside:avoid}.item-name{font-weight:700;overflow-wrap:anywhere}
 .item-numbers,.detail{display:flex;justify-content:space-between;align-items:baseline;gap:2mm;margin:1mm 0}
 .item-numbers b,.detail b{white-space:nowrap;text-align:right}.total{font-weight:900;font-size:14px}
 .footer{text-align:center;margin:2mm 0 0;padding:0;font-weight:700;overflow-wrap:anywhere}
 @media print{html,body{margin:0!important;padding:0!important}.receipt{break-after:avoid;page-break-after:avoid}}
 </style></head><body><main class="receipt"><h1 class="shop">${esc(receipt.storeName||state.data?.store?.name||'MEZON')}</h1><div class="center muted">${esc(dt(receipt.at||new Date().toISOString()))}</div><div class="center muted">Chek: ${esc(receipt.id||'—')}</div>${test?'<div class="status">SINOV CHEKI</div>':`<div class="status">${isStatement?'QARZDORLIK HOLATI':isDebtPayment?'QARZ TO‘LOVI':isDebt?'QARZ / NASIYA':'TO‘LANGAN'}</div>`}${receipt.customerName?`<div>Mijoz: <b>${esc(receipt.customerName)}</b></div>`:''}<hr class="separator">${items}${items?'<hr class="separator">':''}${isStatement?'':`<div class="detail total"><span>${isDebtPayment?'SHU SAFARGI TO‘LOV':'SAVDO JAMI'}</span><b>${esc(som(receipt.total||0))}</b></div><div class="detail"><span>Naqd</span><b>${esc(som(receipt.cash||0))}</b></div><div class="detail"><span>Karta</span><b>${esc(som(receipt.card||0))}</b></div><div class="detail"><span>Nasiya</span><b>${esc(som(receipt.debt||0))}</b></div>`}${st?`<hr class="separator"><div class="detail"><span>JAMI OLINGAN QARZ</span><b>${esc(som(st.total_debt))}</b></div><div class="detail"><span>JAMI TO‘LOVLAR</span><b>${esc(som(st.total_paid))}</b></div><div class="detail"><span>QAYTARISH CHEGIRMASI</span><b>${esc(som(st.returns_reduction))}</b></div><div class="detail total"><span>QOLGAN QARZ</span><b>${esc(som(st.remaining))}</b></div><div class="muted">Qoldiq chek chiqarilgan paytda joriy hisob bo‘yicha.</div>`:(isDebt||isDebtPayment)&&receipt.currentDebt!=null?`<hr class="separator"><div class="detail total"><span>Joriy qarz (taxminiy)</span><b>${esc(som(receipt.currentDebt))}</b></div>`:''}${receipt.offline?'<div class="muted">OFFLINE — TAXMINIY. Server tasdiqlagach yakuniy qarz hisoblanadi</div>':''}<hr class="separator"><p class="footer">${esc(printer.footer)}</p></main></body></html>`;
 // A hidden iframe keeps the operator in POS; Chrome/Windows still controls the printer dialog.
 document.querySelector('#donchi-receipt-frame')?.remove();
 const frame=document.createElement('iframe');frame.id='donchi-receipt-frame';frame.setAttribute('aria-hidden','true');frame.style.cssText='position:fixed;left:-10000px;top:0;width:1px;height:1px;border:0;opacity:0';document.body.appendChild(frame);
 const doc=frame.contentDocument;doc.open();doc.write(html);doc.close();
 // 'size: 58mm auto' is invalid CSS and silently falls back to a full-length page.
 // Measure the rendered receipt and set an explicit roll page height before printing.
 const contentHeightPx=doc.querySelector('.receipt').getBoundingClientRect().height;
 const contentHeightMm=Math.max(35,Math.ceil(contentHeightPx*25.4/96)+3);
 const pageRule=doc.createElement('style');
 pageRule.textContent=`@page { size: ${paper}mm ${contentHeightMm}mm; margin: 0; }`;
 doc.head.appendChild(pageRule);
 if(!test){closeModal();if(state.view!=='sales-history')state.view='pos';render()}
 const clean=()=>{if(frame.isConnected)frame.remove()};
 frame.contentWindow.addEventListener('afterprint',()=>setTimeout(clean,1000),{once:true});
 setTimeout(clean,120000);
 try{frame.contentWindow.focus();frame.contentWindow.print()}catch(e){clean();toast('Chek chop etilmadi: '+e.message,true)}
}
function csvExport(){const rows=[['ID','Sana','Mijoz','Jami','Naqd','Karta','Nasiya'],...(state.data.sales||[]).map(x=>[x.id,x.created_at,x.customer_name||'',x.subtotal,x.cash_paid,x.card_paid,x.debt])];const csv='\uFEFF'+rows.map(r=>r.map(x=>'"'+String(x??'').replace(/"/g,'""')+'"').join(',')).join('\r\n');const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([csv],{type:'text/csv;charset=utf-8'}));a.download='MEZON-savdolar-'+new Date().toISOString().slice(0,10)+'.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)}
async function logoChange(file){if(!file)return;if(file.size>8e6){toast('Logo hajmi juda katta',true);return}if(!['image/png','image/jpeg','image/webp'].includes(file.type)){toast('Faqat PNG/JPG/WEBP',true);return}
 const url=URL.createObjectURL(file);const img=new Image();img.onload=()=>{const c=document.createElement('canvas');const ratio=Math.min(1,240/Math.max(img.width,img.height));c.width=Math.max(1,Math.round(img.width*ratio));c.height=Math.max(1,Math.round(img.height*ratio));c.getContext('2d').drawImage(img,0,0,c.width,c.height);state.logoDraft=c.toDataURL('image/webp',.7);$('#logo-preview').src=state.logoDraft;URL.revokeObjectURL(url)};img.onerror=()=>{URL.revokeObjectURL(url);toast('Rasm ochilmadi',true)};img.src=url}
async function settingsSave(form){const v=Object.fromEntries(new FormData(form).entries());v.logo=state.logoDraft||state.data.store.logo||'';try{await mutate('/settings',v,{method:'PUT'});state.logoDraft='';toast('Sozlamalar saqlandi')}catch(e){toast(e.message||'Xatolik',true)}}

async function doAction(el){const a=el.dataset.a,mid=el.dataset.id;
 try{
  if(await controlAction(a,mid))return;
  if(await m9Action(el,a,mid))return;
  if(await v5Action(el,a,mid))return;
   if(await feedAction(el,a,mid))return;
   if(await mezon4Action(el,a,mid))return;
   if(await workforceAction(el,a))return;
   if(typeof proAction==='function'&&await proAction(el,a,mid))return;
   if(typeof ui10Action==='function'&&await ui10Action(el,a,mid))return;
   if(await sectorAction(el,a))return;
   if(await kilyonkaAction(el,a))return;
   if(await mezon5Action(el,a))return;
   if(await sa6Action(el,a))return;
  if(a==='ui8-admin-stores'){state.view='platform';SA6.tab='stores';state.mobileNav=false;await sa6Load();render();return}
   if(a==='ui8-search'){UI8.open('search');return}
   if(a==='ui8-widgets'){UI8.open('widgets');return}
   if(a==='ui8-timeline'){UI8.open('timeline');return}
   if(a==='ui8-alerts'){UI8.open('alerts');return}
   if(a==='mobile-toggle'||a==='mobile-close'){state.mobileNav=a==='mobile-toggle'?!state.mobileNav:false;render();return}
  if(a.startsWith('pa-')){await window.platformSettingsAction(el);return}
  if(a.startsWith('br-')){await window.botRequestsAction(el);return}
  if(a==='nav'){state.view=el.dataset.v;state.query='';state.mobileNav=false;if(state.view==='companies')await refreshCompanies();
     if(state.view==='mezon4')await loadMezon4();
     if(state.view==='team')await workforceLoad();
     if(typeof PRO!=='undefined'&&PRO.views.includes(state.view))await proLoad(state.view);
     if(state.view==='sector')await refreshSector();
     if(state.view==='platform')await sa6Load();
      if(state.view==='sa-alerts')await sa6RefreshNotifications();
     if(isKilyonka()&&(state.view==='dashboard'||state.view==='sector'))await refreshKilyonka();
     if(state.view==='feed-panel'||(state.view==='pos'&&state.data?.store_type==='feed'))await loadFeedCatalog();
    if(state.view==='categories')await refreshCategories();
    if(state.view==='notifications')await refreshNotifications();
    if(['security','settings'].includes(state.view))await controlLoad(state.view);
    if(state.view==='sales-history')await refreshSalesHistory(true);
    render();if(state.view==='platform-settings')await window.platformSettingsLoad();if(state.view==='bot-requests')await window.botRequestsLoad();window.scrollTo({top:0,behavior:'smooth'});return}
  if(a==='theme'){const current=document.documentElement.dataset.theme==='dark'?'dark':'light';const next=current==='dark'?'light':'dark';state.theme=next;localStorage.setItem('donchi-clean-theme',next);if(UI8.allowed()){UI8.save({theme:next});UI8.applyTheme()}else document.documentElement.dataset.theme=next;render();toast(next==='dark'?'Tungi rejim yoqildi':'Kunduzgi rejim yoqildi');return}
  if(a==='logout'){await signOut();return}
  if(a==='close-modal'||a==='modal-overlay'){closeModal();return}
  if(a==='sync-now'){if(!navigator.onLine)return toast('Internet ulanishi yo‘q',true);await syncQueue();return}
  if(a==='load'){await load();return}
  if(a==='go-pos'){state.view='pos';render();return}
  if(a==='go-debts'){state.view='debts';render();return}
  if(a==='go-categories'){state.view='categories';await refreshCategories();render();return}
  if(a==='switch-store')return;
  if(a==='toggle-store'){const next=el.dataset.status==='active'?'paused':'active';if(!confirm('Do‘kon holatini o‘zgartirasizmi?'))return;await mutate('/stores/'+mid+'/status',{status:next});toast('Do‘kon holati o‘zgardi');return}
  if(a==='close-shift'&&visibleOutbox().length)return toast('Smenani yopishdan avval offline navbatni sinxronlang',true);
  if(['new-category','new-product','new-customer','new-payment','new-movement','new-expense','new-user','new-store','change-password','open-shift','close-shift','new-company','new-company-purchase','pay-company'].includes(a)){openModal(a);return}
  if(a==='store-modules'){openModal('store-modules',mid);return}
  if(a==='return-sale'){openModal('return-sale',mid);return}
  if(a==='mz-code-generate'){const field=$('#mz-product-code');if(!field)return;if(state.modal==='edit-product'&&!confirm('Mavjud kod almashtiriladi. Eski etiketkalar endi ushbu mahsulotni topmaydi. Davom etasizmi?'))return;field.value=mzNewProductCode();$('#mz-code-preview').innerHTML=mzBarcodeFormPreview(field.value);return}
  if(a==='mz-label'){if(!can('owner','manager','warehouse'))return;openModal('mz-label',mid);return}
  if(a==='mz-label-print'){if(!can('owner','manager','warehouse'))return;const p=state.data.products.find(x=>x.id===mid);if(p)mzLabelPrint(p);return}
  
  if(a==='edit-product'){openModal(a,mid);return}
  if(a==='category-edit'){openModal('edit-category',{id:mid,name:el.dataset.name});return}
  if(a==='category-register'){await request('/v8/categories',{method:'POST',body:{name:el.dataset.name}});await refreshCategories();render();toast('Kategoriya ro‘yxatga qo‘shildi');return}
  if(a==='category-delete'){if(!confirm('Kategoriyani arxivlaysizmi?'))return;await request('/v8/categories/'+encodeURIComponent(mid),{method:'DELETE'});await refreshCategories();render();toast('Kategoriya arxivlandi');return}
  if(a==='customer-edit'){openModal('edit-customer',mid);return}
  if(a==='customer-delete'){if(!confirm('Mijozni arxivlaysizmi? Tarix saqlanadi.'))return;await request('/v8/customers/'+encodeURIComponent(mid),{method:'DELETE'});await load();toast('Mijoz arxivlandi');return}
  if(a==='company-edit'){openModal('edit-company',mid);return}
  if(a==='company-delete'){if(!confirm('Korxonani arxivlaysizmi? Xarid tarixi saqlanadi.'))return;await request('/v8/companies/'+encodeURIComponent(mid),{method:'DELETE'});await refreshCompanies();render();toast('Korxona arxivlandi');return}
  if(a==='supplier-return'){openModal('supplier-return',mid);return}
  if(a==='pay-client'){openModal('new-payment',mid);return}
  if(a==='company-pay'){openModal('pay-company',mid);return}
  if(a==='company-transfers'){if(!can('owner','manager'))return;openModal('company-transfers',mid);return}
  if(a==='company-detail'){openModal('company-detail',mid);return}
  if(a==='notification-read'){await request('/v7/notifications/'+encodeURIComponent(mid)+'/read',{method:'POST',body:{}});await refreshNotifications();render();return}
  if(a==='notifications-refresh'){await refreshNotifications();render();return}
  if(a==='sales-history-refresh'){await refreshSalesHistory(true);render();return}
  if(a==='sales-history-more'){await refreshSalesHistory();render();return}
  if(a==='sales-history-print'){
    const sale=state.salesHistory.find(s=>s.id===mid);if(!sale)return toast('Savdo topilmadi',true);
    const receipt=historyReceipt(sale);
    if(sale.debt>0&&sale.customer_id&&state.online){
      try{receipt.statement=await request('/debts/receipt-summary/'+encodeURIComponent(sale.customer_id))}
      catch(e){console.warn('Joriy qarz olinmadi',e);receipt.currentDebt=null}
    }
    printReceipt(receipt);return;
  }
  if(a==='debt-statement-print'){
    if(!state.online)return toast('Aniq qarz holatini chiqarish uchun internet kerak',true);
    const st=await request('/debts/receipt-summary/'+encodeURIComponent(mid));
    printReceipt({kind:'debt-statement',id:'BAL-'+String(st.customer_id).slice(0,8),
      storeName:state.data?.store?.name||'MEZON',customerName:st.customer_name,
      at:new Date().toISOString(),total:0,cash:0,card:0,debt:0,statement:st});return;
  }
  if(a==='debt-payment-print'){
    if(!state.online)return toast('Qarz qoldig‘ini tekshirish uchun internet kerak',true);
    const result=await request('/debts/payments/'+encodeURIComponent(mid)+'/receipt');
    const payment=result.payment,statement=result.summary;
    printReceipt({kind:'debt-payment',id:payment.id,storeName:result.store_name,
       at:payment.created_at,customerName:statement.customer_name,customerId:statement.customer_id,
       total:payment.amount,cash:paymentParts(payment).cash,
       card:paymentParts(payment).card,debt:0,statement});return;
  }
  if(a==='customer-ledger'){await showCustomerLedger(mid);return}
  if(a==='company-refresh'){await refreshCompanies();render();return}
  if(a==='purchase-line-add'){document.querySelector('#purchase-lines')?.insertAdjacentHTML('beforeend',purchaseLineHtml());return}
  if(a==='purchase-line-remove'){const line=el.closest('[data-purchase-line]');if(document.querySelectorAll('[data-purchase-line]').length>1)line?.remove();else toast('Kamida bitta mahsulot kerak',true);return}
  if(a==='go-companies'){state.view='companies';await refreshCompanies();render();return}
  if(a==='user-status'){const active=el.dataset.status!=='1';if(!confirm('Xodim holatini o‘zgartirasizmi?'))return;await mutate('/users/'+mid+'/status',{active});toast('Xodim holati yangilandi');return}
  if(a==='delete-product'){if(!confirm('Mahsulotni o‘chirasizmi? Savdo tarixi saqlanadi.'))return;await mutate('/products/'+mid,undefined,{method:'DELETE'});toast('Mahsulot o‘chirildi');return}
  if(a==='cart-add'){const p=state.data.products.find(x=>x.id===mid);if(!p||num(state.cart[mid])+1>(state.data.branch_stock?.[mid]??p.stock))return toast('Mahsulot qoldig‘i yetarli emas',true);state.cart[mid]=num(state.cart[mid])+1;applyFeedPrice(mid);render();return}
  if(a==='cart-minus'){state.cart[mid]=Math.max(0,num(state.cart[mid])-1);if(!state.cart[mid]){delete state.cart[mid];feedManualPrices.delete(mid)}else applyFeedPrice(mid);render();return}
  if(a==='cart-remove'){delete state.cart[mid];delete state.cartPrices[mid];feedManualPrices.delete(mid);render();return}
  if(a==='cart-clear'){state.cart={};state.cartPrices={};feedManualPrices.clear();render();return}
  if(a==='pay-mode'){state.payMode=el.dataset.mode;render();return}
  if(a==='make-sale'){await makeSale();return}
  if(a==='print-receipt'){printReceipt();return}
  if(a==='printer-connect'){openModal('printer-setup');return}
  if(a==='printer-setup-test'){closeModal();printReceipt({id:'TEST',storeName:state.data?.store?.name||'MEZON',at:new Date().toISOString(),items:[{name:'XP-58TS sinov',qty:1,unit_price:1000}],total:1000,cash:1000,card:0,debt:0},{test:true});return}
  if(a==='save-receipt-printer'){
    const paper=$('#receipt-paper')?.value==='80'?'80':'58',footer=($('#receipt-footer')?.value||'').trim().slice(0,100);
    try{localStorage.setItem(receiptPrinterKey(),JSON.stringify({paper,footer}));toast('Chek printeri sozlamalari saqlandi')}catch{toast('Printer sozlamalari saqlanmadi',true)}
    return;
  }
  if(a==='test-receipt'){
    const paper=$('#receipt-paper')?.value==='80'?'80':'58',footer=($('#receipt-footer')?.value||'').trim().slice(0,100);
    try{localStorage.setItem(receiptPrinterKey(),JSON.stringify({paper,footer}))}catch{}
    printReceipt({id:'TEST',storeName:state.data?.store?.name||'MEZON',at:new Date().toISOString(),items:[{name:'Sinov mahsuloti',qty:1,unit_price:1000}],total:1000,cash:1000,card:0,debt:0},{test:true});return;
  }
  if(a==='export-csv'){csvExport();return}
  if(a==='download-excel'){
    const section=$('#excel-section')?.value||'all';
    const response=await fetch('/api/excel/export?section='+encodeURIComponent(section),{credentials:'same-origin',headers:{...(state.storeId?{'X-Store-ID':state.storeId}:{})}});
    if(!response.ok){let msg='Excel yuklanmadi';try{msg=(await response.json()).detail||msg}catch{}throw new Error(msg)}
    const href=URL.createObjectURL(await response.blob()),download=document.createElement('a');download.href=href;download.download='QUMQISHLOQ-YEM-'+section+'-'+new Date().toISOString().slice(0,10)+'.xlsx';download.click();setTimeout(()=>URL.revokeObjectURL(href),2000);toast('Excel tayyor');return
  }
  if(a==='download-backup'){
    const backup=await request('/export');const file=new Blob([JSON.stringify(backup,null,2)],{type:'application/json'});
    const href=URL.createObjectURL(file),download=document.createElement('a');download.href=href;download.download='MEZON-backup-'+new Date().toISOString().slice(0,10)+'.json';download.click();setTimeout(()=>URL.revokeObjectURL(href),2000);toast('Zaxira nusxa tayyor');return
  }
  if(a==='save-settings'){const f=$('#settings-form');if(f)f.requestSubmit();return}
  if(a==='discard'){await discardOp(mid);return}
  if(a==='retry-op'){await retryOfflineOp(mid);return}
 }catch(e){toast(e.message||'Xatolik',true)}
}
// Guard asynchronous actions so repeated clicks cannot send duplicate
// orders, inventory updates, payments, or account changes.
const pendingButtonActions=new WeakSet();
document.addEventListener('click',e=>{
  const el=e.target.closest('[data-a]');if(!el)return;
  if(el.dataset.a==='modal-overlay'&&e.target!==el)return;
  if(pendingButtonActions.has(el))return;
  pendingButtonActions.add(el);
  const button=el instanceof HTMLButtonElement?el:null;
  if(button)button.disabled=true;
  Promise.resolve().then(()=>doAction(el)).catch(err=>toast(err.message||'Xatolik',true)).finally(()=>{
    pendingButtonActions.delete(el);
    if(button)button.disabled=false;
  });
});
const pendingFormSubmissions=new WeakSet();
document.addEventListener('submit',async e=>{
  const f=e.target;
  if(!f.id.startsWith('pa-')&&!['login-form','modal-form','settings-form','sector-order-form','kilyonka-roll-form','kilyonka-cut-form','kilyonka-quality-form','m5-material','m5-manufacture','m5-schedule','m5-defect','sa6-billing-form','sa6-support-form'].includes(f.id))return;
  e.preventDefault();
  if(pendingFormSubmissions.has(f))return;
  pendingFormSubmissions.add(f);
  const submit=f.querySelector('[type="submit"]');
  if(submit)submit.disabled=true;
  try{
    if(f.id==='br-search')await window.botRequestsSearch(f);
    else if(f.id.startsWith('pa-'))await window.platformSettingsSubmit(f);
    else if(f.id==='login-form'){
      const x=Object.fromEntries(new FormData(f).entries());await login(x.username,x.password);
    }else if(f.id==='modal-form')await onModalSubmit(f);
     else if(f.id==='sector-order-form')await sectorSubmit(f);
     else if(f.id.startsWith('kilyonka-'))await kilyonkaSubmit(f);
     else if(f.id.startsWith('m5-'))await mezon5Submit(f);
     else if(f.id.startsWith('sa6-'))await sa6Submit(f);
    else await settingsSave(f);
  }catch(err){toast(err.message||'Xatolik',true)}
  finally{
    pendingFormSubmissions.delete(f);
    if(submit)submit.disabled=false;
  }
});
document.addEventListener('change',async e=>{const t=e.target;
 if(await m9Change(t))return;
 if(t.id==='br-status'){await window.botRequestsFilter(t.value);return;}
 if(t.id==='pa-logo-file'){await window.platformSettingsLogoChange(t.files[0]);return}
 if(t.dataset.priceId){const price=Number(t.value);if(!Number.isFinite(price)||price<=0){delete state.cartPrices[t.dataset.priceId];toast('Sotuv narxi musbat bo‘lsin',true)}else {state.cartPrices[t.dataset.priceId]=Math.round(price*100)/100;feedManualPrices.add(t.dataset.priceId)}render();return}
 if(t.dataset.qtyId){const p=state.data.products.find(x=>x.id===t.dataset.qtyId);const q=Number(t.value);if(!p||!Number.isFinite(q)||q<=0||q>(state.data.branch_stock?.[p.id]??p.stock)){toast('Miqdor ombor qoldig‘idan oshmasin',true);render();return}state.cart[p.id]=Math.round(q*100)/100;applyFeedPrice(p.id);render();return}
 if(t.dataset.planId){try{await mutate('/stores/'+t.dataset.planId+'/plan',{plan:t.value});toast('Tarif yangilandi')}catch(e){toast(e.message,true)}return}
 if(t.dataset.leadId){try{await mutate('/platform/inquiries/'+t.dataset.leadId+'/status',{status:t.value});toast('Murojaat holati yangilandi')}catch(e){toast(e.message,true)}return}
 if(t.dataset.sa6Ticket){try{await sa6TicketStatus(t)}catch(e){toast(e.message,true);await sa6Load();render()}return}
 if(t.id==='store-select'){await switchShop(t.value);return}
 if(t.id==='branch-select'){if(visibleOutbox().length)return toast('Filial almashtirishdan oldin offline navbatni sinxronlang',true);state.branchId=t.value;localStorage.setItem('donchi-clean-branch',t.value);state.cart={};await load();return}
 if(t.id==='pos-customer'){state.posCustomer=t.value;render();return}
 if(t.id==='logo-input'){await logoChange(t.files[0]);return}
});
document.addEventListener('input',e=>{
 const t=e.target;
 if(m9Input(t))return;
 if(t.id==='mz-product-code'){const prev=$('#mz-code-preview');if(prev)prev.innerHTML=mzBarcodeFormPreview(t.value);return}
 if(t.id==='sa6-search'){SA6.search=t.value;const pos=t.selectionStart;render();const next=document.getElementById('sa6-search');if(next){next.focus();next.setSelectionRange(pos,pos)}return}
 if(['pos-search','product-search','pos-customer-search','customer-search','debt-search'].includes(t.id)){
   if(t.id==='pos-customer-search'||t.id==='customer-search')state.customerSearch=t.value;
   else if(t.id==='debt-search')state.debtSearch=t.value;
   const value=t.value;if(t.id==='pos-search'||t.id==='product-search')state.query=value;const name=t.id;const pos=t.selectionStart;render();const newInput=$('#'+name);if(newInput){newInput.focus();newInput.setSelectionRange(pos,pos)}
 }
});
// Check for the 21:00 report without requiring a manual page refresh.
setInterval(async()=>{
 if(!session||!navigator.onLine)return;
  if(menuRole()==='superadmin'){
    try{
      const before=SA6.unread;
      await sa6RefreshNotifications();
      if(before!==SA6.unread)render();
    }catch(e){console.warn('Super Admin notifications refresh:',e)}
    return;
  }
  if(!can('owner','manager'))return;
 try{
   const before=state.notificationUnread+controlAlertCount();
   await refreshNotifications();
   if(before!==state.notificationUnread+controlAlertCount()&&(state.view==='notifications'||state.view==='dashboard'))render();
 }catch(e){console.warn('Notification refresh:',e)}
},60000);
window.addEventListener('online',()=>{state.online=true;syncQueue()});
window.addEventListener('offline',()=>{state.online=false;render()});
window.addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.repeat&&e.target?.id==='m9-count-scan'&&state.view==='smart9'){e.preventDefault();try{m9CountCode(e.target.value)}catch(err){toast(err.message,true)}return}if(e.key==='Enter'&&!e.isComposing&&!e.repeat&&session&&state.view==='pos'&&!state.modal&&e.target?.id==='pos-search'){e.preventDefault();mzScanProduct(e.target.value);return}if(e.key==='Escape'&&state.modal)closeModal();if(e.ctrlKey&&e.key.toLowerCase()==='k'){if(UI8.allowed())return;e.preventDefault();const input=$('#pos-search')||$('#product-search');if(input)input.focus()}});
(async()=>{
 if('serviceWorker' in navigator&&location.protocol.startsWith('http'))navigator.serviceWorker.register('/sw.js').catch(console.warn);
 try{
   // Online startup must not depend on browser storage availability.
   try{
     if(previousSession?.token){
       session=previousSession; const changed=await request('/session/upgrade',{method:'POST',storeId:null});
       session={user:changed.user}; rememberUser(changed.user);
     }else{
       const current=await request('/session',{storeId:null});
       session={user:current.user}; rememberUser(current.user);
     }
   }catch(e){
     if(looksNetwork(e)){
       const user=previousUser()||previousSession?.user;
       if(user){session={user}; state.online=false; state.usingCache=true}
     }else{
       localStorage.removeItem('donchi-clean-last-user');
       session=null;
     }
   }
   previousSession=null;
   if(session){
     adoptAccountStore(session.user);
     if(routePortal())return;
     state.view=menuRole()==='superadmin'?'platform':menuRole()==='seller'?'pos':menuRole()==='warehouse'?'inventory':'dashboard';
     await load();
   }else render();
   if(session&&navigator.onLine&&visibleOutbox().length)syncQueue();
 }catch(e){console.error(e);toast('Ilova ma’lumotlari ochilmadi. Brauzer sozlamalarini tekshiring',true);render()}
})();
