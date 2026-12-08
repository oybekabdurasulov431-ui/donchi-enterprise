'use strict';
const $=id=>document.getElementById(id),esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
let me=null;
async function api(path,body){const opt={credentials:'same-origin',headers:{'Content-Type':'application/json'}};if(body!==undefined){opt.method='POST';opt.body=JSON.stringify(body)}const r=await fetch('/api'+path,opt);const data=await r.json().catch(()=>({}));if(!r.ok)throw Error(data.detail||'Xatolik yuz berdi');return data}
function toast(msg){const x=$('toast');x.textContent=msg;x.style.display='block';setTimeout(()=>x.style.display='none',4500)}
function putOptions(id,items,placeholder=false){const x=$(id);x.replaceChildren();if(placeholder){const a=document.createElement('option');a.value='';a.textContent='Biriktirilmagan';x.appendChild(a)}for(const y of items){const a=document.createElement('option');a.value=y.id;a.textContent=y.name||y.lot_code||y.full_name||y.id.slice(0,8);x.appendChild(a)}}
function table(id,head,rows){$(id).innerHTML='<table><thead><tr>'+head.map(x=>'<th>'+esc(x)+'</th>').join('')+'</tr></thead><tbody>'+rows.map(row=>'<tr>'+row.map(x=>'<td>'+x+'</td>').join('')+'</tr>').join('')+'</tbody></table>'}
async function refresh(){if(!me)return;const admin=me.role==='superadmin';$('identity').textContent=me.full_name+' · '+me.role;
$('adminPanel').style.display=admin?'block':'none';document.querySelectorAll('.grid>.panel:not(#adminPanel)').forEach(x=>x.style.display=admin?'none':'block');
if(admin){const plans=await api('/v15/admin/plans');table('planRows',['Tarif','Narx','Limit'],plans.map(p=>[esc(p.code),esc(p.monthly_price)+' so‘m',esc(p.max_users)]));return}
const promises=[api('/v15/manufacturing/board'),api('/v15/ingredients/forecast'),api('/v15/products/profitability'),api('/v15/quality/gates'),api('/v15/partner/inbox'),api('/v15/drivers/settlement'),api('/v15/drivers/routes'),api('/products'),api('/customers'),api('/batches'),api('/staff'),api('/v13/dispatches')];
const [board,forecast,profits,gates,partners,settlement,routes,products,customers,batches,staff,dispatches]=await Promise.all(promises);
$('count_batches').textContent=board.batches.length;$('count_tasks').textContent=board.tasks.filter(x=>x.status==='open').length;$('count_requests').textContent=partners.filter(x=>x.status==='pending').length;$('count_shortage').textContent=forecast.ingredients.filter(x=>x.shortage>0).length;
putOptions('batch',batches);putOptions('gateBatch',batches);putOptions('cakeCustomer',customers);putOptions('cakeProduct',products);putOptions('staff',staff.filter(x=>['baker','manager','owner'].includes(x.role)),true);putOptions('routeDispatch',dispatches.filter(x=>x.driver_id));
const byProduct=Object.fromEntries(products.map(x=>[x.id,x.name]));const byBatch=Object.fromEntries(batches.map(x=>[x.id,x.lot_code]));
table('taskRows',['Partiya','Vazifa','Holat','Amal'],board.tasks.map(x=>[esc(byBatch[x.batch_id]||x.batch_id),esc(x.note),esc(x.status),x.status==='open'?`<button class="tiny" data-finish="${esc(x.id)}">Bajarildi</button>`:'—']));
table('forecastRows',['Masalliq','Zaxira','Kerak','Yetishmaydi'],forecast.ingredients.map(x=>[esc(x.name),esc(x.on_hand)+' '+esc(x.unit),esc(x.needed),x.shortage>0?'<b>'+esc(x.shortage)+'</b>':'0']));
table('profitRows',['Mahsulot','Narx','Tannarx*','Marja*'],profits.items.map(x=>[esc(x.name),esc(x.price),esc(x.ingredient_cost+x.packaging_cost),esc(x.estimated_unit_margin)]));
table('gateRows',['Partiya','Natija','Izoh'],gates.map(x=>[esc(byBatch[x.batch_id]||x.batch_id),esc(x.result),esc(x.reason)]));
table('partnerRows',['Mahsulot','Miqdor','Holat','Amal'],partners.map(x=>[esc(byProduct[x.product_id]),esc(x.qty),esc(x.status),x.status==='pending'?`<button class="tiny" data-approve="${esc(x.id)}">Tasdiqlash</button>`:'—']));
table('routeRows',['Tarqatma','Haydovchi','Tartib'],routes.map(x=>[esc(x.dispatch_id.slice(0,8)),esc(x.driver_id.slice(0,8)),esc(x.sequence)]));
$('settlement').textContent='Jami yetkazilgan: '+settlement.delivered_qty+' · Sotilgan: '+settlement.sold_qty+' · Yig‘ilgan pul: '+settlement.cash_collected+' so‘m';
}
function form(id,path,map){$(id).addEventListener('submit',async e=>{e.preventDefault();const b=e.target.querySelector('button');const data=Object.fromEntries(new FormData(e.target));if(map)map(data);b.disabled=true;try{const result=await api(path(data),data);toast('Saqlandi: '+(result.id||result.order_id||'muvaffaqiyatli'));await refresh()}catch(err){toast(err.message)}finally{b.disabled=false}})}
form('taskForm',()=>'/v15/manufacturing/tasks',x=>{if(!x.assignee_id)x.assignee_id=null});
form('cakeForm',()=>'/v15/cakes',x=>{x.qty=Number(x.qty);x.cake_weight_kg=Number(x.cake_weight_kg);x.requested_for=new Date(x.requested_for).toISOString()});
form('gateForm',x=>'/v15/quality/gates/'+encodeURIComponent(x.batch_id));
form('routeForm',()=>'/v15/drivers/routes',x=>x.sequence=Number(x.sequence));
form('planForm',()=>'/v15/admin/plans',x=>{x.monthly_price=Number(x.monthly_price);x.max_users=Number(x.max_users)});
document.addEventListener('click',async e=>{const b=e.target.closest('button[data-finish],button[data-approve]');if(!b)return;try{if(!confirm('Amalni tasdiqlaysizmi?'))return;b.disabled=true;if(b.dataset.finish)await api('/v15/manufacturing/tasks/'+encodeURIComponent(b.dataset.finish)+'/finish',{});else await api('/v15/partner/requests/'+encodeURIComponent(b.dataset.approve)+'/approve',{});toast('Tasdiqlandi');await refresh()}catch(err){toast(err.message)}finally{b.disabled=false}});
(async()=>{try{me=await api('/auth/me');await refresh()}catch(err){toast(err.message+' · Tizimga kirganingizni tekshiring')}})();
