const CACHE='qandolat-public-shell-4.0';
const ASSETS=['/','/static/style.css?v=4.0-install','/static/pro-ui.css?v=4.0-install','/static/app.js?v=4.0-install','/static/manifest.webmanifest','/static/qp-icon.svg','/icons/180.png','/icons/192.png','/icons/512.png','/static/offline.html'];
self.addEventListener('install',e=>e.waitUntil(caches.open(CACHE).then(c=>c.addAll(ASSETS)).then(()=>self.skipWaiting())));
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('qandolat-public-shell-')&&k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{const r=e.request,u=new URL(r.url);if(r.method!=='GET'||u.origin!==self.location.origin||u.pathname.startsWith('/api/'))return;if(r.mode==='navigate'){e.respondWith(fetch(r).catch(()=>caches.match('/static/offline.html')));return}if(ASSETS.includes(u.pathname+u.search)){e.respondWith(fetch(r).catch(()=>caches.match(r)));}});
