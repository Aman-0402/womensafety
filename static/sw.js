// Offline support. Pages are never cached: they hold personal data.
const CACHE = "safety-v2";
const OFFLINE = "/static/offline.html";
const ESSENTIAL = [
    OFFLINE,
    "/static/css/style.css",
    "/static/fonts/plus-jakarta-sans-800.woff2",
    "/static/fonts/inter-400.woff2",
    "/static/fonts/inter-600.woff2"
];

self.addEventListener("install", function (event) {
    event.waitUntil(caches.open(CACHE).then(function (cache) { return cache.addAll(ESSENTIAL); }));
    self.skipWaiting();
});

self.addEventListener("activate", function (event) {
    event.waitUntil(caches.keys().then(function (names) {
        return Promise.all(names.filter(function (name) { return name !== CACHE; })
            .map(function (name) { return caches.delete(name); }));
    }).then(function () { return self.clients.claim(); }));
});

self.addEventListener("fetch", function (event) {
    const request = event.request;
    const url = new URL(request.url);
    if (request.method !== "GET" || url.origin !== self.location.origin) return;

    if (request.mode === "navigate") {
        event.respondWith(fetch(request).catch(function () { return caches.match(OFFLINE); }));
    } else if (ESSENTIAL.includes(url.pathname)) {
        // Network first, so updates show up; the saved copy covers being offline.
        event.respondWith(fetch(request).then(function (response) {
            if (response.ok) {
                const copy = response.clone();
                caches.open(CACHE).then(function (cache) { cache.put(url.pathname, copy); });
            }
            return response;
        }).catch(function () { return caches.match(url.pathname); }));
    }
});
