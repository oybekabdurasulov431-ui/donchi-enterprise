/* DONCHI Super Admin 5.0 — presentation-only layer, no mutations on load.
   Extends the existing authorized Super Admin portal and action handlers.
   Figures are derived only from /api/bootstrap; no fabricated subscription revenue. */
'use strict';
(function(){
  const PLAN_PRICES={START:149000,PLUS:299000,PRO:599000};
  const planName=s=>String(s?.plan||'').toUpperCase();
  const safeNum=v=>Number.isFinite(Number(v))?Math.max(0,Number(v)):0;
  const planBadge=p=>'<span class="sa5-plan sa5-plan-'+(PLAN_PRICES[p]?'paid':'legacy')+'">'+esc(p||'Avvalgi tarif')+'</span>';
  const viewCount=(xs,predicate)=>xs.filter(predicate).length;
  const info=(value,label,caption,icon)=>'<article class="sa5-kpi"><div class="sa5-kpi-top"><span>'+esc(label)+'</span><i>'+ico(icon,19)+'</i></div><div class="sa5-kpi-number">'+value+'</div><p>'+esc(caption)+'</p></article>';
  const bar=(label,amount,total,color)=>'<div class="sa5-bar-row"><div class="sa5-bar-label"><span>'+esc(label)+'</span><strong>'+amount+'</strong></div><div class="sa5-track"><span class="'+color+'" style="width:'+Math.min(100,amount/Math.max(1,total)*100).toFixed(2)+'%"></span></div></div>';
  const toolbar=()=>'<div class="sa5-toolbar"><label class="sa5-search-label">'+ico('search',17)+'<input id="sa5-search" type="search" autocomplete="off" placeholder="Do‘kon nomi yoki ID bo‘yicha qidiring…" aria-label="Do‘konni qidirish"></label><select id="sa5-status" aria-label="Do‘kon holati"><option value="all">Barcha holatlar</option><option value="active">Faol</option><option value="paused">To‘xtatilgan</option></select><select id="sa5-plan" aria-label="Tarif bo‘yicha"><option value="all">Barcha tariflar</option><option value="START">START</option><option value="PLUS">PLUS</option><option value="PRO">PRO</option><option value="legacy">Avvalgi tariflar</option></select><button type="button" id="sa5-export" class="btn secondary">'+ico('receipt',16)+' CSV</button></div>';
  const planOptions=p=>opts([['START','START · 149 000 so‘m'],['PLUS','PLUS · 299 000 so‘m'],['PRO','PRO · 599 000 so‘m']],p);
  const storeRow=s=>{
    const plan=planName(s),active=s.status==='active';
    const label=(String(s.name||'')+' '+String(s.id||'')).toLocaleLowerCase('uz-UZ');
    return '<tr class="sa5-store-row" data-search="'+esc(label)+'" data-status="'+esc(s.status)+'" data-plan="'+esc(PLAN_PRICES[plan]?plan:'legacy')+'"><td><span class="sa5-store-cell"><span class="sa5-avatar" aria-hidden="true">'+esc(String(s.name||'D').charAt(0).toUpperCase())+'</span><span><strong>'+esc(s.name)+'</strong><small>ID: '+esc(String(s.id||'').slice(0,8))+'</small></span></span></td><td>'+planBadge(plan)+'</td><td><span class="sa5-status '+(active?'is-active':'is-paused')+'">'+(active?'Faol':'To‘xtatilgan')+'</span></td><td><strong>'+fmt(safeNum(s.users))+'</strong></td><td><strong>'+som(safeNum(s.revenue))+'</strong><small>'+fmt(safeNum(s.sales))+' ta savdo</small></td><td><div class="sa5-row-actions"><select class="storeselect" data-plan-id="'+esc(s.id)+'" aria-label="'+esc(s.name)+' tarifini belgilash">'+(PLAN_PRICES[plan]?planOptions(plan):'<option selected disabled>Avvalgi: '+esc(plan)+'</option>'+planOptions(''))+'</select><button class="btn sm secondary" data-a="store-modules" data-id="'+esc(s.id)+'" title="Modullar">'+ico('gear',15)+' <span>Modullar</span></button><button class="btn sm '+(active?'secondary':'soft')+'" data-a="toggle-store" data-id="'+esc(s.id)+'" data-status="'+esc(s.status)+'">'+(active?'To‘xtatish':'Faollashtirish')+'</button></div></td></tr>';
  };
  function renderSuperAdmin5(){
    if(menuRole()!=='superadmin')return '';
    const stores=Array.isArray(state.data?.platform)?state.data.platform:[];
    const active=viewCount(stores,s=>s.status==='active');
    const users=stores.reduce((n,s)=>n+safeNum(s.users),0);
    const revenue=stores.reduce((n,s)=>n+safeNum(s.revenue),0);
    const totalSales=stores.reduce((n,s)=>n+safeNum(s.sales),0);
    const distribution=['START','PLUS','PRO'].map(p=>({plan:p,amount:viewCount(stores,s=>planName(s)===p)}));
    const legacy=stores.length-distribution.reduce((n,s)=>n+s.amount,0);
    return '<div class="sa5" aria-label="DONCHI Super Admin 5.0">'+
      '<section class="sa5-hero"><div><span class="sa5-eyebrow">'+ico('shield',15)+' DONCHI CONTROL CENTER <span>5.0</span></span><h1>Platforma boshqaruvi</h1><p>Do‘konlar, tariflar va platforma holati — bir joyda.</p><div class="sa5-hero-meta"><span class="sa5-live-dot"></span> '+(state.online?'Server bilan ulanish mavjud':'Internetga ulanish yo‘q')+' <span class="sa5-bullet">•</span> <span>Ko‘rsatkichlar oxirgi yuklangan ma’lumotlardan</span></div></div><div class="sa5-hero-actions"><button class="btn" data-a="new-store">'+ico('plus',17)+' Yangi do‘kon</button><a class="btn secondary sa5-settings" href="/platform/settings.html">'+ico('gear',16)+' Sozlamalar</a></div></section>'+
      '<section class="sa5-kpis" aria-label="Platforma ko‘rsatkichlari">'+
        info(fmt(stores.length),'Barcha do‘konlar','Platformadagi do‘konlar','store')+
        info(fmt(active),'Faol do‘konlar',fmt(stores.length-active)+' ta to‘xtatilgan','check')+
        info(fmt(users),'Foydalanuvchilar','Barcha do‘konlardagi xodimlar','users')+
        info(som(revenue),'Jami sotuv summasi',fmt(totalSales)+' ta savdo · obuna daromadi emas','chart')+
      '</section>'+
      '<div class="sa5-columns"><section class="sa5-card"><header><div><span class="sa5-overline">TARIFLAR TAQSIMOTI</span><h2>Obuna rejalari</h2></div><span class="sa5-card-icon">'+ico('chart',20)+'</span></header><div class="sa5-bars">'+distribution.map((x,i)=>bar(x.plan,x.amount,stores.length,'sa5-b'+i)).join('')+bar('Avvalgi tariflar',legacy,stores.length,'sa5-legacy')+'</div><p class="sa5-footnote">Bu do‘konlar tanlagan rejalar soni, to‘langan obunalar yoki MRR emas.</p></section>'+
      '<section class="sa5-card"><header><div><span class="sa5-overline">BILLING CENTER</span><h2>Oylik tariflar</h2></div><span class="sa5-card-icon">'+ico('wallet',20)+'</span></header><div class="sa5-price-list">'+Object.entries(PLAN_PRICES).map(([p,v])=>'<div><span class="sa5-price-mark">'+p+'</span><strong>'+som(v)+'</strong><small>/ oy</small></div>').join('')+'</div><div class="sa5-subtle">'+ico('alert',15)+' Tarif o‘zgartirish 30 kunlik qo‘lda faollashtirishdir. Avtomatik to‘lov yechilmaydi.</div></section></div>'+
      '<section class="sa5-card sa5-table-card"><header class="sa5-table-head"><div><span class="sa5-overline">DO‘KONLAR MARKAZI</span><h2>Do‘konlar ro‘yxati <small id="sa5-visible">'+stores.length+'</small></h2><p>Qidirish, filtrlash, tarif va modul boshqaruvi</p></div></header>'+toolbar()+
      '<div class="sa5-table-scroll"><table class="sa5-table"><thead><tr><th>DO‘KON</th><th>TARIF</th><th>HOLAT</th><th>XODIMLAR</th><th>SAVDOLAR</th><th>AMALLAR</th></tr></thead><tbody id="sa5-tbody">'+(stores.length?stores.map(storeRow).join(''):'<tr><td colspan="6"><div class="sa5-empty">Hozircha do‘kon mavjud emas. Yangi do‘kon yaratishdan boshlang.</div></td></tr>')+'</tbody></table></div><div id="sa5-no-match" class="sa5-empty" hidden>Qidiruvga mos do‘kon topilmadi.</div></section>'+
      '<div class="sa5-bottom-note">'+ico('shield',16)+' Super Admin amallari mavjud ruxsatlar bilan himoyalangan. Backup holati bu oynada tekshirilmaydi; Railway zaxirasini alohida tasdiqlang.</div>'+
      '</div>';
  }
  // Keep the original render/router/auth flow. No backend write request on page load.
  window.platform=renderSuperAdmin5;
  function filterRows(){
    const root=document.querySelector('.sa5');if(!root)return;
    const search=(document.getElementById('sa5-search')?.value||'').trim().toLocaleLowerCase('uz-UZ');
    const status=document.getElementById('sa5-status')?.value||'all';
    const plan=document.getElementById('sa5-plan')?.value||'all';
    let visible=0;const rows=root.querySelectorAll('.sa5-store-row');
    rows.forEach(row=>{const ok=(!search||row.dataset.search.includes(search))&&(status==='all'||row.dataset.status===status)&&(plan==='all'||row.dataset.plan===plan);row.hidden=!ok;if(ok)visible++});
    const n=document.getElementById('sa5-visible');if(n)n.textContent=visible;
    const none=document.getElementById('sa5-no-match');if(none)none.hidden=visible!==0||rows.length===0;
  }
  document.addEventListener('input',e=>{if(e.target?.id==='sa5-search')filterRows()});
  document.addEventListener('change',e=>{if(e.target?.id==='sa5-status'||e.target?.id==='sa5-plan')filterRows()});
  document.addEventListener('click',e=>{
    if(e.target?.closest('#sa5-export')===null)return;
    if(menuRole()!=='superadmin')return;
    const records=Array.isArray(state.data?.platform)?state.data.platform:[];
    const term=(document.getElementById('sa5-search')?.value||'').trim().toLocaleLowerCase('uz-UZ');
    const status=document.getElementById('sa5-status')?.value||'all';
    const plan=document.getElementById('sa5-plan')?.value||'all';
    const filtered=records.filter(s=>{
      const p=planName(s);
      return (!term||(String(s.name||'')+' '+String(s.id||'')).toLocaleLowerCase('uz-UZ').includes(term))&&(status==='all'||s.status===status)&&(plan==='all'||(PLAN_PRICES[p]?p:'legacy')===plan);
    });
    // Prefix spreadsheet formulas to prevent CSV injection upon opening in Excel.
    const csv=v=>{let s=String(v??'');if(/^[\s]*[=+@\-\t\r]/.test(s))s="'"+s;return '"'+s.replace(/"/g,'""')+'"';};
    const lines=[['Do‘kon','ID','Tarif','Status','Xodimlar','Savdo soni','Savdo summasi'],...filtered.map(s=>[s.name,s.id,s.plan,s.status,s.users,s.sales,s.revenue])];
    const blob=new Blob(['\uFEFF'+lines.map(row=>row.map(csv).join(',')).join('\r\n')],{type:'text/csv;charset=utf-8'});
    const url=URL.createObjectURL(blob);
    const anchor=document.createElement('a');anchor.href=url;anchor.download='donchi-super-admin-stores.csv';anchor.style.display='none';document.body.appendChild(anchor);anchor.click();anchor.remove();setTimeout(()=>URL.revokeObjectURL(url),2000);
  });
})();
