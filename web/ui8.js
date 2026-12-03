/* MEZON Enterprise UI 8.0 — owner-first progressive enhancement. */
'use strict';
const UI8={
  overlay:null,
  userKey(){return 'mezon-ui8:'+String(session?.user?.id||'guest')+':'+String(state.storeId||'platform')},
  prefs(){try{return JSON.parse(localStorage.getItem(this.userKey())||'{}')}catch{return {}}},
  save(patch){try{localStorage.setItem(this.userKey(),JSON.stringify({...this.prefs(),...patch}))}catch(e){console.warn('UI preference unavailable',e)}},
  allowed(){return !!session&&['owner','manager','superadmin'].includes(menuRole())},
  owner(){return !!session&&['owner','manager'].includes(menuRole())},
  theme(){return this.prefs().theme||'light'},
  applyTheme(){
    if(!this.allowed())return;
    const choice=this.theme();
    const dark=choice==='dark'||(choice==='auto'&&window.matchMedia('(prefers-color-scheme: dark)').matches);
    document.documentElement.dataset.theme=dark?'dark':'light';
    document.documentElement.dataset.ui8='emerald';
    state.theme=choice;
  },
  chooseTheme(value){
    if(!['light','dark','auto'].includes(value))return;
    this.save({theme:value});
    this.applyTheme();
    this.open('settings');
  },
  widgets(){const list=this.prefs().widgets;return Array.isArray(list)?list:['sales','profit','revenue','stock','debt']},
  ownerStrip(){
    if(!this.owner())return '';
    return '<div class="ui8-tools" aria-label="Boshqaruv tezkor amallari">'+
      '<button type="button" class="ui8-tool ui8-tool-primary" data-a="go-pos">'+ico('cart',17)+' Yangi savdo</button>'+
      '<button type="button" class="ui8-tool" data-a="new-product">'+ico('plus',17)+' Mahsulot qo‘shish</button>'+
      '<button type="button" class="ui8-tool" data-a="ui8-search">'+ico('search',17)+' Umumiy qidiruv <kbd>Ctrl K</kbd></button>'+
      '<button type="button" class="ui8-tool" data-a="ui8-widgets">'+ico('grid',17)+' Widgetlar</button>'+
      '<button type="button" class="ui8-tool" data-a="ui8-timeline">'+ico('clock',17)+' Faoliyat tarixi</button>'+
      '<button type="button" class="ui8-tool" data-a="ui8-alerts">'+ico('bell',17)+' Xabarnomalar '+(state.notificationUnread?'<b class="ui8-count">'+state.notificationUnread+'</b>':'')+'</button>'+
      '</div>';
  },
  adminStrip(){
    if(menuRole()!=='superadmin')return '';
    return '<div class="ui8-admin-tools" aria-label="Mobile Admin Center">'+
      '<button class="ui8-tool" data-a="ui8-search">'+ico('search',17)+' Qidiruv</button>'+
      '<button class="ui8-tool" data-a="sa6-alerts-open">'+ico('bell',17)+' Xabarnomalar '+(SA6.unread?'<b class="ui8-count">'+SA6.unread+'</b>':'')+'</button>'+
      '<button class="ui8-tool" data-a="ui8-admin-stores">'+ico('store',17)+' Do‘konlar</button>'+
      '<button class="ui8-tool" data-a="theme">'+ico('gear',17)+' Ko‘rinish</button>'+
      '</div>';
  },
  applyWidgets(){
    if(!this.owner()||state.view!=='dashboard'||(typeof isKilyonka==='function'&&isKilyonka()))return;
    const root=document.querySelector('.layout[data-view="dashboard"] .dash-welcome + .stats-grid');
    if(!root)return;
    const allowed=this.widgets();
    const ids=['sales','profit','revenue','stock','debt'];
    Array.from(root.children).slice(0,5).forEach((item,index)=>{
      item.hidden=!allowed.includes(ids[index]);
      item.classList.add('ui8-kpi');
    });
  },
  htmlFrame(title,content){
    const old=document.querySelector('#ui8-dialog');if(old)old.remove();
    const host=document.createElement('div');host.id='ui8-dialog';host.className='ui8-backdrop';
    host.innerHTML='<section class="ui8-dialog" role="dialog" aria-modal="true" aria-labelledby="ui8-heading"><div class="ui8-dialog-head"><h2 id="ui8-heading">'+esc(title)+'</h2><button class="ui8-close" type="button" data-ui8="close" aria-label="Yopish">×</button></div><div class="ui8-dialog-body">'+content+'</div></section>';
    document.body.append(host);this.overlay=host;
    host.addEventListener('click',e=>{if(e.target===host||e.target.closest('[data-ui8="close"]'))this.close()});
    host.querySelector('.ui8-close').focus();
  },
  close(){this.searchRequest=(this.searchRequest||0)+1;document.querySelector('#ui8-dialog')?.remove();this.overlay=null},
  index(){
    const values=[],d=state.data||{};
    const add=(kind,title,detail,view)=>values.push({kind,title:String(title||''),detail:String(detail||''),view});
    if(menuRole()==='superadmin'){
      (d.platform||[]).forEach(s=>add('Do‘kon',s.name,s.plan||'', 'platform'));
      (d.inquiries||[]).forEach(q=>add('Demo so‘rovi',q.name,q.business||'','inquiries'));
      (SA6?.tickets||[]).forEach(t=>add('Support',t.subject,t.store_name||'','platform'));
    }else{
      (d.products||[]).forEach(p=>add('Mahsulot',p.name,p.unit||'','products'));
      (d.customers||[]).forEach(c=>add('Mijoz',c.name,c.phone||'','customers'));
      (d.sales||[]).forEach(s=>add('Savdo',s.id,s.customer_name||'','sales-history'));
      (d.users||[]).forEach(u=>add('Xodim',u.full_name,u.username||'','team'));
    }
    return values.slice(0,2500);
  },
  searchRequest:0,
  search(q=''){
    const safe=esc(q);
    this.htmlFrame('Umumiy qidiruv','<label class="ui8-search-label">Mahsulot, mijoz, savdo yoki do‘kon</label><input class="ui8-search-input" id="ui8-query" autocomplete="off" placeholder="Qidirishni boshlang…" value="'+safe+'"><div id="ui8-results" class="ui8-results" aria-live="polite"></div><p class="ui8-hint">Natijalar sizning rolingiz va do‘koningizga tegishli server ma’lumotlaridan olinadi.</p>');
    const input=document.getElementById('ui8-query');input.focus();let timer;input.addEventListener('input',()=>{clearTimeout(timer);const next=input.value;this.searchRequest++;timer=setTimeout(()=>this.searchResults(next),230)});this.searchResults(q);
  },
  async searchResults(value){
    const target=document.getElementById('ui8-results');if(!target)return;
    const needle=value.trim();
    const turn=++this.searchRequest;
    if(needle.length<2){target.textContent='Kamida 2 ta belgi kiriting.';return}
    target.textContent='Qidirilmoqda…';
    try{
      const payload=await request('/v16/search?q='+encodeURIComponent(needle),{storeId:menuRole()==='superadmin'?null:state.storeId});
      if(turn!==this.searchRequest||!document.getElementById('ui8-results'))return;
      const items=payload.items||[];
      target.replaceChildren();
      if(!items.length){target.textContent='Mos ma’lumot topilmadi.';return}
      items.forEach(row=>{
        const item=document.createElement('button');item.className='ui8-result';item.type='button';
        item.innerHTML='<span class="ui8-result-kind">'+esc(row.kind)+'</span><strong>'+esc(row.title)+'</strong><small>'+esc(row.detail)+'</small>';
        item.addEventListener('click',async()=>{
          this.close();state.view=row.view;state.mobileNav=false;
          if(row.view==='platform'){SA6.tab='stores';await sa6Load()}
          if(row.view==='sales-history')await refreshSalesHistory(true);
          render();
        });target.append(item);
      });
    }catch(e){if(turn===this.searchRequest&&document.getElementById('ui8-results'))target.textContent=e.message||'Qidiruv xatosi'}
  },
  widgetsDialog(){
    const widgets=[['sales','Bugungi savdo'],['profit','Bugungi foyda'],['revenue','Umumiy savdo'],['stock','Ombor tannarxi'],['debt','Qolgan nasiya']];
    const enabled=this.widgets();
    this.htmlFrame('Dashboard Widget Builder','<p class="ui8-hint">Dashboardda ko‘rinadigan statistik kartalarni tanlang. Tanlov shu hisob va do‘kon uchun saqlanadi.</p>'+widgets.map(([id,title])=>'<label class="ui8-choice"><input type="checkbox" data-ui8-widget="'+id+'" '+(enabled.includes(id)?'checked':'')+'><span>'+title+'</span></label>').join('')+'<button class="btn ui8-wide" type="button" id="ui8-save-widgets">Saqlash</button>');
    document.getElementById('ui8-save-widgets').onclick=()=>{
      const ids=Array.from(document.querySelectorAll('[data-ui8-widget]:checked')).map(x=>x.dataset.ui8Widget);
      this.save({widgets:ids});this.close();this.applyWidgets();toast('Dashboard kartalari saqlandi');
    };
  },
  async timeline(){
    this.htmlFrame('Activity Timeline','<p class="ui8-hint" id="ui8-activity-loading">Faoliyat tarixi yuklanmoqda…</p><div id="ui8-activity-items"></div>');
    try{
      const payload=await request('/v16/activity');
      const box=document.getElementById('ui8-activity-items');
      if(!box)return;
      const rows=payload.items||[];
      document.getElementById('ui8-activity-loading').textContent='Do‘koningizdagi so‘nggi amallar, eng yangisidan boshlab.';
      box.innerHTML=rows.length?'<div class="ui8-activity">'+rows.map(a=>'<div><span class="ui8-activity-dot"></span><strong>'+esc(a.action)+'</strong><small>'+esc(a.username||'')+' · '+esc(dt(a.created_at))+'</small></div>').join('')+'</div>':'<p class="ui8-hint">Hozircha qayd etilgan amallar yo‘q.</p>';
    }catch(e){const el=document.getElementById('ui8-activity-loading');if(el)el.textContent=e.message||'Tarixni olishda xatolik'}
  },
  alerts(){
    if(menuRole()==='superadmin'){this.close();SA6.tab='alerts';state.view='platform';render();return}
    const items=state.notifications||[];
    this.htmlFrame('Smart Notification Center','<div class="ui8-alert-tabs"><button class="ui8-filter selected" data-ui8-filter="all">Barchasi</button><button class="ui8-filter" data-ui8-filter="unread">O‘qilmagan</button><button class="ui8-filter" data-ui8-filter="read">O‘qilgan</button></div><div class="ui8-alert-list" id="ui8-alert-list"></div><button class="btn secondary ui8-wide" data-ui8="open-notifications">Xabarnomalar sahifasi</button>');
    const list=document.getElementById('ui8-alert-list');
    const draw=filter=>{
      const showing=items.filter(n=>filter==='all'||(filter==='unread'?!n.read_at:!!n.read_at));
      list.innerHTML=showing.length?showing.slice(0,40).map(n=>'<div class="ui8-alert-row"><strong>'+esc(n.title)+'</strong><small>'+esc(dt(n.created_at))+'</small><span>'+esc(n.read_at?'O‘qilgan':'Yangi')+'</span></div>').join(''):'<p class="ui8-hint">Bu bo‘limda xabar yo‘q.</p>';
    };
    draw('all');
    this.overlay.querySelectorAll('[data-ui8-filter]').forEach(b=>b.onclick=()=>{this.overlay.querySelectorAll('.ui8-filter').forEach(x=>x.classList.remove('selected'));b.classList.add('selected');draw(b.dataset.ui8Filter)});
    this.overlay.querySelector('[data-ui8="open-notifications"]').onclick=()=>{this.close();state.view='notifications';render()};
  },
  settings(){
    this.htmlFrame('MEZON ko‘rinishi','<p class="ui8-hint">Rang rejimini tanlang.</p><div class="ui8-theme-options">'+[['light','Light'],['dark','Dark'],['auto','Auto (qurilma)']].map(([id,t])=>'<button class="ui8-theme-choice '+(this.theme()===id?'selected':'')+'" data-ui8-theme="'+id+'">'+t+'</button>').join('')+'</div>');
    this.overlay.querySelectorAll('[data-ui8-theme]').forEach(b=>b.onclick=()=>this.chooseTheme(b.dataset.ui8Theme));
  },
  open(which){if(!this.allowed())return;if(which==='search')return this.search();if(which==='widgets'&&this.owner())return this.widgetsDialog();if(which==='timeline'&&this.owner())return this.timeline();if(which==='alerts')return this.alerts();if(which==='settings')return this.settings()},
  afterRender(){if(!this.allowed()){delete document.documentElement.dataset.ui8;return}this.applyTheme();this.applyWidgets()}
};
const ui8Media=window.matchMedia('(prefers-color-scheme: dark)');
if(ui8Media.addEventListener)ui8Media.addEventListener('change',()=>{if(UI8.allowed()&&UI8.theme()==='auto')UI8.applyTheme()});
document.addEventListener('keydown',event=>{
  if(event.key==='Escape'&&document.getElementById('ui8-dialog')){UI8.close();return}
  if((event.ctrlKey||event.metaKey)&&event.key.toLowerCase()==='k'&&UI8.allowed()){
    event.preventDefault();UI8.search();
  }
});
