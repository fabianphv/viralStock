const CACHE = "viralstock-public-v2";
const PUBLIC_DATA = "/pwa/datos-publicos.json";
const SHELL = [
  "/static/offline.html", "/static/offline.js", "/static/viralstock.css",
  "/static/discovery.css",
  "/static/brand.svg", "/static/pwa-192.png", "/static/pwa-512.png",
];
const PUBLIC_PAGES = new Set([
  "/", "/ahorro/", "/ahorro/mayoristas/", "/ahorro/supermercados/",
  "/ahorro/supermercados/historico/", "/negocios/", "/negocios/radar/",
  "/negocios/demanda-publica/", "/negocios/escenarios-de-mercado/",
]);

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) =>
    cache.addAll(SHELL.map((url) => new Request(url, {credentials: "omit"}))),
  ));
});

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    const names = await caches.keys();
    await Promise.all(names.filter((name) => name.startsWith("viralstock-public-") && name !== CACHE)
      .map((name) => caches.delete(name)));
    await self.clients.claim();
  })());
});

async function publicData() {
  const cache = await caches.open(CACHE);
  try {
    const response = await fetch(PUBLIC_DATA, {credentials: "omit", redirect: "error", cache: "no-store"});
    if (response.ok && response.headers.get("X-ViralStock-Public") === "1"
      && response.headers.get("Content-Type")?.startsWith("application/json")) {
      await cache.put(PUBLIC_DATA, response.clone());
      return response;
    }
  } catch {
    // Solo se consulta la copia explícitamente pública.
  }
  return await cache.match(PUBLIC_DATA) || Response.error();
}

self.addEventListener("fetch", (event) => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin) return;

  if (url.pathname === PUBLIC_DATA && !url.search) {
    event.respondWith(publicData());
  } else if (!url.search && SHELL.includes(url.pathname)) {
    event.respondWith(caches.open(CACHE).then(async (cache) =>
      await cache.match(url.pathname) || await fetch(request),
    ));
  } else if (request.mode === "navigate" && PUBLIC_PAGES.has(url.pathname)) {
    event.respondWith(fetch(request).catch(async () => {
      const cache = await caches.open(CACHE);
      return await cache.match("/static/offline.html") || Response.error();
    }));
  }
});

