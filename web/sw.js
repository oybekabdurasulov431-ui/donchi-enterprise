/* MEZON safe offline shell; no auth API responses or user data cached. */
const CACHE='mezon-enterprise-qandolat3-20261210-v13';
const SHELL=[
  '/mezon4.js?v=qandolat-3-20261210-r2',
  '/sector-ui.js?v=qandolat-3-20261210-r2',
  '/superadmin6.js?v=qandolat-3-20261210-r2',
  '/app.js?v=qandolat-3-20261210-r2',
  '/mezon-ui10.css?v=qandolat-3-20261210-r2',
  '/icon.svg?v=mezon-icon-20261209',
  '/manifest.webmanifest?v=mezon-icon-20261209',
  '/mezon4.js?v=workforce-pro-20261208',
  '/superadmin6.js?v=6.1-alerts',
  '/ui8.js?v=8.0-20261203',
  '/app.js?v=workforce-pro-20261208',
  '/dashboard-v3.css?v=3.0.0',
  '/ui8.css?v=8.0-20261203',
  '/emerald-premium9.css?v=9.0-20261206',
  '/icon.svg?v=mezon-8.0-20261203',
  '/v5.js?v=1.1.0',
  '/premium.css?v=2.0.0',
  '/pwa-install.js?v=8.1-bot-requests-20261204',
  '/pwa-install.js?v=2.0.0',
  '/icon-192.png?v=mezon-icon-20261209',
  '/icon-512.png?v=mezon-icon-20261209',
  '/', '/index.html', '/app/', '/platform/', '/platform/settings.html',
  '/site/','/site/style.css',
  '/style.css?v=2.0.0', '/premium.css?v=2.1.0',
  '/app.js?v=ui10-20261208c','/mezon5.js?v=5.0','/kilyonka-pro.js?v=1.0','/sector-ui.js?v=mezon-sectors-1','/mezon4.js?v=4.0-dev','/mezon-pro.js?v=pro-1.7','/mezon-ui10.js?v=10.5','/mezon-ui10.css?v=10.6','/feed-panel.js?v=mezon-feed-1','/v5.js?v=1.2.0','/pwa-install.js?v=mezon-20261129',
  '/superadmin6.js?v=6.2-bot-requests-20261204','/superadmin6.css?v=6.1-alerts','/platform-admin.js?v=8.1-bot-requests-20261204','/platform-admin.css?v=8.1-bot-requests-20261204',
  '/ui8.js?v=8.0','/ui8.css?v=8.0','/platform/settings.js?v=1.3.0','/icon.svg','/mezon-logo.svg','/mezon-brand.css?v=classic-green-20261129','/manifest.webmanifest'
];
self.addEventListener('install',event=>{
  event.waitUntil(caches.open(CACHE)
    .then(cache=>cache.addAll(SHELL))
    .then(()=>self.skipWaiting()));
});
self.addEventListener('activate',event=>{
  event.waitUntil(caches.keys().then(keys=>Promise.all(
    keys.filter(key=>(key.startsWith('donchi-enterprise-')||key.startsWith('mezon-enterprise-'))&&key!==CACHE)
      .map(key=>caches.delete(key))
  )).then(()=>self.clients.claim()));
});
self.addEventListener('fetch',event=>{
  const req=event.request,url=new URL(req.url);
  if(url.origin!==self.location.origin || req.method!=='GET' ||
     url.pathname.startsWith('/api/') || req.headers.has('Authorization'))return;
  // HTML and code must try the network first to avoid a stale application.
  const networkFirst=req.mode==='navigate'||/\.(js|css)$/.test(url.pathname);
  if(networkFirst){
    event.respondWith(fetch(req,{cache:'no-cache'}).catch(async()=>{
      const cached=await caches.match(req,{ignoreSearch:false});
      return cached||Response.error();
    }));
  } else if(SHELL.some(path=>new URL(path,self.location.origin).pathname===url.pathname)){
    event.respondWith(caches.match(req,{ignoreSearch:false}).then(
      cached=>cached||fetch(req)
    ));
  }
});
