// Keeps the app and the ghat bends usable without phone signal.
// Live data is never answered from the cache: old "live" data would be dangerous.
const CACHE = "navisense-v1";
const OFFLINE_DATA = ["/api/ghats/offline-pack", "/api/places", "/api/roads"];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((c) => c.addAll(["/", "/icon.svg", "/karnataka.json"])));
  self.skipWaiting();
});
self.addEventListener("activate", (event) => {
  event.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))));
  self.clients.claim();
});
self.addEventListener("fetch", (event) => {
  const { request } = event;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== location.origin) return;
  const isData = OFFLINE_DATA.includes(url.pathname);
  if (url.pathname.startsWith("/api/") && !isData) return;

  const store = (response) => {
    if (response.ok) { const copy = response.clone(); caches.open(CACHE).then((c) => c.put(request.mode === "navigate" ? "/" : request, copy)); }
    return response;
  };
  if (request.mode === "navigate") {
    event.respondWith(fetch(request).then(store).catch(() => caches.match("/")));
  } else if (isData) {
    event.respondWith(fetch(request).then(store).catch(() => caches.match(request).then((r) => r || Response.error())));
  } else {
    event.respondWith(caches.match(request).then((r) => r || fetch(request).then(store)));
  }
});
