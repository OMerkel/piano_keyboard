/** Precache and serve the app shell for offline use. */
const CACHE_PREFIX = `piano-keyboard:${self.registration.scope}:`;
const CACHE_NAME = `${CACHE_PREFIX}v32-95e0c34993ec0a46`;
const MIDI_DIRECTORY = new URL("asset/midi/", self.registration.scope);
const MIDI_INDEX = new URL("manifest.json", MIDI_DIRECTORY);
const ASSETS = Object.freeze([
  "./",
  "./index.html",
  "./manifest.webmanifest",
  "./css/styles.css",
  "./js/app.js",
  "./js/domain/pianoModel.js",
  "./js/services/audioEngine.js",
  "./js/services/autoplayScheduler.js",
  "./js/services/midiParser.js",
  "./js/services/offlineSupport.js",
  "./js/services/songCatalog.js",
  "./js/ui/keyboardView.js",
  "./js/ui/settingsView.js",
  "./img/icons/favicon.ico",
  "./img/icons/pianokeyboard192.png",
  "./img/icons/pianokeyboard512.png",
  "./img/oliver_piano.jpg",
]);

/**
 * Precaches the app and every indexed MIDI file as one offline release.
 */
async function precache() {
  const response = await fetch(MIDI_INDEX);
  if (!response.ok) {
    throw new Error(`Could not load MIDI index (HTTP ${response.status}).`);
  }
  const names = await response.clone().json();
  if (
    !Array.isArray(names) ||
    names.length === 0 ||
    names.some(
      (name) => typeof name !== "string" || !/^[^/\\]+\.mid$/i.test(name),
    ) ||
    new Set(names).size !== names.length
  ) {
    throw new Error("The MIDI filename index is invalid.");
  }
  const urls = names.map(
    (name) => new URL(encodeURIComponent(name), MIDI_DIRECTORY).href,
  );
  const cache = await caches.open(CACHE_NAME);
  await cache.addAll([...ASSETS, ...urls]);
  await cache.put(MIDI_INDEX, response);
}

self.addEventListener("install", (event) => {
  event.waitUntil(precache());
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((names) =>
        Promise.all(
          names
            .filter(
              (name) => name.startsWith(CACHE_PREFIX) && name !== CACHE_NAME,
            )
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
