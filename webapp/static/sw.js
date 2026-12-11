// Optik Form Okuyucu - service worker.
// Uygulama kabuğunu (sayfa, stil, betik, ikon) önbellekte tutar ki ana ekrandan hızlı açılsın.
// Puanlama ve sonuçlar her zaman sunucudan gelir; bunlar asla önbelleğe alınmaz.
const CACHE = "ofo-shell-v1";
const SHELL = [
  "/mobil",
  "/static/style.css",
  "/static/mobile.css",
  "/static/mobile.js",
  "/static/icons/icon-192.png",
  "/static/icons/icon-512.png",
  "/manifest.webmanifest",
];

self.addEventListener("install", event => {
  event.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", event => {
  event.waitUntil(caches.keys()
    .then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener("fetch", event => {
  const req = event.request;
  const url = new URL(req.url);
  if (req.method !== "GET" || url.origin !== self.location.origin) return;
  if (!SHELL.includes(url.pathname)) return;          // API, sonuçlar, görseller: doğrudan ağ
  // Önce ağ (her zaman güncel sürüm), ağ yoksa önbellek
  event.respondWith(
    fetch(req)
      .then(res => { const copy = res.clone(); caches.open(CACHE).then(c => c.put(req, copy)); return res; })
      .catch(() => caches.match(req))
  );
});
