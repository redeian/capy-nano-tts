/* Capy Nano TTS offline cache. Bump CACHE_NAME when shipped assets change. */
const CACHE_NAME = "capy-nano-tts-0.3.0-10";
const SCOPE = self.registration.scope;

const PRECACHE = [
  "index.html",
  "about.html",
  "app-v03.js",
  "feedback.js",
  "show.js",
  "assets/hero-capy.jpg",
  "audio/compare/v022_mix.mp3",
  "audio/compare/v022_th.mp3",
  "audio/compare/v022_en.mp3",
  "audio/compare/v03_mix.mp3",
  "audio/compare/v03_th.mp3",
  "audio/compare/v03_en.mp3",
  "prompts.json",
  "styles-v03.css",
  "assets/markdigital-logo.png",
  "capy/worker.js",
  "capy/index.js",
  "capy/engine.js",
  "capy/lexicon.js",
  "capy/normalize.js",
  "capy/pauses.js",
  "capy/thai.js",
  "capy/english.js",
  "capy/numbers-en.js",
  "capy/model.bin",
  "capy/text.bin.gz",
];

const PRECACHE_URLS = PRECACHE.map((path) => new URL(path, SCOPE).href);

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE_NAME)
      .then((cache) => cache.addAll(PRECACHE_URLS.map((u) => new Request(u, { cache: "reload" }))))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(
          keys
            .filter((key) => key.startsWith("capy-nano-tts-") && key !== CACHE_NAME)
            .map((key) => caches.delete(key))
        )
      )
      .then(() => self.clients.claim())
  );
});

async function networkFirst(request, cache) {
  try {
    const response = await fetch(request);
    if (response && response.ok) {
      cache.put(request, response.clone()).catch(() => {});
    }
    return response;
  } catch (err) {
    const cached = await cache.match(request);
    if (cached) return cached;
    return cache.match(new URL("index.html", SCOPE).href);
  }
}

async function cacheFirst(request, cache) {
  const cached = await cache.match(request, { ignoreSearch: true });
  if (cached) return cached;
  const response = await fetch(request);
  if (response && response.ok) {
    cache.put(request, response.clone()).catch(() => {});
  }
  return response;
}

self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;

  event.respondWith(
    caches.open(CACHE_NAME).then((cache) => {
      if (request.mode === "navigate") return networkFirst(request, cache);
      return cacheFirst(request, cache);
    })
  );
});
