/* Capy Nano TTS offline cache. Bump CACHE_NAME when shipped assets change. */
const CACHE_NAME = "capy-nano-tts-v025-20261230-listen";
const SCOPE = self.registration.scope;

const PRECACHE = [
  "index.html",
  "app.js",
  "phrase-split.js",
  "styles.css",
  "favicon.svg",
  "assets/hero-banner.jpg",
  "assets/markdigital-logo.png",
  "model/capy_nano_tts_stream_int8_min_perrow.onnx",
  "model/voices/clean_male.bin",
  "model/voices/clean_female.bin",
  "model/vocab.json",
  "model/prompt_ids.json",
  "vendor/onnxruntime-web/ort.min.js",
  "vendor/onnxruntime-web/ort-wasm-simd-threaded.wasm",
  "vendor/onnxruntime-web/ort-wasm-simd-threaded.mjs",
  "vendor/makham-g2p/g2p.js",
  "vendor/makham-g2p/normalizer.js",
  "vendor/makham-g2p/tokenizer.js",
  "vendor/makham-g2p/dict.json",
];

const PRECACHE_URLS = PRECACHE.map((path) => new URL(path, SCOPE).href);

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE_NAME)
      .then((cache) => cache.addAll(PRECACHE_URLS))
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
