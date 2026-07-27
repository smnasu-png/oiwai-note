/* おいわいノート — オフラインキャッシュ専用の Service Worker。
 *
 * 通知はこのアプリの機能ではないので、push / showNotification は書かない。
 * （tests/test_static_assets.py がそれを機械的に確かめている）
 *
 * パスは全部相対（"./"）。将来サブパスに置いても、ZIP で配っても壊れないようにする。
 */

/* リリースのたびに手で上げる。activate で古いキャッシュを全部消す。 */
const CACHE = "oiwai-v20";

/* ここに並べたファイルは全部実在していないと addAll() ごと失敗し、
   Service Worker が入らずオフラインで白画面になる。
   tests/test_static_assets.py が実在チェックをしている。 */
const PRECACHE = [
  "./",
  "./index.html",
  "./app.css",
  "./font.css",
  "./fonts/oiwai-serif.woff2",
  "./manifest.webmanifest",
  "./js/main.js",
  "./js/anniversary.js",
  "./js/model.js",
  "./js/storage.js",
  "./js/merge.js",
  "./js/avatars.js",
  "./js/dom.js",
  "./js/views/home.js",
  "./js/views/people.js",
  "./js/views/person_row.js",
  "./js/views/calendar.js",
  "./js/views/person_edit.js",
  "./js/views/settings.js",
  "./icons/ui/home.png",
  "./icons/ui/people.png",
  "./icons/ui/calendar.png",
  "./icons/ui/settings.png",
  "./icons/ui/birthday.png",
  "./icons/ui/debut.png",
  "./icons/ui/collab.png",
  "./icons/ui/joined.png",
  "./icons/ui/milestone.png",
  "./icons/ui/custom.png",
  "./icons/ui/warn.png",
  "./icons/ui/gift.png",
  "./icons/ui/firststream.png",
  "./icons/ui/costume.png",
  "./icons/ui/met.png",
  "./icons/ui/graduation.png",
  "./icons/icon-192.png",
  "./icons/icon-512.png",
  "./icons/icon-maskable-512.png",
  "./icons/apple-touch-icon-180.png",
  "./icons/empty.png",
  "./icons/logo.png",
  "./icons/ornament.png",
  "./icons/credit-avatar.png",
  "./icons/credit-art.png",
  "./icons/sky.jpg",
  "./icons/skyband.jpg",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE)
      .then((cache) => cache.addAll(PRECACHE))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

function putInCache(request, response) {
  const copy = response.clone();
  caches.open(CACHE).then((cache) => cache.put(request, copy));
  return response;
}

self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET") return;

  const wantsHtml =
    request.mode === "navigate" ||
    (request.headers.get("accept") || "").includes("text/html");

  if (wantsHtml) {
    // HTML を cache-first にすると二度と更新できなくなる。ここは必ず network-first。
    event.respondWith(
      fetch(request)
        .then((res) => putInCache(request, res))
        .catch(() =>
          caches.match(request).then((hit) => hit || caches.match("./index.html"))
        )
    );
    return;
  }

  // css / js / 画像は cache-first（オフラインでも即出る）
  event.respondWith(
    caches
      .match(request)
      .then((hit) => hit || fetch(request).then((res) => putInCache(request, res)))
  );
});
