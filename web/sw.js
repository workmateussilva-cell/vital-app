// Rede primeiro: uma publicação nova aparece logo. A cópia só serve para abrir sem rede.
// Os dados de saúde (/api/) nunca ficam guardados no telemóvel.
const CAIXA = "vital-1", FICHEIROS = ["/", "/app.js", "/graficos.js", "/lingua.js", "/estilo.css", "/icone.svg"];
self.addEventListener("install", (e) => { self.skipWaiting(); e.waitUntil(caches.open(CAIXA).then((c) => c.addAll(FICHEIROS))); });
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));
self.addEventListener("fetch", (e) => {
  const u = new URL(e.request.url);
  if (e.request.method !== "GET" || u.origin !== location.origin || !FICHEIROS.includes(u.pathname)) return;
  e.respondWith(fetch(e.request).then((r) => {
    if (r.ok) { const copia = r.clone(); caches.open(CAIXA).then((c) => c.put(u.pathname, copia)); }
    return r;
  }).catch(() => caches.match(u.pathname)));
});

// Avisos do Vital. O telemóvel exige que cada envio mostre uma notificação.
self.addEventListener("push", (e) => {
  let d = {};
  try { d = e.data.json(); } catch { /* sem texto: mostra o genérico */ }
  e.waitUntil(Promise.all([
    self.registration.showNotification(d.titulo || "Vital", { body: d.corpo || "Tem um aviso novo.", icon: "/icone-192.png", badge: "/distintivo.png", data: { ecra: d.ecra } }),
    self.navigator.setAppBadge?.().catch(() => {}),
  ]));
});
self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  const ecra = e.notification.data?.ecra || "hoje";
  e.waitUntil(self.clients.matchAll({ type: "window", includeUncontrolled: true }).then((l) => {
    if (!l.length) return self.clients.openWindow("/#" + ecra);
    l[0].postMessage({ ir: ecra });
    return l[0].focus();
  }));
});
