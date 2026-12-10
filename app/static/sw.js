const CACHE='qandolat-public-shell-2.1.2';
const ASSETS=['/','/static/style.css?v=2.1-polished','/static/pro-ui.css?v=2.1-polished','/static/app.js?v=2.1-polished','/static/manifest.webmanifest','/static/qp-icon.svg','/static/offline.html'];
self.addEventListener('install',e=>e.waitUntil(caches.open(CACHE).then(c=>c.addAll(ASSETS)).then(()=>self.skipWaiting())));
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(keys=>Promise.all(keys.filter(k=>k.startsWith('qandolat-public-shell-')&&k!==CACHE).map(k=>caches.delete(k)))).then(()=>self.clients.claim())));
self.addEventListener('fetch',e=>{const r=e.request,u=new URL(r.url);if(r.method!=='GET'||u.origin!==self.location.origin||u.pathname.startsWith('/api/'))return;if(r.mode==='navigate'){e.respondWith(fetch(r).catch(()=>caches.match('/static/offline.html')));return}if(ASSETS.includes(u.pathname+u.search)){e.respondWith(fetch(r).catch(()=>caches.match(r)));}});
