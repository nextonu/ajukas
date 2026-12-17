// Ajukase service worker: leht töötab ka ilma internetita.
// Alati proovitakse enne võrku (nii tulevad uuendused kohe), võrgu puudumisel antakse viimane salvestatud versioon.
const CACHE = 'ajukas-v1';
// 'ajukas-audio': audioraamatu allalaaditud peatükid (leht haldab ise), seda ei kustutata
// 'ajukas-seaded': tunni teavituse jaoks valitud rühmad (leht kirjutab, siin loetakse)
const CORE = ['./', 'index.html', 'manifest.webmanifest', 'icon-192.png', 'icon-512.png', 'apple-touch-icon.png', 'og.png', 'qr.svg', 'tunniplaan.json', 'louna.json'];

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(CORE)).then(() => self.skipWaiting()));
});

self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE && k !== 'ajukas-audio' && k !== 'ajukas-seaded').map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});

self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return; // Firebase, Edupage jm käivad otse
  e.respondWith(
    // no-cache: küsi serverilt alati üle, kas fail on muutunud (muidu võib brauser 10 min vana koopiat näidata)
    fetch(req, { cache: 'no-cache' }).then((res) => {
      if (res.ok) { const copy = res.clone(); caches.open(CACHE).then((c) => c.put(req, copy)); }
      return res;
    }).catch(() => caches.match(req, { ignoreSearch: true }).then((hit) => hit || (req.mode === 'navigate' ? caches.match('./') : undefined)))
  );
});

// Audioraamatu taustal allalaadimine (Background Fetch): valmis peatükid vahemällu 'ajukas-audio'
async function keepAudio(e) {
  const c = await caches.open('ajukas-audio');
  let n = 0;
  for (const r of await e.registration.matchAll()) {
    try {
      const res = await r.responseReady;
      if (res && res.status === 200) {
        await c.put(r.request.url, new Response(res.body, { headers: res.headers.get('Content-Length') ? { 'Content-Type': 'audio/mpeg', 'Content-Length': res.headers.get('Content-Length') } : { 'Content-Type': 'audio/mpeg' } }));
        n++;
      }
    } catch (x) {}
  }
  for (const cl of await self.clients.matchAll({ includeUncontrolled: true })) cl.postMessage({ type: 'ajukas-audio' });
  return n;
}
self.addEventListener('backgroundfetchsuccess', (e) => {
  e.waitUntil(keepAudio(e).then(() => e.updateUI({ title: 'Audioraamat on alla laaditud ✓' })));
});
self.addEventListener('backgroundfetchfail', (e) => {
  e.waitUntil(keepAudio(e).then((n) => e.updateUI({ title: n ? 'Osa peatükke laaditi alla (' + n + ')' : 'Allalaadimine ebaõnnestus' })));
});
// peatatud: juba valmis peatükid jäävad alles
self.addEventListener('backgroundfetchabort', (e) => { e.waitUntil(keepAudio(e)); });
self.addEventListener('backgroundfetchclick', (e) => {
  e.waitUntil(self.clients.matchAll({ type: 'window' }).then((l) => (l.length ? l[0].focus() : self.clients.openWindow('./#dorian'))));
});

// --- Tunni teavitus: server saadab järgmise tunni kõik variandid, siin valitakse sinu rühma oma ---
async function ryhmad() {
  try { const r = await (await caches.open('ajukas-seaded')).match('ryhmad'); return r ? await r.json() : []; } catch (x) { return []; }
}
async function naitaTundi(d) {
  const k = Array.isArray(d && d.k) ? d.k : [];
  if (!k.length) return;
  const my = await ryhmad();
  let list = k.filter((x) => !x.g || my.indexOf(x.g) >= 0);
  if (!list.length) list = k; // rühm valimata: näita kõiki variante
  const ruum = (r) => (/^\d/.test(r) ? 'ruum ' + r : r);
  const alg = String(d.alg || '').replace(':', '.');
  let title, body;
  if (list.length === 1) {
    title = 'Järgmine tund: ' + ruum(list[0].r);
    body = list[0].s + (alg ? ' · algab ' + alg : '');
  } else {
    title = 'Järgmine tund' + (alg ? ' algab ' + alg : '');
    body = list.map((x) => x.s + ': ' + ruum(x.r)).join('\n');
  }
  await self.registration.showNotification(title, { body, tag: 'ajukas-tund', renotify: true, icon: 'icon-192.png', badge: 'icon-192.png', lang: 'et' });
}
self.addEventListener('push', (e) => {
  let d = null;
  try { d = e.data.json(); } catch (x) {}
  if (d && d.t === 'tund') e.waitUntil(naitaTundi(d));
});
// leht küsib näidist (seaded → „Näita näidist”)
self.addEventListener('message', (e) => {
  if (e.data && e.data.type === 'tund-proov') e.waitUntil(naitaTundi(e.data.d));
});
self.addEventListener('notificationclick', (e) => {
  e.notification.close();
  if (e.notification.tag !== 'ajukas-tund') return;
  e.waitUntil(self.clients.matchAll({ type: 'window' }).then((l) => (l.length ? l[0].focus() : self.clients.openWindow('./'))));
});
