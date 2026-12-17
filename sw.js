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

// --- Tunni teavitus: server saadab klassi järgmise tunni kõik variandid, siin valitakse sinu rühma oma ---
async function valik(klass) { // { v: minu rühmad, e: rühmad, kus ma ei käi }
  try {
    const r = await (await caches.open('ajukas-seaded')).match('ryhmad'), o = r ? await r.json() : null;
    if (o && !Array.isArray(o) && o.k === klass) return { v: o.v || [], e: o.e || [] };
  } catch (x) {}
  return { v: [], e: [] };
}
async function naitaTundi(d) {
  if (!Array.isArray(d && d.k) || !d.k.length) return;
  const my = await valik(d.c);
  const k = d.k.filter((x) => !x.m || my.e.indexOf(x.m) < 0); // m: ainult kitsale või laiale matemaatikale (KÕR)
  const g = (x) => [].concat(x.g || []);
  const minu = k.filter((x) => g(x).some((n) => my.v.indexOf(n) >= 0));
  const terve = k.filter((x) => !g(x).length);
  const teadmata = k.filter((x) => g(x).length && !g(x).some((n) => my.v.indexOf(n) >= 0 || my.e.indexOf(n) >= 0));
  // minu rühma tund > terve klassi tund; vastamata valiku korral näita kõiki variante
  const list = minu.length ? minu : terve.concat(teadmata);
  const ruum = (r) => (!r ? 'ruumi pole kirjas' : /^\d/.test(r) ? 'ruum ' + r : r);
  const alg = String(d.alg || '').replace(':', '.');
  let title, body;
  if (!list.length) {
    title = 'Järgmisel tunnil sul tundi pole';
    body = alg ? 'Tund algaks ' + alg : '';
  } else if (list.length === 1) {
    title = 'Järgmine tund: ' + (list[0].r ? ruum(list[0].r) : list[0].s);
    body = (list[0].r ? list[0].s : 'Ruumi pole tunniplaanis') + (alg ? ' · algab ' + alg : '');
  } else {
    title = 'Järgmine tund' + (alg ? ' algab ' + alg : '');
    body = list.map((x) => (list.filter((y) => y.s === x.s).length > 1 && g(x).length ? g(x).join(', ') : x.s) + ': ' + ruum(x.r)).join('\n');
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
