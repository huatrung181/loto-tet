// Lô tô Tết: keeps the game (and its AI voice clips) on the phone so it runs with no network.
// The hash after the version is rewritten by tools/make_voice.py whenever the voice clips change.
const CACHE = "loto-tet-v6-2bbef523";
const CORE = ["./", "./index.html", "./phrases.json", "./manifest.webmanifest", "./icon-192.png", "./icon-512.png", "./fonts/oswald-digits.woff2"];

async function audioFiles() {
  try {
    const r = await fetch("./audio/index.json", { cache: "no-store" });
    if (!r.ok) return [];
    const j = await r.json();
    const ids = [...new Set(Object.values(j.clips))];
    return ["./audio/index.json", ...j.voices.flatMap((v) => ids.map((c) => `./audio/${v.id}/${c}.mp3`))];
  } catch (e) {
    return [];
  }
}

self.addEventListener("install", (e) => {
  e.waitUntil((async () => {
    const c = await caches.open(CACHE);
    // cache:"reload" skips the browser's HTTP cache so a new version never stores an old page.
    await c.addAll(CORE.map((u) => new Request(u, { cache: "reload" })));
    // Voice clips are optional: cache what exists, never fail the install over them.
    await Promise.allSettled((await audioFiles()).map((u) => c.add(u)));
  })());
  self.skipWaiting();
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

// Same-origin files: serve from the phone first, refresh in the background when online.
// Other hosts (the Supabase room) go straight to the network.
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin) return;
  e.respondWith(
    caches.match(e.request, { ignoreSearch: true }).then((hit) => {
      const net = fetch(e.request)
        .then((res) => {
          if (res && res.ok) {
            const copy = res.clone();
            caches.open(CACHE).then((c) => c.put(e.request, copy));
          }
          return res;
        })
        .catch(() => hit || caches.match("./index.html"));
      return hit || net;
    })
  );
});
