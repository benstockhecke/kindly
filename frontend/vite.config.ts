/// <reference types="vitest/config" />
// The build of kindly's app (ADR-0162). No index.html: Django renders the shell (templates/app/shell.html) and
// reads .vite/manifest.json to find the entry's script and styles. The output goes into Django's static files.
import { createHash } from "node:crypto";
import react from "@vitejs/plugin-react";
import { defineConfig, type Plugin } from "vite";

/** Writes sw.js next to the assets: the service worker with the list of files to keep in the device. Only the
 * program of the app, never an answer of the API (ADR-0162, section 2). */
function serviceWorker(): Plugin {
  return {
    name: "kindly-service-worker",
    apply: "build",
    generateBundle(_options, bundle) {
      const files = Object.keys(bundle)
        .filter((name) => name.startsWith("assets/"))
        .sort()
        .map((name) => `/static/app/${name}`);
      const version = createHash("sha256").update(files.join("|")).digest("hex").slice(0, 12);
      this.emitFile({
        type: "asset",
        fileName: "sw.js",
        source: SW_SOURCE.replace("__FILES__", JSON.stringify(files)).replace("__VERSION__", version),
      });
    },
  };
}

// Plain JavaScript on purpose: it runs as it is, in its own scope, and must stay small enough to read in one go.
// __RELEASE__ and __STATIC__ are filled in by Django when it serves /sw.js (core/spa.py: service_worker).
const SW_SOURCE = `// kindly's service worker (ADR-0162, ADR-0163): keeps the program of the app, the shell for offline use and the
// site's stylesheet, fonts, icons and chart library in the device, and shows that shell when there is no network.
// It never keeps an answer of the API or a page with a person's data: those stay encrypted with the app.
const CACHE = "kindly-app-__VERSION__-__RELEASE__";
const FILES = __FILES__;
const STATIC = __STATIC__;
const OFFLINE = "/offline/";
const OFFLINE_APP = "/offline/app/";
const STATIC_PATHS = new Set(STATIC.map((url) => new URL(url, self.location.origin).pathname));

// only a direct, good answer of the server: never one that was redirected to another page
async function keep(cache, url) {
  try {
    const answer = await fetch(url, { credentials: "same-origin", redirect: "manual", cache: "no-store" });
    if (answer.ok && answer.type === "basic" && !answer.redirected) await cache.put(url, answer);
  } catch {
    // without it the page shown offline is plainer; nothing else depends on it
  }
}

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE)
      .then((cache) => cache.addAll(FILES).then(() => Promise.all([OFFLINE, OFFLINE_APP, ...STATIC].map((url) => keep(cache, url)))))
      .then(() => self.skipWaiting()),
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((key) => key.startsWith("kindly-app-") && key !== CACHE).map((key) => caches.delete(key))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET") return;
  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith("/static/app/assets/")) {
    event.respondWith(caches.match(request, { ignoreSearch: true }).then((hit) => hit || fetch(request)));
    return;
  }
  if (STATIC_PATHS.has(url.pathname)) {
    event.respondWith(fetch(request).catch(() => caches.match(request, { ignoreSearch: true }).then((hit) => hit || Response.error())));
    return;
  }
  if (request.mode === "navigate") {
    event.respondWith(
      fetch(request).catch(() =>
        caches.match(OFFLINE_APP).then((page) => page || caches.match(OFFLINE)).then((page) => page || Response.error()),
      ),
    );
  }
});
`;

export default defineConfig({
  base: "/static/app/",
  plugins: [react(), serviceWorker()],
  build: {
    outDir: "../src/static/app",
    emptyOutDir: true,
    manifest: true,
    sourcemap: false,
    rollupOptions: { input: "src/main.tsx" },
  },
  test: {
    environment: "jsdom",
    globals: false,
    setupFiles: ["tests/setup.ts"],
    include: ["src/**/*.test.{ts,tsx}", "tests/**/*.test.ts"],
  },
});
