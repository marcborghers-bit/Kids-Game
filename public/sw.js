// Verhoog het nummer als je een nieuwe versie op de server zet.
const C='getallenstraat-v8',F=['./','index.html','manifest.webmanifest','uitleg.html','straat.svg','kerstman.mp3','icon-180.png','icon-512.png','andika-latin-400-normal.woff2','andika-latin-700-normal.woff2','baloo-2-latin-700-normal.woff2','baloo-2-latin-800-normal.woff2'];
self.addEventListener('install',e=>{self.skipWaiting();e.waitUntil(caches.open(C).then(c=>c.addAll(F.map(f=>new Request(f,{cache:'reload'})))))});
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x.startsWith('getallenstraat-')&&x!==C).map(x=>caches.delete(x)))).then(()=>self.clients.claim())));
// Eerst het netwerk (zo komen verbeteringen vanzelf binnen), zonder internet de bewaarde kopie.
// 'no-cache': vraag de server altijd of er iets nieuws is, anders houdt de browser de oude pagina tot 10 minuten vast.
self.addEventListener('fetch',e=>{if(e.request.method!=='GET'||new URL(e.request.url).origin!==location.origin)return;
  e.respondWith(fetch(e.request,{cache:'no-cache'}).then(r=>{if(r.ok){const c=r.clone();e.waitUntil(caches.open(C).then(x=>x.put(e.request,c)))}return r}).catch(()=>caches.match(e.request,{ignoreSearch:true}).then(r=>r||caches.match('./'))))});
