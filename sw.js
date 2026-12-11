// Service worker : l'app s'ouvre sans réseau. Réseau d'abord, repli sur le cache.
var V = 'gi-sorties-v19';
var COQUILLE = ['./', 'index.html', 'style.css', 'app.js', 'classer.js', 'manifest.webmanifest', 'lib/leaflet.js', 'lib/leaflet.css',
  'icons/icon-192.png', 'data/communes.json', 'data/sorties.json', 'data/offices.json', 'data/lieux.json'];
self.addEventListener('install', function (e) {
  e.waitUntil(caches.open(V).then(function (c) { return c.addAll(COQUILLE); }).then(function () { return self.skipWaiting(); }));
});
self.addEventListener('activate', function (e) {
  e.waitUntil(caches.keys().then(function (ks) {
    return Promise.all(ks.filter(function (k) { return k !== V; }).map(function (k) { return caches.delete(k); }));
  }).then(function () { return self.clients.claim(); }));
});
self.addEventListener('fetch', function (e) {
  if (e.request.method !== 'GET') return;
  var u = new URL(e.request.url);
  if (u.hostname.indexOf('tile.openstreetmap.org') !== -1) return;
  e.respondWith(fetch(e.request, { cache: 'no-cache' }).then(function (r) {
    if (r.ok) { var c = r.clone(); caches.open(V).then(function (k) { k.put(e.request, c); }); }
    return r;
  }).catch(function () { return caches.match(e.request); }));
});
