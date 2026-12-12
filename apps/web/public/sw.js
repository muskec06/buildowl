// Offline shell (D-119): the app shell and the reference data a phone on site needs to open
// the app without a connection (who am I, menu/projects, cost codes, locations, work items).
// Other API answers are never cached; writes go through the app's offline queue.
const CACHE = "buildowl-shell-v3";
const API_CACHE = "buildowl-api-v1";
const SHELL = ["/", "/manifest.webmanifest", "/icon.svg"];
const REFERENCE = [
  /^\/api\/v1\/auth\/me$/,
  /^\/api\/v1\/shell$/,
  /^\/api\/v1\/cost-codes$/,
  /^\/api\/v1\/projects\/[^/]+\/(locations|work-items)$/,
];

// The entry script and styles are loaded before this worker controls the page, so take them
// from index.html at install: the app then opens offline after its first visit.
async function precache() {
  const cache = await caches.open(CACHE);
  await cache.addAll(SHELL);
  const html = await (await cache.match("/")).text();
  const assets = [...html.matchAll(/(?:src|href)="(\/assets\/[^"]+)"/g)].map((m) => m[1]);
  await cache.addAll(assets);
}

self.addEventListener("install", (event) => {
  event.waitUntil(precache());
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE && k !== API_CACHE).map((k) => caches.delete(k)))),
  );
  self.clients.claim();
});

// Sign-out: the next user of this device must not see the previous user's data.
self.addEventListener("message", (event) => {
  if (event.data?.type === "clear-api") event.waitUntil(caches.delete(API_CACHE));
});

function networkFirst(request, cacheName, fallback) {
  return fetch(request)
    .then((response) => {
      if (response.ok) {
        const copy = response.clone();
        void caches.open(cacheName).then((c) => c.put(request, copy));
      }
      return response;
    })
    .catch(() =>
      caches.match(request, { ignoreVary: true }).then(async (hit) => hit ?? (await fallback?.()) ?? Response.error()),
    );
}

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET" || url.origin !== self.location.origin) return;
  if (url.pathname.startsWith("/api/")) {
    if (REFERENCE.some((re) => re.test(url.pathname))) event.respondWith(networkFirst(event.request, API_CACHE));
    return;
  }
  // Network first; fall back to cache (navigation falls back to the shell).
  event.respondWith(
    networkFirst(event.request, CACHE, () => (event.request.mode === "navigate" ? caches.match("/") : undefined)),
  );
});
