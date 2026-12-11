// Optik Form Okuyucu - service worker.
// Uygulama kabuğunu (sayfa, stil, betik, ikon) önbellekte tutar ki ana ekrandan hızlı açılsın.
// Puanlama ve sonuçlar her zaman sunucudan gelir; bunlar asla önbelleğe alınmaz.
const CACHE = "ofo-shell-v3";
const LIBS = "ofo-libs-v1";   // Pyodide, NumPy, OpenCV, pdf.js (internetsiz mod): büyük, nadiren değişir
// Statik kopyada (python main.py build-mobile) sayfa "sw.js?static=1" ile kaydedilir; adresler kapsama göreli.
const STATIC = new URL(self.location.href).searchParams.has("static");
const SHELL_REL = STATIC
  ? ["./", "index.html", "static/style.css", "static/mobile.css", "static/mobile.js", "static/offline-worker.js",
     "static/icons/icon-192.png", "static/icons/icon-512.png", "manifest.webmanifest", "omr.zip",
     "form/bos_form_40.pdf", "form/bos_form_20.pdf", "form/bos_form_30.pdf"]
  : ["mobil", "static/style.css", "static/mobile.css", "static/mobile.js", "static/offline-worker.js",
     "offline/omr.zip", "static/icons/icon-192.png", "static/icons/icon-512.png", "manifest.webmanifest"];
const SHELL = SHELL_REL.map(p => new URL(p, self.registration.scope).pathname);

self.addEventListener("install", event => {
  event.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", event => {
  event.waitUntil(caches.keys()
    .then(keys => Promise.all(keys.filter(k => k !== CACHE && k !== LIBS).map(k => caches.delete(k))))
    .then(() => self.clients.claim()));
});

self.addEventListener("fetch", event => {
  const req = event.request;
  const url = new URL(req.url);
  if (req.method !== "GET") return;
  if (url.origin !== self.location.origin) {
    // CDN kütüphaneleri: önce önbellek (sürüm numarası adreste olduğu için içerik değişmez)
    if (/cdn\.jsdelivr\.net\/(pyodide|npm\/pdfjs-dist)/.test(req.url)) {
      event.respondWith(caches.open(LIBS).then(async c => {
        const hit = await c.match(req);
        if (hit) return hit;
        const res = await fetch(req);
        if (res.ok) c.put(req, res.clone());
        return res;
      }));
    }
    return;
  }
  if (!SHELL.includes(url.pathname)) return;          // API, sonuçlar, görseller: doğrudan ağ
  // Önce ağ (her zaman güncel sürüm), ağ yoksa önbellek
  event.respondWith(
    fetch(req)
      .then(res => { const copy = res.clone(); caches.open(CACHE).then(c => c.put(req, copy)); return res; })
      .catch(() => caches.match(req))
  );
});
