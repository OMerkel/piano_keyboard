/** Registration of the app-scoped offline service worker. */

/** Registers offline support when the browser supports service workers. */
export function registerOfflineSupport() {
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker
      .register(new URL("../../service-worker.js", import.meta.url), { updateViaCache: "none" })
      .catch((error) => console.error("Could not register offline support.", error));
  }
}
