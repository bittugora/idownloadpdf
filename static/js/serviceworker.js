/* OpenLovePDF service worker — offline shell, never caches uploads or API POSTs. */
const VERSION = 'idownloadpdf-v4';
const APP_SHELL = [
  '/',
  '/offline/',
  '/static/css/main.css',
  '/static/css/modern.css',
  '/static/css/brand.css',
  '/static/css/blog.css',
  '/static/css/monetization.css',
  '/static/css/responsive.css',
  '/static/js/main.js',
  '/static/js/theme-switcher.js',
  '/static/js/pwa.js',
  '/static/js/monetization.js',
  '/static/img/favicon.ico',
  '/static/img/brand/idownloadpdf-192.png',
  '/static/img/brand/idownloadpdf-512.png',
  '/static/img/brand/idownloadpdf-icon.svg'
];

self.addEventListener('install', (event) => {
  self.skipWaiting();
  event.waitUntil(
    caches.open(VERSION).then((cache) =>
      // Individual failures must not abort the whole install.
      Promise.allSettled(APP_SHELL.map((url) => cache.add(url)))
    )
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((key) => key !== VERSION).map((key) => caches.delete(key))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const request = event.request;
  if (request.method !== 'GET') return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;
  // Never cache authenticated, payment or conversion endpoints.
  if (/^\/(admin|account|pricing|monetization|login|signup|logout|paywall)\b/.test(url.pathname)) return;

  if (request.mode === 'navigate') {
    event.respondWith(
      fetch(request)
        .then((response) => {
          const copy = response.clone();
          caches.open(VERSION).then((cache) => cache.put(request, copy));
          return response;
        })
        .catch(() =>
          caches.match(request).then((cached) => cached || caches.match('/offline/'))
        )
    );
    return;
  }

  // JavaScript/CSS must update immediately after a deploy; stale app JS was
  // serving an old paywall gate. Network-first for code, cache-first for media.
  const isCode = /\.(?:js|css)$/.test(url.pathname);
  if (isCode) {
    event.respondWith(
      fetch(request)
        .then((response) => {
          if (response.ok && response.type === 'basic') {
            const copy = response.clone();
            caches.open(VERSION).then((cache) => cache.put(request, copy));
          }
          return response;
        })
        .catch(() => caches.match(request))
    );
    return;
  }

  // Other static assets: cache-first, then network with a background refresh.
  event.respondWith(
    caches.match(request).then((cached) => {
      const network = fetch(request)
        .then((response) => {
          if (response.ok && response.type === 'basic') {
            const copy = response.clone();
            caches.open(VERSION).then((cache) => cache.put(request, copy));
          }
          return response;
        })
        .catch(() => cached);
      return cached || network;
    })
  );
});
