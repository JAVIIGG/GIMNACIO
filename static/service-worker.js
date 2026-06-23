// =========================================================================
// service-worker.js - Service Worker de la PWA del Gimnasio
//
// Estrategia:
//   - Assets estáticos (CSS, JS, íconos, manifest) -> cache-first, para que
//     la app cargue rápido y funcione aunque no haya internet.
//   - Peticiones a /api/ -> SIEMPRE van a la red (network-only). Nunca se
//     cachean, porque son datos en vivo (asistencia, pagos, sesión) y
//     servir una versión vieja desde caché causaría errores graves
//     (ej. mostrar una membresía vencida como vigente).
//   - Páginas HTML -> network-first con fallback a caché, para que si no
//     hay internet al menos se muestre la última versión vista.
// =========================================================================

const NOMBRE_CACHE = "gimnasio-cache-v1";

const ASSETS_ESTATICOS = [
  "/static/css/estilos.css",
  "/static/js/principal.js",
  "/static/js/registro.js",
  "/static/js/admin_login.js",
  "/static/js/admin_panel.js",
  "/static/js/login_usuario.js",
  "/static/js/verificar.js",
  "/static/js/recuperar.js",
  "/static/icons/icon-192.png",
  "/static/icons/icon-512.png",
  "/manifest.json",
];

self.addEventListener("install", (evento) => {
  evento.waitUntil(
    caches.open(NOMBRE_CACHE).then((cache) => cache.addAll(ASSETS_ESTATICOS))
  );
  self.skipWaiting();
});

self.addEventListener("activate", (evento) => {
  evento.waitUntil(
    caches.keys().then((nombresCache) =>
      Promise.all(
        nombresCache
          .filter((nombre) => nombre !== NOMBRE_CACHE)
          .map((nombre) => caches.delete(nombre))
      )
    )
  );
  self.clients.claim();
});

self.addEventListener("fetch", (evento) => {
  const url = new URL(evento.request.url);

  // 1) Nunca cachear la API: siempre red, datos en vivo.
  if (url.pathname.startsWith("/api/")) {
    evento.respondWith(fetch(evento.request));
    return;
  }

  // 2) Assets estáticos: cache-first.
  if (url.pathname.startsWith("/static/") || url.pathname === "/manifest.json") {
    evento.respondWith(
      caches.match(evento.request).then((respuestaCache) => {
        return respuestaCache || fetch(evento.request).then((respuestaRed) => {
          return caches.open(NOMBRE_CACHE).then((cache) => {
            cache.put(evento.request, respuestaRed.clone());
            return respuestaRed;
          });
        });
      })
    );
    return;
  }

  // 3) Páginas HTML (navegación): network-first con fallback a caché.
  if (evento.request.mode === "navigate") {
    evento.respondWith(
      fetch(evento.request)
        .then((respuestaRed) => {
          caches.open(NOMBRE_CACHE).then((cache) => cache.put(evento.request, respuestaRed.clone()));
          return respuestaRed;
        })
        .catch(() => caches.match(evento.request))
    );
  }
});
