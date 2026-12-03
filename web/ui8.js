/* MEZON Enterprise UI 8.0: scoped enhancements; no business mutations. */
'use strict';
(function(){
 const storage={get(k,d){try{return localStorage.getItem(k)||d}catch{return d}},set(k,v){try{localStorage.setItem(k,v)}catch{}}};
 let theme=storage.get('mezon-ui8-theme','light');
 const media=matchMedia('(prefers-color-scheme: dark)');
 function applyTheme(){document.documentElement.dataset.theme=theme==='auto'?(media.matches?'dark':'light'):theme}
 applyTheme();
 if(media.addEventListener)media.addEventListener('change',()=>{if(theme==='auto')applyTheme()});
 const options=[['dashboard','Boshqaruv','owner,manager'],['pos','POS','owner,manager,seller'],['products','Mahsulotlar','owner,manager,warehouse'],['customers','Mijozlar','owner,manager,seller'],['inventory','Ombor','owner,manager,warehouse'],['debts','Nasiya','owner,manager,seller'],['analytics','Hisobotlar','owner,manager'],['notifications','Xabarnomalar','owner,manager'],['platform','Super Admin','superadmin'],['inquiries','Demo so‘rovlari','superadmin'],['sa-alerts','Xabarnomalar','superadmin']];
 const allowed=x=>x[2].split(',').includes(session?.user?.role||'')&&menus.some(m=>m[0]===x[0]&&canMenu(m));
 const names=['Bugungi savdo','Bugungi foyda','Umumiy savdo','Ombor tannarxi','Qolgan nasiya'];
 function selected(){try{let a=JSON.parse(storage.get('mezon-ui8-widgets','null'));return Array.isArray(a)?names.filter(n=>a.includes(n)):names}catch{return names}}
 function ownerWidgets(markup){
   const grid=document.createElement('div');grid.innerHTML=markup;
   const stats=[...grid.querySelectorAll('.stat')].map(x=>x.outerHTML);
   return '<section class="ui8-widgets"><div class="ui8-widgets-title"><b>Biznes ko‘rsatkichlari</b><button class="btn sm secondary" data-ui8="widgets">⚙ Moslash</button></div><div class="stats-grid">'+selected().map(n=>stats[names.indexOf(n)]||'').join('')+'</div></section>';
 }
 function ownerQuickActions(){
   if(!['owner','manager'].includes(session?.user?.role))return '';
   return '<div class="ui8-quick"><b>Tezkor amallar</b><div>'+[['pos','Yangi savdo'],['inventory','Ombor'],['debts','Nasiya'],['analytics','Hisobotlar']].filter(x=>menus.some(m=>m[0]===x[0]&&canMenu(m))).map(x=>'<button class="ui8-quick-btn" data-a="nav" data-v="'+x[0]+'">'+x[1]+'</button>').join('')+'</div></div>';
 }
 function toolbar(){return '<button class="icon-btn" data-ui8="search" aria-label="Global qidiruv" title="Global Search (Ctrl+K)">⌕</button><button class="icon-btn" data-ui8="theme" aria-label="Rang rejimi" title="Light / Dark / Auto">◐</button>'}
 function overlay(html){let d=document.getElementById('ui8-overlay');if(!d){d=document.createElement('div');d.id='ui8-overlay';document.body.append(d)}d.innerHTML='<div class="ui8-backdrop" data-ui8="close"></div><section class="ui8-modal" role="dialog" aria-modal="true" aria-label="MEZON boshqaruvi"><button class="ui8-close" data-ui8="close" aria-label="Yopish">×</button>'+html+'</section>';return d}
 function close(){document.getElementById('ui8-overlay')?.replaceChildren()}
 function search(){
   overlay('<h2>Global Search</h2><input id="ui8-query" type="search" placeholder="Bo‘lim, do‘kon yoki mahsulot..." aria-label="Qidiruv" autocomplete="off"><div id="ui8-found" class="ui8-found"></div>');
   refreshSearch('');document.getElementById('ui8-query')?.focus()
 }
 function refreshSearch(query){
   const root=document.getElementById('ui8-found');if(!root)return;root.replaceChildren();
   const q=query.trim().toLocaleLowerCase('uz-UZ');
   const result=options.filter(allowed).filter(x=>!q||x[1].toLocaleLowerCase('uz-UZ').includes(q)).map(x=>({name:x[1],type:'Bo‘lim',kind:'go',id:x[0]}));
   if(q&&session?.user?.role==='superadmin'){
     result.push(...(SA6.data?.stores||[]).filter(x=>x.name.toLocaleLowerCase('uz-UZ').includes(q)).slice(0,10).map(x=>({name:x.name,type:'Do‘kon',kind:'shop',id:x.id})));
   }else if(q&&session?.user?.role!=='superadmin'){
     const d=state.data||{};
     if(options.some(x=>x[0]==='products'&&allowed(x)))result.push(...(d.products||[]).filter(x=>x.name.toLocaleLowerCase('uz-UZ').includes(q)).slice(0,8).map(x=>({name:x.name,type:'Mahsulot',kind:'go',id:'products'})));
     if(options.some(x=>x[0]==='customers'&&allowed(x)))result.push(...(d.customers||[]).filter(x=>x.name?.toLocaleLowerCase('uz-UZ').includes(q)).slice(0,8).map(x=>({name:x.name,type:'Mijoz',kind:'go',id:'customers'})));
   }
   if(!result.length){root.textContent='Natija topilmadi';return}
   result.slice(0,18).forEach(item=>{const b=document.createElement('button');b.className='ui8-hit';b.dataset.ui8=item.kind;b.dataset.id=item.id;const strong=document.createElement('strong');strong.textContent=item.name;const small=document.createElement('small');small.textContent=item.type;b.append(strong,small);root.append(b)});
 }
 function widgets(){const d=overlay('<h2>Dashboard Widget Builder</h2><p>Ko‘rinadigan ko‘rsatkichlarni tanlang. Bu ma’lumotlarni o‘chirmaydi.</p><div class="ui8-options"></div><button class="btn" data-ui8="save">Saqlash</button>');const box=d.querySelector('.ui8-options');names.forEach(n=>{const l=document.createElement('label'),i=document.createElement('input');i.type='checkbox';i.value=n;i.checked=selected().includes(n);l.append(i,document.createTextNode(n));box.append(l)})}
 function themeMenu(){overlay('<h2>Rang rejimi</h2><div class="ui8-options">'+[['light','Light'],['dark','Dark'],['auto','Auto']].map(([id,label])=>'<button class="ui8-hit" data-ui8="set-theme" data-id="'+id+'">'+(theme===id?'✓ ':'')+label+'</button>').join('')+'</div>')}
 document.addEventListener('click',async e=>{const el=e.target.closest('[data-ui8]');if(!el)return;e.preventDefault();e.stopPropagation();const a=el.dataset.ui8;
   if(a==='search')search();else if(a==='theme')themeMenu();else if(a==='widgets')widgets();else if(a==='close')close();
   else if(a==='set-theme'){theme=el.dataset.id;storage.set('mezon-ui8-theme',theme);applyTheme();close()}
   else if(a==='save'){storage.set('mezon-ui8-widgets',JSON.stringify([...document.querySelectorAll('.ui8-options input:checked')].map(x=>x.value)));close();render()}
   else if(a==='go'){close();state.view=el.dataset.id;render();scrollTo(0,0)}
   else if(a==='shop'){close();state.view='platform';SA6.tab='stores';await sa6Store(el.dataset.id);render()}
 },true);
 document.addEventListener('input',e=>{if(e.target.id==='ui8-query')refreshSearch(e.target.value)});
 document.addEventListener('keydown',e=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'&&session){e.preventDefault();search()}if(e.key==='Escape')close()});
 window.MEZON_UI8={toolbar,ownerQuickActions,ownerWidgets,applyTheme};
})();