// XaIA: primero intenta la red (así siempre ves la última versión);
// si no hay conexión, usa la copia guardada de la interfaz.
// Las llamadas a la IA (/chat, /vision, /status...) nunca se guardan.
const CACHE_NAME = "xaia-v2";

const ARCHIVOS = [
    "./",
    "./index.html",
    "./manifest.json",
    "./icons/icon-192.png",
    "./icons/icon-512.png"
];

self.addEventListener("install", event => {
    event.waitUntil(
        caches.open(CACHE_NAME).then(cache => cache.addAll(ARCHIVOS))
    );
    self.skipWaiting();
});

self.addEventListener("activate", event => {
    event.waitUntil(
        caches.keys().then(nombres => Promise.all(
            nombres.filter(n => n !== CACHE_NAME).map(n => caches.delete(n))
        ))
    );
    self.clients.claim();
});

self.addEventListener("fetch", event => {
    const url = new URL(event.request.url);
    const esInterfaz =
        event.request.method === "GET" &&
        url.origin === self.location.origin &&
        ARCHIVOS.some(a => url.pathname.endsWith(a.replace("./", "/")));

    if (!esInterfaz) return; // la IA va siempre directa a la red

    event.respondWith(
        fetch(event.request)
            .then(respuesta => {
                const copia = respuesta.clone();
                caches.open(CACHE_NAME).then(c => c.put(event.request, copia));
                return respuesta;
            })
            .catch(() => caches.match(event.request))
    );
});
