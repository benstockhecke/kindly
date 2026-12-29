// Registers the service worker (/sw.js, built by vite.config.ts): the program of the app in the device and a page
// without a network. Not in development builds of the browser's dev tools, and never a reason for the app to fail.
export function registerServiceWorker(): void {
  if (!("serviceWorker" in navigator) || window.location.protocol !== "https:") return;
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js", { scope: "/" }).catch(() => {
      /* without it the app works as before */
    });
  });
}
