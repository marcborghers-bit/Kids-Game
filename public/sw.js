importScripts('dienst.js','taal.js');
// Verhoog het nummer als je een nieuwe versie op de server zet.
const C='getallenstraat-v19',F=['./','index.html','manifest.webmanifest','uitleg.html','uitleg-fr.html','uitleg-en.html','uitleg.css','dienst.js','taal.js','straat.svg','kerstman.mp3','fluister.mp3','icon-180.png','icon-192.png','icon-512.png','andika-latin-400-normal.woff2','andika-latin-700-normal.woff2','baloo-2-latin-700-normal.woff2','baloo-2-latin-800-normal.woff2'];
self.addEventListener('install',e=>{self.skipWaiting();e.waitUntil(caches.open(C).then(c=>c.addAll(F.map(f=>new Request(f,{cache:'reload'})))))});
self.addEventListener('activate',e=>e.waitUntil(caches.keys().then(k=>Promise.all(k.filter(x=>x.startsWith('getallenstraat-')&&x!==C).map(x=>caches.delete(x)))).then(()=>self.clients.claim())));
// Eerst het netwerk (zo komen verbeteringen vanzelf binnen), zonder internet de bewaarde kopie.
// 'no-cache': vraag de server altijd of er iets nieuws is, anders houdt de browser de oude pagina tot 10 minuten vast.
self.addEventListener('fetch',e=>{if(e.request.method!=='GET'||new URL(e.request.url).origin!==location.origin)return;
  e.respondWith(fetch(e.request,{cache:'no-cache'}).then(r=>{if(r.ok){const c=r.clone();e.waitUntil(caches.open(C).then(x=>x.put(e.request,c)))}return r}).catch(()=>caches.match(e.request,{ignoreSearch:true}).then(r=>r||caches.match('./'))))});
// Meldingen komen zonder inhoud aan. Het toestel vraagt zelf op wie er jarig is, met de sleutel uit de bewaarde stand.
const stand=()=>new Promise((ok,no)=>{const q=indexedDB.open('getallenstraat',1);q.onupgradeneeded=()=>q.result.createObjectStore('k');q.onerror=no;
  q.onsuccess=()=>{const r=q.result.transaction('k').objectStore('k').get('stand');r.onsuccess=()=>{q.result.close();ok(r.result)};r.onerror=no}});
// de taal staat ook in de stand; wie al speelde voor er talen waren, ziet Nederlands
let taal='nl';const L=(x,...v)=>vertaal(taal,x,v);
const bericht=async()=>{const p=await stand(),sleutel=p.jarig.sleutel;taal=welkeTaal(p.taal??'nl');const r=await fetch(DIENST+'/bericht',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({sleutel})}),b=await r.json(),n=b.jarigen;
  if(!b.knuffel&&!n.length)return L`Meldingen werken op dit toestel.`;
  if(b.knuffel)return L`Je kreeg een verjaardagsknuffel! Kom je kijken?`;
  return n.length>1?L`${L`${n.slice(0,-1).join(', ')} en ${n.at(-1)}`} zijn vandaag jarig! Stuur je een knuffel?`:L`${n[0]} is vandaag jarig! Stuur je een knuffel?`};
// iPhones eisen dat elke melding iets toont, dus ook zonder antwoord van de dienst
self.addEventListener('push',e=>e.waitUntil(bericht().catch(()=>L`Er is een verjaardag in de straat! Kom je kijken?`).then(body=>self.registration.showNotification('De Getallenstraat',{body,icon:'icon-512.png',badge:'icon-180.png',lang:TAALCODE[taal],tag:'verjaardag'}))));
self.addEventListener('notificationclick',e=>{e.notification.close();e.waitUntil(self.clients.matchAll({type:'window',includeUncontrolled:true}).then(c=>c[0]?c[0].focus():self.clients.openWindow('./')))});
