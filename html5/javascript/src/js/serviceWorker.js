/** Precache and serve the app shell for offline use. */
const CACHE_PREFIX = `piano-keyboard:${self.registration.scope}:`;
const CACHE_NAME = `${CACHE_PREFIX}v29`;
const ASSETS = Object.freeze([
  "./",
  "./index.html",
  "./manifest.webmanifest",
  "./css/styles.css",
  "./js/app.js",
  "./js/data/songs.js",
  "./js/domain/pianoModel.js",
  "./js/services/audioEngine.js",
  "./js/services/autoplayScheduler.js",
  "./js/services/offlineSupport.js",
  "./js/ui/keyboardView.js",
  "./js/ui/settingsView.js",
  "./img/icons/favicon.ico",
  "./img/icons/pianokeyboard192.png",
  "./img/icons/pianokeyboard512.png",
  "./img/oliver_piano.jpg",
]);

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE_NAME).then((cache) => cache.addAll(ASSETS)));
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((names) =>
        Promise.all(
          names
            .filter((name) => name.startsWith(CACHE_PREFIX) && name !== CACHE_NAME)
            .map((name) => caches.delete(name)),
        ),
      ),
  );
});

self.addEventListener("fetch", (event) => {
  if (event.request.method !== "GET") return;
  event.respondWith(
    caches
      .open(CACHE_NAME)
      .then((cache) => cache.match(event.request))
      .then((response) => response || fetch(event.request)),
  );
});
